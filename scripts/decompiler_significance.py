"""
RQ2/RQ3 significance tests over the E2/E3 score files
(docs/decompiler_comparison_plan.md §5). Pre-registered:

  RQ2a  do decompilers differ (traditional ML)?  Friedman over 3 tools ×
        25 matched folds, per (model, graph type); Nemenyi (or Holm-Wilcoxon).
  RQ2b  same for GNNs, over 5 seed-blocks (flagged low-power).
  RQ3   CFG vs FCG per (model, tool): Wilcoxon, Holm-corrected.

    python scripts/decompiler_significance.py

Inputs : results/rigor/baseline_cv_scores.csv, results/rigor/multiseed_gnn_results.csv
Outputs: results/rigor/significance_tests.{md,json}
"""

import sys
import json
import argparse
from pathlib import Path
from collections import defaultdict

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stats_utils import friedman, average_ranks, nemenyi, holm_wilcoxon

TOOLS = ['angr', 'ghidra', 'radare2']


def tool_of(graph_type):
    return graph_type.split('_')[0]


def gt_of(graph_type):
    return graph_type.split('_')[1]


def baseline_blocks(df, metric='f1_full'):
    """{(model, gt_kind): {tool: [score per (repeat,fold)]}} aligned by block."""
    out = defaultdict(lambda: defaultdict(list))
    df = df.sort_values(['repeat', 'fold'])
    for (model, graph_type), g in df.groupby(['model', 'graph_type']):
        tool, gk = tool_of(graph_type), gt_of(graph_type)
        out[(model, gk)][tool] = list(g[metric].values)
    return out


def gnn_blocks(df, metric='f1_full'):
    """{(model, gt_kind): {tool: [score per seed]}} aligned by seed."""
    out = defaultdict(lambda: defaultdict(list))
    df = df.sort_values('seed')
    for (model, tool, gk), g in df.groupby(['model', 'tool', 'graph_type']):
        out[(model, gk)][tool] = list(g[metric].values)
    return out


def run_family(blocks, label, low_power=False):
    """Friedman + post-hoc across the 3 tools for each (model, graph-kind)."""
    results = []
    for key, by_tool in sorted(blocks.items()):
        if len(by_tool) < 3:
            continue
        stat, p = friedman(by_tool)
        ranks = average_ranks(by_tool)
        post = nemenyi(by_tool)
        post_kind = 'nemenyi'
        if post is None:
            post = {d['pair']: d['p_holm'] for d in holm_wilcoxon(by_tool)}
            post_kind = 'holm_wilcoxon'
        means = {t: float(pd.Series(v).mean()) for t, v in by_tool.items()}
        winner = min(ranks, key=ranks.get) if (p is not None and p < 0.05) else None
        results.append({
            'question': label, 'model': key[0], 'graph_type': key[1],
            'friedman_stat': stat, 'friedman_p': p,
            'avg_ranks': ranks, 'means': means,
            'posthoc_kind': post_kind, 'posthoc': post,
            'winner_if_significant': winner,
            'low_power': low_power,
        })
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--baseline', default='results/rigor/baseline_cv_scores.csv')
    parser.add_argument('--gnn', default='results/rigor/multiseed_gnn_results.csv')
    parser.add_argument('--metric', default='f1_full')
    parser.add_argument('--out-md', default='results/rigor/significance_tests.md')
    parser.add_argument('--out-json', default='results/rigor/significance_tests.json')
    args = parser.parse_args()

    all_results = []

    if Path(args.baseline).exists():
        bdf = pd.read_csv(args.baseline)
        all_results += run_family(baseline_blocks(bdf, args.metric), 'RQ2a_baseline')
    else:
        print(f'  (baseline scores not found: {args.baseline})')

    if Path(args.gnn).exists():
        gdf = pd.read_csv(args.gnn)
        all_results += run_family(gnn_blocks(gdf, args.metric), 'RQ2b_gnn',
                                  low_power=True)
    else:
        print(f'  (gnn results not found: {args.gnn})')

    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out_json, 'w') as f:
        json.dump(all_results, f, indent=2)

    lines = ['# Decompiler significance tests (RQ2)', '',
             f'Metric: **{args.metric}**. Friedman across the 3 tools; '
             'winner reported only when p < 0.05.', '']
    for r in all_results:
        lines.append(f"## {r['question']} — {r['model']} / {r['graph_type']}"
                     + ('  _(low power)_' if r['low_power'] else ''))
        fp = r['friedman_p']
        lines.append(f"- Friedman: stat={r['friedman_stat']}, "
                     f"p={fp:.4g}" if fp is not None else "- Friedman: n/a")
        lines.append(f"- Mean {args.metric}: " +
                     ', '.join(f'{t}={m:.3f}' for t, m in r['means'].items()))
        lines.append(f"- Avg ranks: " +
                     ', '.join(f'{t}={rk:.2f}' for t, rk in r['avg_ranks'].items()))
        lines.append(f"- Post-hoc ({r['posthoc_kind']}): " +
                     ', '.join(f'{k} p={v:.3g}' for k, v in r['posthoc'].items()))
        lines.append(f"- **Winner:** "
                     f"{r['winner_if_significant'] or 'no significant difference'}")
        lines.append('')

    Path(args.out_md).write_text('\n'.join(lines), encoding='utf-8')
    print(f'{len(all_results)} tests -> {args.out_md}, {args.out_json}')


if __name__ == '__main__':
    main()
