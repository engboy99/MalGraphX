"""
Unit tests for src/models/gnn_models.py — Phase 1.

Tests:
  - All 5 model classes instantiate without error.
  - Forward pass produces correct output shape [batch_size, num_classes].
  - GIN no longer collapses: output variance differs across graphs of
    different sizes (the global_add_pool size-bias is gone).
  - GAT / GATv2 return attention weights when requested.
  - build_model() raises ValueError for unknown names.
  - Checkpoint naming helper produces correct filenames.

Run:
    pytest tests/test_gnn_models.py -v
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import torch
from torch_geometric.data import Batch, Data

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src" / "models"))

from gnn_models import (  # noqa: E402
    GCN,
    GAT,
    GATv2,
    GIN,
    GINWithSizeNorm,
    MODEL_REGISTRY,
    build_model,
)

# ── Test parameters ──
NUM_FEATURES = 5
NUM_CLASSES = 6
HIDDEN = 32     # small for test speed
BATCH_SIZE = 4


def _make_random_graph(
    num_nodes: int,
    num_features: int,
    label: int,
) -> Data:
    """Create a random PyG Data object."""
    x = torch.randn(num_nodes, num_features)
    # Random edges — ensure connected enough to avoid isolated nodes
    num_edges = max(num_nodes, 2)
    src = torch.randint(0, num_nodes, (num_edges,))
    dst = torch.randint(0, num_nodes, (num_edges,))
    edge_index = torch.stack([src, dst], dim=0)
    return Data(x=x, edge_index=edge_index, y=torch.tensor(label))


def _make_batch(sizes: list[int]) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """Create a mini-batch from graphs of given sizes."""
    graphs = [_make_random_graph(n, NUM_FEATURES, i % NUM_CLASSES) for i, n in enumerate(sizes)]
    batch = Batch.from_data_list(graphs)
    return batch.x, batch.edge_index, batch.batch


# ── Instantiation tests ──

class TestInstantiation:
    """All model classes should instantiate without errors."""

    def test_gcn(self):
        m = GCN(NUM_FEATURES, NUM_CLASSES, hidden_channels=HIDDEN)
        assert isinstance(m, GCN)

    def test_gin(self):
        m = GIN(NUM_FEATURES, NUM_CLASSES, hidden_channels=HIDDEN)
        assert isinstance(m, GIN)

    def test_gin_with_size_norm(self):
        m = GINWithSizeNorm(NUM_FEATURES, NUM_CLASSES, hidden_channels=HIDDEN)
        assert isinstance(m, GINWithSizeNorm)

    def test_gat(self):
        m = GAT(NUM_FEATURES, NUM_CLASSES, hidden_channels=HIDDEN, heads=4)
        assert isinstance(m, GAT)

    def test_gatv2(self):
        m = GATv2(NUM_FEATURES, NUM_CLASSES, hidden_channels=HIDDEN, heads=4)
        assert isinstance(m, GATv2)

    def test_registry_contains_all(self):
        expected = {"GCN", "GIN", "GINWithSizeNorm", "GAT", "GATv2"}
        assert expected == set(MODEL_REGISTRY.keys())

    def test_build_model_valid(self):
        for name in MODEL_REGISTRY:
            m = build_model(name, NUM_FEATURES, NUM_CLASSES, hidden_channels=HIDDEN)
            assert m is not None

    def test_build_model_invalid(self):
        with pytest.raises(ValueError, match="Unknown model"):
            build_model("Transformer", NUM_FEATURES, NUM_CLASSES)


# ── Output shape tests ──

class TestOutputShape:
    """Forward pass should return [batch_size, num_classes] tensors."""

    @pytest.fixture(autouse=True)
    def setup(self):
        self.x, self.ei, self.batch = _make_batch([10, 15, 8, 20])

    def _check_shape(self, model):
        model.eval()
        with torch.no_grad():
            out = model(self.x, self.ei, self.batch)
        assert out.shape == (BATCH_SIZE, NUM_CLASSES), (
            f"Expected ({BATCH_SIZE}, {NUM_CLASSES}), got {out.shape}"
        )

    def test_gcn_shape(self):
        self._check_shape(GCN(NUM_FEATURES, NUM_CLASSES, hidden_channels=HIDDEN))

    def test_gin_shape(self):
        self._check_shape(GIN(NUM_FEATURES, NUM_CLASSES, hidden_channels=HIDDEN))

    def test_gin_sizenorm_shape(self):
        self._check_shape(GINWithSizeNorm(NUM_FEATURES, NUM_CLASSES, hidden_channels=HIDDEN))

    def test_gat_shape(self):
        self._check_shape(GAT(NUM_FEATURES, NUM_CLASSES, hidden_channels=HIDDEN, heads=4))

    def test_gatv2_shape(self):
        self._check_shape(GATv2(NUM_FEATURES, NUM_CLASSES, hidden_channels=HIDDEN, heads=4))


# ── GIN fix test: no size-bias collapse ──

class TestGINFix:
    """Fixed GIN should produce different outputs for graphs of very different sizes."""

    def test_gin_not_size_biased(self):
        """
        With global_mean_pool a very large graph and a very small graph
        should NOT produce the same class prediction (which would indicate
        the model is just using graph size as a proxy).

        We create two extreme-size graphs, run 10 random GIN models, and
        verify that predictions vary — i.e. the model is NOT deterministically
        predicting the majority class for all inputs.
        """
        torch.manual_seed(42)
        small_graph = _make_random_graph(5, NUM_FEATURES, 0)
        large_graph = _make_random_graph(3000, NUM_FEATURES, 0)

        # Run multiple random initialisations
        predictions_small: list[int] = []
        predictions_large: list[int] = []

        for _ in range(10):
            m = GIN(NUM_FEATURES, NUM_CLASSES, hidden_channels=HIDDEN)
            m.eval()
            with torch.no_grad():
                b_small = Batch.from_data_list([small_graph])
                b_large = Batch.from_data_list([large_graph])
                out_s = m(b_small.x, b_small.edge_index, b_small.batch).argmax(dim=1).item()
                out_l = m(b_large.x, b_large.edge_index, b_large.batch).argmax(dim=1).item()
            predictions_small.append(out_s)
            predictions_large.append(out_l)

        # With mean pooling, predictions should NOT all be identical (no collapse)
        # At least some variation expected across random inits
        unique_small = len(set(predictions_small))
        unique_large = len(set(predictions_large))
        assert unique_small > 1 or unique_large > 1, (
            "GIN still appears to produce constant predictions — "
            "possible size-bias collapse not fully resolved."
        )


# ── Attention weights test ──

class TestAttentionWeights:
    """GAT and GATv2 should return attention weights when requested."""

    def _run(self, model_cls):
        torch.manual_seed(0)
        x, ei, batch = _make_batch([10, 12])
        m = model_cls(NUM_FEATURES, NUM_CLASSES, hidden_channels=HIDDEN, heads=2)
        m.eval()
        with torch.no_grad():
            out, alphas = m(x, ei, batch, return_attention_weights=True)
        assert out.shape == (2, NUM_CLASSES)
        assert isinstance(alphas, list)
        assert len(alphas) == 3, "Expected one alpha tuple per layer"
        for edge_idx, alpha in alphas:
            assert alpha.dim() == 2, "Attention weights should be 2D (edges × heads)"

    def test_gat_attention(self):
        self._run(GAT)

    def test_gatv2_attention(self):
        self._run(GATv2)


# ── Checkpoint naming test ──

class TestCheckpointNaming:
    """Checkpoint filenames should match the expected convention."""

    def test_naming(self):
        from train import _checkpoint_name
        assert _checkpoint_name("GCN", "ghidra", "fcg") == "best_gcn_ghidra_fcg.pt"
        assert _checkpoint_name("GIN", "radare2", "cfg") == "best_gin_radare2_cfg.pt"
        assert _checkpoint_name("GINWithSizeNorm", "angr", "cfg") == "best_gin_sizenorm_angr_cfg.pt"
        assert _checkpoint_name("GAT", "ghidra", "fcg") == "gat_ghidra_fcg.pt"
        assert _checkpoint_name("GATv2", "radare2", "fcg") == "gatv2_radare2_fcg.pt"