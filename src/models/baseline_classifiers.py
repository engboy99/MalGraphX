"""
Baseline Classifiers — RF, SVM, XGBoost on PE Feature Matrices.

Standalone version that runs 5-fold CV on all 6 graph types and saves
results to results/classification_report/baseline_results.csv.

For full evaluation (with confusion matrices, ROC, Wilcoxon),
use src/models/evaluate.py instead.

Usage:
    python src/models/baseline_classifiers.py
    python src/models/baseline_classifiers.py --graph-types ghidra_fcg radare2_fcg
"""

import os
import sys
import json
import argparse
import logging
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.preprocessing import LabelEncoder, StandardScaler, FunctionTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer

try:
    from xgboost import XGBClassifier
    HAS_XGB = True
except ImportError:
    HAS_XGB = False

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
FAMILY_NAMES = ["Benign", "Locker", "Mediyes", "Winwebsec", "Zbot", "Zeroaccess"]

GRAPH_TYPES = [
    "angr_cfg", "angr_fcg",
    "ghidra_cfg", "ghidra_fcg",
    "radare2_cfg", "radare2_fcg",
]

# Exported for use by evaluate.py
models = {}


# Winning hyperparameters chosen by src/models/tune_baselines.py (pooled macro-F1
# over all 6 decompiler/graph-type matrices, tuned on a seed-999 split kept
# separate from the reporting folds). Loaded at build time; if the file is
# absent, build_models falls back to _DEFAULT_PARAMS so evaluate.py still runs.
TUNED_PARAMS_PATH = PROJECT_ROOT / "results" / "rigor" / "baseline_best_params.json"

# Fallback tunable params — reproduce the pre-tuning hardcoded behavior exactly
# (SVM/XGBoost empty entries defer to the library defaults, as before).
_DEFAULT_PARAMS = {
    "Random Forest": {"n_estimators": 200},
    "SVM": {},
    "XGBoost": {"n_estimators": 200},
}


def _clip_extremes(X):
    """Clip post-scaling z-scores to a float32-safe range.

    A test-fold outlier absent from training can scale to a z-score beyond
    float32 max (trees cast inputs to float32), crashing predict().
    """
    return np.clip(X, -1e30, 1e30)


def load_tuned_params(path=None):
    """Return {model_name: params} from the tuning artifact, or {} if missing."""
    path = path or TUNED_PARAMS_PATH
    try:
        with open(path) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def build_models():
    """Build baseline model pipelines using tuned hyperparameters when available.

    Each classifier's tunable params come from results/rigor/baseline_best_params.json
    (produced by tune_baselines.py); models absent from that file — or all of them,
    if the file is missing — fall back to _DEFAULT_PARAMS. The fixed, non-tuned
    settings (random_state, n_jobs, SVM probability=True, XGBoost metrics) are held
    constant here, mirroring how tune_baselines._make_pipeline built its candidates.
    """
    tuned = load_tuned_params()

    def _params(name):
        return tuned.get(name, _DEFAULT_PARAMS[name])

    sources = {name: ("tuned" if name in tuned else "default")
               for name in ("Random Forest", "SVM", "XGBoost")}
    logger.info("Baseline hyperparameter source (%s): %s",
                TUNED_PARAMS_PATH.name, sources)

    m = {
        "Random Forest": Pipeline([
            ("imputer", SimpleImputer(strategy="mean")),
            ("scaler", StandardScaler()),
            ("clip", FunctionTransformer(_clip_extremes)),
            ("clf", RandomForestClassifier(
                random_state=42, n_jobs=-1, **_params("Random Forest"))),
        ]),
        "SVM": Pipeline([
            ("imputer", SimpleImputer(strategy="mean")),
            ("scaler", StandardScaler()),
            ("clip", FunctionTransformer(_clip_extremes)),
            ("clf", SVC(kernel="rbf", probability=True, random_state=42,
                        **_params("SVM"))),
        ]),
    }
    if HAS_XGB:
        m["XGBoost"] = Pipeline([
            ("imputer", SimpleImputer(strategy="mean")),
            ("scaler", StandardScaler()),
            ("clip", FunctionTransformer(_clip_extremes)),
            ("clf", XGBClassifier(
                use_label_encoder=False, eval_metric="mlogloss",
                random_state=42, n_jobs=-1, verbosity=0,
                **_params("XGBoost"))),
        ])
    return m


def main():
    parser = argparse.ArgumentParser(description="Baseline classifiers on PE features")
    parser.add_argument("--feature-dir", default="results/feature_report_pe_v2")
    parser.add_argument("--output-dir", default="results/classification_report")
    parser.add_argument("--graph-types", nargs="+", default=None)
    args = parser.parse_args()

    feature_dir = PROJECT_ROOT / args.feature_dir
    output_dir = PROJECT_ROOT / args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    graph_types = args.graph_types or GRAPH_TYPES
    all_models = build_models()
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    metrics = ["accuracy", "precision_macro", "recall_macro", "f1_macro"]
    all_results = []

    for gt in graph_types:
        csv_path = feature_dir / f"feature_matrix_{gt}.csv"
        if not csv_path.exists():
            logger.warning(f"Skipping {gt}: {csv_path.name} not found")
            continue

        df = pd.read_csv(csv_path)
        meta_cols = ["label", "binary"]
        feature_cols = [c for c in df.columns if c not in meta_cols]
        X = df[feature_cols].replace([np.inf, -np.inf], np.nan)
        le = LabelEncoder()
        le.classes_ = np.array(FAMILY_NAMES)
        y = le.transform(df["label"])

        logger.info(f"\n{'='*50}")
        logger.info(f"Graph type: {gt}  |  Samples: {len(df)}  |  Features: {len(feature_cols)}")
        logger.info(f"{'='*50}")

        for name, pipe in all_models.items():
            logger.info(f"  Training {name}...")
            cv_results = cross_validate(pipe, X, y, cv=cv, scoring=metrics, n_jobs=-1)

            result = {
                "graph_type": gt,
                "model": name,
                "accuracy": np.mean(cv_results["test_accuracy"]),
                "precision": np.mean(cv_results["test_precision_macro"]),
                "recall": np.mean(cv_results["test_recall_macro"]),
                "f1_macro": np.mean(cv_results["test_f1_macro"]),
            }
            all_results.append(result)
            logger.info(f"    Acc={result['accuracy']:.4f}  F1={result['f1_macro']:.4f}")

    # Save
    results_df = pd.DataFrame(all_results)
    csv_out = output_dir / "baseline_results.csv"
    results_df.to_csv(csv_out, index=False)
    logger.info(f"\nResults saved to {csv_out}")
    logger.info(f"\n{results_df.to_markdown(index=False)}")


if __name__ == "__main__":
    main()
