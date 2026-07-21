"""
Weighted multi-criteria decision matrix — the defensible "best decompiler"
answer (docs/decompiler_comparison_plan.md §6). Replaces the old bare argmax.

Aggregates the rigor outputs into per-tool criteria, min-max normalizes each
across the 3 tools (failure rate and time inverted so higher = better), applies
the pre-registered weights, and runs a sensitivity analysis (equal weights +
±50% single-weight perturbations) to report whether the winner is rank-stable.

    python scripts/build_decision_matrix.py

Outputs: results/rigor/decision_matrix.{md,csv,json}
"""

import sys
import json
import argparse
from pathlib import Path
from collections import defaultdict

import numpy as np
import pandas as pd

TOOLS = ['angr', 'ghidra', 'radare2']

WEIGHTS = {
    'gnn_f1': 0.30,
    'baseline_f1': 0.15,
    'transfer': 0.15,
    'stability': 0.15,
    'failure_rate': 0.10,   # inverted
    'time': 0.10,           # inverted
    'richness': 0.05,
}
INVERTED = {'failure_rate', 'time'}


def safe_mean(series):
    return float(series.mean()) if len(series) else None


def gnn_criterion(path):
    if not Path(path).exists():
        return {}
    df = pd.read_csv(path)
    return {t: safe_mean(df[df['tool'] == t]['f1_full']) for t in TOOLS}


def baseline_criterion(path):
    if not Path(path).exists():
        return {}
    df = pd.read_csv(path)
    df['tool'] = df['graph_type'].str.split('_').str[0]
    return {t: safe_mean(df[df['tool'] == t]['f1_full']) for t in TOOLS}


def transfer_criterion(cross_dir):
    """Row mean of off-diagonal f1 per train tool, averaged over any matrices."""
    d = Path(cross_dir)
    if not d.exists():
        return {}
    acc = defaultdict(list)
    for csv_path in d.glob('transfer_*.csv'):
        df = pd.read_csv(csv_path)
        for t in TOOLS:
            off = df[(df['train_tool'] == t) & (df['test_tool'] != t)]['f1_macro']
            if off.notna().any():
                acc[t].append(off.mean())
    return {t: float(np.mean(v)) if v else None for t, v in acc.items()}


def stability_criterion(stability_json):
    """Mean similarity a tool contributes across metrics/pairs (higher=better)."""
    if not Path(stability_json).exists():
        return {}
    rep = json.loads(Path(stability_json).read_text())
    tool_scores = defaultdict(list)
    for metric, m in rep.get('metrics', {}).items():
        if m.get('excluded'):
            continue
        if not m.get('higher_is_better', True):
            continue
        for pair, mean in m.get('means', {}).items():
            for t in TOOLS:
                if t in pair:
                    tool_scores[t].append(mean)
    return {t: float(np.mean(v)) if v else None for t, v in tool_scores.items()}


def batch_criteria(batch_csv):
    """failure rate + mean extraction time per tool from batch_results.csv."""
    if not Path(batch_csv).exists():
        return {}, {}
    df = pd.read_csv(batch_csv)
    tcol = 'tool' if 'tool' in df.columns else None
    fail, time = {}, {}
    if tcol:
        for t in TOOLS:
            g = df[df[tcol] == t]
            if len(g):
                if 'success' in g.columns:
                    fail[t] = 1 - g['success'].mean()
                if 'time_seconds' in g.columns:
                    time[t] = g['time_seconds'].mean()
    return fail, time


def richness_criterion(stability_json):
    """Avg node count recovered per tool, if present in the stability report."""
    return {}  # optional; left empty unless a per-tool metrics source is wired


def minmax_normalize(crit, inverted=False):
    vals = {t: v for t, v in crit.items() if v is not None}
    if len(vals) < 2:
        # Not comparable (missing or single-tool data): neutral for EVERY
        # tool, so a tool doesn't score above the others merely for being
        # the only one with data for this criterion.
        return {t: 0.5 for t in TOOLS}
    lo, hi = min(vals.values()), max(vals.values())
    out = {}
    for t, v in crit.items():
        if v is None:
            out[t] = 0.0
        elif hi == lo:
            out[t] = 0.5
        else:
            n = (v - lo) / (hi - lo)
            out[t] = 1 - n if inverted else n
    return out


