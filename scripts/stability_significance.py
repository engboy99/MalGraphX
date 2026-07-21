"""
E1 statistics — post-hoc on the stability pairwise-similarity metrics
(docs/decompiler_comparison_plan.md §5, RQ1).

For each stability metric: Friedman across the 3 tool-pairs (blocks = binaries),
Holm-corrected pairwise Wilcoxon, Cliff's delta effect sizes, and bootstrap 95%
CIs of the per-pair means. A degenerate-metric guard auto-excludes metrics that
are ~0 everywhere (e.g. the CFG address-Jaccard artifact) with the reason recorded.

    python scripts/stability_significance.py \
        --similarity results/stability_report_fcg_v2/pairwise_similarity.csv \
        --output results/rigor/stability_significance_fcg.md

Reads pairwise_similarity.csv (columns: binary,family,pair,<metrics...>).
"""

import sys
import json
import argparse
from pathlib import Path
from collections import defaultdict

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stats_utils import (friedman, average_ranks, holm_wilcoxon, nemenyi,
                         cliffs_delta, bootstrap_ci)

METRIC_COLS = ['node_jaccard', 'address_jaccard', 'edge_jaccard',
               'degree_wasserstein', 'spectral_distance', 'motif_cosine_sim']
# lower-is-better metrics (distances) — flipped so "higher = more similar"
LOWER_BETTER = {'degree_wasserstein', 'spectral_distance',
                'node_count_diff', 'edge_count_diff'}


def matched_blocks(df, metric):
    """
    {pair: [value per binary]} aligned by binary across the 3 tool-pairs.
    Only binaries present for all pairs are kept (true matched blocks).
    """
    pivot = df.pivot_table(index='binary', columns='pair', values=metric)
    pivot = pivot.dropna(axis=0, how='any')
    return {pair: list(pivot[pair].values) for pair in pivot.columns}, pivot.index


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--similarity', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--out-json', default=None)
    parser.add_argument('--degenerate-eps', type=float, default=1e-9)
    args = parser.parse_args()

    df = pd.read_csv(args.similarity)
    metrics = [m for m in METRIC_COLS if m in df.columns]

    report = {'source': args.similarity, 'metrics': {}}
    lines = [f'# Stability significance — {Path(args.similarity).parent.name}', '']

    for metric in metrics:
        blocks, _ = matched_blocks(df, metric)
        if len(blocks) < 3:
            continue

        # degenerate guard: variance ~0 and mean ~0 -> exclude with reason
        allvals = np.concatenate([np.asarray(v) for v in blocks.values()])
        if np.nanstd(allvals) < args.degenerate_eps and \
                abs(np.nanmean(allvals)) < args.degenerate_eps:
            report['metrics'][metric] = {'excluded': True,
                'reason': 'degenerate (variance≈0, mean≈0) — measures label '
                          'formatting, not structure'}
            lines += [f'## {metric}', '- **EXCLUDED** — degenerate '
                      '(variance≈0, mean≈0); construct-validity exclusion, '
                      'not cherry-picking.', '']
            continue

        stat, p = friedman(blocks)
        ranks = average_ranks(blocks)
        post = nemenyi(blocks) or {d['pair']: d['p_holm']
                                   for d in holm_wilcoxon(blocks)}
        means = {pair: float(np.mean(v)) for pair, v in blocks.items()}
        cis = {pair: bootstrap_ci(v) for pair, v in blocks.items()}
        # Cliff's delta for each pair-of-pairs
        pairs = list(blocks)
        deltas = {}
        for i in range(len(pairs)):
            for j in range(i + 1, len(pairs)):
                deltas[f'{pairs[i]}_vs_{pairs[j]}'] = cliffs_delta(
                    blocks[pairs[i]], blocks[pairs[j]])

        report['metrics'][metric] = {
            'excluded': False, 'friedman_stat': stat, 'friedman_p': p,
            'avg_ranks': ranks, 'means': means,
            'ci95': cis, 'posthoc': post, 'cliffs_delta': deltas,
            'higher_is_better': metric not in LOWER_BETTER,
        }

        lines.append(f'## {metric} '
                     f'({"higher" if metric not in LOWER_BETTER else "lower"}=more similar)')
        lines.append(f"- Friedman: stat={stat}, p={p:.4g}" if p is not None
                     else "- Friedman: n/a")
        lines.append('- Mean per pair: ' +
                     ', '.join(f'{k}={v:.4f}' for k, v in means.items()))
        lines.append('- Cliff\'s delta: ' +
                     ', '.join(f'{k}={v:+.3f}' for k, v in deltas.items()))
        lines.append('')

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text('\n'.join(lines), encoding='utf-8')
    out_json = args.out_json or str(Path(args.output).with_suffix('.json'))
    with open(out_json, 'w') as f:
        json.dump(report, f, indent=2)
    print(f'Stability stats -> {args.output}, {out_json}')


if __name__ == '__main__':
    main()
