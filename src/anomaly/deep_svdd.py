"""
Phase 2b — Deep Support Vector Data Description (Deep SVDD).

Maps graph feature vectors to a hypersphere.  Samples far from the
hypersphere centre c are anomalies / zero-days.

Two training modes:
  - Global: one model trained on all families combined.
  - Per-family: one model per known family, flag if score exceeds ALL thresholds.

Architecture:
  Linear(in → 128) → LeakyReLU → BatchNorm →
  Linear(128 → 64) → LeakyReLU → BatchNorm →
  Linear(64 → 32)                             ← embedding space
  ||z - c||^2                                 ← loss = mean squared distance to centre c

Training uses the one-class SVDD objective:
  L = (1/n) Σ ||φ(x_i) - c||^2

References:
  Ruff et al. (2018) "Deep One-Class Classification"
  https://proceedings.mlr.press/v80/ruff18a.html

Usage
-----
    from src.anomaly.deep_svdd import DeepSVDDDetector

    detector = DeepSVDDDetector(input_dim=36, embedding_dim=32, mode="global")
    detector.fit(X_train)
    scores = detector.score(X_test)       # higher = more anomalous
    detector.save("results/phase2/svdd_global.pt")
"""

from __future__ import annotations

import logging
import pickle
from pathlib import Path
from typing import Optional

import numpy as np
import torch
import torch.nn as nn
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer

logger = logging.getLogger(__name__)

SEED: int = 42


# ---------------------------------------------------------------------------
# Neural network backbone
# ---------------------------------------------------------------------------

