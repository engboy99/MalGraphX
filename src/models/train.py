import os
import sys
import argparse
import random
import json
import subprocess
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from torch_geometric.loader import DataLoader
from gnn_models import GCN, GIN
from malware_graph_dataset import (get_train_val_test_loaders,
                                   get_group_aware_loaders)


# Tunable hyperparameters resolved at startup with the precedence
# CLI flag > gnn_best_params.json > the hardcoded fallbacks below.
# Mirrors baseline_classifiers.build_models(), so a tuned config reaches every
# entry point (the E3 grid, ad-hoc runs) without each one re-forwarding flags.
TUNED_PARAMS_PATH = (Path(__file__).resolve().parent.parent.parent
                     / 'results' / 'rigor' / 'gnn_best_params.json')

_PARAM_FALLBACKS = {
    'lr': 0.001,
    'weight_decay': 1e-4,
    'hidden_channels': 64,
    'num_layers': 3,
}


def load_tuned_params(model_name, path=None):
    """Winning params for one model family from the tuning artifact, or {}."""
    try:
        with open(path or TUNED_PARAMS_PATH) as f:
            return json.load(f).get(model_name, {})
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def resolve_params(args):
    """Fill any hyperparameter left as None from the tuned file, else the
    fallback. Returns the source of each value for provenance in the run JSON."""
    tuned = load_tuned_params(args.model, args.tuned_params)
    sources = {}
    for name, fallback in _PARAM_FALLBACKS.items():
        if getattr(args, name) is not None:
            sources[name] = 'cli'
        elif name in tuned:
            setattr(args, name, tuned[name])
            sources[name] = 'tuned'
        else:
            setattr(args, name, fallback)
            sources[name] = 'default'
    return sources


