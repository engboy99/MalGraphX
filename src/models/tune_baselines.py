"""
Pooled hyperparameter search for the E2 baseline classifiers (RF/SVM/XGBoost).

Each candidate configuration is scored on ALL 6 decompiler/graph-type feature
matrices, using a tuning-only StratifiedGroupKFold split that is deliberately
SEPARATE from results/rigor/cv_fold_assignments.csv (the 25 folds reserved
for the final reported numbers / Friedman test). Picking hyperparameters on
the same folds you later report scores on would let the choice "peek" at
the test data — a subtle optimism bias.

For each candidate, the validation macro-F1 is averaged across all 6 combos
(not concatenated into one dataset -- different tools have different feature
distributions, and merging rows would risk splitting the same binary's
angr/ghidra/radare2 versions across train/test). The single best-average
candidate per model family becomes the one frozen configuration meant to be
copied into baseline_classifiers.build_models() (and evaluate.py's
build_baseline_models(), which currently duplicates the same hyperparameters)
so every decompiler is scored under an identical, fairly-chosen setup.

    python src/models/tune_baselines.py \
        --feature-dir results/feature_report_pe_v2 \
        --cluster-map data/processed/cluster_map.csv

Output:
    results/rigor/baseline_tuning_scores.csv   (model,graph_type,params,mean_f1)
    results/rigor/baseline_best_params.json    (model -> winning params)

Note: grids are intentionally small (a handful of candidates per model) --
the goal is a fair, pooled choice, not an exhaustive search. Runtime scales
as len(grid) x 6 combos x n_repeats x n_splits fits per model family.
"""

import sys
import json
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import LabelEncoder, StandardScaler, FunctionTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.metrics import f1_score

try:
    from xgboost import XGBClassifier
    HAS_XGB = True
except ImportError:
    HAS_XGB = False

sys.path.insert(0, str(Path(__file__).resolve().parent))
from split_utils import load_cluster_map, cluster_for

GRAPH_TYPES = [
    "angr_cfg", "angr_fcg",
    "ghidra_cfg", "ghidra_fcg",
    "radare2_cfg", "radare2_fcg",
]

# Deliberately different from the seed=42 folds used for final reporting
# (results/rigor/cv_fold_assignments.csv) -- this is a throwaway tuning
# split, never reused for the numbers that get published.
TUNING_SEED = 999

PARAM_GRIDS = {
    "Random Forest": [
        {"n_estimators": n, "max_depth": d}
        for n in (100, 300)
        for d in (None, 15)
    ],
    "SVM": [
        {"C": c, "gamma": g}
        for c in (0.1, 1, 10)
        for g in ("scale", 0.01)
    ],
    "XGBoost": [
        {"n_estimators": n, "max_depth": d, "learning_rate": lr}
        for n in (100, 300)
        for d in (3, 6)
        for lr in (0.05, 0.15)
    ],
}


def _clip_extremes(X):
    """Clip post-scaling z-scores to a float32-safe range (mirrors
    baseline_classifiers._clip_extremes)."""
    return np.clip(X, -1e30, 1e30)


def _make_pipeline(model_name, params):
    """One pipeline for a given model family + hyperparameter candidate."""
    if model_name == "Random Forest":
        clf = RandomForestClassifier(random_state=42, n_jobs=-1, **params)
    elif model_name == "SVM":
        # probability=False during search: we only need predict()/F1 here,
        # and Platt-scaling calibration (probability=True) multiplies fit
        # time several-fold for something this loop never uses. The winning
        # params still get probability=True when copied into build_models().
        clf = SVC(kernel="rbf", probability=False, random_state=42, **params)
    elif model_name == "XGBoost":
        clf = XGBClassifier(random_state=42, n_jobs=-1, verbosity=0,
                             use_label_encoder=False, eval_metric="mlogloss",
                             **params)
    else:
        raise ValueError(model_name)
    return Pipeline([
        ("imputer", SimpleImputer(strategy="mean")),
        ("scaler", StandardScaler()),
        ("clip", FunctionTransformer(_clip_extremes)),
        ("clf", clf),
    ])


