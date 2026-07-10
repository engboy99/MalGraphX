"""
Unit tests for src/anomaly/ — Phase 2.

All tests use synthetic data and do NOT require real checkpoints,
graph files, or GPU.  They verify:

  - IsolationForestDetector: fit/score/predict/LOO/save/load
  - DeepSVDD (network): forward pass shape
  - DeepSVDDDetector: fit/score/predict in global + per_family modes
  - MCDropoutDetector: enable_dropout helper + predictive_entropy
  - MahalanobisDetector: _mahalanobis distance computation
  - EnsembleOODDetector: weighted score combination
  - EnsembleOODDetector.generate_alert: correct alert dict structure

Run:
    pytest tests/test_anomaly.py -v
"""

from __future__ import annotations

import pickle
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest
import torch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src" / "models"))

# ── fixtures ──────────────────────────────────────────────────────────────

N_TRAIN = 120
N_TEST = 40
N_FEATURES = 36
N_CLASSES = 6
SEED = 42

rng = np.random.default_rng(SEED)


def _make_X_y(n: int = N_TRAIN) -> tuple[np.ndarray, np.ndarray]:
    """Synthetic feature matrix and labels."""
    X = rng.standard_normal((n, N_FEATURES)).astype(np.float32)
    y = rng.integers(0, N_CLASSES, size=n, dtype=np.int64)
    return X, y


# ═══════════════════════════════════════════════════════════════════════════
# 2a — Isolation Forest
# ═══════════════════════════════════════════════════════════════════════════

class TestIsolationForest:
    """Tests for IsolationForestDetector."""

    def test_fit_and_score(self):
        from src.anomaly.isolation_forest import IsolationForestDetector

        X_train, _ = _make_X_y(N_TRAIN)
        X_test, _ = _make_X_y(N_TEST)
        det = IsolationForestDetector(n_estimators=10)
        det.fit(X_train)
        scores = det.score(X_test)
        assert scores.shape == (N_TEST,), f"Expected ({N_TEST},), got {scores.shape}"
        assert scores.min() >= 0.0 and scores.max() <= 1.0, "Scores not in [0,1]"

    def test_predict_returns_binary(self):
        from src.anomaly.isolation_forest import IsolationForestDetector

        X_train, _ = _make_X_y(N_TRAIN)
        X_test, _ = _make_X_y(N_TEST)
        det = IsolationForestDetector(n_estimators=10)
        det.fit(X_train)
        preds = det.predict(X_test, threshold=0.5)
        assert set(np.unique(preds)).issubset({0, 1}), "Predictions must be binary"

    def test_tune_contamination_runs(self):
        from src.anomaly.isolation_forest import IsolationForestDetector

        X_known, _ = _make_X_y(80)
        X_novel, _ = _make_X_y(20)
        det = IsolationForestDetector(n_estimators=10)
        best_c = det.tune_contamination(X_known, X_novel, grid=[0.05, 0.10])
        assert best_c in [0.05, 0.10], f"Unexpected contamination: {best_c}"

    def test_loo_auc_returns_all_families(self):
        from src.anomaly.isolation_forest import IsolationForestDetector

        X, y = _make_X_y(N_TRAIN + N_TEST)
        # Ensure all classes present
        for c in range(N_CLASSES):
            y[c] = c
        det = IsolationForestDetector(n_estimators=10)
        det.fit(X[y != 0])
        loo = det.leave_one_out_auc(X, y, families=[], label_names=["F" + str(i) for i in range(N_CLASSES)])
        assert "mean" in loo, "LOO result must include 'mean' key"
        assert len(loo) == N_CLASSES + 1, f"Expected {N_CLASSES+1} entries, got {len(loo)}"

    def test_save_and_load(self, tmp_path):
        from src.anomaly.isolation_forest import IsolationForestDetector

        X_train, _ = _make_X_y(N_TRAIN)
        det = IsolationForestDetector(n_estimators=10)
        det.fit(X_train)
        path = tmp_path / "if_test.pkl"
        det.save(path)
        loaded = IsolationForestDetector.load(path)
        scores_orig = det.score(X_train)
        scores_loaded = loaded.score(X_train)
        np.testing.assert_allclose(scores_orig, scores_loaded, rtol=1e-5)

    def test_score_before_fit_raises(self):
        from src.anomaly.isolation_forest import IsolationForestDetector

        det = IsolationForestDetector()
        with pytest.raises(RuntimeError):
            det.score(np.zeros((5, N_FEATURES)))


