"""
P1 — Feature-level family signatures (docs/family_pattern_discovery_plan.md §4).

For each family, a one-vs-rest comparison on each of the 36 handcrafted graph
features: Cliff's delta effect size + Holm-corrected Mann-Whitney U test on
TRAIN-split cluster representatives, delta sign consistency across the 25
shared CV training sets, and fold-wise RF/XGBoost one-vs-rest importances
(mean ± std). A feature enters a family's signature only under the
pre-registered rule: |delta| >= 0.33 AND corrected p < 0.05 AND same sign in
every fold.

    python src/explainability/family_signatures.py            # all 6 combos
    python src/explainability/family_signatures.py --tools ghidra --graph-types fcg

Outputs (per tool x graph type, under --output):
    p1_feature_signatures_{tool}_{gt}.csv    all statistics, all features
    p1_feature_signatures_{tool}_{gt}.json   included features per family
    p1_summary.md, p1_meta.json
"""

import sys
import argparse
import logging
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.explainability.pattern_utils import (  # noqa: E402
    FAMILIES, TOOLS, load_thresholds, one_vs_rest_stats,
    fold_sign_consistency, apply_inclusion_rule, discovery_split,
    fold_training_sets, representative_subset, run_meta, write_json)

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

META_COLS = ['label', 'binary']


def load_feature_matrix(feature_dir, tool, graph_type):
    path = Path(feature_dir) / f'feature_matrix_{tool}_{graph_type}.csv'
    if not path.exists():
        return None, None
    df = pd.read_csv(path)
    df = df.replace([np.inf, -np.inf], np.nan)
    feature_cols = [c for c in df.columns if c not in META_COLS]
    df = df.rename(columns={'binary': 'name', 'label': 'family'})
    return df, feature_cols


def fold_importances(df, feature_cols, fold_sets, skip_xgb=False):
    """
    One-vs-rest RF (and XGBoost when installed) feature importances fitted on
    each fold training subset. Returns DataFrame [family, feature,
    rf_imp_mean, rf_imp_std, xgb_imp_mean, xgb_imp_std].
    """
    from src.models.baseline_classifiers import build_models
    wanted = ['Random Forest'] + ([] if skip_xgb else ['XGBoost'])
    acc = {}  # (family, feature, model) -> [importances]
    for names in fold_sets:
        sub = df[df['name'].isin(names)]
        X = sub[feature_cols]
        for fam in FAMILIES:
            y = (sub['family'] == fam).astype(int)
            if y.nunique() < 2:
                continue
            for model_name, pipe in build_models().items():
                if model_name not in wanted:
                    continue
                pipe.fit(X, y)
                imps = pipe.named_steps['clf'].feature_importances_
                for feat, imp in zip(feature_cols, imps):
                    acc.setdefault((fam, feat, model_name), []).append(float(imp))
    rows = {}
    for (fam, feat, model_name), vals in acc.items():
        key = (fam, feat)
        row = rows.setdefault(key, {'family': fam, 'feature': feat})
        tag = 'rf' if model_name == 'Random Forest' else 'xgb'
        row[f'{tag}_imp_mean'] = float(np.mean(vals))
        row[f'{tag}_imp_std'] = float(np.std(vals))
    return pd.DataFrame(list(rows.values()))


def analyze_combo(tool, graph_type, args, thresholds, split, folds_sets_all):
    df, feature_cols = load_feature_matrix(args.feature_dir, tool, graph_type)
    if df is None:
        logger.warning(f'{tool}_{graph_type}: feature matrix missing — skipped')
        return None

    train_names, _, _, name_to_family, cmap = split
    pool = set(train_names) & set(df['name'])
    reps = representative_subset(pool, cmap)
    disc = df[df['name'].isin(reps)]
    full = df[df['name'].isin(pool)]  # duplicates kept — sensitivity view
    logger.info(f'{tool}_{graph_type}: discovery reps={len(disc)} '
                f'(train pool {len(pool)}, matrix rows {len(df)})')

    # Headline statistics on train-split cluster representatives
    stats = one_vs_rest_stats(disc, feature_cols)

    # Sensitivity: same effect sizes with duplicates left in
    sens = one_vs_rest_stats(full, feature_cols)[['family', 'feature', 'delta']]
    sens = sens.rename(columns={'delta': 'delta_full_set'})
    stats = stats.merge(sens, on=['family', 'feature'], how='left')

    # Fold-wise sign consistency (25 CV training sets ∩ discovery reps)
    fold_sets = [s & reps for s in folds_sets_all]
    signs = fold_sign_consistency(disc, feature_cols, fold_sets)
    stats = stats.merge(signs, on=['family', 'feature'], how='left')

    # Fold-wise ML importances
    if not args.skip_ml:
        imps = fold_importances(disc, feature_cols, fold_sets,
                                skip_xgb=args.skip_xgb)
        if len(imps):
            stats = stats.merge(imps, on=['family', 'feature'], how='left')

    stats = apply_inclusion_rule(stats, thresholds['min_delta'],
                                 thresholds['alpha'])
    stats.insert(0, 'graph_type', graph_type)
    stats.insert(0, 'tool', tool)
    return stats


