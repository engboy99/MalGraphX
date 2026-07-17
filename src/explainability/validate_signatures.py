"""
Signature validation protocol (docs/family_pattern_discovery_plan.md §5).

Four pre-registered checks over the P1/P2/P3 outputs:

  1. Fidelity — per family, Wilcoxon signed-rank test that deleting the
     explanation's top-k nodes drops the model's confidence MORE than
     deleting k random nodes (Holm-corrected across families).
  2. Stability across seeds — Jaccard overlap of top-k explanation node
     sets for the same graph across seed checkpoints (reported mean ± std
     per family; low stability is disclosed, not hidden).
  3. Cross-decompiler consistency — a P1/P2 signature is labeled
     decompiler-robust if it passes the inclusion rule in >= 2 of 3 tools.
  4. Held-out sanity floor — a nearest-centroid classifier using ONLY each
     family's P1 signature features, trained on train-split representatives
     and evaluated on the untouched test split; must beat 16.7% chance.

    python src/explainability/validate_signatures.py

Outputs: results/patterns/validation_report.{md,json}
"""

import sys
import json
import argparse
import logging
from pathlib import Path
from itertools import combinations
from collections import defaultdict

import numpy as np
import pandas as pd
from scipy import stats as sps

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.explainability.pattern_utils import (  # noqa: E402
    FAMILIES, TOOLS, load_thresholds, holm_correction, discovery_split,
    representative_subset, run_meta, write_json, df_to_markdown)
from src.explainability.family_signatures import load_feature_matrix  # noqa: E402

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)


def load_jsonl_records(raw_dir):
    """All P3 per-graph records, grouped by (tool, graph_type)."""
    grouped = defaultdict(list)
    for path in sorted(Path(raw_dir).glob('*.jsonl')):
        with open(path) as f:
            for line in f:
                r = json.loads(line)
                grouped[(r['tool'], r['graph_type'])].append(r)
    return grouped


# ───────────────────────── 1. fidelity ─────────────────────────

def fidelity_check(records):
    """Per family: Wilcoxon(drop_explanation > drop_random), Holm across families."""
    rows = []
    for fam in FAMILIES:
        pairs = [(r['drop_explanation'], r['drop_random'])
                 for r in records if r['family'] == fam
                 and r['drop_explanation'] is not None
                 and r['drop_random'] is not None]
        if len(pairs) < 5:
            rows.append({'family': fam, 'n': len(pairs), 'p_raw': np.nan,
                         'median_drop_expl': np.nan, 'median_drop_rand': np.nan})
            continue
        e = np.array([p[0] for p in pairs])
        r_ = np.array([p[1] for p in pairs])
        try:
            p = float(sps.wilcoxon(e, r_, alternative='greater').pvalue)
        except ValueError:  # all differences zero
            p = 1.0
        rows.append({'family': fam, 'n': len(pairs), 'p_raw': p,
                     'median_drop_expl': float(np.median(e)),
                     'median_drop_rand': float(np.median(r_))})
    df = pd.DataFrame(rows)
    df['p_holm'] = holm_correction(df['p_raw'].to_numpy())
    df['passes'] = (df['p_holm'] < 0.05) & \
                   (df['median_drop_expl'] > df['median_drop_rand'])
    return df


# ─────────────────── 2. stability across seeds ───────────────────

