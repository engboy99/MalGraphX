"""
E2 — traditional-ML classifiers under the shared group-aware CV folds
(docs/decompiler_comparison_plan.md §4).

RF / SVM / XGBoost × 6 graph types, scored on the SAME 5×5 StratifiedGroupKFold
assignments as every other experiment (results/rigor/cv_fold_assignments.csv).
That yields 25 matched scores per (model, graph type) — the blocks the Friedman
test needs. 3 models × 6 graph types × 25 folds = 450 fits.

Each fold's metrics are computed on the full test fold AND on its dedup subset
(one representative per cluster), mirroring the GNN dedup-honesty rule.

    python src/models/baseline_group_cv.py \
        --feature-dir results/feature_report_pe_v2 \
        --folds results/rigor/cv_fold_assignments.csv \
        --cluster-map data/processed/cluster_map.csv

Output: results/rigor/baseline_cv_scores.csv
        (model,graph_type,repeat,fold,acc_full,f1_full,mcc_full,acc_dedup,f1_dedup,n_test)
"""

import sys
import csv
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, matthews_corrcoef
from sklearn.preprocessing import LabelEncoder

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from baseline_classifiers import build_models, FAMILY_NAMES, GRAPH_TYPES

sys.path.insert(0, str(PROJECT_ROOT / 'src' / 'models'))
from split_utils import load_cluster_map, dedup_representatives


def load_feature_matrix(feature_dir, gt):
    """Return (df, feature_cols, name_col). Binary-name column is 'binary'."""
    path = Path(feature_dir) / f'feature_matrix_{gt}.csv'
    if not path.exists():
        return None, None, None
    df = pd.read_csv(path)
    name_col = 'binary' if 'binary' in df.columns else df.columns[-1]
    meta = {'label', 'binary'}
    feature_cols = [c for c in df.columns if c not in meta]
    return df, feature_cols, name_col


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--feature-dir', default='results/feature_report_pe_v2')
    parser.add_argument('--folds', default='results/rigor/cv_fold_assignments.csv')
    parser.add_argument('--cluster-map', default='data/processed/cluster_map.csv')
    parser.add_argument('--graph-types', nargs='+', default=GRAPH_TYPES)
    parser.add_argument('--output', default='results/rigor/baseline_cv_scores.csv')
    args = parser.parse_args()

    folds_df = pd.read_csv(args.folds)
    cluster_map = load_cluster_map(args.cluster_map)
    le = LabelEncoder()
    le.classes_ = np.array(FAMILY_NAMES)

    rows = []
    for gt in args.graph_types:
        df, feature_cols, name_col = load_feature_matrix(args.feature_dir, gt)
        if df is None:
            print(f'  skip {gt}: feature matrix not found')
            continue

        df = df.copy()
        df['_name'] = df[name_col].astype(str)
        merged = df.merge(folds_df, left_on='_name', right_on='name', how='inner')
        if merged.empty:
            print(f'  skip {gt}: no name overlap between features and folds')
            continue

        X_all = merged[feature_cols].replace([np.inf, -np.inf], np.nan)
        y_all = le.transform(merged['family'])
        names_all = merged['_name'].values

        n_reps = int(folds_df['repeat'].max()) + 1
        n_folds = int(folds_df['fold'].max()) + 1
        models = build_models()

        for model_name, pipe in models.items():
            for repeat in range(n_reps):
                for fold in range(n_folds):
                    te = (merged['repeat'] == repeat) & (merged['fold'] == fold)
                    # Train strictly within the same repeat: the merge duplicates
                    # every binary once per repeat, so `~te` would leak the test
                    # binaries' exact feature vectors into training via the other
                    # repeats (RF/XGB then memorize them -> perfect scores).
                    tr = (merged['repeat'] == repeat) & (merged['fold'] != fold)
                    if te.sum() == 0 or tr.sum() == 0:
                        continue
                    from sklearn.base import clone
                    clf = clone(pipe)
                    clf.fit(X_all[tr.values], y_all[tr.values])
                    y_pred = clf.predict(X_all[te.values])
                    y_true = y_all[te.values]

                    row = {
                        'model': model_name, 'graph_type': gt,
                        'repeat': repeat, 'fold': fold,
                        'acc_full': accuracy_score(y_true, y_pred),
                        'f1_full': f1_score(y_true, y_pred, average='macro', zero_division=0),
                        'mcc_full': matthews_corrcoef(y_true, y_pred)
                                    if len(set(y_true)) > 1 else 0.0,
                        'n_test': int(te.sum()),
                    }
                    # dedup subset of this test fold
                    te_names = names_all[te.values]
                    keep = dedup_representatives(list(te_names), cluster_map)
                    mask = np.array([n in keep for n in te_names])
                    if mask.sum() > 0:
                        row['acc_dedup'] = accuracy_score(y_true[mask], y_pred[mask])
                        row['f1_dedup'] = f1_score(y_true[mask], y_pred[mask],
                                                   average='macro', zero_division=0)
                    else:
                        row['acc_dedup'] = row['f1_dedup'] = None
                    rows.append(row)
            print(f'  {gt:<12} {model_name:<14} done '
                  f'({n_reps * n_folds} folds)')

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    fields = ['model', 'graph_type', 'repeat', 'fold', 'acc_full', 'f1_full',
              'mcc_full', 'acc_dedup', 'f1_dedup', 'n_test']
    with open(args.output, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f'\n{len(rows)} fold-scores -> {args.output}')


if __name__ == '__main__':
    main()
