"""
P3 — GNN explanation signatures (docs/family_pattern_discovery_plan.md §4).

Runs PyG's GNNExplainer over the rigor checkpoints (best model per tool,
all 5 seeds) on every CORRECTLY-classified test-split graph. Each
explanation's top-k node subgraph is characterized with the 22-dim P2 motif
vector, turning thousands of explanation subgraphs into comparable
fingerprints. Per family we report the dominant explanation motif profile
and its coverage (fraction of graphs whose fingerprint matches at cosine
>= 0.8).

While the model is loaded we also record the raw fidelity numbers used by
validate_signatures.py: the confidence drop from deleting the explanation's
top-k nodes vs deleting k random nodes.

Requires torch + torch_geometric (Linux/GPU box). Test graphs only — the
model never trained on them, so aggregated explanations describe
generalizing behavior, not memorization.

    python src/explainability/gnn_explainer_runner.py --tools ghidra --graph-type fcg --seeds 0 1 2 3 4
    python src/explainability/gnn_explainer_runner.py --limit 10   # smoke run

Outputs (under --output):
    explanations/raw/{model}_{tool}_{gt}_seed{s}.jsonl   per-graph records
    explanations/{family}/*.png                          top exemplar subgraphs
    p3_explanation_signatures_{tool}_{gt}.json/.md, p3_meta.json
"""

import sys
import json
import argparse
import logging
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / 'src' / 'models'))

from src.explainability.pattern_utils import (  # noqa: E402
    FAMILIES, TOOLS, MOTIF_KEYS, load_thresholds, discovery_split,
    load_graph, motif_vector, motif_array, cosine_sim, run_meta, write_json)

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)


def checkpoint_path(model_name, tool, graph_type, seed):
    return (PROJECT_ROOT / 'models' / 'checkpoints' /
            f'best_{model_name.lower()}_{tool}_{graph_type}_rigor_seed{seed}.pt')


def build_model(model_name, device):
    from gnn_models import GCN, GIN
    from malware_graph_dataset import FAMILY_TO_LABEL
    cls = {'GCN': GCN, 'GIN': GIN}[model_name]
    return cls(num_node_features=5, num_classes=len(FAMILY_TO_LABEL),
               hidden_channels=64, num_layers=3).to(device)


def predict(model, data, device):
    """(predicted label, softmax confidence of that label)."""
    import torch
    with torch.no_grad():
        batch = torch.zeros(data.num_nodes, dtype=torch.long, device=device)
        out = model(data.x.to(device), data.edge_index.to(device), batch)
        probs = torch.softmax(out, dim=1)[0]
        pred = int(probs.argmax())
        return pred, float(probs[pred])


def confidence_without_nodes(model, data, drop_idx, target, device):
    """Softmax confidence of `target` after deleting the given node indices."""
    import torch
    from torch_geometric.utils import subgraph
    keep = torch.ones(data.num_nodes, dtype=torch.bool)
    keep[list(drop_idx)] = False
    if int(keep.sum()) == 0:
        return None
    edge_index, _ = subgraph(keep, data.edge_index, relabel_nodes=True,
                             num_nodes=data.num_nodes)
    x = data.x[keep].to(device)
    with torch.no_grad():
        batch = torch.zeros(x.size(0), dtype=torch.long, device=device)
        out = model(x, edge_index.to(device), batch)
        return float(torch.softmax(out, dim=1)[0][target])


def explain_graph(explainer, data, device):
    """Node-importance mask (np array [num_nodes]) from GNNExplainer."""
    import torch
    batch = torch.zeros(data.num_nodes, dtype=torch.long, device=device)
    explanation = explainer(x=data.x.to(device),
                            edge_index=data.edge_index.to(device),
                            batch=batch)
    return explanation.node_mask.detach().cpu().numpy().reshape(-1)


