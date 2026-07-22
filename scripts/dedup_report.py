"""
E5 — dedup-honesty and leakage-audit report
(docs/decompiler_comparison_plan.md §3.4, §4).

Reports per-family duplicate rates + cluster-size histogram (from
dataset_stats.json / cluster_map.csv), the full-vs-dedup test macro-F1 gap for
every GNN and baseline combo, and an explicit leakage-check line proving no
cluster spans folds in cv_fold_assignments.csv.

    python scripts/dedup_report.py

Output: results/rigor/dedup_report.md
"""

import sys
import json
import argparse
from pathlib import Path
from collections import Counter, defaultdict

import pandas as pd


def leakage_check(folds_csv):
    """No cluster may span folds within a repeat. Returns (passed, detail)."""
    if not Path(folds_csv).exists():
        return None, 'cv_fold_assignments.csv not found'
    df = pd.read_csv(folds_csv)
    for repeat, g in df.groupby('repeat'):
        cf = {}
        for _, row in g.iterrows():
            cid, fold = row['cluster_id'], row['fold']
            if cid in cf and cf[cid] != fold:
                return False, f'cluster {cid} spans folds in repeat {repeat}'
            cf[cid] = fold
    return True, f'{df["cluster_id"].nunique()} clusters, none span folds'


def full_vs_dedup(csv_path, group_cols, f1_full='f1_full', f1_dedup='f1_dedup'):
    if not Path(csv_path).exists():
        return None
    df = pd.read_csv(csv_path)
    if f1_full not in df.columns:
        return None
    rows = []
    for key, g in df.groupby(group_cols):
        full = g[f1_full].mean()
        dedup = g[f1_dedup].mean() if f1_dedup in g and g[f1_dedup].notna().any() else None
        rows.append((key, full, dedup))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--dataset-stats', default='results/rigor/dataset_stats.json')
    parser.add_argument('--cluster-map', default='data/processed/cluster_map.csv')
    parser.add_argument('--folds', default='results/rigor/cv_fold_assignments.csv')
    parser.add_argument('--gnn', default='results/rigor/multiseed_gnn_results.csv')
    parser.add_argument('--baseline', default='results/rigor/baseline_cv_scores.csv')
    parser.add_argument('--output', default='results/rigor/dedup_report.md')
    args = parser.parse_args()

    lines = ['# Dedup-honesty & leakage report', '']

    # Per-family duplicate rates
    if Path(args.dataset_stats).exists():
        stats = json.loads(Path(args.dataset_stats).read_text())
        lines += ['## Per-family structure counts', '',
                  '| Family | Complete | Unique | Selected | Dup rate |',
                  '|---|---|---|---|---|']
        for fam, s in stats.get('families', {}).items():
            lines.append(f"| {fam} | {s['complete']} | {s['unique_structures']} "
                         f"| {s['selected']} | {s['duplicate_rate']:.1%} |")
        lines.append('')

    # Cluster-size histogram
    if Path(args.cluster_map).exists():
        cm = pd.read_csv(args.cluster_map)
        sizes = cm.drop_duplicates('cluster_id')['cluster_size']
        hist = Counter(sizes)
        lines += ['## Cluster-size histogram (selected corpus)', '',
                  '| Cluster size | # clusters |', '|---|---|']
        for size in sorted(hist):
            lines.append(f'| {size} | {hist[size]} |')
        lines.append('')

    # Full vs dedup test F1
    lines += ['## Full vs deduplicated test macro-F1', '']
    gnn = full_vs_dedup(args.gnn, ['model', 'tool', 'graph_type'])
    if gnn:
        lines += ['### GNN', '',
                  '| Model | Tool | Graph | F1 full | F1 dedup | Δ |',
                  '|---|---|---|---|---|---|']
        for key, full, dedup in sorted(gnn):
            d = f'{full - dedup:+.3f}' if dedup is not None else 'n/a'
            dd = f'{dedup:.3f}' if dedup is not None else 'n/a'
            lines.append(f'| {key[0]} | {key[1]} | {key[2]} | {full:.3f} | {dd} | {d} |')
        lines.append('')
    base = full_vs_dedup(args.baseline, ['model', 'graph_type'])
    if base:
        lines += ['### Baselines', '',
                  '| Model | Graph | F1 full | F1 dedup | Δ |',
                  '|---|---|---|---|---|']
        for key, full, dedup in sorted(base):
            d = f'{full - dedup:+.3f}' if dedup is not None else 'n/a'
            dd = f'{dedup:.3f}' if dedup is not None else 'n/a'
            lines.append(f'| {key[0]} | {key[1]} | {full:.3f} | {dd} | {d} |')
        lines.append('')

    # Leakage check
    passed, detail = leakage_check(args.folds)
    verdict = 'PASS' if passed else ('FAIL' if passed is False else 'SKIPPED')
    lines += ['## Leakage audit', '', f'**Leakage check: {verdict}** — {detail}', '']

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text('\n'.join(lines), encoding='utf-8')
    print(f'dedup report -> {args.output}  (leakage check: {verdict})')


if __name__ == '__main__':
    main()