def stability_check(records):
    """
    Mean pairwise Jaccard of top-k node sets for the same graph across seeds.
    Only graphs explained under >= 2 seeds contribute (test splits differ per
    seed, so overlap is partial by design).
    """
    by_name = defaultdict(dict)  # name -> {seed: set(nodes)}
    fam_of = {}
    for r in records:
        by_name[r['name']][r['seed']] = set(r['top_nodes'])
        fam_of[r['name']] = r['family']
    fam_scores = defaultdict(list)
    for name, seed_sets in by_name.items():
        if len(seed_sets) < 2:
            continue
        jacs = []
        for s1, s2 in combinations(sorted(seed_sets), 2):
            a, b = seed_sets[s1], seed_sets[s2]
            union = a | b
            jacs.append(len(a & b) / len(union) if union else 0.0)
        fam_scores[fam_of[name]].append(float(np.mean(jacs)))
    rows = []
    for fam in FAMILIES:
        vals = fam_scores.get(fam, [])
        rows.append({'family': fam, 'n_multi_seed_graphs': len(vals),
                     'jaccard_mean': float(np.mean(vals)) if vals else np.nan,
                     'jaccard_std': float(np.std(vals)) if vals else np.nan})
    return pd.DataFrame(rows)


# ─────────────── 3. cross-decompiler consistency ───────────────

def robustness_check(patterns_dir, prefix, graph_types):
    """
    P1/P2 signature entries included in >= 2 of 3 tools (per graph type)
    are labeled decompiler-robust (§5). Reads p{1,2}_*_{tool}_{gt}.csv.
    """
    rows = []
    for gt in graph_types:
        per_tool = {}
        for tool in TOOLS:
            path = Path(patterns_dir) / f'{prefix}_{tool}_{gt}.csv'
            if not path.exists():
                continue
            df = pd.read_csv(path)
            inc = df[df['included']]
            per_tool[tool] = {(r['family'], r['feature'], np.sign(r['delta']))
                              for _, r in inc.iterrows()}
        if not per_tool:
            continue
        all_sigs = set().union(*per_tool.values())
        for fam, feat, sign in sorted(all_sigs):
            tools_with = [t for t, s in per_tool.items()
                          if (fam, feat, sign) in s]
            rows.append({'graph_type': gt, 'family': fam, 'feature': feat,
                         'direction': '+' if sign > 0 else '-',
                         'tools': ','.join(tools_with),
                         'n_tools': len(tools_with),
                         'robust': len(tools_with) >= 2})
    return pd.DataFrame(rows)


# ──────────────── 4. held-out sanity floor ────────────────

def sanity_floor(feature_dir, patterns_dir, manifest, cluster_map,
                 tool, gt, seed):
    """
    Nearest-centroid on the union of P1 signature features: centroids fitted
    on train-split representatives, accuracy measured on the untouched test
    split. Must beat 1/6 chance.
    """
    sig_path = Path(patterns_dir) / f'p1_feature_signatures_{tool}_{gt}.json'
    if not sig_path.exists():
        return None
    sig = json.loads(sig_path.read_text())
    features = sorted({rec['feature'] for fam in FAMILIES
                       for rec in sig.get(fam, [])})
    if not features:
        return {'tool': tool, 'graph_type': gt, 'n_features': 0,
                'accuracy': np.nan, 'note': 'no signature features'}

    df, _ = load_feature_matrix(feature_dir, tool, gt)
    if df is None:
        return None
    train, _, test, _, cmap = discovery_split(manifest, cluster_map, seed=seed)
    reps = representative_subset(set(train) & set(df['name']), cmap)
    tr = df[df['name'].isin(reps)]
    te = df[df['name'].isin(set(test))]
    if len(te) == 0 or len(tr) == 0:
        return None

    # z-score with train statistics; NaNs imputed with train means
    mu = tr[features].mean()
    sd = tr[features].std().replace(0, 1.0)
    trz = ((tr[features] - mu) / sd).fillna(0.0)
    tez = ((te[features] - mu) / sd).fillna(0.0)

    centroids = {fam: trz[tr['family'] == fam].mean().to_numpy()
                 for fam in FAMILIES if (tr['family'] == fam).any()}
    fams = list(centroids)
    C = np.stack([centroids[f] for f in fams])
    X = tez.to_numpy()
    pred = [fams[i] for i in np.argmin(
        ((X[:, None, :] - C[None, :, :]) ** 2).sum(axis=2), axis=1)]
    acc = float(np.mean(np.array(pred) == te['family'].to_numpy()))
    return {'tool': tool, 'graph_type': gt, 'n_features': len(features),
            'n_test': len(te), 'accuracy': acc, 'chance': 1 / len(FAMILIES),
            'beats_chance': acc > 1 / len(FAMILIES)}