def run_seed(model_name, tool, graph_type, seed, args, thresholds, device):
    """Explain every correctly-classified test graph for one checkpoint."""
    import torch
    from torch_geometric.explain import Explainer, GNNExplainer
    from malware_graph_dataset import nx_to_pyg, FAMILY_TO_LABEL

    ckpt = checkpoint_path(model_name, tool, graph_type, seed)
    if not ckpt.exists():
        logger.warning(f'missing checkpoint {ckpt.name} — skipping')
        return []
    model = build_model(model_name, device)
    model.load_state_dict(torch.load(ckpt, map_location=device))
    model.eval()

    explainer = Explainer(
        model=model,
        algorithm=GNNExplainer(epochs=thresholds['explainer_epochs']),
        explanation_type='model',
        node_mask_type='object',
        edge_mask_type='object',
        model_config=dict(mode='multiclass_classification',
                          task_level='graph', return_type='raw'),
    )

    # Test split for THIS seed (matches the checkpoint's training split)
    _, _, test_names, name_to_family, _ = discovery_split(
        args.manifest, args.cluster_map, seed=seed)
    rng = np.random.default_rng(args.seed + seed)
    k = thresholds['top_k_nodes']

    records, per_family = [], {}
    for name in sorted(test_names):
        family = name_to_family[name]
        if args.max_per_family and per_family.get(family, 0) >= args.max_per_family:
            continue
        if args.limit and len(records) >= args.limit:
            break
        g = load_graph(args.processed_dir, tool, graph_type, name)
        if g is None or g.number_of_nodes() < thresholds['min_nodes']:
            continue
        data = nx_to_pyg(g, FAMILY_TO_LABEL[family])
        if data is None:
            continue

        pred, conf = predict(model, data, device)
        if pred != FAMILY_TO_LABEL[family]:
            continue  # only correctly-classified graphs (§4 P3)

        try:
            mask = explain_graph(explainer, data, device)
        except Exception as e:
            logger.warning(f'explainer failed on {name}: {e}')
            continue

        top_idx = np.argsort(-mask)[:min(k, data.num_nodes)]
        nodes = list(g.nodes())
        sub_nodes = [nodes[i] for i in top_idx]
        fingerprint = motif_vector(g.subgraph(sub_nodes))

        # Raw fidelity numbers (consumed by validate_signatures.py)
        conf_expl = confidence_without_nodes(model, data, top_idx, pred, device)
        rand_idx = rng.choice(data.num_nodes, size=len(top_idx), replace=False)
        conf_rand = confidence_without_nodes(model, data, rand_idx, pred, device)

        records.append({
            'name': name, 'family': family, 'seed': seed,
            'tool': tool, 'graph_type': graph_type, 'model': model_name,
            'confidence': conf,
            'drop_explanation': None if conf_expl is None else conf - conf_expl,
            'drop_random': None if conf_rand is None else conf - conf_rand,
            'top_nodes': [str(n) for n in sub_nodes],
            'fingerprint': {mk: float(v) for mk, v in fingerprint.items()},
        })
        per_family[family] = per_family.get(family, 0) + 1

    logger.info(f'{model_name} {tool}_{graph_type} seed{seed}: '
                f'{len(records)} explanations')
    return records


def aggregate(records, coverage_cosine):
    """
    Per family: dominant explanation motif profile (mean of L2-normalized
    fingerprints) + coverage (fraction with cosine >= threshold).
    """
    out = {}
    for fam in FAMILIES:
        fam_recs = [r for r in records if r['family'] == fam]
        if not fam_recs:
            out[fam] = {'n_explanations': 0}
            continue
        vecs = []
        for r in fam_recs:
            v = motif_array(r['fingerprint'])
            n = np.linalg.norm(v)
            vecs.append(v / n if n > 0 else v)
        mat = np.stack(vecs)
        dominant = mat.mean(axis=0)
        dn = np.linalg.norm(dominant)
        if dn > 0:
            dominant = dominant / dn
        cosines = [cosine_sim(v, dominant) for v in vecs]
        matches = [c >= coverage_cosine for c in cosines]
        top_dims = np.argsort(-dominant)[:5]
        out[fam] = {
            'n_explanations': len(fam_recs),
            'dominant_profile': dict(zip(MOTIF_KEYS, dominant.tolist())),
            'dominant_top_motifs': [MOTIF_KEYS[i] for i in top_dims
                                    if dominant[i] > 0],
            'coverage': float(np.mean(matches)),
            'cosine_mean': float(np.mean(cosines)),
            'cosine_std': float(np.std(cosines)),
        }
        # exemplars for visualization: highest cosine to dominant profile
        order = np.argsort(-np.array(cosines))[:3]
        out[fam]['exemplars'] = [
            {'name': fam_recs[i]['name'], 'seed': fam_recs[i]['seed'],
             'top_nodes': fam_recs[i]['top_nodes'],
             'cosine': float(cosines[i])}
            for i in order]
    return out


