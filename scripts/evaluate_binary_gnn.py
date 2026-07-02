"""
Binary GNN Evaluation Script.

Loads the best checkpoints identified by run_binary_gnn_search.py
(results/binary_gnn_results/best_configs.json) and evaluates each on
the held-out test split, producing:

  results/binary_gnn_results/
    evaluation_results.json        — full numeric results
    comparison_table.md            — markdown summary, sorted by AUC-ROC
    gcn_confusion_matrices.png     — 2×3 grid of CMs for GCN
    gin_confusion_matrices.png     — 2×3 grid of CMs for GIN
    gcn_roc_curves.png             — all 6 GCN ROC curves on one axes
    gin_roc_curves.png             — all 6 GIN ROC curves on one axes

Usage (from project root):
    python scripts/evaluate_binary_gnn.py
"""

import sys
import json
import torch
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from pathlib import Path
from sklearn.metrics import (
    accuracy_score, f1_score, precision_score, recall_score,
    roc_auc_score, confusion_matrix, roc_curve,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / 'src' / 'models'))

from gnn_models import GCN, GIN
from malware_graph_dataset import get_train_val_test_loaders

RESULTS_DIR = PROJECT_ROOT / 'results' / 'binary_gnn_results'
MANIFEST    = PROJECT_ROOT / 'data' / 'common_graphs' / 'common_manifest_labeled.txt'
DATA_DIR    = PROJECT_ROOT / 'data' / 'common_graphs'

TOOL_ORDER  = ['angr', 'ghidra', 'radare2']
GTYPE_ORDER = ['cfg', 'fcg']
CLASS_NAMES = ['Benign', 'Malware']


def evaluate_model(cfg, device):
    model_name = cfg['model']
    tool       = cfg['tool']
    gtype      = cfg['graph_type']
    h          = cfg['hidden_channels']
    l          = cfg['num_layers']
    ckpt_path  = PROJECT_ROOT / cfg['checkpoint']

    if not ckpt_path.exists():
        print(f'  SKIP: checkpoint not found — {ckpt_path.name}')
        return None

    _, _, test_loader, dataset = get_train_val_test_loaders(
        processed_dir=str(DATA_DIR),
        tool=tool,
        graph_type=gtype,
        manifest_path=str(MANIFEST),
        batch_size=64,
        binary_mode=True,
        seed=42,
    )

    ModelClass = GCN if model_name == 'GCN' else GIN
    model = ModelClass(
        num_node_features=dataset.num_node_features,
        num_classes=2,
        hidden_channels=h,
        num_layers=l,
    ).to(device)
    model.load_state_dict(torch.load(str(ckpt_path), map_location=device, weights_only=False))
    model.eval()

    all_preds, all_labels, all_probs = [], [], []
    with torch.no_grad():
        for data in test_loader:
            data = data.to(device)
            if data.x is None:
                data.x = torch.ones((data.num_nodes, 1), device=device)
            out   = model(data.x, data.edge_index, data.batch)
            probs = torch.softmax(out, dim=1)
            all_probs.extend(probs[:, 1].cpu().numpy())
            all_preds.extend(out.argmax(dim=1).cpu().numpy())
            all_labels.extend(data.y.cpu().numpy())

    y_true  = np.array(all_labels)
    y_pred  = np.array(all_preds)
    y_proba = np.array(all_probs)

    fpr, tpr, _ = roc_curve(y_true, y_proba)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])

    return {
        'model':           model_name,
        'tool':            tool,
        'graph_type':      gtype,
        'hidden_channels': h,
        'num_layers':      l,
        'accuracy':        float(accuracy_score(y_true, y_pred)),
        'f1':              float(f1_score(y_true, y_pred, pos_label=1, zero_division=0)),
        'precision':       float(precision_score(y_true, y_pred, pos_label=1, zero_division=0)),
        'recall':          float(recall_score(y_true, y_pred, pos_label=1, zero_division=0)),
        'auc_roc':         float(roc_auc_score(y_true, y_proba)),
        'confusion_matrix': cm.tolist(),
        'roc_fpr':          fpr.tolist(),
        'roc_tpr':          tpr.tolist(),
    }


