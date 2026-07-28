"""
run_zeroday.py — Complete Zero-Day Detection Pipeline for DIKE PKL graphs.

This is the ONE script you run to prove zero-day detection works.

What it does:
  1. Loads all 1674 PKL graphs from common_graphs/
  2. Extracts 36 features per graph → feature matrix
  3. Trains Isolation Forest on features
  4. Fits Mahalanobis detector on GCN embeddings
     (requires GCN checkpoint — run train_gnn.py first)
  5. Builds ensemble
  6. Runs leave-one-out evaluation (hides each family as zero-day)
  7. Saves AUC table, heatmap, UMAP plot

Usage:
    # Step 1: Extract features (run once, takes ~10 min)
    py -3.13 src/data/extract_features.py \
        --graph-dir data/common_graphs/ghidra_fcg_graphs \
        --manifest data/common_graphs/balanced_family_manifest_v2.txt \
        --output results/feature_report_pe/feature_matrix_ghidra_fcg.csv

    # Step 2: Train GCN (run once, takes ~20-40 min)
    py -3.13 src/data/train_gnn.py --tool ghidra --graph-type fcg

    # Step 3: Run full zero-day detection (this script)
    py -3.13 run_zeroday.py

    # OR: skip GCN (just IF + SVDD, no checkpoint needed, fastest)
    py -3.13 run_zeroday.py --no-gnn
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path
from datetime import datetime

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src" / "models"))
sys.path.insert(0, str(PROJECT_ROOT / "src" / "data"))
sys.path.insert(0, str(PROJECT_ROOT / "src" / "anomaly"))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

FAMILY_NAMES = ["Benign", "Locker", "Mediyes", "Winwebsec", "Zbot", "Zeroaccess"]
SEED = 42


def load_feature_matrix(csv_path: str):
    """Load feature CSV and return X, y arrays."""
    df = pd.read_csv(csv_path)
    meta_cols = ["hash", "family", "label"]
    feature_cols = [c for c in df.columns if c not in meta_cols]
    X = df[feature_cols].replace([np.inf, -np.inf], np.nan).values.astype(np.float32)
    y = df["label"].values.astype(np.int64)
    logger.info(f"Features: {X.shape}, Classes: {np.bincount(y)}")
    return X, y, df


def split_data(X, y, train_ratio=0.70, val_ratio=0.15, seed=SEED):
    """Split into train/val/test."""
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(X))
    n_train = int(len(X) * train_ratio)
    n_val = int(len(X) * val_ratio)
    train_idx = idx[:n_train]
    val_idx = idx[n_train:n_train + n_val]
    test_idx = idx[n_train + n_val:]
    return (X[train_idx], y[train_idx],
            X[val_idx], y[val_idx],
            X[test_idx], y[test_idx])


def main():
    parser = argparse.ArgumentParser(
        description="Zero-Day Detection Pipeline for DIKE PKL graphs"
    )
    parser.add_argument(
        "--feature-csv",
        default="results/feature_report_pe/feature_matrix_ghidra_fcg.csv",
        help="Feature matrix CSV (produced by extract_features.py)"
    )
    parser.add_argument(
        "--checkpoint",
        default="models/checkpoints/best_gcn_ghidra_fcg.pt",
        help="GCN checkpoint (produced by train_gnn.py)"
    )
    parser.add_argument(
        "--graph-dir",
        default="data/common_graphs/ghidra_fcg_graphs",
    )
    parser.add_argument(
        "--manifest",
        default="data/common_graphs/balanced_family_manifest_v2.txt",
    )
    parser.add_argument(
        "--output-dir",
        default="results/phase2",
    )
    parser.add_argument(
        "--no-gnn", action="store_true",
        help="Skip GCN-based detectors (MC Dropout + Mahalanobis). "
             "Use when checkpoint not yet available."
    )
    parser.add_argument(
        "--skip-svdd", action="store_true",
        help="Skip Deep SVDD (slowest component)."
    )
    args = parser.parse_args()

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = Path(args.output_dir) / timestamp
    output_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"Output directory: {output_dir}")

    t0 = time.time()

    # ── Step 1: Load features ──────────────────────────────────────────────
    logger.info("\n" + "="*60)
    logger.info("STEP 1: Loading feature matrix")
    logger.info("="*60)

    feature_csv = Path(args.feature_csv)
    if not feature_csv.exists():
        logger.error(
            f"Feature CSV not found: {feature_csv}\n"
            f"Run this first:\n"
            f"  py -3.13 src/data/extract_features.py "
            f"--graph-dir {args.graph_dir} "
            f"--manifest {args.manifest} "
            f"--output {feature_csv}"
        )
        sys.exit(1)

    X, y, df = load_feature_matrix(str(feature_csv))
    X_train, y_train, X_val, y_val, X_test, y_test = split_data(X, y)
    logger.info(f"Train: {len(X_train)}, Val: {len(X_val)}, Test: {len(X_test)}")

    # ── Step 2: Isolation Forest ───────────────────────────────────────────
    logger.info("\n" + "="*60)
    logger.info("STEP 2: Isolation Forest (Phase 2a)")
    logger.info("="*60)

    from isolation_forest import IsolationForestDetector

    if_det = IsolationForestDetector(contamination=0.1, n_estimators=200)
    if_det.fit(X_train)
    if_det.save(output_dir / "isolation_forest.pkl")

    logger.info("Running Leave-One-Out evaluation...")
    if_loo = if_det.leave_one_out_auc(
        X=np.vstack([X_train, X_test]),
        y=np.concatenate([y_train, y_test]),
        families=FAMILY_NAMES,
        label_names=FAMILY_NAMES,
    )
    with open(output_dir / "if_loo_auc.json", "w") as f:
        json.dump({k: float(v) for k, v in if_loo.items()}, f, indent=2)
    logger.info(f"IF LOO Mean AUC: {if_loo['mean']:.4f}")

    # ── Step 3: Deep SVDD ──────────────────────────────────────────────────
    svdd_det = None
    if not args.skip_svdd:
        logger.info("\n" + "="*60)
        logger.info("STEP 3: Deep SVDD (Phase 2b)")
        logger.info("="*60)

        from deep_svdd import DeepSVDDDetector

        svdd_det = DeepSVDDDetector(
            input_dim=X_train.shape[1],
            hidden_dim=128,
            embedding_dim=32,
            mode="global",
            epochs=100,
            lr=1e-3,
        )
        svdd_det.fit(X_train)
        svdd_det.save(output_dir / "svdd_global.pt")

        svdd_loo = svdd_det.leave_one_out_auc(
            X=np.vstack([X_train, X_test]),
            y=np.concatenate([y_train, y_test]),
            label_names=FAMILY_NAMES,
        )
        with open(output_dir / "svdd_loo_auc.json", "w") as f:
            json.dump({k: float(v) for k, v in svdd_loo.items()}, f, indent=2)
        logger.info(f"SVDD LOO Mean AUC: {svdd_loo['mean']:.4f}")
    else:
        logger.info("STEP 3: Deep SVDD — SKIPPED")

    # ── Step 4: GCN-based detectors ───────────────────────────────────────
    mc_det = None
    maha_det = None
    mc_scores = None
    maha_scores = None

    checkpoint = Path(args.checkpoint)
    if not args.no_gnn and checkpoint.exists():
        logger.info("\n" + "="*60)
        logger.info("STEP 4a: MC Dropout (Phase 2c)")
        logger.info("="*60)

        from graph_loader import get_dataloaders
        train_loader, val_loader, test_loader, _ = get_dataloaders(
            graph_dir=args.graph_dir,
            manifest_path=args.manifest,
            batch_size=32,
        )

        from mc_dropout import MCDropoutDetector
        mc_det = MCDropoutDetector(
            checkpoint_path=checkpoint,
            num_classes=6,
            num_node_features=5,
            num_passes=50,
        )
        mc_det.load()
        mc_det.calibrate(val_loader)
        mc_entropy, _ = mc_det.score_loader(test_loader)
        e_min, e_max = mc_entropy.min(), mc_entropy.max()
        mc_scores = (mc_entropy - e_min) / (e_max - e_min + 1e-9)
        logger.info(f"MC Dropout entropy — mean: {mc_entropy.mean():.4f}, "
                    f"max: {mc_entropy.max():.4f}")

        logger.info("\nSTEP 4b: Mahalanobis Distance (Phase 2d)")
        from mahalanobis import MahalanobisDetector
        maha_det = MahalanobisDetector(
            checkpoint_path=checkpoint,
            num_classes=6,
            num_node_features=5,
        )
        maha_det.fit(train_loader)
        maha_det.calibrate(val_loader)
        maha_scores = maha_det.score(test_loader)
        maha_det.save(output_dir / "mahalanobis.pt")

        maha_loo = maha_det.leave_one_out_auc(
            train_loader=train_loader,
            test_loader=test_loader,
            y_test=y_test[:len(maha_scores)],
            label_names=FAMILY_NAMES,
        )
        with open(output_dir / "mahalanobis_loo_auc.json", "w") as f:
            json.dump({k: float(v) for k, v in maha_loo.items()}, f, indent=2)
        logger.info(f"Mahalanobis LOO Mean AUC: {maha_loo['mean']:.4f}")
    else:
        if args.no_gnn:
            logger.info("STEP 4: GCN detectors SKIPPED (--no-gnn flag)")
        else:
            logger.info(f"STEP 4: GCN detectors SKIPPED — checkpoint not found: {checkpoint}")
            logger.info("  Run: py -3.13 src/data/train_gnn.py --tool ghidra --graph-type fcg")

    # ── Step 5: Ensemble + LOO ─────────────────────────────────────────────
    logger.info("\n" + "="*60)
    logger.info("STEP 5: Ensemble OOD + Leave-One-Out Evaluation (Phase 2e)")
    logger.info("="*60)

    from ensemble_ood import EnsembleOODDetector

    ensemble = EnsembleOODDetector(
        weights={"if": 0.25, "svdd": 0.25, "mc": 0.25, "maha": 0.25}
    )
    ensemble.fit(
        if_detector=if_det,
        svdd_detector=svdd_det,
        mc_detector=mc_det,
        maha_detector=maha_det,
    )

    loo_results = ensemble.evaluate_loo(
        X=np.vstack([X_train, X_test]),
        y=np.concatenate([y_train, y_test]),
        label_names=FAMILY_NAMES,
        output_dir=output_dir / "loo",
    )

    logger.info(f"\nEnsemble LOO Mean AUC = {loo_results['mean_auc']:.4f}")

    # ── Step 6: UMAP Clustering ────────────────────────────────────────────
    if not args.no_gnn and checkpoint.exists():
        logger.info("\n" + "="*60)
        logger.info("STEP 6: Novel Family Clustering — UMAP + HDBSCAN (Phase 2f)")
        logger.info("="*60)
        try:
            from novel_clustering import NovelFamilyClustering
            nc = NovelFamilyClustering(
                checkpoint_path=checkpoint,
                num_classes=6,
                num_node_features=5,
            )
            nc.fit(
                train_loader=train_loader,
                test_loader=test_loader,
                y_test=y_test[:len(test_loader.dataset)],
                label_names=FAMILY_NAMES,
            )
            nc.save_visualisations(output_dir / "clustering")
        except ImportError as e:
            logger.warning(f"Clustering skipped — install umap-learn and hdbscan: {e}")

    # ── Final Summary ──────────────────────────────────────────────────────
    elapsed = time.time() - t0
    logger.info(f"\n{'='*60}")
    logger.info(f"ZERO-DAY DETECTION PIPELINE COMPLETE")
    logger.info(f"Time: {elapsed/60:.1f} minutes")
    logger.info(f"Results: {output_dir}")
    logger.info(f"{'='*60}")
    logger.info(f"\nKEY RESULT:")
    logger.info(f"  Ensemble LOO Mean AUC = {loo_results['mean_auc']:.4f}")
    logger.info(f"\nPer-family AUC:")
    for family, auc in loo_results['per_family'].items():
        if family != 'mean':
            logger.info(f"  {family:12s}: {auc:.4f}")
    logger.info(f"\nFull results saved to: {output_dir}/loo/loo_auc_table.csv")

    # Save summary
    summary = {
        "timestamp": timestamp,
        "ensemble_mean_auc": loo_results["mean_auc"],
        "per_family_auc": loo_results["per_family"],
        "output_dir": str(output_dir),
        "elapsed_minutes": round(elapsed / 60, 1),
    }
    with open(output_dir / "summary.json", "w") as f:
        json.dump(summary, f, indent=2)


if __name__ == "__main__":
    main()