"""
Phase 2c — MC Dropout Uncertainty Estimation on trained GCN.

Enables dropout layers at inference time and runs T=50 stochastic forward
passes on the same input.  The *variance* of the T predictions is a measure
of model uncertainty — high variance means the model is uncertain about the
input, indicating it is likely out-of-distribution (zero-day candidate).

Uncertainty measure: predictive entropy of the mean softmax distribution.
    H = -Σ_c  p̄_c · log(p̄_c)
where p̄_c = (1/T) Σ_t p_{t,c}.

High H (close to log(num_classes)) = high uncertainty = likely OOD.

References:
  Gal & Ghahramani (2016) "Dropout as a Bayesian Approximation"
  https://arxiv.org/abs/1506.02142

Usage
-----
    from src.anomaly.mc_dropout import MCDropoutDetector

    detector = MCDropoutDetector(checkpoint_path="models/checkpoints/best_gcn_ghidra_fcg.pt",
                                 num_classes=6, num_node_features=5)
    detector.load()
    scores, probs = detector.score_loader(test_loader)
    # scores: [n_samples] predictive entropy — higher = more uncertain/OOD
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


def _enable_dropout(model: torch.nn.Module) -> None:
    """Set all Dropout layers to training mode (enables stochastic behaviour).

    Args:
        model: A torch.nn.Module.
    """
    for m in model.modules():
        if isinstance(m, torch.nn.Dropout):
            m.train()


def predictive_entropy(probs: np.ndarray) -> np.ndarray:
    """Compute predictive entropy from a probability distribution.

    Args:
        probs: Array [n_samples, n_classes] of mean predicted probabilities.

    Returns:
        1-D array [n_samples] of entropy values.
    """
    eps = 1e-10
    return -np.sum(probs * np.log(probs + eps), axis=1)


def variation_ratio(preds: np.ndarray) -> np.ndarray:
    """Compute variation ratio = 1 - (mode_count / T) across MC samples.

    Args:
        preds: Integer array [T, n_samples] of argmax class predictions.

    Returns:
        1-D array [n_samples] of variation ratios (higher = more uncertain).
    """
    T, n = preds.shape
    vr = np.zeros(n)
    for i in range(n):
        counts = np.bincount(preds[:, i], minlength=int(preds.max()) + 1)
        vr[i] = 1.0 - counts.max() / T
    return vr


class MCDropoutDetector:
    """MC Dropout uncertainty estimator built on a trained GCN checkpoint.

    Args:
        checkpoint_path: Path to the GCN .pt checkpoint.
        num_classes: Number of malware families (default 6).
        num_node_features: Node feature dimensionality (default 5).
        hidden_channels: GCN hidden width (default 64).
        num_passes: Number of stochastic forward passes T (default 50).
        device: Torch device string ('cpu' or 'cuda').
        calibration_quantile: Quantile of validation set entropy used as
            OOD threshold (default 0.95 → top 5% most uncertain = OOD).
    """

    def __init__(
        self,
        checkpoint_path: str | Path,
        num_classes: int = 6,
        num_node_features: int = 5,
        hidden_channels: int = 64,
        num_passes: int = 50,
        device: Optional[str] = None,
        calibration_quantile: float = 0.95,
    ) -> None:
        self.checkpoint_path = Path(checkpoint_path)
        self.num_classes = num_classes
        self.num_node_features = num_node_features
        self.hidden_channels = hidden_channels
        self.num_passes = num_passes
        self.device = torch.device(
            device if device else ("cuda" if torch.cuda.is_available() else "cpu")
        )
        self.calibration_quantile = calibration_quantile
        self._model: Optional[torch.nn.Module] = None
        self._threshold: float = 0.5

    # ------------------------------------------------------------------
    # Load
    # ------------------------------------------------------------------

    def load(self) -> "MCDropoutDetector":
        """Load the GCN checkpoint.

        Returns:
            self
        """
        import sys
        from pathlib import Path as _P

        # Add src/models to path for GCN import
        project_root = _P(__file__).resolve().parent.parent.parent
        sys.path.insert(0, str(project_root / "src" / "models"))

        from gnn_models import GCN

        model = GCN(
            num_node_features=self.num_node_features,
            num_classes=self.num_classes,
            hidden_channels=self.hidden_channels,
        ).to(self.device)

        if not self.checkpoint_path.exists():
            raise FileNotFoundError(
                f"GCN checkpoint not found: {self.checkpoint_path}"
            )

        state = torch.load(
            self.checkpoint_path, map_location=self.device, weights_only=False
        )
        model.load_state_dict(state)
        self._model = model
        logger.info(f"MCDropout: loaded GCN from {self.checkpoint_path.name}")
        return self

    # ------------------------------------------------------------------
    # MC forward passes
    # ------------------------------------------------------------------

    def mc_forward(
        self, data_list: list
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Run T stochastic forward passes on a list of PyG Data objects.

        Args:
            data_list: List of PyG Data objects.

        Returns:
            Tuple of:
              - mean_probs: [n_samples, num_classes] mean softmax probs.
              - variance:   [n_samples, num_classes] variance across passes.
              - entropy:    [n_samples] predictive entropy.
        """
        if self._model is None:
            raise RuntimeError("Call load() first.")

        from torch_geometric.data import Batch  # lazy — only needed at runtime

        batch = Batch.from_data_list(data_list).to(self.device)
        if batch.x is None:
            batch.x = torch.ones((batch.num_nodes, 1), device=self.device)

        # T stochastic forward passes with dropout enabled
        all_probs = []
        self._model.eval()
        _enable_dropout(self._model)  # keep Dropout in train mode

        with torch.no_grad():
            for _ in range(self.num_passes):
                out = self._model(batch.x, batch.edge_index, batch.batch)
                prob = F.softmax(out, dim=1).cpu().numpy()
                all_probs.append(prob)

        all_probs_arr = np.stack(all_probs, axis=0)  # [T, n, C]
        mean_probs = all_probs_arr.mean(axis=0)       # [n, C]
        variance = all_probs_arr.var(axis=0)          # [n, C]
        entropy = predictive_entropy(mean_probs)      # [n]

        return mean_probs, variance, entropy

    # ------------------------------------------------------------------
    # Score from DataLoader
    # ------------------------------------------------------------------

    def score_loader(
        self,
        loader,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Run MC Dropout over a full DataLoader.

        Args:
            loader: PyG DataLoader (batch_size can be any value; each batch
                is run through mc_forward independently).

        Returns:
            Tuple of:
              - entropy:    [n_samples] predictive entropy scores.
              - mean_probs: [n_samples, num_classes] mean predicted probs.
        """
        all_entropy: list[np.ndarray] = []
        all_probs: list[np.ndarray] = []

        for batch in loader:
            # Decompose batch into individual graphs for mc_forward
            data_list = batch.to_data_list()
            mean_p, _, ent = self.mc_forward(data_list)
            all_entropy.append(ent)
            all_probs.append(mean_p)

        return np.concatenate(all_entropy), np.vstack(all_probs)

    # ------------------------------------------------------------------
    # Calibration
    # ------------------------------------------------------------------

    def calibrate(self, val_loader) -> float:
        """Set the OOD threshold as the 95th percentile of validation entropy.

        Args:
            val_loader: DataLoader of known-family validation samples.

        Returns:
            Threshold value.
        """
        entropy, _ = self.score_loader(val_loader)
        self._threshold = float(np.quantile(entropy, self.calibration_quantile))
        logger.info(
            f"MCDropout threshold calibrated: {self._threshold:.4f} "
            f"(q={self.calibration_quantile}, "
            f"val_mean_entropy={entropy.mean():.4f})"
        )
        return self._threshold

    def predict(
        self,
        loader,
        threshold: Optional[float] = None,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Predict OOD labels from a DataLoader.

        Args:
            loader: PyG DataLoader.
            threshold: Entropy threshold (default: calibrated value).

        Returns:
            Tuple of (labels [n], scores [n]).
              labels: 1 = OOD / uncertain, 0 = in-distribution.
        """
        scores, _ = self.score_loader(loader)
        thr = threshold if threshold is not None else self._threshold
        return (scores >= thr).astype(int), scores

    # ------------------------------------------------------------------
    # Leave-one-out AUC
    # ------------------------------------------------------------------

    def leave_one_out_auc(
        self,
        all_loaders: dict[str, object],
        family_names: list[str],
    ) -> dict[str, float]:
        """Leave-one-out AUC: treat each family as held-out zero-day.

        NOTE: MC Dropout does NOT retrain; it uses the fixed GCN checkpoint.
        The LOO logic here tests whether the fixed GCN is MORE uncertain about
        samples from a family it theoretically should generalise to, which
        provides a pessimistic bound on uncertainty-based detection.

        Args:
            all_loaders: Dict mapping family_name → DataLoader of that family.
            family_names: All family names.

        Returns:
            Dict mapping family_name → AUC.
        """
        from sklearn.metrics import roc_auc_score

        # Score everything first
        all_entropy_list: list[np.ndarray] = []
        all_labels: list[np.ndarray] = []

        for fname, loader in all_loaders.items():
            ent, _ = self.score_loader(loader)
            all_entropy_list.append(ent)
            # Label: 1 if this is the held-out family
            all_labels.append(np.array([fname] * len(ent)))

        all_entropy = np.concatenate(all_entropy_list)
        all_family_labels = np.concatenate(all_labels)

        results: dict[str, float] = {}
        for fname in family_names:
            y_ood = (all_family_labels == fname).astype(int)
            try:
                auc_val = roc_auc_score(y_ood, all_entropy)
            except ValueError:
                auc_val = float("nan")
            results[fname] = auc_val
            logger.info(f"  MC-Dropout LOO [{fname:12s}] AUC = {auc_val:.4f}")

        results["mean"] = float(np.nanmean(list(results.values())))
        return results