def plot_confusion_matrices(results, model_name, out_path):
    entries = [r for r in results if r['model'] == model_name]
    fig, axes = plt.subplots(2, 3, figsize=(13, 9))
    fig.suptitle(f'{model_name} — Binary Confusion Matrices (Benign vs Malware)',
                 fontsize=14, fontweight='bold')

    for row_idx, gtype in enumerate(GTYPE_ORDER):
        for col_idx, tool in enumerate(TOOL_ORDER):
            ax = axes[row_idx][col_idx]
            match = next((r for r in entries if r['tool'] == tool and r['graph_type'] == gtype), None)
            if match is None:
                ax.set_visible(False)
                continue
            cm = np.array(match['confusion_matrix'])
            im = ax.imshow(cm, cmap='Blues')
            ax.set_xticks([0, 1]); ax.set_xticklabels(CLASS_NAMES)
            ax.set_yticks([0, 1]); ax.set_yticklabels(CLASS_NAMES)
            ax.set_xlabel('Predicted'); ax.set_ylabel('True')
            ax.set_title(f'{tool} / {gtype.upper()}\nAcc={match["accuracy"]:.3f}  AUC={match["auc_roc"]:.3f}')
            for i in range(2):
                for j in range(2):
                    ax.text(j, i, str(cm[i, j]), ha='center', va='center',
                            color='white' if cm[i, j] > cm.max() / 2 else 'black', fontsize=12)

    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f'  Saved: {out_path.name}')


def plot_roc_curves(results, model_name, out_path):
    entries = [r for r in results if r['model'] == model_name]
    fig, ax = plt.subplots(figsize=(9, 7))
    colors = plt.cm.tab10(np.linspace(0, 0.9, len(entries)))

    for i, r in enumerate(sorted(entries, key=lambda x: -x['auc_roc'])):
        label = f"{r['tool']} / {r['graph_type'].upper()} (AUC={r['auc_roc']:.3f})"
        ax.plot(r['roc_fpr'], r['roc_tpr'], lw=2, color=colors[i], label=label)

    ax.plot([0, 1], [0, 1], 'k--', lw=1, alpha=0.5, label='Random (AUC=0.500)')
    ax.set_xlim([0, 1]); ax.set_ylim([0, 1.02])
    ax.set_xlabel('False Positive Rate', fontsize=12)
    ax.set_ylabel('True Positive Rate', fontsize=12)
    ax.set_title(f'{model_name} — ROC Curves (Binary: Benign vs Malware)', fontsize=13, fontweight='bold')
    ax.legend(loc='lower right', fontsize=9)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f'  Saved: {out_path.name}')


def write_markdown_table(results, out_path):
    # Sort by AUC-ROC descending
    sorted_r = sorted(results, key=lambda x: -x['auc_roc'])

    lines = ['# Binary GNN Classification Results\n',
             '**Task:** Benign (0) vs Malware (1)  |  '
             '**Dataset:** 1800 graphs (831 Benign / 969 Malware)\n',
             '## All Configurations (sorted by AUC-ROC)\n',
             '| Model | Tool | Graph | Accuracy | F1 | Precision | Recall | AUC-ROC | Config |',
             '|-------|------|-------|----------|----|-----------|--------|---------|--------|']

    for r in sorted_r:
        lines.append(
            f"| {r['model']} | {r['tool']} | {r['graph_type'].upper()} "
            f"| {r['accuracy']:.4f} | {r['f1']:.4f} "
            f"| {r['precision']:.4f} | {r['recall']:.4f} "
            f"| {r['auc_roc']:.4f} "
            f"| h={r['hidden_channels']}, l={r['num_layers']} |"
        )

    # Per-model tables
    for model_name in ['GCN', 'GIN']:
        subset = [r for r in sorted_r if r['model'] == model_name]
        if not subset:
            continue
        lines += [f'\n## {model_name} Results\n',
                  '| Tool | Graph | Accuracy | F1 | Precision | Recall | AUC-ROC | Config |',
                  '|------|-------|----------|----|-----------|--------|---------|--------|']
        for r in subset:
            lines.append(
                f"| {r['tool']} | {r['graph_type'].upper()} "
                f"| {r['accuracy']:.4f} | {r['f1']:.4f} "
                f"| {r['precision']:.4f} | {r['recall']:.4f} "
                f"| {r['auc_roc']:.4f} "
                f"| h={r['hidden_channels']}, l={r['num_layers']} |"
            )

    # Verdict
    best_overall = sorted_r[0]
    best_gcn = next((r for r in sorted_r if r['model'] == 'GCN'), None)
    best_gin = next((r for r in sorted_r if r['model'] == 'GIN'), None)

    # Best decompiler: average AUC-ROC across both graph types per tool
    tool_scores = {}
    for r in results:
        tool_scores.setdefault(r['tool'], []).append(r['auc_roc'])
    best_tool = max(tool_scores, key=lambda t: sum(tool_scores[t]) / len(tool_scores[t]))
    best_tool_avg = sum(tool_scores[best_tool]) / len(tool_scores[best_tool])

    # Best graph type: average AUC-ROC across all tools per graph type
    gtype_scores = {}
    for r in results:
        gtype_scores.setdefault(r['graph_type'], []).append(r['auc_roc'])
    best_gtype = max(gtype_scores, key=lambda g: sum(gtype_scores[g]) / len(gtype_scores[g]))

    lines += ['\n## Verdict\n']
    if best_gcn:
        lines.append(f'- **Best GCN:** `{best_gcn["tool"]}` / `{best_gcn["graph_type"].upper()}`'
                     f'  → AUC-ROC={best_gcn["auc_roc"]:.4f}, Acc={best_gcn["accuracy"]:.4f}')
    if best_gin:
        lines.append(f'- **Best GIN:** `{best_gin["tool"]}` / `{best_gin["graph_type"].upper()}`'
                     f'  → AUC-ROC={best_gin["auc_roc"]:.4f}, Acc={best_gin["accuracy"]:.4f}')
    lines.append(f'- **Overall best model:** {best_overall["model"]} + '
                 f'`{best_overall["tool"]}` / `{best_overall["graph_type"].upper()}`'
                 f'  → AUC-ROC={best_overall["auc_roc"]:.4f}, Acc={best_overall["accuracy"]:.4f}')
    lines.append(f'- **Best decompiler:** `{best_tool}` (avg AUC-ROC={best_tool_avg:.4f} across all graph types)')
    lines.append(f'- **Best graph type:** `{best_gtype.upper()}` '
                 f'(avg AUC-ROC={sum(gtype_scores[best_gtype])/len(gtype_scores[best_gtype]):.4f})')

    out_path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(f'  Saved: {out_path.name}')