# ───────────────────────── report ─────────────────────────

def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    parser.add_argument('--patterns-dir', default='results/patterns')
    parser.add_argument('--feature-dir', default='results/feature_report_pe_v2')
    parser.add_argument('--manifest',
                        default='data/processed/balanced_family_manifest_v2.txt')
    parser.add_argument('--cluster-map', default='data/processed/cluster_map.csv')
    parser.add_argument('--graph-types', nargs='+', default=['cfg', 'fcg'])
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()

    patterns_dir = PROJECT_ROOT / args.patterns_dir
    raw_dir = patterns_dir / 'explanations' / 'raw'
    result = {'meta': run_meta(step='validate_signatures', seed=args.seed,
                               thresholds=load_thresholds())}
    lines = ['# Signature validation report (§5)', '']

    # 1 + 2: fidelity and stability from P3 records
    fid_frames, stab_frames = [], []
    if raw_dir.exists():
        for (tool, gt), records in sorted(load_jsonl_records(raw_dir).items()):
            fid = fidelity_check(records)
            fid.insert(0, 'graph_type', gt)
            fid.insert(0, 'tool', tool)
            fid_frames.append(fid)
            stab = stability_check(records)
            stab.insert(0, 'graph_type', gt)
            stab.insert(0, 'tool', tool)
            stab_frames.append(stab)
    if fid_frames:
        fid_all = pd.concat(fid_frames, ignore_index=True)
        stab_all = pd.concat(stab_frames, ignore_index=True)
        result['fidelity'] = fid_all.to_dict('records')
        result['stability'] = stab_all.to_dict('records')
        lines += ['## 1. Fidelity (explanation drop vs random drop)', '',
                  df_to_markdown(fid_all), '',
                  '## 2. Explanation stability across seeds', '',
                  df_to_markdown(stab_all), '']
    else:
        lines += ['## 1–2. Fidelity / stability', '',
                  '_P3 explanation records not found — run '
                  'gnn_explainer_runner.py first._', '']

    # 3: cross-decompiler robustness
    for prefix, label in [('p1_feature_signatures', 'P1 features'),
                          ('p2_motif_signatures', 'P2 motifs')]:
        rob = robustness_check(patterns_dir, prefix, args.graph_types)
        key = f'robustness_{prefix.split("_")[0]}'
        if len(rob):
            result[key] = rob.to_dict('records')
            robust = rob[rob['robust']]
            lines += [f'## 3. Cross-decompiler consistency — {label}', '',
                      f'{len(robust)}/{len(rob)} signature entries are '
                      f'decompiler-robust (included in >= 2 of 3 tools):', '',
                      df_to_markdown(robust) if len(robust)
                      else '_none_', '']

    # 4: held-out sanity floor
    floors = []
    for gt in args.graph_types:
        for tool in TOOLS:
            fl = sanity_floor(args.feature_dir, patterns_dir, args.manifest,
                              args.cluster_map, tool, gt, args.seed)
            if fl:
                floors.append(fl)
    if floors:
        fdf = pd.DataFrame(floors)
        result['sanity_floor'] = floors
        lines += ['## 4. Held-out sanity floor (nearest-centroid on '
                  'signature features only)', '',
                  df_to_markdown(fdf), '',
                  'Chance = 16.7%. Signatures must beat it by a wide margin '
                  'to count as generalizing rather than memorized.', '']

    write_json(patterns_dir / 'validation_report.json', result)
    (patterns_dir / 'validation_report.md').write_text(
        '\n'.join(lines), encoding='utf-8')
    logger.info(f'-> {patterns_dir / "validation_report.md"}')


if __name__ == '__main__':
    main()