class DeepSVDD(nn.Module):
    """Feature encoder for Deep SVDD.

    Args:
        input_dim: Dimensionality of input feature vectors (36 for DIKE).
        hidden_dim: Width of hidden layers (default 128).
        embedding_dim: Dimensionality of the hypersphere embedding (default 32).
        dropout: Dropout probability (default 0.1).
    """

    def __init__(
        self,
        input_dim: int,
        hidden_dim: int = 128,
        embedding_dim: int = 32,
        dropout: float = 0.1,
    ) -> None:
        super().__init__()
        self.embedding_dim = embedding_dim

        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.LeakyReLU(0.2),
            nn.BatchNorm1d(hidden_dim),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.LeakyReLU(0.2),
            nn.BatchNorm1d(hidden_dim // 2),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim // 2, embedding_dim),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Map input features to hypersphere embedding.

        Args:
            x: Feature tensor [batch, input_dim].

        Returns:
            Embedding tensor [batch, embedding_dim].
        """
        return self.net(x)


# ---------------------------------------------------------------------------
# Detector wrapper
# ---------------------------------------------------------------------------

class DeepSVDDDetector:
    """Deep SVDD OOD detector.

    Args:
        input_dim: Dimensionality of input feature vectors.
        hidden_dim: Width of hidden layers (default 128).
        embedding_dim: Hypersphere embedding dimensionality (default 32).
        mode: 'global' (one model for all families) or 'per_family'.
        lr: Learning rate (default 1e-3).
        epochs: Training epochs (default 100).
        batch_size: Mini-batch size (default 64).
        nu: Fraction of training data allowed outside hypersphere (default 0.1).
        random_state: Random seed (default 42).
    """

    def __init__(
        self,
        input_dim: int = 36,
        hidden_dim: int = 128,
        embedding_dim: int = 32,
        mode: str = "global",
        lr: float = 1e-3,
        epochs: int = 100,
        batch_size: int = 64,
        nu: float = 0.1,
        random_state: int = SEED,
    ) -> None:
        self.input_dim = input_dim
        self.hidden_dim = hidden_dim
        self.embedding_dim = embedding_dim
        self.mode = mode
        self.lr = lr
        self.epochs = epochs
        self.batch_size = batch_size
        self.nu = nu
        self.random_state = random_state

        torch.manual_seed(random_state)
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

        # Will be set after fit()
        self._model: Optional[DeepSVDD] = None
        self._centre: Optional[torch.Tensor] = None
        self._radius: float = 0.0
        self._scaler: Optional[StandardScaler] = None
        self._imputer: Optional[SimpleImputer] = None

        # Per-family mode
        self._family_models: dict[int, DeepSVDD] = {}
        self._family_centres: dict[int, torch.Tensor] = {}
        self._family_radii: dict[int, float] = {}

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _preprocess(self, X: np.ndarray) -> torch.Tensor:
        """Impute → scale → tensor."""
        X_clean = self._scaler.transform(self._imputer.transform(X))  # type: ignore[union-attr]
        return torch.tensor(X_clean, dtype=torch.float32)

    def _train_one_model(
        self,
        X_tensor: torch.Tensor,
    ) -> tuple[DeepSVDD, torch.Tensor, float]:
        """Train a single SVDD model.

        Args:
            X_tensor: Pre-processed feature tensor [n, input_dim].

        Returns:
            Tuple of (trained_model, centre_tensor, radius).
        """
        model = DeepSVDD(
            input_dim=self.input_dim,
            hidden_dim=self.hidden_dim,
            embedding_dim=self.embedding_dim,
        ).to(self.device)

        # Initialise centre c as mean of initial embeddings (warm start)
        model.eval()
        with torch.no_grad():
            init_emb = model(X_tensor.to(self.device))
        centre = init_emb.mean(dim=0).detach()

        optimizer = torch.optim.Adam(model.parameters(), lr=self.lr, weight_decay=1e-5)
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
            optimizer, T_max=self.epochs
        )

        n = X_tensor.size(0)
        dataset = torch.utils.data.TensorDataset(X_tensor)
        loader = torch.utils.data.DataLoader(
            dataset, batch_size=self.batch_size, shuffle=True
        )

        model.train()
        for epoch in range(1, self.epochs + 1):
            epoch_loss = 0.0
            for (batch_x,) in loader:
                batch_x = batch_x.to(self.device)
                optimizer.zero_grad()
                z = model(batch_x)
                # SVDD loss: mean squared distance to centre
                dist = torch.sum((z - centre) ** 2, dim=1)
                loss = dist.mean()
                loss.backward()
                optimizer.step()
                epoch_loss += loss.item() * batch_x.size(0)
            scheduler.step()

            if epoch % 20 == 0 or epoch == 1:
                logger.debug(f"  SVDD epoch {epoch:03d} | loss={epoch_loss/n:.6f}")

        # Compute radius R as the (1-nu)-quantile of training distances
        model.eval()
        with torch.no_grad():
            z_all = model(X_tensor.to(self.device))
            dists = torch.sum((z_all - centre) ** 2, dim=1)
        radius = float(torch.quantile(dists, 1.0 - self.nu).cpu())

        return model, centre.cpu(), radius

    # ------------------------------------------------------------------
    # Fit
    # ------------------------------------------------------------------

    def fit(
        self,
        X: np.ndarray,
        y: Optional[np.ndarray] = None,
        label_names: Optional[list[str]] = None,
    ) -> "DeepSVDDDetector":
        """Train the Deep SVDD model(s).

        Args:
            X: Feature matrix [n_samples, n_features].
            y: Integer class labels (required for per_family mode).
            label_names: Human-readable family names (same order as class indices).

        Returns:
            self
        """
        torch.manual_seed(self.random_state)

        self._imputer = SimpleImputer(strategy="mean").fit(X)
        self._scaler = StandardScaler().fit(self._imputer.transform(X))
        X_tensor = self._preprocess(X)

        if self.mode == "global":
            logger.info(f"Training global Deep SVDD on {X.shape[0]} samples…")
            self._model, self._centre, self._radius = self._train_one_model(X_tensor)
            logger.info(f"  Hypersphere radius R = {self._radius:.4f}")

        elif self.mode == "per_family":
            if y is None:
                raise ValueError("Per-family mode requires label array y.")
            unique_labels = np.unique(y)
            for lbl in unique_labels:
                name = label_names[lbl] if label_names and lbl < len(label_names) else str(lbl)
                logger.info(f"  Training per-family SVDD for [{name}]…")
                mask = y == lbl
                X_fam = X_tensor[mask]
                m, c, r = self._train_one_model(X_fam)
                self._family_models[int(lbl)] = m
                self._family_centres[int(lbl)] = c
                self._family_radii[int(lbl)] = r
                logger.info(f"    Radius R = {r:.4f}")
        else:
            raise ValueError(f"Unknown mode '{self.mode}'. Use 'global' or 'per_family'.")

        return self

    # ------------------------------------------------------------------
    # Score
    # ------------------------------------------------------------------

    def score(self, X: np.ndarray) -> np.ndarray:
        """Compute anomaly scores (higher = more anomalous / farther from centre).

        For global mode: distance to the single centre.
        For per-family mode: minimum distance across all family centres
            (a sample is anomalous if it's far from ALL known families).

        Args:
            X: Feature matrix [n_samples, n_features].

        Returns:
            1-D array of distances [n_samples], normalised to [0, 1].
        """
        X_tensor = self._preprocess(X).to(self.device)

        if self.mode == "global":
            if self._model is None:
                raise RuntimeError("Call fit() first.")
            self._model.eval()
            with torch.no_grad():
                z = self._model(X_tensor)
                dists = torch.sum((z - self._centre.to(self.device)) ** 2, dim=1)
            scores = dists.cpu().numpy()

        else:
            if not self._family_models:
                raise RuntimeError("Call fit() first.")
            all_dists = []
            for lbl, m in self._family_models.items():
                m.eval()
                with torch.no_grad():
                    z = m(X_tensor)
                    d = torch.sum((z - self._family_centres[lbl].to(self.device)) ** 2, dim=1)
                all_dists.append(d.cpu().numpy())
            # Min-distance: score = how far from the CLOSEST known family
            scores = np.stack(all_dists, axis=1).min(axis=1)

        # Normalise to [0, 1]
        s_min, s_max = scores.min(), scores.max()
        if s_max > s_min:
            scores = (scores - s_min) / (s_max - s_min)
        return scores

    def predict(self, X: np.ndarray, threshold: Optional[float] = None) -> np.ndarray:
        """Predict anomaly labels.

        Args:
            X: Feature matrix [n_samples, n_features].
            threshold: Score threshold (default 0.5).

        Returns:
            1-D int array: 1 = anomaly, 0 = known.
        """
        thr = threshold if threshold is not None else 0.5
        return (self.score(X) >= thr).astype(int)

    def leave_one_out_auc(
        self,
        X: np.ndarray,
        y: np.ndarray,
        label_names: list[str],
    ) -> dict[str, float]:
        """Leave-one-out AUC across all families.

        Args:
            X: Feature matrix [n_samples, n_features].
            y: Integer labels [n_samples].
            label_names: Family names in label order.

        Returns:
            Dict mapping family_name → AUC.
        """
        from sklearn.metrics import roc_auc_score

        results: dict[str, float] = {}
        for held_out in np.unique(y):
            name = label_names[held_out] if held_out < len(label_names) else str(held_out)
            X_train = X[y != held_out]
            y_train = y[y != held_out]

            det = DeepSVDDDetector(
                input_dim=self.input_dim,
                hidden_dim=self.hidden_dim,
                embedding_dim=self.embedding_dim,
                mode=self.mode,
                lr=self.lr,
                epochs=self.epochs,
                batch_size=self.batch_size,
                nu=self.nu,
                random_state=self.random_state,
            )
            det.fit(X_train, y_train if self.mode == "per_family" else None, label_names)
            scores = det.score(X)
            y_ood = (y == held_out).astype(int)
            try:
                auc_val = roc_auc_score(y_ood, scores)
            except ValueError:
                auc_val = float("nan")
            results[name] = auc_val
            logger.info(f"  SVDD LOO [{name:12s}] AUC = {auc_val:.4f}")

        results["mean"] = float(np.nanmean(list(results.values())))
        return results

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self, path: str | Path) -> None:
        """Save the fitted detector.

        Args:
            path: Destination .pt file (uses torch.save for model state).
        """
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "config": {
                "input_dim": self.input_dim,
                "hidden_dim": self.hidden_dim,
                "embedding_dim": self.embedding_dim,
                "mode": self.mode,
                "lr": self.lr,
                "epochs": self.epochs,
                "batch_size": self.batch_size,
                "nu": self.nu,
                "random_state": self.random_state,
                "radius": self._radius,
            },
            "imputer": self._imputer,
            "scaler": self._scaler,
            "model_state": self._model.state_dict() if self._model else None,
            "centre": self._centre,
            "family_states": {
                k: m.state_dict() for k, m in self._family_models.items()
            },
            "family_centres": self._family_centres,
            "family_radii": self._family_radii,
        }
        torch.save(payload, path)
        logger.info(f"DeepSVDDDetector saved → {path}")

    @classmethod
    def load(cls, path: str | Path) -> "DeepSVDDDetector":
        """Load a saved detector.

        Args:
            path: .pt file written by save().

        Returns:
            Loaded DeepSVDDDetector.
        """
        payload = torch.load(path, map_location="cpu", weights_only=False)
        cfg = payload["config"]
        det = cls(**{k: v for k, v in cfg.items() if k != "radius"})
        det._imputer = payload["imputer"]
        det._scaler = payload["scaler"]
        det._radius = cfg.get("radius", 0.0)
        det._centre = payload["centre"]
        det._family_centres = payload["family_centres"]
        det._family_radii = payload["family_radii"]

        if payload["model_state"] is not None:
            det._model = DeepSVDD(cfg["input_dim"], cfg["hidden_dim"], cfg["embedding_dim"])
            det._model.load_state_dict(payload["model_state"])

        for k, state in payload["family_states"].items():
            m = DeepSVDD(cfg["input_dim"], cfg["hidden_dim"], cfg["embedding_dim"])
            m.load_state_dict(state)
            det._family_models[k] = m

        logger.info(f"DeepSVDDDetector loaded ← {path}")
        return det