def main():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    best_configs_path = RESULTS_DIR / 'best_configs.json'

    if not best_configs_path.exists():
        print(f'ERROR: {best_configs_path} not found.')
        print('Run scripts/run_binary_gnn_search.py first.')
        sys.exit(1)

    with open(best_configs_path) as f:
        best_configs = json.load(f)

    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f'Device: {device}')
    print(f'Evaluating {len(best_configs)} configurations...\n')

    results = []
    for config_key, cfg in sorted(best_configs.items()):
        print(f'  Evaluating {config_key} ...')
        r = evaluate_model(cfg, device)
        if r:
            results.append(r)
            print(f'    Acc={r["accuracy"]:.4f}  F1={r["f1"]:.4f}  AUC={r["auc_roc"]:.4f}')

    if not results:
        print('No results to report. Check that checkpoints exist.')
        sys.exit(1)

    # Save raw results
    out_json = RESULTS_DIR / 'evaluation_results.json'
    with open(out_json, 'w') as f:
        json.dump(results, f, indent=2)
    print(f'\n  Saved: {out_json.name}')

    # Generate plots and tables
    print('\nGenerating plots and comparison table...')
    plot_confusion_matrices(results, 'GCN', RESULTS_DIR / 'gcn_confusion_matrices.png')
    plot_confusion_matrices(results, 'GIN', RESULTS_DIR / 'gin_confusion_matrices.png')
    plot_roc_curves(results, 'GCN', RESULTS_DIR / 'gcn_roc_curves.png')
    plot_roc_curves(results, 'GIN', RESULTS_DIR / 'gin_roc_curves.png')
    write_markdown_table(results, RESULTS_DIR / 'comparison_table.md')

    print('\n' + '='*60)
    print('Evaluation complete.')
    print(f'Results: {RESULTS_DIR}')
    print('='*60)

    # Print final summary to stdout
    sorted_r = sorted(results, key=lambda x: -x['auc_roc'])
    print('\nTop 5 by AUC-ROC:')
    print(f'  {"Model":<6} {"Tool":<9} {"Graph":<5} {"Acc":>7} {"F1":>7} {"AUC-ROC":>8}')
    print('  ' + '-'*46)
    for r in sorted_r[:5]:
        print(f'  {r["model"]:<6} {r["tool"]:<9} {r["graph_type"].upper():<5} '
              f'{r["accuracy"]:>7.4f} {r["f1"]:>7.4f} {r["auc_roc"]:>8.4f}')


if __name__ == '__main__':
    main()
