"""
E4 — cross-decompiler transfer (docs/decompiler_comparison_plan.md §4, RQ4).

Train on tool A's graphs, test on tool B's graphs — a 3×3 matrix. Node features
are the same 5 topology dims for every tool, so a GNN checkpoint trained on tool
A is input-compatible with tool B's graphs. The test set is the SHARED set of
test binary names (recomputed deterministically from the group-aware split and
hard-asserted identical across tools), so every cell scores the same binaries.

    python scripts/cross_decompiler_eval.py --graph-type fcg --model GCN --seed 0

Outputs: results/rigor/cross_decompiler/transfer_{model}_{gt}.csv + summary md.
"""

import sys
import csv
import argparse
from pathlib import Path

import numpy as np
import torch
from torch_geometric.loader import DataLoader

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / 'src' / 'models'))
from gnn_models import GCN, GIN
from malware_graph_dataset import MalwareGraphDataset, FAMILY_TO_LABEL
from split_utils import (read_manifest, family_of, load_cluster_map,
                         make_group_aware_split, assert_no_cluster_spans)

TOOLS = ['angr', 'ghidra', 'radare2']


def shared_test_names(manifest, cluster_map_path, seed):
    """Deterministic group-aware test-split names (tool-independent)."""
    lines = read_manifest(manifest)
    names = [Path(l).stem for l in lines]  # .stem matches '<stem>_run1.pkl'
    families = [family_of(l) for l in lines]
    cmap = load_cluster_map(cluster_map_path) if Path(cluster_map_path).exists() else {}
    _, _, test = make_group_aware_split(names, families, cmap, seed=seed)
    assert_no_cluster_spans([test], cmap, context='cross-decompiler-test')
    return dict(zip(names, families)), test


# Worker state for materialize(); set before the pool forks (copy-on-write).
_MAT_DS = None


def _materialize_one(i):
    return _MAT_DS[i]


def materialize(dataset, workers):
    """Convert every graph in the dataset to a PyG Data object (CPU-bound)."""
    global _MAT_DS
    if len(dataset) == 0:
        return []
    if workers > 1:
        import multiprocessing as mp
        _MAT_DS = dataset
        with mp.get_context('fork').Pool(workers) as pool:
            graphs = pool.map(_materialize_one, range(len(dataset)), chunksize=8)
        _MAT_DS = None
        return graphs
    return [dataset[i] for i in range(len(dataset))]


@torch.no_grad()
def eval_on(model, graphs, device, batch_size=64):
    from sklearn.metrics import f1_score, accuracy_score
    if not graphs:
        return None, None
    loader = DataLoader(graphs, batch_size=batch_size, shuffle=False)
    model.eval()
    ys, ps = [], []
    for data in loader:
        data = data.to(device)
        if data.x is None:
            data.x = torch.ones((data.num_nodes, 1), device=device)
        out = model(data.x, data.edge_index, data.batch)
        ps.append(out.argmax(1).cpu().numpy())
        ys.append(data.y.cpu().numpy())
    y, p = np.concatenate(ys), np.concatenate(ps)
    return (float(accuracy_score(y, p)),
            float(f1_score(y, p, average='macro', zero_division=0)))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--graph-type', default='fcg', choices=['fcg', 'cfg'])
    parser.add_argument('--model', default='GCN', choices=['GCN', 'GIN'])
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--processed-dir', default='data/processed')
    parser.add_argument('--manifest',
                        default='data/processed/balanced_family_manifest_v2.txt')
    parser.add_argument('--cluster-map', default='data/processed/cluster_map.csv')
    parser.add_argument('--checkpoint-suffix', default=None,
                        help='defaults to _rigor_seed{seed}')
    parser.add_argument('--hidden-channels', type=int, default=64)
    parser.add_argument('--num-layers', type=int, default=3)
    parser.add_argument('--out-dir', default='results/rigor/cross_decompiler')
    parser.add_argument('--workers', type=int, default=1,
                        help='parallel workers for test-graph materialization')
    args = parser.parse_args()

    suffix = args.checkpoint_suffix or f'_rigor_seed{args.seed}'
    name_to_family, test_names = shared_test_names(
        args.manifest, args.cluster_map, args.seed)
    test_pairs = [(n, name_to_family[n]) for n in test_names]
    ModelCls = GCN if args.model == 'GCN' else GIN

    # Materialize each tool's test graphs once (CPU-bound; fork pool), BEFORE
    # any CUDA work so forking is safe — then reuse across all train tools.
    test_graphs = {}
    for test_tool in TOOLS:
        ds = MalwareGraphDataset(args.processed_dir, test_tool,
                                 args.graph_type, names=test_pairs)
        test_graphs[test_tool] = materialize(ds, args.workers)
        print(f'  materialized {len(test_graphs[test_tool])} test graphs '
              f'for {test_tool} ({args.workers} worker(s))')

    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

    matrix = {}  # (train_tool, test_tool) -> (acc, f1)
    for train_tool in TOOLS:
        ckpt = (PROJECT_ROOT / 'models' / 'checkpoints' /
                f'best_{args.model.lower()}_{train_tool}_{args.graph_type}{suffix}.pt')
        if not ckpt.exists():
            print(f'  missing checkpoint: {ckpt.name} — skipping row {train_tool}')
            continue
        model = ModelCls(num_node_features=5, num_classes=len(FAMILY_TO_LABEL),
                         hidden_channels=args.hidden_channels,
                         num_layers=args.num_layers).to(device)
        model.load_state_dict(torch.load(ckpt, map_location=device))

        for test_tool in TOOLS:
            acc, f1 = eval_on(model, test_graphs[test_tool], device)
            matrix[(train_tool, test_tool)] = (acc, f1)
            tag = 'self ' if train_tool == test_tool else 'trans'
            print(f'  train={train_tool:<8} test={test_tool:<8} [{tag}] '
                  f'f1={f1 if f1 is not None else float("nan"):.4f}')

    out_dir = PROJECT_ROOT / args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / f'transfer_{args.model}_{args.graph_type}_seed{args.seed}.csv'
    with open(csv_path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['train_tool', 'test_tool', 'accuracy', 'f1_macro'])
        for (tr, te), (acc, f1) in sorted(matrix.items()):
            w.writerow([tr, te, acc, f1])

    # portability: mean off-diagonal f1 per train tool
    lines = [f'# Cross-decompiler transfer — {args.model} {args.graph_type} '
             f'seed {args.seed}', '',
             '| Train ↓ / Test → | ' + ' | '.join(TOOLS) + ' | off-diag mean |',
             '|---|' + '---|' * (len(TOOLS) + 1)]
    for tr in TOOLS:
        cells, off = [], []
        for te in TOOLS:
            f1 = matrix.get((tr, te), (None, None))[1]
            cells.append(f'{f1:.3f}' if f1 is not None else 'n/a')
            if tr != te and f1 is not None:
                off.append(f1)
        offmean = f'{np.mean(off):.3f}' if off else 'n/a'
        lines.append(f'| {tr} | ' + ' | '.join(cells) + f' | {offmean} |')
    md = out_dir / f'transfer_{args.model}_{args.graph_type}_seed{args.seed}.md'
    md.write_text('\n'.join(lines), encoding='utf-8')
    print(f'\nMatrix -> {csv_path}\nSummary -> {md}')


if __name__ == '__main__':
    main()
