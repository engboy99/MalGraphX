"""
Phase 2a — Isolation Forest Baseline OOD Detector.

Trains an Isolation Forest on the 36 topological+spectral features extracted
from the DIKE corpus training split.  At inference, each binary receives an
anomaly score in [-1, +1]; low (negative) scores indicate novelty / possible
zero-day samples.

Design notes
------------
- One global IF model trained on ALL known families combined.
- ``contamination`` tuned on a held-out mix of benign + known-malware via
  F1-optimisation (maximising detection of deliberately withheld samples).
- The ``score_samples()`` output is negated so that higher = more anomalous
  (consistent with the other detectors in the ensemble).

Usage
-----
    from src.anomaly.isolation_forest import IsolationForestDetector

    detector = IsolationForestDetector(contamination=0.1)
    detector.fit(X_train)
    scores = detector.score(X_test)   # higher = more anomalous
    labels = detector.predict(X_test) # 1 = anomaly, 0 = known
    detector.save("results/phase2/isolation_forest.pkl")
"""

from __future__ import annotations

import logging
import pickle
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

logger = logging.getLogger(__name__)

SEED: int = 42


class IsolationForestDetector:
    """Isolation Forest OOD detector for malware graph feature vectors.

    Args:
        contamination: Expected proportion of outliers in training data
            (default 0.1).  Tuned via ``tune_contamination()`` if data
            for validation is provided.
        n_estimators: Number of isolation trees (default 200).
        random_state: Random seed (default 42).
    """

    def __init__(
        self,
        contamination: float = 0.1,
        n_estimators: int = 200,
        random_state: int = SEED,
    ) -> None:
        self.contamination = contamination
        self.n_estimators = n_estimators
        self.random_state = random_state
        self._pipeline: Optional[Pipeline] = None
        self._threshold: float = 0.0   # score threshold; above = anomaly

    # ------------------------------------------------------------------
    # Fit
    # ------------------------------------------------------------------

    def fit(self, X: np.ndarray) -> "IsolationForestDetector":
        """Fit the Isolation Forest on known-family feature vectors.

        Args:
            X: Feature matrix of shape [n_samples, n_features].

        Returns:
            self
        """
        self._pipeline = Pipeline([
            ("imputer", SimpleImputer(strategy="mean")),
            ("scaler", StandardScaler()),
            ("iforest", IsolationForest(
                n_estimators=self.n_estimators,
                contamination=self.contamination,
                random_state=self.random_state,
                n_jobs=-1,
            )),
        ])
        self._pipeline.fit(X)
        logger.info(
            f"IsolationForest fitted on {X.shape[0]} samples, "
            f"{X.shape[1]} features, contamination={self.contamination}."
        )
        return self

    # ------------------------------------------------------------------
    # Score
    # ------------------------------------------------------------------

    def score(self, X: np.ndarray) -> np.ndarray:
        """Return anomaly scores (higher = more anomalous).

        Isolation Forest's ``score_samples()`` returns negative average path
        lengths; we negate so that large positive values = more anomalous.

        Args:
            X: Feature matrix [n_samples, n_features].

        Returns:
            1-D array of anomaly scores in roughly [0, 1] after normalisation.
        """
        if self._pipeline is None:
            raise RuntimeError("Call fit() before score().")

        # Transform through imputer + scaler, then get raw IF scores
        imputer = self._pipeline.named_steps["imputer"]
        scaler = self._pipeline.named_steps["scaler"]
        iforest = self._pipeline.named_steps["iforest"]

        X_clean = scaler.transform(imputer.transform(X))
        raw = iforest.score_samples(X_clean)   # more negative = more anomalous

        # Negate and normalise to [0, 1]
        scores = -raw                           # now higher = more anomalous
        s_min, s_max = scores.min(), scores.max()
        if s_max > s_min:
            scores = (scores - s_min) / (s_max - s_min)
        return scores

    def predict(self, X: np.ndarray, threshold: Optional[float] = None) -> np.ndarray:
        """Predict anomaly labels.

        Args:
            X: Feature matrix [n_samples, n_features].
            threshold: Score threshold above which a sample is flagged as
                anomaly (default: use ``contamination`` quantile on training
                set, stored during fit).

        Returns:
            1-D array of int: 1 = anomaly (possible zero-day), 0 = known.
        """
        scores = self.score(X)
        thr = threshold if threshold is not None else self._threshold
        return (scores >= thr).astype(int)

    # ------------------------------------------------------------------
    # Contamination tuning
    # ------------------------------------------------------------------

    def tune_contamination(
        self,
        X_known: np.ndarray,
        X_novel: np.ndarray,
        grid: Optional[list[float]] = None,
    ) -> float:
        """Grid-search contamination to maximise F1 on held-out novel samples.

        Args:
            X_known: Feature matrix of known-family samples (negative class).
            X_novel: Feature matrix of held-out novel samples (positive class).
            grid: Contamination values to try (default [0.05, 0.10, 0.15, 0.20]).

        Returns:
            Best contamination value found.
        """
        if grid is None:
            grid = [0.05, 0.10, 0.15, 0.20]

        X_eval = np.vstack([X_known, X_novel])
        y_eval = np.array([0] * len(X_known) + [1] * len(X_novel))

        best_f1 = -1.0
        best_c = self.contamination

        for c in grid:
            det = IsolationForestDetector(
                contamination=c,
                n_estimators=self.n_estimators,
                random_state=self.random_state,
            )
            det.fit(X_known)
            scores = det.score(X_eval)

            # Sweep thresholds on this score to find best F1
            for thr in np.percentile(scores, np.arange(50, 95, 5)):
                preds = (scores >= thr).astype(int)
                tp = int(((preds == 1) & (y_eval == 1)).sum())
                fp = int(((preds == 1) & (y_eval == 0)).sum())
                fn = int(((preds == 0) & (y_eval == 1)).sum())
                prec = tp / (tp + fp + 1e-9)
                rec = tp / (tp + fn + 1e-9)
                f1 = 2 * prec * rec / (prec + rec + 1e-9)
                if f1 > best_f1:
                    best_f1 = f1
                    best_c = c
                    self._threshold = float(thr)

        logger.info(
            f"Tuned contamination: {best_c} → best F1={best_f1:.4f} "
            f"at threshold={self._threshold:.4f}"
        )
        self.contamination = best_c
        return best_c

    # ------------------------------------------------------------------
    # Leave-one-out evaluation
    # ------------------------------------------------------------------

    def leave_one_out_auc(
        self,
        X: np.ndarray,
        y: np.ndarray,
        families: list[str],
        label_names: list[str],
    ) -> dict[str, float]:
        """Leave-one-out evaluation: train on 5 families, test with 6th as novel.

        Args:
            X: Feature matrix [n_samples, n_features].
            y: Integer class labels [n_samples].
            families: Unique family names aligned with class indices.
            label_names: Human-readable family names (same order as class 0,1,…).

        Returns:
            Dict mapping family_name → AUC (ROC-AUC for OOD detection).
        """
        from sklearn.metrics import roc_auc_score

        results: dict[str, float] = {}
        unique_labels = np.unique(y)

        for held_out_label in unique_labels:
            family_name = label_names[held_out_label] if held_out_label < len(label_names) else str(held_out_label)

            # Train on all OTHER families
            X_train = X[y != held_out_label]
            X_test = X
            y_ood = (y == held_out_label).astype(int)  # 1 = held-out (novel)

            det = IsolationForestDetector(
                contamination=self.contamination,
                n_estimators=self.n_estimators,
                random_state=self.random_state,
            )
            det.fit(X_train)
            scores = det.score(X_test)

            try:
                auc = roc_auc_score(y_ood, scores)
            except ValueError:
                auc = float("nan")

            results[family_name] = auc
            logger.info(f"  LOO [{family_name:12s}] AUC = {auc:.4f}")

        mean_auc = np.nanmean(list(results.values()))
        results["mean"] = mean_auc
        logger.info(f"  LOO Mean AUC = {mean_auc:.4f}")
        return results

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self, path: str | Path) -> None:
        """Save the fitted detector to disk.

        Args:
            path: File path (use .pkl extension).
        """
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as f:
            pickle.dump(self, f)
        logger.info(f"IsolationForestDetector saved → {path}")

    @classmethod
    def load(cls, path: str | Path) -> "IsolationForestDetector":
        """Load a detector from disk.

        Args:
            path: File path to saved .pkl.

        Returns:
            Loaded IsolationForestDetector instance.
        """
        with open(path, "rb") as f:
            obj = pickle.load(f)
        logger.info(f"IsolationForestDetector loaded ← {path}")
        return obj