# ═══════════════════════════════════════════════════════════════════════════
# 2b — Deep SVDD
# ═══════════════════════════════════════════════════════════════════════════

class TestDeepSVDD:
    """Tests for DeepSVDD network and DeepSVDDDetector."""

    def test_network_forward_shape(self):
        from src.anomaly.deep_svdd import DeepSVDD

        model = DeepSVDD(input_dim=N_FEATURES, hidden_dim=32, embedding_dim=16)
        x = torch.randn(8, N_FEATURES)
        out = model(x)
        assert out.shape == (8, 16), f"Expected (8, 16), got {out.shape}"

    def test_global_fit_and_score(self):
        from src.anomaly.deep_svdd import DeepSVDDDetector

        X_train, _ = _make_X_y(60)
        X_test, _ = _make_X_y(20)
        det = DeepSVDDDetector(
            input_dim=N_FEATURES, hidden_dim=32, embedding_dim=16,
            mode="global", epochs=3, batch_size=32
        )
        det.fit(X_train)
        scores = det.score(X_test)
        assert scores.shape == (20,)
        assert scores.min() >= 0.0 and scores.max() <= 1.0

    def test_per_family_fit_and_score(self):
        from src.anomaly.deep_svdd import DeepSVDDDetector

        X_train, y_train = _make_X_y(60)
        for c in range(N_CLASSES):
            y_train[c] = c   # ensure all classes present
        X_test, _ = _make_X_y(20)
        det = DeepSVDDDetector(
            input_dim=N_FEATURES, hidden_dim=32, embedding_dim=16,
            mode="per_family", epochs=3, batch_size=32
        )
        det.fit(X_train, y_train, label_names=["F" + str(i) for i in range(N_CLASSES)])
        scores = det.score(X_test)
        assert scores.shape == (20,)

    def test_per_family_requires_labels(self):
        from src.anomaly.deep_svdd import DeepSVDDDetector

        X_train, _ = _make_X_y(20)
        det = DeepSVDDDetector(input_dim=N_FEATURES, mode="per_family", epochs=2)
        with pytest.raises(ValueError):
            det.fit(X_train)  # no y provided

    def test_save_load_global(self, tmp_path):
        from src.anomaly.deep_svdd import DeepSVDDDetector

        X_train, _ = _make_X_y(40)
        det = DeepSVDDDetector(
            input_dim=N_FEATURES, hidden_dim=32, embedding_dim=16,
            mode="global", epochs=2
        )
        det.fit(X_train)
        path = tmp_path / "svdd_test.pt"
        det.save(path)
        loaded = DeepSVDDDetector.load(path)
        scores_orig = det.score(X_train)
        scores_loaded = loaded.score(X_train)
        np.testing.assert_allclose(scores_orig, scores_loaded, rtol=1e-4)


# ═══════════════════════════════════════════════════════════════════════════
# 2c — MC Dropout helpers
# ═══════════════════════════════════════════════════════════════════════════

