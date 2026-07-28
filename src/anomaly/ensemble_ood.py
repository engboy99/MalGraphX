"""
Phase 2e — Ensemble OOD Score.

Combines four detectors into a single weighted confidence score:
    ensemble_score(x) = w_IF · s_IF(x)
                      + w_SVDD · s_SVDD(x)
                      + w_MC · s_MC(x)
                      + w_Maha · s_Maha(x)

All individual scores are normalised to [0, 1] before combination.
Output: a confidence score in [0, 1] where 1 = definitely novel.

Evaluation via leave-one-out experiment:
  - Train on 5 families, use 6th as unseen zero-day.
  - Repeat for each of the 5 malware families (not Benign).
  - Average the per-family AUC.
  - This is the key evaluation metric for Phase 2.

Usage
-----
    from src.anomaly.ensemble_ood import EnsembleOODDetector

    ensemble = EnsembleOODDetector(weights={"if": 0.25, "svdd": 0.25,
                                            "mc": 0.25, "maha": 0.25})
    ensemble.fit(if_detector, svdd_detector, mc_detector, maha_detector)
    ood_scores = ensemble.score(X=X_test, loader=test_loader)
    report = ensemble.evaluate_loo(X, y, loader, train_loader, label_names)
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

logger = logging.getLogger(__name__)


class EnsembleOODDetector:
    """Weighted ensemble of Isolation Forest, Deep SVDD, MC Dropout, Mahalanobis.

    Args:
        weights: Dict of detector weights.  Keys: 'if', 'svdd', 'mc', 'maha'.
            Values are automatically normalised to sum to 1.0.
            Default: equal weights {0.25, 0.25, 0.25, 0.25}.
        threshold: Score above which a sample is flagged as OOD (default 0.5).
    """

    def __init__(
        self,
        weights: Optional[dict[str, float]] = None,
        threshold: float = 0.5,
    ) -> None:
        if weights is None:
            weights = {"if": 0.25, "svdd": 0.25, "mc": 0.25, "maha": 0.25}
        # Normalise weights
        total = sum(weights.values())
        self.weights = {k: v / total for k, v in weights.items()}
        self.threshold = threshold
        self._detectors: dict = {}

    # ------------------------------------------------------------------
    # Attach fitted detectors
    # ------------------------------------------------------------------

    def fit(
        self,
        if_detector=None,
        svdd_detector=None,
        mc_detector=None,
        maha_detector=None,
    ) -> "EnsembleOODDetector":
        """Attach pre-fitted detector instances.

        Args:
            if_detector: Fitted IsolationForestDetector (or None to skip).
            svdd_detector: Fitted DeepSVDDDetector (or None to skip).
            mc_detector: Fitted MCDropoutDetector (or None to skip).
            maha_detector: Fitted MahalanobisDetector (or None to skip).

        Returns:
            self
        """
        if if_detector is not None:
            self._detectors["if"] = if_detector
        if svdd_detector is not None:
            self._detectors["svdd"] = svdd_detector
        if mc_detector is not None:
            self._detectors["mc"] = mc_detector
        if maha_detector is not None:
            self._detectors["maha"] = maha_detector

        active = list(self._detectors.keys())
        total = sum(self.weights[k] for k in active)
        self._active_weights = {k: self.weights[k] / total for k in active}

        logger.info(
            f"EnsembleOOD: active detectors = {active}, "
            f"normalised weights = {self._active_weights}"
        )
        return self

    # ------------------------------------------------------------------
    # Score
    # ------------------------------------------------------------------

    def score(
        self,
        X: Optional[np.ndarray] = None,
        loader=None,
    ) -> np.ndarray:
        """Compute ensemble OOD scores.

        Args:
            X: Feature matrix [n, F] for IF and SVDD detectors.
            loader: PyG DataLoader for MC Dropout and Mahalanobis detectors.

        Returns:
            1-D array [n_samples] ensemble scores in [0, 1].
        """
        score_vectors: dict[str, np.ndarray] = {}

        if "if" in self._detectors and X is not None:
            score_vectors["if"] = self._detectors["if"].score(X)

        if "svdd" in self._detectors and X is not None:
            score_vectors["svdd"] = self._detectors["svdd"].score(X)

        if "mc" in self._detectors and loader is not None:
            entropy, _ = self._detectors["mc"].score_loader(loader)
            # Normalise entropy to [0, 1]
            e_min, e_max = entropy.min(), entropy.max()
            if e_max > e_min:
                score_vectors["mc"] = (entropy - e_min) / (e_max - e_min)
            else:
                score_vectors["mc"] = entropy

        if "maha" in self._detectors and loader is not None:
            score_vectors["maha"] = self._detectors["maha"].score(loader)

        if not score_vectors:
            raise RuntimeError(
                "No detector scores available. Provide X for IF/SVDD and/or "
                "loader for MC/Mahalanobis."
            )

        # Weighted sum — only over detectors that produced scores
        n = next(iter(score_vectors.values())).shape[0]
        ensemble = np.zeros(n)
        weight_sum = 0.0

        for key, scores in score_vectors.items():
            w = self._active_weights.get(key, 0.0)
            ensemble += w * scores
            weight_sum += w

        if weight_sum > 0:
            ensemble /= weight_sum

        return ensemble

    def predict(
        self,
        X: Optional[np.ndarray] = None,
        loader=None,
        threshold: Optional[float] = None,
    ) -> np.ndarray:
        """Predict OOD labels.

        Args:
            X: Feature matrix for IF/SVDD.
            loader: DataLoader for MC/Mahalanobis.
            threshold: Override threshold.

        Returns:
            1-D int array: 1 = OOD, 0 = known.
        """
        scores = self.score(X=X, loader=loader)
        thr = threshold if threshold is not None else self.threshold
        return (scores >= thr).astype(int)

    # ------------------------------------------------------------------
    # Leave-one-out evaluation (KEY Phase 2 evaluation)
    # ------------------------------------------------------------------

    def evaluate_loo(
        self,
        X: np.ndarray,
        y: np.ndarray,
        label_names: list[str],
        loader=None,
        output_dir: Optional[Path] = None,
    ) -> dict:
        """Leave-one-out evaluation: train on N-1 families, test with Nth as novel.

        Steps per held-out family:
          1. Train IF and SVDD on X_train (y != held_out).
          2. Score ALL samples.
          3. Compute ROC-AUC where y_ood = (y == held_out).
          4. Record per-family AUC.

        The MC Dropout and Mahalanobis detectors use fixed pre-fitted models
        (not retrained per fold) since their underlying GCN is fixed.

        Args:
            X: Feature matrix [n, F] for IF/SVDD.
            y: Integer labels [n].
            label_names: Family names aligned with class indices.
            loader: DataLoader for MC/Mahalanobis (all samples, in same order as X, y).
            output_dir: If provided, saves CSV and plots here.

        Returns:
            Dict with keys: per-family AUCs, mean AUC, full results table.
        """
        from sklearn.metrics import roc_auc_score, RocCurveDisplay
        from sklearn.metrics import roc_curve, auc as sk_auc
        import pandas as pd

        results: dict[str, float] = {}
        mc_scores = maha_scores = None

        # Pre-compute MC and Mahalanobis scores (fixed models, computed once)
        if "mc" in self._detectors and loader is not None:
            entropy, _ = self._detectors["mc"].score_loader(loader)
            e_min, e_max = entropy.min(), entropy.max()
            mc_scores = (entropy - e_min) / (e_max - e_min) if e_max > e_min else entropy

        if "maha" in self._detectors and loader is not None:
            maha_scores = self._detectors["maha"].score(loader)

        # LOO loop over each malware family (skip Benign — it's not a zero-day)
        malware_labels = [i for i, name in enumerate(label_names) if name != "Benign"]

        all_family_aucs: dict[str, dict[str, float]] = {}

        for held_out in malware_labels:
            name = label_names[held_out]
            logger.info(f"\n── LOO: holding out [{name}] as zero-day ──")

            X_train = X[y != held_out]
            y_ood = (y == held_out).astype(int)  # 1 = novel

            score_parts: dict[str, np.ndarray] = {}

            # Refit IF on remaining families
            if "if" in self._detectors:
                from src.anomaly.isolation_forest import IsolationForestDetector

                if_det = IsolationForestDetector(
                    contamination=self._detectors["if"].contamination,
                    n_estimators=self._detectors["if"].n_estimators,
                )
                if_det.fit(X_train)
                score_parts["if"] = if_det.score(X)

            # Refit SVDD on remaining families
            if "svdd" in self._detectors:
                orig = self._detectors["svdd"]
                from src.anomaly.deep_svdd import DeepSVDDDetector
                svdd_det = DeepSVDDDetector(
                    input_dim=orig.input_dim,
                    embedding_dim=orig.embedding_dim,
                    mode="global",
                    epochs=orig.epochs,
                    lr=orig.lr,
                    nu=orig.nu,
                )
                svdd_det.fit(X_train)
                score_parts["svdd"] = svdd_det.score(X)

            # Use pre-computed MC and Mahalanobis scores
            if mc_scores is not None:
                score_parts["mc"] = mc_scores
            if maha_scores is not None:
                score_parts["maha"] = maha_scores

            # Weighted ensemble
            n = len(y)
            ensemble = np.zeros(n)
            w_total = 0.0
            for k, s in score_parts.items():
                w = self._active_weights.get(k, 0.0)
                ensemble += w * s
                w_total += w
            if w_total > 0:
                ensemble /= w_total

            # AUC per detector
            family_aucs: dict[str, float] = {}
            for k, s in score_parts.items():
                try:
                    family_aucs[k] = roc_auc_score(y_ood, s)
                except ValueError:
                    family_aucs[k] = float("nan")

            try:
                family_aucs["ensemble"] = roc_auc_score(y_ood, ensemble)
            except ValueError:
                family_aucs["ensemble"] = float("nan")

            all_family_aucs[name] = family_aucs
            results[name] = family_aucs.get("ensemble", float("nan"))
            logger.info(f"  [{name}] AUCs: {family_aucs}")

        # Mean AUC
        mean_auc = float(np.nanmean(list(results.values())))
        results["mean"] = mean_auc
        logger.info(f"\nEnsemble LOO Mean AUC = {mean_auc:.4f}")

        # Compile full table
        full_table = []
        for fname, aucs in all_family_aucs.items():
            row = {"family": fname}
            row.update(aucs)
            full_table.append(row)

        import pandas as pd
        table_df = pd.DataFrame(full_table)

        if output_dir:
            output_dir = Path(output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)
            table_df.to_csv(output_dir / "loo_auc_table.csv", index=False)
            self._plot_loo(table_df, output_dir)
            with open(output_dir / "loo_auc_summary.json", "w") as f:
                json.dump({k: float(v) for k, v in results.items()}, f, indent=2)
            logger.info(f"LOO results saved → {output_dir}")

        return {
            "per_family": results,
            "mean_auc": mean_auc,
            "table": table_df,
        }

    # ------------------------------------------------------------------
    # Plotting
    # ------------------------------------------------------------------

    def _plot_loo(self, table_df, output_dir: Path) -> None:
        """Plot LOO AUC heatmap by detector and family.

        Args:
            table_df: DataFrame with family + detector AUC columns.
            output_dir: Output directory for the plot.
        """
        detector_cols = [c for c in table_df.columns if c != "family"]
        plot_df = table_df.set_index("family")[detector_cols]

        fig, ax = plt.subplots(figsize=(max(6, len(detector_cols) * 1.5), max(4, len(table_df) * 0.8)))
        sns.heatmap(
            plot_df.astype(float),
            annot=True,
            fmt=".3f",
            cmap="YlOrRd",
            vmin=0.5,
            vmax=1.0,
            ax=ax,
            linewidths=0.5,
        )
        ax.set_title("Phase 2 — Leave-One-Out OOD Detection AUC\n(per family × per detector)", fontsize=13)
        ax.set_xlabel("Detector")
        ax.set_ylabel("Held-Out Family (zero-day)")
        fig.tight_layout()
        fig.savefig(output_dir / "loo_auc_heatmap.png", dpi=150)
        plt.close(fig)
        logger.info(f"LOO AUC heatmap saved → {output_dir / 'loo_auc_heatmap.png'}")

    def generate_alert(
        self,
        score: float,
        family_similarities: Optional[dict[str, float]] = None,
        threshold: float = 0.5,
    ) -> dict:
        """Generate a zero-day alert dict for the webapp.

        Args:
            score: Ensemble OOD score (0-1).
            family_similarities: Dict mapping known family → similarity (0-1).
            threshold: Score above which an alert is raised.

        Returns:
            Alert dict suitable for JSON serialisation.
        """
        is_alert = score >= threshold
        return {
            "is_zero_day": is_alert,
            "ood_score": round(float(score), 4),
            "threshold": threshold,
            "message": (
                "UNKNOWN MALWARE PATTERN — possible zero-day."
                if is_alert
                else "Sample resembles known malware family."
            ),
            "family_similarities": {
                k: round(float(v), 4)
                for k, v in (family_similarities or {}).items()
            },
            "recommended_action": (
                "Manual analysis by threat analyst recommended."
                if is_alert
                else "Classify using standard family pipeline."
            ),
        }