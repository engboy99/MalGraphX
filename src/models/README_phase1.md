# Phase 1 — GNN Models: GIN Fix + GAT + GATv2

## What Changed

### Phase 1a — GIN Bug Fix
| | Before | After |
|---|---|---|
| File | `gnn_models.py` line 46 | same |
| Pooling | `global_add_pool` | `global_mean_pool` |
| Collapse? | Yes — 4/6 graph types | No |

`global_add_pool` summed all node embeddings per graph. Benign graphs have
3,000–8,000 nodes vs 50–300 for malware families. The model learned:
**"large L2 norm → predict Benign (46%)"** — not structure.

`global_mean_pool` averages embeddings, making the readout scale-invariant.

### Phase 1a (secondary) — GINWithSizeNorm
Concatenates `log(graph_size + 1)` as an explicit scalar to the mean-pooled
embedding before the output MLP. Lets the model *use or ignore* size
deliberately rather than leaking it through the pooling.

### Phase 1b — GAT
3-layer Graph Attention Network:
- Layers 1-2: `GATConv(heads=8, concat=True)` → output dim = 8 × hidden
- Layer  3  : `GATConv(heads=8, concat=False)` → mean → hidden dim
- Readout: `global_mean_pool` → Dropout → Linear

Edge-weighted attention lets the model learn which function-call edges
carry the most signal. Especially valuable for FCG where encryption
and network API calls should dominate for ransomware / banking trojans.

Get attention weights: `model(x, ei, batch, return_attention_weights=True)`
returns `(logits, [(edge_index, alpha), ...])` per layer.

Checkpoint: `gat_<tool>_<graph_type>.pt`

### Phase 1c — GATv2
Same architecture as GAT but uses `GATv2Conv` (Brody et al., 2022):
- More expressive attention: `e(h_i, h_j) = a^T · LeakyReLU(W[h_i ‖ h_j])`
- vs GAT: `e = a^T · LeakyReLU([W·h_i ‖ W·h_j])` (decomposed, less expressive)
- Captures asymmetric caller→callee vs callee→caller attention

Checkpoint: `gatv2_<tool>_<graph_type>.pt`

## Training

```bash
# Train everything (5 models × 6 configs = 30 runs)
bash scripts/run_phase1.sh

# Train specific models only
bash scripts/run_phase1.sh --models GAT GATv2

# Skip already-complete checkpoints
bash scripts/run_phase1.sh --skip-existing

# Single run
python src/models/train.py --model GAT --tool ghidra --graph-type fcg

# Compile results table after training
python src/models/compile_phase1_results.py
```

## Outputs

```
models/checkpoints/
  best_gcn_<tool>_<gt>.pt
  best_gin_<tool>_<gt>.pt          ← fixed
  best_gin_sizenorm_<tool>_<gt>.pt ← new
  gat_<tool>_<gt>.pt               ← new
  gatv2_<tool>_<gt>.pt             ← new

results/phase1/
  phase1_master_table.csv    ← ALL models × ALL configs × accuracy
  phase1_gnn_comparison.csv  ← GNN-only: broken vs fixed GIN vs GAT vs GATv2
  phase1_summary.md          ← human-readable markdown report
```

## Unit Tests

```bash
pytest tests/test_gnn_models.py -v
```

## Model Registry

```python
from src.models.gnn_models import build_model

model = build_model("GAT", num_node_features=5, num_classes=6)
```

Available names: `GCN`, `GIN`, `GINWithSizeNorm`, `GAT`, `GATv2`