def draw_exemplars(agg, tool, graph_type, args, out_root):
    """PNG of each family's top explanation subgraphs (plan §6)."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import networkx as nx

    for fam, info in agg.items():
        for ex in info.get('exemplars', []):
            g = load_graph(args.processed_dir, tool, graph_type, ex['name'])
            if g is None:
                continue
            node_set = set(ex['top_nodes'])
            sub = g.subgraph([n for n in g.nodes() if str(n) in node_set])
            if sub.number_of_nodes() == 0:
                continue
            fam_dir = out_root / fam
            fam_dir.mkdir(parents=True, exist_ok=True)
            fig, ax = plt.subplots(figsize=(5, 4))
            pos = nx.spring_layout(sub, seed=42)
            nx.draw_networkx(sub, pos=pos, ax=ax, node_size=220,
                             node_color='#d62728', font_size=6,
                             with_labels=False, arrows=True)
            ax.set_title(f'{fam} — {ex["name"][:16]}… '
                         f'(seed {ex["seed"]}, cos {ex["cosine"]:.2f})',
                         fontsize=9)
            ax.axis('off')
            fig.tight_layout()
            fig.savefig(fam_dir / f'{tool}_{graph_type}_{ex["name"][:24]}'
                                  f'_seed{ex["seed"]}.png', dpi=150)
            plt.close(fig)


def write_markdown(agg, model_name, tool, graph_type, path):
    lines = [f'# P3 — GNN explanation signatures ({model_name} '
             f'{tool} {graph_type})', '',
             '| Family | n | Coverage | Cosine (mean±std) | Dominant motifs |',
             '|---|---|---|---|---|']
    for fam in FAMILIES:
        info = agg.get(fam, {})
        if not info.get('n_explanations'):
            lines.append(f'| {fam} | 0 | – | – | _no correct test graphs '
                         'explained_ |')
            continue
        lines.append(
            f"| {fam} | {info['n_explanations']} | {info['coverage']:.2f} | "
            f"{info['cosine_mean']:.2f}±{info['cosine_std']:.2f} | "
            f"{', '.join(info['dominant_top_motifs'][:4])} |")
    lines += ['', 'Coverage = fraction of correctly-classified test graphs '
              'whose explanation-subgraph motif fingerprint matches the '
              'family dominant profile at cosine >= 0.8. High coverage = one '
              'consistent structure recognizes the family; low coverage = '
              'heterogeneous cues (also a finding).', '']
    Path(path).write_text('\n'.join(lines), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    parser.add_argument('--processed-dir', default='data/processed')
    parser.add_argument('--manifest',
                        default='data/processed/balanced_family_manifest_v2.txt')
    parser.add_argument('--cluster-map', default='data/processed/cluster_map.csv')
    parser.add_argument('--tools', nargs='+', default=TOOLS)
    parser.add_argument('--graph-type', default='fcg', choices=['fcg', 'cfg'])
    parser.add_argument('--model', default='GIN', choices=['GCN', 'GIN'],
                        help='best rigor model (GIN won every combo)')
    parser.add_argument('--seeds', type=int, nargs='+', default=[0, 1, 2, 3, 4])
    parser.add_argument('--output', default='results/patterns')
    parser.add_argument('--limit', type=int, default=0,
                        help='total explanation cap per seed (smoke gate)')
    parser.add_argument('--max-per-family', type=int, default=0)
    parser.add_argument('--seed', type=int, default=42,
                        help='rng seed for the random-fidelity baseline')
    parser.add_argument('--no-plots', action='store_true')
    args = parser.parse_args()

    import torch
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    logger.info(f'device: {device}')

    thresholds = load_thresholds()
    out_dir = PROJECT_ROOT / args.output
    raw_dir = out_dir / 'explanations' / 'raw'
    raw_dir.mkdir(parents=True, exist_ok=True)

    for tool in args.tools:
        all_records = []
        for seed in args.seeds:
            records = run_seed(args.model, tool, args.graph_type, seed,
                               args, thresholds, device)
            jsonl = raw_dir / (f'{args.model}_{tool}_{args.graph_type}'
                               f'_seed{seed}.jsonl')
            with open(jsonl, 'w') as f:
                for r in records:
                    f.write(json.dumps(r) + '\n')
            all_records.extend(records)
        if not all_records:
            logger.warning(f'{tool}: no explanations produced')
            continue

        agg = aggregate(all_records, thresholds['coverage_cosine'])
        write_json(out_dir / f'p3_explanation_signatures_{tool}_'
                             f'{args.graph_type}.json',
                   {'model': args.model, 'families': agg})
        write_markdown(agg, args.model, tool, args.graph_type,
                       out_dir / f'p3_explanation_signatures_{tool}_'
                                 f'{args.graph_type}.md')
        if not args.no_plots:
            draw_exemplars(agg, tool, args.graph_type, args,
                           out_dir / 'explanations')

    write_json(out_dir / 'p3_meta.json', run_meta(
        step='p3_gnn_explainer', model=args.model, seeds=args.seeds,
        graph_type=args.graph_type, tools=args.tools, thresholds=thresholds,
        manifest=str(args.manifest), cluster_map=str(args.cluster_map),
        limit=args.limit, max_per_family=args.max_per_family))
    logger.info('P3 done')


if __name__ == '__main__':
    main()
