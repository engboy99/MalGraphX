"""
run_phase2.py — Phase 2 Entry Point: Zero-Day / Open-Set Detection System.

Orchestrates the complete Phase 2 pipeline:
  2a. Train Isolation Forest on 36 topological+spectral features
  2b. Train Deep SVDD (global + per-family)
  2c. Load GCN checkpoint + calibrate MC Dropout uncertainty threshold
  2d. Fit Mahalanobis distance detector on GCN penultimate layer
  2e. Build ensemble OOD detector; run leave-one-out AUC evaluation
  2f. Run HDBSCAN + UMAP novel family clustering; save static + HTML plots

All results saved to results/phase2/<timestamp>/

Usage
-----
    # Full pipeline (all detectors)
    python src/anomaly/run_phase2.py

    # Choose GCN checkpoint and feature matrix
    python src/anomaly/run_phase2.py \\
        --checkpoint models/checkpoints/best_gcn_ghidra_fcg.pt \\
        --feature-csv results/feature_report_pe_v2/feature_matrix_ghidra_fcg.csv

    # Run subset of detectors
    python src/anomaly/run_phase2.py --detectors isolation_forest mahalanobis

    # Skip slow Deep SVDD training
    python src/anomaly/run_phase2.py --skip-svdd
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

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src" / "models"))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

FAMILY_NAMES = ["Benign", "Locker", "Mediyes", "Winwebsec", "Zbot", "Zeroaccess"]
SEED: int = 42


# ---------------------------------------------------------------------------
# Data loading helpers
# ---------------------------------------------------------------------------

def load_features(csv_path: Path) -> tuple[np.ndarray, np.ndarray]:
    """Load feature matrix CSV and return X, y arrays.

    Args:
        csv_path: Path to feature_matrix_<graphtype>.csv.

    Returns:
        Tuple of (X [n, F], y [n]) with integer labels.
    """
    df = pd.read_csv(csv_path)
    meta = [c for c in ["label", "binary", "hash", "family"] if c in df.columns]
    feature_cols = [c for c in df.columns if c not in meta]

    X = df[feature_cols].replace([np.inf, -np.inf], np.nan).values.astype(np.float32)

    label_col = "label" if "label" in df.columns else "family"
    raw_labels = df[label_col].values
    # Map string labels to integers
    label_to_int = {name: i for i, name in enumerate(FAMILY_NAMES)}
    y = np.array([label_to_int.get(str(l), 0) for l in raw_labels], dtype=np.int64)

    logger.info(f"Features loaded: {X.shape}, labels: {np.bincount(y)}")
    return X, y


def get_data_loaders(
    processed_dir: Path,
    manifest: Path,
    tool: str,
    graph_type: str,
    batch_size: int = 64,
    seed: int = SEED,
):
    """Return train/val/test PyG DataLoaders.

    Args:
        processed_dir: Root of processed graph files.
        manifest: balanced_manifest.txt path.
        tool: Decompiler tool name.
        graph_type: 'cfg' or 'fcg'.
        batch_size: DataLoader batch size.
        seed: Random seed for deterministic splits.

    Returns:
        Tuple of (train_loader, val_loader, test_loader, dataset).
    """
    from malware_graph_dataset import get_train_val_test_loaders

    return get_train_val_test_loaders(
        processed_dir=str(processed_dir),
        tool=tool,
        graph_type=graph_type,
        manifest_path=str(manifest),
        batch_size=batch_size,
        seed=seed,
    )


# ---------------------------------------------------------------------------
# Train / Evaluate each detector
# ---------------------------------------------------------------------------

def run_isolation_forest(
    X_train: np.ndarray,
    X_test: np.ndarray,
    y_train: np.ndarray,
    y_test: np.ndarray,
    output_dir: Path,
) -> tuple:
    """Phase 2a: Train and evaluate Isolation Forest.

    Args:
        X_train: Training features.
        X_test: Test features.
        y_train: Training labels.
        y_test: Test labels.
        output_dir: Output directory.

    Returns:
        Tuple of (fitted_detector, test_scores).
    """
    from src.anomaly.isolation_forest import IsolationForestDetector

    logger.info("\n── Phase 2a: Isolation Forest ──")
    det = IsolationForestDetector(contamination=0.1)
    det.tune_contamination(X_train, X_test[y_test != 0])  # Use non-benign test as "novel"
    det.fit(X_train)
    det.save(output_dir / "isolation_forest.pkl")

    scores = det.score(X_test)
    loo = det.leave_one_out_auc(
        X=np.vstack([X_train, X_test]),
        y=np.concatenate([y_train, y_test]),
        families=FAMILY_NAMES,
        label_names=FAMILY_NAMES,
    )
    logger.info(f"IF LOO AUC: {loo}")

    with open(output_dir / "if_loo_auc.json", "w") as f:
        json.dump({k: float(v) for k, v in loo.items()}, f, indent=2)

    return det, scores, loo


def run_deep_svdd(
    X_train: np.ndarray,
    X_test: np.ndarray,
    y_train: np.ndarray,
    y_test: np.ndarray,
    input_dim: int,
    output_dir: Path,
    epochs: int = 100,
) -> tuple:
    """Phase 2b: Train and evaluate Deep SVDD (global + per-family).

    Args:
        X_train: Training features.
        X_test: Test features.
        y_train: Training labels.
        y_test: Test labels.
        input_dim: Feature vector dimensionality.
        output_dir: Output directory.
        epochs: SVDD training epochs.

    Returns:
        Tuple of (global_detector, per_family_detector, global_scores).
    """
    from src.anomaly.deep_svdd import DeepSVDDDetector

    logger.info("\n── Phase 2b: Deep SVDD ──")

    # Global model
    logger.info("  Training global SVDD…")
    global_det = DeepSVDDDetector(input_dim=input_dim, mode="global", epochs=epochs)
    global_det.fit(X_train)
    global_det.save(output_dir / "svdd_global.pt")

    global_scores = global_det.score(X_test)
    global_loo = global_det.leave_one_out_auc(
        X=np.vstack([X_train, X_test]),
        y=np.concatenate([y_train, y_test]),
        label_names=FAMILY_NAMES,
    )
    with open(output_dir / "svdd_global_loo_auc.json", "w") as f:
        json.dump({k: float(v) for k, v in global_loo.items()}, f, indent=2)

    # Per-family model
    logger.info("  Training per-family SVDD…")
    pf_det = DeepSVDDDetector(input_dim=input_dim, mode="per_family", epochs=epochs)
    pf_det.fit(X_train, y_train, label_names=FAMILY_NAMES)
    pf_det.save(output_dir / "svdd_per_family.pt")

    pf_loo = pf_det.leave_one_out_auc(
        X=np.vstack([X_train, X_test]),
        y=np.concatenate([y_train, y_test]),
        label_names=FAMILY_NAMES,
    )
    with open(output_dir / "svdd_pf_loo_auc.json", "w") as f:
        json.dump({k: float(v) for k, v in pf_loo.items()}, f, indent=2)

    logger.info(f"SVDD Global LOO AUC: {global_loo}")
    logger.info(f"SVDD PerFamily LOO AUC: {pf_loo}")

    return global_det, pf_det, global_scores


def run_mc_dropout(
    checkpoint: Path,
    train_loader,
    val_loader,
    test_loader,
    num_classes: int,
    output_dir: Path,
) -> tuple:
    """Phase 2c: MC Dropout uncertainty estimation.

    Args:
        checkpoint: GCN checkpoint path.
        train_loader: Training DataLoader.
        val_loader: Validation DataLoader.
        test_loader: Test DataLoader.
        num_classes: Number of classes.
        output_dir: Output directory.

    Returns:
        Tuple of (detector, test_entropy_scores).
    """
    from src.anomaly.mc_dropout import MCDropoutDetector

    logger.info("\n── Phase 2c: MC Dropout ──")
    det = MCDropoutDetector(
        checkpoint_path=checkpoint,
        num_classes=num_classes,
        num_passes=50,
    )
    det.load()
    threshold = det.calibrate(val_loader)
    entropy, _ = det.score_loader(test_loader)

    logger.info(
        f"MC Dropout: threshold={threshold:.4f}, "
        f"mean_entropy={entropy.mean():.4f}, "
        f"max_entropy={entropy.max():.4f}"
    )
    with open(output_dir / "mc_dropout_threshold.json", "w") as f:
        json.dump({
            "threshold": float(threshold),
            "val_mean_entropy": float(entropy.mean()),
        }, f, indent=2)

    return det, entropy


def run_mahalanobis(
    checkpoint: Path,
    train_loader,
    val_loader,
    test_loader,
    y_test: np.ndarray,
    num_classes: int,
    output_dir: Path,
) -> tuple:
    """Phase 2d: Mahalanobis distance detector.

    Args:
        checkpoint: GCN checkpoint path.
        train_loader: Training DataLoader.
        val_loader: Validation DataLoader.
        test_loader: Test DataLoader.
        y_test: True labels for test set.
        num_classes: Number of classes.
        output_dir: Output directory.

    Returns:
        Tuple of (detector, test_mahal_scores).
    """
    from src.anomaly.mahalanobis import MahalanobisDetector

    logger.info("\n── Phase 2d: Mahalanobis Distance ──")
    det = MahalanobisDetector(
        checkpoint_path=checkpoint,
        num_classes=num_classes,
    )
    det.fit(train_loader)
    threshold = det.calibrate(val_loader)
    scores = det.score(test_loader)
    det.save(output_dir / "mahalanobis.pt")

    loo = det.leave_one_out_auc(
        train_loader=train_loader,
        test_loader=test_loader,
        y_test=y_test,
        label_names=FAMILY_NAMES,
    )
    with open(output_dir / "mahalanobis_loo_auc.json", "w") as f:
        json.dump({k: float(v) for k, v in loo.items()}, f, indent=2)

    logger.info(f"Mahalanobis threshold={threshold:.4f}, LOO AUC: {loo}")
    return det, scores, loo


def run_ensemble(
    if_det,
    svdd_det,
    mc_det,
    maha_det,
    X_test: np.ndarray,
    y_test: np.ndarray,
    test_loader,
    output_dir: Path,
) -> dict:
    """Phase 2e: Ensemble OOD + leave-one-out evaluation.

    Args:
        if_det: Fitted IsolationForestDetector.
        svdd_det: Fitted DeepSVDDDetector.
        mc_det: Fitted MCDropoutDetector.
        maha_det: Fitted MahalanobisDetector.
        X_test: Test feature matrix.
        y_test: Test labels.
        test_loader: Test DataLoader.
        output_dir: Output directory.

    Returns:
        LOO evaluation results dict.
    """
    from src.anomaly.ensemble_ood import EnsembleOODDetector

    logger.info("\n── Phase 2e: Ensemble OOD ──")
    ensemble = EnsembleOODDetector(
        weights={"if": 0.25, "svdd": 0.25, "mc": 0.25, "maha": 0.25}
    )
    ensemble.fit(if_det, svdd_det, mc_det, maha_det)

    # Full X and y (to allow LOO refitting of IF and SVDD)
    loo_results = ensemble.evaluate_loo(
        X=X_test,
        y=y_test,
        label_names=FAMILY_NAMES,
        loader=test_loader,
        output_dir=output_dir / "loo",
    )

    logger.info(f"\nEnsemble LOO Mean AUC = {loo_results['mean_auc']:.4f}")
    return loo_results


def run_novel_clustering(
    checkpoint: Path,
    train_loader,
    test_loader,
    y_test: np.ndarray,
    ood_scores: np.ndarray,
    num_classes: int,
    output_dir: Path,
) -> None:
    """Phase 2f: HDBSCAN + UMAP novel family clustering.

    Args:
        checkpoint: GCN checkpoint path.
        train_loader: Training DataLoader.
        test_loader: Test DataLoader.
        y_test: Test labels.
        ood_scores: Ensemble OOD scores per test sample.
        num_classes: Number of classes.
        output_dir: Output directory for plots.
    """
    from src.anomaly.novel_clustering import NovelFamilyClustering

    logger.info("\n── Phase 2f: Novel Family Clustering ──")
    nc = NovelFamilyClustering(
        checkpoint_path=checkpoint,
        num_classes=num_classes,
    )
    nc.fit(
        train_loader=train_loader,
        test_loader=test_loader,
        y_test=y_test,
        label_names=FAMILY_NAMES,
        ood_scores=ood_scores,
    )
    nc.save_visualisations(output_dir / "clustering")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    """Parse arguments and orchestrate the Phase 2 pipeline."""
    parser = argparse.ArgumentParser(
        description="Phase 2 — Zero-Day / Open-Set Detection Pipeline"
    )
    parser.add_argument(
        "--checkpoint",
        default="models/checkpoints/best_gcn_ghidra_fcg.pt",
        help="GCN checkpoint for MC Dropout and Mahalanobis (default: Ghidra FCG).",
    )
    parser.add_argument(
        "--feature-csv",
        default="results/feature_report_pe_v2/feature_matrix_ghidra_fcg.csv",
        help="Feature matrix CSV for Isolation Forest and Deep SVDD.",
    )
    parser.add_argument(
        "--processed-dir",
        default="data/common_graphs",
        help="Processed graph directory (for GNN-based detectors).",
    )
    parser.add_argument(
        "--manifest",
        default="data/common_graphs/common_manifest_labeled.txt",
    )
    parser.add_argument(
        "--tool", default="ghidra",
        choices=["angr", "ghidra", "radare2"],
    )
    parser.add_argument(
        "--graph-type", default="fcg",
        choices=["cfg", "fcg"],
    )
    parser.add_argument(
        "--output-dir",
        default="results/phase2",
        help="Root output directory.",
    )
    parser.add_argument(
        "--detectors",
        nargs="+",
        default=["isolation_forest", "deep_svdd", "mc_dropout", "mahalanobis", "ensemble", "clustering"],
        choices=["isolation_forest", "deep_svdd", "mc_dropout", "mahalanobis", "ensemble", "clustering"],
        help="Which detectors to run.",
    )
    parser.add_argument("--skip-svdd", action="store_true",
                        help="Skip Deep SVDD (slowest component).")
    parser.add_argument("--svdd-epochs", type=int, default=100)
    parser.add_argument("--batch-size", type=int, default=64)
    args = parser.parse_args()

    # ── Output directory ──
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = PROJECT_ROOT / args.output_dir / timestamp
    output_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"Phase 2 output directory: {output_dir}")

    # ── Resolve paths ──
    checkpoint = PROJECT_ROOT / args.checkpoint
    feature_csv = PROJECT_ROOT / args.feature_csv
    processed_dir = PROJECT_ROOT / args.processed_dir
    manifest = PROJECT_ROOT / args.manifest

    detectors = set(args.detectors)
    if args.skip_svdd:
        detectors.discard("deep_svdd")

    t0 = time.time()

    # ── Load feature matrix ──
    logger.info("\n── Loading feature matrix ──")
    X, y = load_features(feature_csv)
    np.random.seed(SEED)
    idx = np.random.permutation(len(X))
    split_train = int(0.7 * len(X))
    split_val = int(0.85 * len(X))
    X_train, y_train = X[idx[:split_train]], y[idx[:split_train]]
    X_val, y_val = X[idx[split_train:split_val]], y[idx[split_train:split_val]]
    X_test, y_test = X[idx[split_val:]], y[idx[split_val:]]
    logger.info(f"Splits: train={len(X_train)}, val={len(X_val)}, test={len(X_test)}")

    # ── Load GNN dataloaders (for MC Dropout + Mahalanobis + Clustering) ──
    train_loader = val_loader = test_loader = None
    gnn_enabled = bool({"mc_dropout", "mahalanobis", "ensemble", "clustering"} & detectors)

    if gnn_enabled and processed_dir.exists() and manifest.exists():
        logger.info("\n── Loading GNN DataLoaders ──")
        try:
            train_loader, val_loader, test_loader, dataset = get_data_loaders(
                processed_dir=processed_dir,
                manifest=manifest,
                tool=args.tool,
                graph_type=args.graph_type,
                batch_size=args.batch_size,
            )
        except Exception as e:
            logger.warning(f"Could not load GNN data: {e}. GNN detectors disabled.")
            gnn_enabled = False

    # ── Run detectors ──
    if_det = svdd_det = mc_det = maha_det = None
    if_scores = svdd_scores = mc_scores = maha_scores = None
    if_loo = {}

    if "isolation_forest" in detectors:
        if_det, if_scores, if_loo = run_isolation_forest(
            X_train, X_test, y_train, y_test, output_dir
        )

    if "deep_svdd" in detectors:
        svdd_det, _, svdd_scores = run_deep_svdd(
            X_train, X_test, y_train, y_test,
            input_dim=X_train.shape[1],
            output_dir=output_dir,
            epochs=args.svdd_epochs,
        )

    if "mc_dropout" in detectors and gnn_enabled and checkpoint.exists():
        mc_det, mc_scores = run_mc_dropout(
            checkpoint=checkpoint,
            train_loader=train_loader,
            val_loader=val_loader,
            test_loader=test_loader,
            num_classes=6,
            output_dir=output_dir,
        )

    if "mahalanobis" in detectors and gnn_enabled and checkpoint.exists():
        maha_det, maha_scores, maha_loo = run_mahalanobis(
            checkpoint=checkpoint,
            train_loader=train_loader,
            val_loader=val_loader,
            test_loader=test_loader,
            y_test=np.array([d.y.item() for loader in [test_loader] for batch in loader for d in batch.to_data_list()]) if test_loader else y_test,
            num_classes=6,
            output_dir=output_dir,
        )

    ood_scores = None
    if "ensemble" in detectors:
        loo_results = run_ensemble(
            if_det, svdd_det, mc_det, maha_det,
            X_test, y_test,
            test_loader,
            output_dir,
        )
        ood_scores = np.zeros(len(X_test))
        if if_scores is not None:
            ood_scores += 0.25 * if_scores
        if svdd_scores is not None:
            ood_scores += 0.25 * svdd_scores

    if "clustering" in detectors and gnn_enabled and checkpoint.exists():
        run_novel_clustering(
            checkpoint=checkpoint,
            train_loader=train_loader,
            test_loader=test_loader,
            y_test=y_test,
            ood_scores=ood_scores,
            num_classes=6,
            output_dir=output_dir,
        )

    # ── Summary ──
    elapsed = time.time() - t0
    logger.info(
        f"\n{'='*60}\n"
        f"Phase 2 COMPLETE in {elapsed/60:.1f} min\n"
        f"Results: {output_dir}\n"
        f"{'='*60}"
    )


if __name__ == "__main__":
    main()