def signature_json(stats):
    """{family: [record per included feature, sorted by |delta| desc]}."""
    out = {}
    for fam in FAMILIES:
        sub = stats[(stats['family'] == fam) & stats['included']]
        sub = sub.reindex(sub['delta'].abs().sort_values(ascending=False).index)
        out[fam] = [
            {k: (None if pd.isna(v) else v) for k, v in row.items()
             if k not in ('tool', 'graph_type')}
            for row in sub.to_dict('records')
        ]
    return out


def write_summary(all_stats, out_dir):
    lines = ['# P1 — Feature-level family signatures', '',
             'Inclusion rule: |Cliff delta| >= 0.33, Holm-corrected p < 0.05, '
             'same sign in all 25 CV training folds. Statistics computed on '
             'train-split WL-cluster representatives only.', '']
    for (tool, gt), stats in all_stats.items():
        lines.append(f'## {tool} / {gt}')
        lines.append('')
        lines.append('| Family | Signature features (delta, fold mean±std) |')
        lines.append('|---|---|')
        for fam in FAMILIES:
            sub = stats[(stats['family'] == fam) & stats['included']]
            sub = sub.reindex(sub['delta'].abs().sort_values(ascending=False).index)
            if len(sub) == 0:
                cell = '_none pass the inclusion rule_'
            else:
                cell = '; '.join(
                    f"{r.feature} ({r.delta:+.2f}, {r.delta_fold_mean:+.2f}"
                    f"±{r.delta_fold_std:.2f})"
                    for r in sub.itertuples())
            lines.append(f'| {fam} | {cell} |')
        lines.append('')
    (out_dir / 'p1_summary.md').write_text('\n'.join(lines), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    parser.add_argument('--feature-dir', default='results/feature_report_pe_v2')
    parser.add_argument('--manifest',
                        default='data/processed/balanced_family_manifest_v2.txt')
    parser.add_argument('--cluster-map', default='data/processed/cluster_map.csv')
    parser.add_argument('--folds', default='results/rigor/cv_fold_assignments.csv')
    parser.add_argument('--tools', nargs='+', default=TOOLS)
    parser.add_argument('--graph-types', nargs='+', default=['cfg', 'fcg'])
    parser.add_argument('--output', default='results/patterns')
    parser.add_argument('--min-delta', type=float, default=None)
    parser.add_argument('--alpha', type=float, default=None)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--skip-ml', action='store_true',
                        help='skip fold-wise RF/XGB importances (fast pass)')
    parser.add_argument('--skip-xgb', action='store_true')
    args = parser.parse_args()

    thresholds = load_thresholds()
    if args.min_delta is not None:
        thresholds['min_delta'] = args.min_delta
    if args.alpha is not None:
        thresholds['alpha'] = args.alpha

    out_dir = PROJECT_ROOT / args.output
    out_dir.mkdir(parents=True, exist_ok=True)

    split = discovery_split(args.manifest, args.cluster_map, seed=args.seed)
    folds_sets_all = fold_training_sets(args.folds)

    all_stats = {}
    for tool in args.tools:
        for gt in args.graph_types:
            stats = analyze_combo(tool, gt, args, thresholds, split,
                                  folds_sets_all)
            if stats is None:
                continue
            all_stats[(tool, gt)] = stats
            stats.to_csv(out_dir / f'p1_feature_signatures_{tool}_{gt}.csv',
                         index=False)
            write_json(out_dir / f'p1_feature_signatures_{tool}_{gt}.json',
                       signature_json(stats))
            n_inc = int(stats['included'].sum())
            logger.info(f'{tool}_{gt}: {n_inc} signature features across '
                        f'{len(FAMILIES)} families')

    if not all_stats:
        logger.error('No feature matrices found — nothing written')
        sys.exit(1)

    write_summary(all_stats, out_dir)
    write_json(out_dir / 'p1_meta.json', run_meta(
        step='p1_family_signatures', seed=args.seed, thresholds=thresholds,
        feature_dir=str(args.feature_dir), manifest=str(args.manifest),
        cluster_map=str(args.cluster_map), folds=str(args.folds),
        combos=[f'{t}_{g}' for t, g in all_stats]))
    logger.info(f'-> {out_dir / "p1_summary.md"}')


if __name__ == '__main__':
    main()
