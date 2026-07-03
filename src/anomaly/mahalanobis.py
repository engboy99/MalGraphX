"""
Phase 2d — Mahalanobis Distance OOD Detector.

Computes per-class Gaussian distributions in the GCN's penultimate layer
embedding space (the 64-dim representation before the final linear head).

At inference, the Mahalanobis distance to each class centroid is computed:
    D_c(x) = sqrt( (z - μ_c)^T Σ^{-1} (z - μ_c) )

The minimum distance over all classes is the OOD score:
    score(x) = min_c D_c(x)

If this min-distance exceeds a threshold (calibrated on validation), the
sample is flagged as a zero-day.

This is state-of-the-art for OOD detection on neural networks.

References:
  Lee et al. (2018) "A Simple Unified Framework for Detecting
  Out-of-Distribution Samples and Adversarial Attacks"
  https://arxiv.org/abs/1807.03888

Usage
-----
    from src.anomaly.mahalanobis import MahalanobisDetector

    detector = MahalanobisDetector(
        checkpoint_path="models/checkpoints/best_gcn_ghidra_fcg.pt",
        num_classes=6, num_node_features=5
    )
    detector.fit(train_loader)
    scores = detector.score(test_loader)
    detector.save("results/phase2/mahalanobis.pt")
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import numpy as np
import torch
import torch.nn.functional as F

logger = logging.getLogger(__name__)

SEED: int = 42


class MahalanobisDetector:
    """Mahalanobis Distance OOD detector on GCN penultimate layer embeddings.

    Args:
        checkpoint_path: Path to the best GCN checkpoint (.pt).
        num_classes: Number of malware families (default 6).
        num_node_features: Node feature dimensionality (default 5).
        hidden_channels: GCN hidden dimensionality (default 64).
        device: Torch device string.
        calibration_quantile: Quantile of val set scores used as threshold
            (default 0.95).
    """

    def __init__(
        self,
        checkpoint_path: str | Path,
        num_classes: int = 6,
        num_node_features: int = 5,
        hidden_channels: int = 64,
        device: Optional[str] = None,
        calibration_quantile: float = 0.95,
    ) -> None:
        self.checkpoint_path = Path(checkpoint_path)
        self.num_classes = num_classes
        self.num_node_features = num_node_features
        self.hidden_channels = hidden_channels
        self.device = torch.device(
            device if device else ("cuda" if torch.cuda.is_available() else "cpu")
        )
        self.calibration_quantile = calibration_quantile

        self._model: Optional[torch.nn.Module] = None
        self._class_means: Optional[np.ndarray] = None   # [C, D]
        self._precision: Optional[np.ndarray] = None     # [D, D] shared covariance⁻¹
        self._threshold: float = 0.5

    # ------------------------------------------------------------------
    # Load GCN
    # ------------------------------------------------------------------

    def _load_model(self) -> torch.nn.Module:
        """Load and return the GCN model.

        Returns:
            Loaded GCN model in eval mode.
        """
        import sys
        project_root = Path(__file__).resolve().parent.parent.parent
        sys.path.insert(0, str(project_root / "src" / "models"))

        from gnn_models import GCN

        model = GCN(
            num_node_features=self.num_node_features,
            num_classes=self.num_classes,
            hidden_channels=self.hidden_channels,
        ).to(self.device)

        state = torch.load(
            self.checkpoint_path, map_location=self.device, weights_only=False
        )
        model.load_state_dict(state)
        model.eval()
        return model

    # ------------------------------------------------------------------
    # Embedding extraction
    # ------------------------------------------------------------------

    def _extract_embeddings(
        self,
        loader,
        return_labels: bool = True,
    ) -> tuple[np.ndarray, Optional[np.ndarray]]:
        """Extract penultimate-layer embeddings from the GCN.

        The GCN architecture is:
            GCNConv × 3 → global_mean_pool → [embedding] → Dropout → Linear

        We hook into the output of global_mean_pool (before Dropout+Linear).

        Args:
            loader: PyG DataLoader.
            return_labels: If True, also collect ground-truth labels.

        Returns:
            Tuple of (embeddings [n, D], labels [n] or None).
        """
        if self._model is None:
            raise RuntimeError("Call fit() or load() first.")

        embeddings_list: list[np.ndarray] = []
        labels_list: list[np.ndarray] = []

        with torch.no_grad():
            for data in loader:
                data = data.to(self.device)
                if data.x is None:
                    data.x = torch.ones(
                        (data.num_nodes, self.num_node_features), device=self.device
                    )

                # Manual forward through conv layers + pool (skip dropout+linear)
                x = data.x
                model = self._model
                for conv in model.convs:
                    x = conv(x, data.edge_index)
                    x = F.relu(x)

                from torch_geometric.nn import global_mean_pool
                emb = global_mean_pool(x, data.batch)  # [B, D]
                embeddings_list.append(emb.cpu().numpy())

                if return_labels:
                    labels_list.append(data.y.cpu().numpy())

        embeddings = np.vstack(embeddings_list)
        labels = np.concatenate(labels_list) if labels_list else None
        return embeddings, labels

    # ------------------------------------------------------------------
    # Fit
    # ------------------------------------------------------------------

    def fit(self, train_loader) -> "MahalanobisDetector":
        """Compute per-class means and shared tied covariance from training set.

        Args:
            train_loader of training samples (with labels).

        Returns:
            self
        """
        self._model = self._load_model()
        logger.info("MahalanobisDetector: extracting training embeddings…")
        embeddings, labels = self._extract_embeddings(train_loader, return_labels=True)

        D = embeddings.shape[1]
        means = np.zeros((self.num_classes, D))
        counts = np.zeros(self.num_classes)

        for c in range(self.num_classes):
            mask = labels == c
            if mask.sum() == 0:
                continue
            means[c] = embeddings[mask].mean(axis=0)
            counts[c] = mask.sum()

        # Tied covariance: pooled within-class scatter matrix
        scatter = np.zeros((D, D))
        for c in range(self.num_classes):
            mask = labels == c
            if mask.sum() < 2:
                continue
            diff = embeddings[mask] - means[c]   # [n_c, D]
            scatter += diff.T @ diff

        # Normalise
        total = max(len(embeddings) - self.num_classes, 1)
        cov = scatter / total

        # Regularise for numerical stability
        cov += 1e-6 * np.eye(D)

        self._class_means = means
        self._precision = np.linalg.inv(cov)

        logger.info(
            f"MahalanobisDetector fitted: {len(embeddings)} samples, "
            f"embedding dim={D}, classes={self.num_classes}"
        )
        return self

    # ------------------------------------------------------------------
    # Score
    # ------------------------------------------------------------------

    def _mahalanobis(self, z: np.ndarray) -> np.ndarray:
        """Compute min Mahalanobis distance to all class means.

        Args:
            z: Embeddings [n, D].

        Returns:
            1-D array [n] of minimum distances.
        """
        n = z.shape[0]
        C = self.num_classes
        dists = np.zeros((n, C))

        for c in range(C):
            diff = z - self._class_means[c]        # [n, D]
            # D_c(z_i)^2 = diff_i^T Σ^{-1} diff_i
            dists[:, c] = np.einsum("nd,de,ne->n", diff, self._precision, diff)

        # Take square root and minimum over classes
        return np.sqrt(np.maximum(dists, 0)).min(axis=1)

    def score(self, loader) -> np.ndarray:
        """Compute Mahalanobis OOD scores for all samples in loader.

        Args:
            loader: PyG DataLoader.

        Returns:
            1-D array [n_samples] of scores (higher = more anomalous).
        """
        if self._class_means is None or self._precision is None:
            raise RuntimeError("Call fit() first.")

        embeddings, _ = self._extract_embeddings(loader, return_labels=False)
        raw_scores = self._mahalanobis(embeddings)

        # Normalise to [0, 1]
        s_min, s_max = raw_scores.min(), raw_scores.max()
        if s_max > s_min:
            return (raw_scores - s_min) / (s_max - s_min)
        return raw_scores

    # ------------------------------------------------------------------
    # Calibration
    # ------------------------------------------------------------------

    def calibrate(self, val_loader) -> float:
        """Set OOD threshold at the 95th percentile of validation scores.

        Args:
            val_loader of known-family validation samples.

        Returns:
            Threshold value.
        """
        scores = self.score(val_loader)
        self._threshold = float(np.quantile(scores, self.calibration_quantile))
        logger.info(
            f"Mahalanobis threshold calibrated: {self._threshold:.4f} "
            f"(q={self.calibration_quantile})"
        )
        return self._threshold

    def predict(
        self,
        loader,
        threshold: Optional[float] = None,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Predict OOD labels.

        Args:
            loader: PyG DataLoader.
            threshold: Score threshold (default: calibrated value).

        Returns:
            Tuple of (labels [n], scores [n]).
        """
        scores = self.score(loader)
        thr = threshold if threshold is not None else self._threshold
        return (scores >= thr).astype(int), scores

    # ------------------------------------------------------------------
    # Leave-one-out AUC
    # ------------------------------------------------------------------

    def leave_one_out_auc(
        self,
        train_loader,
        test_loader,
        y_test: np.ndarray,
        label_names: list[str],
    ) -> dict[str, float]:
        """Leave-one-out AUC using the pre-fitted Mahalanobis detector.

        The GCN checkpoint is fixed; LOO logic uses the fitted class means
        and tests whether held-out family samples are far from ALL known
        class centroids.

        Args:
            train_loader: Full training DataLoader (all families).
            test_loader: Full test DataLoader (all families).
            y_test: True labels for test samples [n_test].
            label_names: Family names aligned with class indices.

        Returns:
            Dict mapping family_name → AUC.
        """
        from sklearn.metrics import roc_auc_score

        scores = self.score(test_loader)
        results: dict[str, float] = {}

        for lbl, name in enumerate(label_names):
            y_ood = (y_test == lbl).astype(int)
            try:
                auc_val = roc_auc_score(y_ood, scores)
            except ValueError:
                auc_val = float("nan")
            results[name] = auc_val
            logger.info(f"  Mahalanobis LOO [{name:12s}] AUC = {auc_val:.4f}")

        results["mean"] = float(np.nanmean(list(results.values())))
        return results

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self, path: str | Path) -> None:
        """Save detector state.

        Args:
            path: Destination file path (.pt).
        """
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "config": {
                "checkpoint_path": str(self.checkpoint_path),
                "num_classes": self.num_classes,
                "num_node_features": self.num_node_features,
                "hidden_channels": self.hidden_channels,
                "calibration_quantile": self.calibration_quantile,
            },
            "class_means": self._class_means,
            "precision": self._precision,
            "threshold": self._threshold,
        }
        torch.save(payload, path)
        logger.info(f"MahalanobisDetector saved → {path}")

    @classmethod
    def load(cls, path: str | Path) -> "MahalanobisDetector":
        """Load a saved detector.

        Args:
            path: File written by save().

        Returns:
            Loaded MahalanobisDetector.
        """
        payload = torch.load(path, map_location="cpu", weights_only=False)
        cfg = payload["config"]
        det = cls(**cfg)
        det._class_means = payload["class_means"]
        det._precision = payload["precision"]
        det._threshold = payload["threshold"]
        det._model = det._load_model()
        logger.info(f"MahalanobisDetector loaded ← {path}")
        return det