def load_feature_matrix(feature_dir, gt):
    path = Path(feature_dir) / f"feature_matrix_{gt}.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path)
    meta = {"label", "binary"}
    feature_cols = [c for c in df.columns if c not in meta]
    return df, feature_cols


def score_candidate(model_name, params, df, feature_cols, cluster_map,
                     n_splits, n_repeats):
    """Mean macro-F1 for one (model, params) on one graph type, averaged
    over n_repeats independent, cluster-grouped StratifiedGroupKFold splits."""
    X = df[feature_cols].replace([np.inf, -np.inf], np.nan)
    le = LabelEncoder()
    y = le.fit_transform(df["label"])
    groups = np.array([cluster_for(b, cluster_map)
                        for b in df["binary"].astype(str)])

    fold_scores = []
    for rep in range(n_repeats):
        sgkf = StratifiedGroupKFold(n_splits=n_splits, shuffle=True,
                                    random_state=TUNING_SEED + rep)
        for train_idx, test_idx in sgkf.split(X, y, groups):
            pipe = _make_pipeline(model_name, params)
            pipe.fit(X.iloc[train_idx], y[train_idx])
            y_pred = pipe.predict(X.iloc[test_idx])
            fold_scores.append(f1_score(y[test_idx], y_pred,
                                        average="macro", zero_division=0))
    return float(np.mean(fold_scores))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--feature-dir", default="results/feature_report_pe_v2")
    parser.add_argument("--cluster-map", default="data/processed/cluster_map.csv")
    parser.add_argument("--graph-types", nargs="+", default=GRAPH_TYPES)
    parser.add_argument("--models", nargs="+",
                        default=["Random Forest", "SVM"]
                                + (["XGBoost"] if HAS_XGB else []))
    parser.add_argument("--n-splits", type=int, default=5)
    parser.add_argument("--n-repeats", type=int, default=2)
    parser.add_argument("--scores-output",
                        default="results/rigor/baseline_tuning_scores.csv")
    parser.add_argument("--params-output",
                        default="results/rigor/baseline_best_params.json")
    args = parser.parse_args()

    cluster_map = load_cluster_map(args.cluster_map)

    matrices = {}
    for gt in args.graph_types:
        loaded = load_feature_matrix(args.feature_dir, gt)
        if loaded is None:
            print(f"  skip {gt}: feature matrix not found")
            continue
        matrices[gt] = loaded

    if not matrices:
        raise SystemExit("No feature matrices found -- check --feature-dir")

    rows = []
    best_params = {}

    for model_name in args.models:
        grid = PARAM_GRIDS[model_name]
        print(f"\n=== {model_name}: {len(grid)} candidates x {len(matrices)} "
              f"graph types x {args.n_repeats}x{args.n_splits}-fold ===")

        candidate_avg = []
        for params in grid:
            per_combo_scores = []
            for gt, (df, feature_cols) in matrices.items():
                score = score_candidate(model_name, params, df, feature_cols,
                                        cluster_map, args.n_splits, args.n_repeats)
                per_combo_scores.append(score)
                rows.append({
                    "model": model_name, "graph_type": gt,
                    "params": json.dumps(params), "mean_f1": score,
                })
            avg = float(np.mean(per_combo_scores))
            candidate_avg.append((params, avg))
            print(f"  {json.dumps(params):<45} avg_f1(6 combos)={avg:.4f}")

        best = max(candidate_avg, key=lambda kv: kv[1])
        best_params[model_name] = best[0]
        print(f"  -> WINNER: {best[0]}  (avg macro-F1 = {best[1]:.4f})")

    Path(args.scores_output).parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(args.scores_output, index=False)
    with open(args.params_output, "w") as f:
        json.dump(best_params, f, indent=2)

    print(f"\nAll candidate scores -> {args.scores_output}")
    print(f"Winning configuration -> {args.params_output}")
    print(json.dumps(best_params, indent=2))


if __name__ == "__main__":
    main()