def score(norm, weights):
    return {t: sum(weights[c] * norm.get(c, {}).get(t, 0.0) for c in weights)
            for t in TOOLS}


def rank(scores):
    return sorted(TOOLS, key=lambda t: -scores[t])


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--gnn', default='results/rigor/multiseed_gnn_results.csv')
    parser.add_argument('--baseline', default='results/rigor/baseline_cv_scores.csv')
    parser.add_argument('--cross-dir', default='results/rigor/cross_decompiler')
    parser.add_argument('--stability-json',
                        default='results/rigor/stability_significance_fcg.json')
    parser.add_argument('--batch-csv', default='data/processed/batch_results.csv')
    parser.add_argument('--out-prefix', default='results/rigor/decision_matrix')
    args = parser.parse_args()

    fail, time = batch_criteria(args.batch_csv)
    raw = {
        'gnn_f1': gnn_criterion(args.gnn),
        'baseline_f1': baseline_criterion(args.baseline),
        'transfer': transfer_criterion(args.cross_dir),
        'stability': stability_criterion(args.stability_json),
        'failure_rate': fail,
        'time': time,
        'richness': richness_criterion(args.stability_json),
    }
    norm = {c: minmax_normalize(raw[c], inverted=(c in INVERTED)) for c in raw}

    base_scores = score(norm, WEIGHTS)
    base_rank = rank(base_scores)

    # Sensitivity: equal weights + ±50% single-weight perturbations
    sens = {}
    equal_w = {c: 1 / len(WEIGHTS) for c in WEIGHTS}
    sens['equal_weights'] = rank(score(norm, equal_w))[0]
    flips = 0
    for c in WEIGHTS:
        for factor in (0.5, 1.5):
            w = dict(WEIGHTS)
            w[c] = WEIGHTS[c] * factor
            tot = sum(w.values())
            w = {k: v / tot for k, v in w.items()}
            winner = rank(score(norm, w))[0]
            sens[f'{c}×{factor}'] = winner
            if winner != base_rank[0]:
                flips += 1
    stable = flips == 0 and sens['equal_weights'] == base_rank[0]

    result = {
        'weights': WEIGHTS, 'raw_criteria': raw, 'normalized': norm,
        'scores': base_scores, 'ranking': base_rank,
        'winner': base_rank[0],
        'sensitivity': sens, 'rank_stable': stable,
    }

    out = Path(args.out_prefix)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out.with_suffix('.json'), 'w') as f:
        json.dump(result, f, indent=2)

    # CSV of normalized criteria × tools
    rows = []
    for c in WEIGHTS:
        row = {'criterion': c, 'weight': WEIGHTS[c]}
        row.update({t: norm[c].get(t) for t in TOOLS})
        rows.append(row)
    pd.DataFrame(rows).to_csv(out.with_suffix('.csv'), index=False)

    lines = ['# Decompiler decision matrix', '',
             f'**Winner: {base_rank[0]}** '
             f"({'rank-stable' if stable else 'NOT rank-stable — see sensitivity'})",
             '', '## Weighted scores', '',
             '| Tool | Score | Rank |', '|---|---|---|']
    for i, t in enumerate(base_rank, 1):
        lines.append(f'| {t} | {base_scores[t]:.4f} | {i} |')
    lines += ['', '## Normalized criteria (higher = better)', '',
              '| Criterion | Weight | ' + ' | '.join(TOOLS) + ' |',
              '|---|---|' + '---|' * len(TOOLS)]
    for c in WEIGHTS:
        cells = ' | '.join(f'{norm[c].get(t, 0):.3f}' for t in TOOLS)
        lines.append(f'| {c} | {WEIGHTS[c]:.2f} | {cells} |')
    lines += ['', '## Sensitivity analysis', '',
              f'- Equal weights → winner: **{sens["equal_weights"]}**',
              f'- ±50% single-weight perturbations that flip the winner: '
              f'**{flips} / {2 * len(WEIGHTS)}**',
              f'- Overall: **{"rank-stable" if stable else "ranking flips under some weightings"}**', '']
    out.with_suffix('.md').write_text('\n'.join(lines), encoding='utf-8')

    print(f'Winner: {base_rank[0]} (rank_stable={stable})')
    print(f'-> {out.with_suffix(".md")}')


if __name__ == '__main__':
    main()