def set_seed(seed):
    """Seed python/numpy/torch BEFORE model construction (weight init)."""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def git_hash():
    try:
        return subprocess.check_output(
            ['git', 'rev-parse', '--short', 'HEAD'],
            stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return 'unknown'


def train(model, loader, optimizer, device):
    model.train()
    total_loss = 0
    correct = 0
    for data in loader:
        data = data.to(device)
        optimizer.zero_grad()
        if data.x is None:
            data.x = torch.ones((data.num_nodes, 1), device=device)
        out = model(data.x, data.edge_index, data.batch)
        loss = F.cross_entropy(out, data.y)
        loss.backward()
        optimizer.step()
        total_loss += loss.item() * data.num_graphs
        pred = out.argmax(dim=1)
        correct += int((pred == data.y).sum())
    return total_loss / len(loader.dataset), correct / len(loader.dataset)


@torch.no_grad()
def evaluate_loss_acc(model, loader, device):
    model.eval()
    total_loss = 0
    correct = 0
    for data in loader:
        data = data.to(device)
        if data.x is None:
            data.x = torch.ones((data.num_nodes, 1), device=device)
        out = model(data.x, data.edge_index, data.batch)
        total_loss += F.cross_entropy(out, data.y).item() * data.num_graphs
        pred = out.argmax(dim=1)
        correct += int((pred == data.y).sum())
    return total_loss / len(loader.dataset), correct / len(loader.dataset)


@torch.no_grad()
def collect_predictions(model, loader, device):
    """Return (y_true, y_pred) numpy arrays over the loader, in order."""
    model.eval()
    ys, ps = [], []
    for data in loader:
        data = data.to(device)
        if data.x is None:
            data.x = torch.ones((data.num_nodes, 1), device=device)
        out = model(data.x, data.edge_index, data.batch)
        ps.append(out.argmax(dim=1).cpu().numpy())
        ys.append(data.y.cpu().numpy())
    if not ys:
        return np.array([]), np.array([])
    return np.concatenate(ys), np.concatenate(ps)


def classification_metrics(y_true, y_pred):
    """accuracy, macro-F1, per-class F1, macro precision/recall, MCC."""
    from sklearn.metrics import (accuracy_score, f1_score, precision_score,
                                 recall_score, matthews_corrcoef)
    if len(y_true) == 0:
        return {}
    return {
        'accuracy': float(accuracy_score(y_true, y_pred)),
        'f1_macro': float(f1_score(y_true, y_pred, average='macro', zero_division=0)),
        'precision_macro': float(precision_score(y_true, y_pred, average='macro', zero_division=0)),
        'recall_macro': float(recall_score(y_true, y_pred, average='macro', zero_division=0)),
        'mcc': float(matthews_corrcoef(y_true, y_pred)) if len(set(y_true)) > 1 else 0.0,
        'per_class_f1': [float(x) for x in
                         f1_score(y_true, y_pred, average=None, zero_division=0)],
    }


def dedup_test_metrics(model, test_dataset, test_names, cluster_map_path, device,
                       batch_size):
    """Metrics on one representative per cluster (dedup-honesty view)."""
    if not cluster_map_path or not Path(cluster_map_path).exists() or not test_names:
        return {}
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from split_utils import load_cluster_map, dedup_representatives
    cmap = load_cluster_map(cluster_map_path)
    keep = dedup_representatives(test_names, cmap)
    # test_dataset.samples order matches test_names order (both from split)
    idxs = [i for i, n in enumerate(test_names) if n in keep]
    if not idxs:
        return {}
    graphs = [test_dataset[i] for i in idxs]
    loader = DataLoader(graphs, batch_size=batch_size, shuffle=False)
    y_true, y_pred = collect_predictions(model, loader, device)
    return classification_metrics(y_true, y_pred)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', type=str, default='GCN', choices=['GCN', 'GIN'])
    parser.add_argument('--epochs', type=int, default=100)
    parser.add_argument('--batch_size', type=int, default=64)
    # None = "not set on the CLI" -> resolve_params() fills it from
    # gnn_best_params.json, else from _PARAM_FALLBACKS.
    parser.add_argument('--lr', type=float, default=None)
    parser.add_argument('--patience', type=int, default=20)
    parser.add_argument('--tool', type=str, required=True, choices=['angr', 'ghidra', 'radare2'])
    parser.add_argument('--graph-type', type=str, default='fcg', choices=['fcg', 'cfg'])
    parser.add_argument('--processed-dir', type=str, default='data/processed')
    parser.add_argument('--manifest', type=str, default='data/processed/balanced_family_manifest_v2.txt')
    parser.add_argument('--cluster-map', type=str, default='data/processed/cluster_map.csv')
    parser.add_argument('--output-json', type=str, default='results/rigor/gnn_runs/result.json')
    parser.add_argument('--weight-decay', type=float, default=None)
    parser.add_argument('--binary', action='store_true')
    parser.add_argument('--hidden-channels', type=int, default=None)
    parser.add_argument('--num-layers', type=int, default=None)
    parser.add_argument('--tuned-params', type=str, default=None,
                        help='path to gnn_best_params.json (default: '
                             'results/rigor/gnn_best_params.json). Values here '
                             'are used only for flags not given on the CLI.')
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--checkpoint-suffix', type=str, default='')
    parser.add_argument('--checkpoint-dir', type=str, default='models/checkpoints',
                        help='where to write the best checkpoint. Only '
                             'models/checkpoints/*.pt is force-tracked in git; '
                             'point throwaway runs (e.g. tuning) elsewhere so '
                             'their .pt files are gitignored and cannot be '
                             'committed even if a run is interrupted.')
    parser.add_argument('--legacy-split', action='store_true',
                        help='use the old torch.randperm split (not group-aware)')
    args = parser.parse_args()
    param_sources = resolve_params(args)

    set_seed(args.seed)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"Using device: {device} | seed={args.seed}")
    print(f"Hyperparameters: lr={args.lr} weight_decay={args.weight_decay} "
          f"hidden={args.hidden_channels} layers={args.num_layers} "
          f"(source: {param_sources})")

    print(f"Loading {args.tool} {args.graph_type} dataset...")
    test_names = None
    test_dataset = None
    if args.legacy_split:
        train_loader, val_loader, test_loader, dataset = get_train_val_test_loaders(
            processed_dir=args.processed_dir, tool=args.tool,
            graph_type=args.graph_type, manifest_path=args.manifest,
            batch_size=args.batch_size, seed=args.seed, binary_mode=args.binary)
        num_features = dataset.num_node_features
        num_classes = dataset.num_classes
    else:
        (train_loader, val_loader, test_loader,
         datasets, split_record) = get_group_aware_loaders(
            processed_dir=args.processed_dir, tool=args.tool,
            graph_type=args.graph_type, manifest_path=args.manifest,
            cluster_map_path=args.cluster_map, batch_size=args.batch_size,
            seed=args.seed, binary_mode=args.binary)
        num_features = datasets['train'].num_node_features
        num_classes = datasets['train'].num_classes
        test_dataset = datasets['test']
        # test_names must align with test_dataset.samples order
        test_names = [Path(p).name.replace('_run1.pkl', '')
                      for p, _ in test_dataset.samples]

    ModelCls = GCN if args.model == 'GCN' else GIN
    model = ModelCls(num_node_features=num_features, num_classes=num_classes,
                     hidden_channels=args.hidden_channels,
                     num_layers=args.num_layers).to(device)

    optimizer = torch.optim.Adam(model.parameters(), lr=args.lr,
                                 weight_decay=args.weight_decay)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode='min', factor=0.5, patience=10, min_lr=1e-6)

    best_val_loss = float('inf')
    best_val_acc = 0.0
    best_val_f1 = 0.0
    patience_counter = 0
    os.makedirs(args.checkpoint_dir, exist_ok=True)
    binary_suffix = '_binary' if args.binary else ''
    save_path = os.path.join(
        args.checkpoint_dir,
        f'best_{args.model.lower()}_{args.tool}'
        f'_{args.graph_type}{binary_suffix}{args.checkpoint_suffix}.pt')

    print(f"Training {args.model} for up to {args.epochs} epochs...")
    epoch = 0
    for epoch in range(1, args.epochs + 1):
        train_loss, train_acc = train(model, train_loader, optimizer, device)
        val_loss, val_acc = evaluate_loss_acc(model, val_loader, device)
        scheduler.step(val_loss)
        print(f"Epoch {epoch:03d} | train {train_loss:.4f}/{train_acc:.4f} "
              f"| val {val_loss:.4f}/{val_acc:.4f}")
        if val_loss < best_val_loss:
            best_val_loss, best_val_acc, patience_counter = val_loss, val_acc, 0
            # Macro-F1 on the val split at the checkpointed (min val-loss) epoch.
            # This is the signal tune_gnn.py selects on: kept as macro-F1 so
            # hyperparameter selection matches the metric used everywhere else
            # (E3 report, baselines, decision-matrix gnn_f1). Computed only on
            # improvement epochs, so the extra val pass is cheap.
            vy_true, vy_pred = collect_predictions(model, val_loader, device)
            best_val_f1 = classification_metrics(vy_true, vy_pred).get('f1_macro', 0.0)
            torch.save(model.state_dict(), save_path)
        else:
            patience_counter += 1
            if patience_counter >= args.patience:
                print(f"Early stopping at epoch {epoch}")
                break

    if os.path.exists(save_path):
        model.load_state_dict(torch.load(save_path))

    y_true, y_pred = collect_predictions(model, test_loader, device)
    full_metrics = classification_metrics(y_true, y_pred)
    dedup_metrics = {}
    if not args.legacy_split:
        dedup_metrics = dedup_test_metrics(
            model, test_dataset, test_names, args.cluster_map, device,
            args.batch_size)

    print(f"\nTest (full):  acc={full_metrics.get('accuracy', 0):.4f} "
          f"f1_macro={full_metrics.get('f1_macro', 0):.4f}")
    if dedup_metrics:
        print(f"Test (dedup): acc={dedup_metrics.get('accuracy', 0):.4f} "
              f"f1_macro={dedup_metrics.get('f1_macro', 0):.4f}")

    result = {
        'model': args.model, 'tool': args.tool, 'graph_type': args.graph_type,
        'seed': args.seed,
        'binary_mode': args.binary,
        'test_full': full_metrics,
        'test_dedup': dedup_metrics,
        'best_val_loss': best_val_loss, 'best_val_acc': best_val_acc,
        'best_val_f1': best_val_f1,
        'hidden_channels': args.hidden_channels, 'num_layers': args.num_layers,
        'lr': args.lr, 'weight_decay': args.weight_decay,
        'param_sources': param_sources,
        'epochs_trained': epoch,
        'manifest': args.manifest, 'cluster_map': args.cluster_map,
        'checkpoint': save_path, 'git_hash': git_hash(),
    }

    # Write a self-contained per-run JSON (key includes seed & binary_mode,
    # so multi-seed runs never overwrite each other).
    os.makedirs(os.path.dirname(args.output_json), exist_ok=True)
    with open(args.output_json, 'w') as f:
        json.dump(result, f, indent=2)
    print(f"Result saved to {args.output_json}")


if __name__ == '__main__':
    main()