class TestMCDropoutHelpers:
    """Tests for MC Dropout utility functions (no checkpoint needed)."""

    def test_predictive_entropy_shape(self):
        from src.anomaly.mc_dropout import predictive_entropy

        probs = np.abs(rng.standard_normal((20, N_CLASSES)))
        probs /= probs.sum(axis=1, keepdims=True)
        H = predictive_entropy(probs)
        assert H.shape == (20,), f"Expected (20,), got {H.shape}"
        assert np.all(H >= 0), "Entropy must be non-negative"

    def test_predictive_entropy_uniform_is_max(self):
        from src.anomaly.mc_dropout import predictive_entropy

        uniform = np.full((1, N_CLASSES), 1.0 / N_CLASSES)
        H_uniform = predictive_entropy(uniform)[0]
        confident = np.zeros((1, N_CLASSES))
        confident[0, 0] = 1.0
        H_confident = predictive_entropy(confident)[0]
        assert H_uniform > H_confident, (
            "Uniform dist should have higher entropy than confident prediction"
        )

    def test_variation_ratio(self):
        from src.anomaly.mc_dropout import variation_ratio

        # All passes predict class 0 → variation ratio = 0
        preds_certain = np.zeros((10, 5), dtype=int)
        vr = variation_ratio(preds_certain)
        assert np.allclose(vr, 0.0), f"Expected all zeros, got {vr}"

        # Random predictions → variation ratio > 0 on average
        preds_random = rng.integers(0, N_CLASSES, size=(50, 5))
        vr_random = variation_ratio(preds_random)
        assert vr_random.mean() > 0.0

    def test_enable_dropout(self):
        from src.anomaly.mc_dropout import _enable_dropout

        model = torch.nn.Sequential(
            torch.nn.Linear(10, 10),
            torch.nn.Dropout(0.5),
        )
        model.eval()  # Set to eval (disables dropout)
        _enable_dropout(model)
        # After _enable_dropout, dropout should be in training mode
        dropout_layers = [m for m in model.modules() if isinstance(m, torch.nn.Dropout)]
        for d in dropout_layers:
            assert d.training, "Dropout should be in train mode after _enable_dropout"


# ═══════════════════════════════════════════════════════════════════════════
# 2d — Mahalanobis (unit-test the distance computation only)
# ═══════════════════════════════════════════════════════════════════════════

class TestMahalanobisDistance:
    """Tests for Mahalanobis distance computation (no GCN needed)."""

    def test_distance_to_own_centroid_is_zero(self):
        """A sample exactly at a class centroid should have distance ≈ 0."""
        from src.anomaly.mahalanobis import MahalanobisDetector

        det = MahalanobisDetector.__new__(MahalanobisDetector)
        det.num_classes = 2

        # Class 0 centroid at [1, 0], class 1 at [0, 1]
        det._class_means = np.array([[1.0, 0.0], [0.0, 1.0]])
        det._precision = np.eye(2)

        # A point exactly at class 0 centroid
        z = np.array([[1.0, 0.0]])
        dists = det._mahalanobis(z)
        # min distance should be 0 (distance to class 0 centroid)
        assert dists[0] < 1e-6, f"Distance at centroid should be ~0, got {dists[0]}"

    def test_farther_point_has_larger_distance(self):
        from src.anomaly.mahalanobis import MahalanobisDetector

        det = MahalanobisDetector.__new__(MahalanobisDetector)
        det.num_classes = 2
        det._class_means = np.array([[0.0, 0.0], [10.0, 10.0]])
        det._precision = np.eye(2)

        z_close = np.array([[0.1, 0.1]])   # near class 0
        z_far = np.array([[5.0, 5.0]])     # equidistant from both

        d_close = det._mahalanobis(z_close)[0]
        d_far = det._mahalanobis(z_far)[0]
        assert d_far > d_close, (
            f"Farther point should have larger min-distance: d_close={d_close}, d_far={d_far}"
        )


# ═══════════════════════════════════════════════════════════════════════════
# 2e — Ensemble OOD
# ═══════════════════════════════════════════════════════════════════════════

class TestEnsembleOOD:
    """Tests for EnsembleOODDetector."""

    def _make_mock_detector(self, scores: np.ndarray):
        """Build a mock detector with a score() method returning given scores."""
        class MockDetector:
            def __init__(self, s):
                self._s = s
            def score(self, X):
                return self._s
            def score_loader(self, loader):
                return self._s, None

        return MockDetector(scores)

    def test_equal_weights_average(self):
        from src.anomaly.ensemble_ood import EnsembleOODDetector

        n = 10
        s1 = np.full(n, 0.2)
        s2 = np.full(n, 0.8)

        ensemble = EnsembleOODDetector(weights={"if": 0.5, "svdd": 0.5})
        ensemble._detectors = {
            "if": self._make_mock_detector(s1),
            "svdd": self._make_mock_detector(s2),
        }
        ensemble._active_weights = {"if": 0.5, "svdd": 0.5}
        scores = ensemble.score(X=np.zeros((n, N_FEATURES)))
        np.testing.assert_allclose(scores, np.full(n, 0.5), rtol=1e-5)

    def test_weights_normalised(self):
        from src.anomaly.ensemble_ood import EnsembleOODDetector

        ensemble = EnsembleOODDetector(weights={"if": 1.0, "svdd": 3.0})
        assert abs(sum(ensemble.weights.values()) - 1.0) < 1e-6, (
            "Weights must normalise to 1.0"
        )

    def test_predict_binary(self):
        from src.anomaly.ensemble_ood import EnsembleOODDetector

        n = 20
        scores = rng.random(n).astype(np.float32)
        ensemble = EnsembleOODDetector()
        ensemble._detectors = {"if": self._make_mock_detector(scores)}
        ensemble._active_weights = {"if": 1.0}
        preds = ensemble.predict(X=np.zeros((n, N_FEATURES)), threshold=0.5)
        assert set(np.unique(preds)).issubset({0, 1})

    def test_generate_alert_above_threshold(self):
        from src.anomaly.ensemble_ood import EnsembleOODDetector

        ensemble = EnsembleOODDetector(threshold=0.5)
        alert = ensemble.generate_alert(score=0.87, family_similarities={"Locker": 0.23})
        assert alert["is_zero_day"] is True
        assert "UNKNOWN" in alert["message"]
        assert "ood_score" in alert
        assert alert["family_similarities"]["Locker"] == pytest.approx(0.23, rel=1e-3)

    def test_generate_alert_below_threshold(self):
        from src.anomaly.ensemble_ood import EnsembleOODDetector

        ensemble = EnsembleOODDetector(threshold=0.5)
        alert = ensemble.generate_alert(score=0.2)
        assert alert["is_zero_day"] is False

    def test_no_detectors_raises(self):
        from src.anomaly.ensemble_ood import EnsembleOODDetector

        ensemble = EnsembleOODDetector()
        ensemble._detectors = {}
        ensemble._active_weights = {}
        with pytest.raises(RuntimeError):
            ensemble.score(X=np.zeros((5, N_FEATURES)))


# ═══════════════════════════════════════════════════════════════════════════
# Integration: IF + SVDD pipeline (no GCN)
# ═══════════════════════════════════════════════════════════════════════════

class TestIFSVDDIntegration:
    """Integration test: IF + SVDD ensemble without any GNN components."""

    def test_combined_score_shape(self):
        from src.anomaly.isolation_forest import IsolationForestDetector
        from src.anomaly.deep_svdd import DeepSVDDDetector
        from src.anomaly.ensemble_ood import EnsembleOODDetector

        X_train, _ = _make_X_y(60)
        X_test, _ = _make_X_y(20)

        if_det = IsolationForestDetector(n_estimators=10).fit(X_train)
        svdd_det = DeepSVDDDetector(
            input_dim=N_FEATURES, hidden_dim=32, embedding_dim=16,
            mode="global", epochs=2
        ).fit(X_train)

        ensemble = EnsembleOODDetector(weights={"if": 0.5, "svdd": 0.5})
        ensemble.fit(if_det, svdd_det)
        scores = ensemble.score(X=X_test)

        assert scores.shape == (20,)
        assert scores.min() >= 0.0 and scores.max() <= 1.0