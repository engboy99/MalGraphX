# Phase 4: GNN-Based Malware Classification — Detailed Technical Report

> **Prepared for:** Evaluation Panel  
> **Date:** May 13, 2026  
> **Project:** Static Malware Binary Analysis using Graph Neural Networks  
> **Objective O3:** Train ML classifiers achieving ≥85% accuracy on graph-based malware classification

---

## 1. Problem Statement

Given a PE binary file, classify it into one of **6 classes** (1 benign + 5 malware families) using only the **structural graph** extracted by a decompiler — no dynamic analysis, no raw byte features. The graph representations are:

- **CFG (Control Flow Graph):** Nodes = basic blocks, Edges = control flow transitions
- **FCG (Function Call Graph):** Nodes = functions, Edges = call relationships

We evaluate **3 decompiler tools** (Angr, Ghidra, Radare2) × **2 graph types** (CFG, FCG) = **6 graph datasets**, each classified by **2 GNN architectures** (GCN, GIN) = **12 total experiments**.

---

## 2. Dataset

### 2.1 Common Graph Dataset

To ensure a **fair comparison** across all 6 graph types, we computed the intersection of binaries that have successfully extracted graphs from all 6 combinations (3 tools × 2 types). This yielded exactly **1,800 common binaries**.

**Source:** `data/common_graphs/` with labeled manifest `common_manifest_labeled.txt`

### 2.2 Class Distribution

| Class (Label ID) | Family | Count | Percentage |
|:-:|---|---:|---:|
| 0 | **Benign** | 831 | 46.2% |
| 1 | **Locker** | 146 | 8.1% |
| 2 | **Mediyes** | 331 | 18.4% |
| 3 | **Winwebsec** | 167 | 9.3% |
| 4 | **Zbot** | 159 | 8.8% |
| 5 | **Zeroaccess** | 166 | 9.2% |

> [!NOTE]
> The dataset is **imbalanced** — Benign samples comprise 46.2% while Locker is only 8.1%. Despite this, GCN achieves strong performance without oversampling.

### 2.3 Train / Validation / Test Split

| Split | Count | Percentage | Purpose |
|---|---:|---:|---|
| **Train** | 1,260 | 70% | Model weight optimization |
| **Validation** | 270 | 15% | Early stopping & hyperparameter selection |
| **Test** | 270 | 15% | Final held-out evaluation (reported accuracy) |

- **Splitting method:** Deterministic random permutation (`torch.manual_seed(42)` + `torch.randperm`)
- **Stratification:** Not explicitly stratified, but the random seed is fixed for reproducibility
- **No data leakage:** The same binary never appears in multiple splits

---

## 3. Node Feature Engineering

Since decompiler-generated graphs have **no inherent node attributes** (unlike molecular graphs or social networks), we engineer **5 structural features** per node from the graph topology:

| # | Feature | Formula | Range | Rationale |
|---|---|---|---|---|
| 1 | `in_degree` | `G.in_degree(n) / max_deg` | [0, 1] | Measures how many callers/predecessors a node has |
| 2 | `out_degree` | `G.out_degree(n) / max_deg` | [0, 1] | Measures how many callees/successors a node has |
| 3 | `total_degree` | `(in + out) / max_deg` | [0, 1] | Overall connectivity importance |
| 4 | `clustering_coeff` | `nx.clustering(G_undirected, n)` | [0, 1] | Local neighborhood density — high in tightly-coupled code |
| 5 | `is_leaf` | `1 if out_degree == 0 else 0` | {0, 1} | Identifies terminal functions/blocks (e.g., API calls, exit points) |

All degree features are **normalized by the maximum degree** in each graph to keep values in [0, 1], which prevents large graphs from dominating the gradient.

**Implementation:** [compute_node_features()](file:///home/binary_files/Documents/GitHub/malware-static-analysis/src/models/malware_graph_dataset.py#L51-L95) in `malware_graph_dataset.py`

---

## 4. Graph-to-Tensor Conversion (PyG Pipeline)

Each NetworkX pickle graph is converted to a PyTorch Geometric `Data` object:

```
NetworkX DiGraph (.pkl)
        │
        ▼
┌───────────────────┐
│  nx_to_pyg()      │
│                   │
│  1. Node mapping: node_name → integer index (0..N-1)
│  2. Edge index:   [2, E] tensor of (src, dst) pairs
│  3. Node features: [N, 5] tensor from compute_node_features()
│  4. Label:        [1] tensor (0-5 class ID)
│                   │
└───────────────────┘
        │
        ▼
  PyG Data(x, edge_index, y, num_nodes)
```

**Batching:** PyTorch Geometric's `DataLoader` stacks multiple graphs into a single disconnected graph using a `batch` vector that maps each node to its source graph. This enables efficient GPU batching without padding.

---

## 5. GNN Architectures

### 5.1 GCN — Graph Convolutional Network

**Paper:** Kipf & Welling, "Semi-Supervised Classification with Graph Convolutional Networks" (ICLR 2017)

**Architecture:**

```
Input: x ∈ ℝ^{N×5}     (N nodes, 5 features each)
       edge_index       (sparse adjacency)

Layer 1: GCNConv(5 → 64) → ReLU
Layer 2: GCNConv(64 → 64) → ReLU
Layer 3: GCNConv(64 → 64) → ReLU
         ↓
Global Mean Pool: ℝ^{N×64} → ℝ^{64}    (average all node embeddings)
         ↓
Dropout(p=0.5)
         ↓
Linear(64 → 6)          (6 class logits)
```

**How GCNConv works (message passing):**

At each layer, every node updates its representation by aggregating normalized messages from its neighbors:

```
h_v^{(l+1)} = ReLU( Σ_{u ∈ N(v) ∪ {v}}  (1 / √(d_u · d_v)) · W^{(l)} · h_u^{(l)} )
```

Where:
- `h_v^{(l)}` = node v's embedding at layer l
- `N(v)` = neighbors of v (plus self-loop)
- `d_u, d_v` = node degrees (for symmetric normalization)
- `W^{(l)}` = learnable weight matrix (shared across all nodes)

After 3 layers, each node has information from its **3-hop neighborhood**. The `global_mean_pool` then averages all node embeddings to produce a single **graph-level vector**.

**Parameter count:** ~40KB per checkpoint (40,345 bytes)

### 5.2 GIN — Graph Isomorphism Network

**Paper:** Xu et al., "How Powerful are Graph Neural Networks?" (ICLR 2019)

**Architecture:**

```
Input: x ∈ ℝ^{N×5}

Layer 1: GINConv(MLP(5→64→64) + BatchNorm) → ReLU
Layer 2: GINConv(MLP(64→64→64) + BatchNorm) → ReLU
Layer 3: GINConv(MLP(64→64→64) + BatchNorm) → ReLU
         ↓
Global Add Pool: ℝ^{N×64} → ℝ^{64}     (SUM all node embeddings)
         ↓
Linear(64 → 64) → ReLU → Dropout(0.5)
         ↓
Linear(64 → 6)
```

**How GINConv works:**

```
h_v^{(l+1)} = MLP^{(l)}( (1 + ε) · h_v^{(l)} + Σ_{u ∈ N(v)} h_u^{(l)} )
```

Where:
- `ε` is a learnable scalar (or fixed at 0)
- The **MLP** (2-layer with BatchNorm) replaces GCN's single linear transform
- This is provably **as powerful as the Weisfeiler-Leman graph isomorphism test**

**Key difference from GCN:** Uses `global_add_pool` (sum) instead of `global_mean_pool` (mean).

**Parameter count:** ~118KB per checkpoint (118,221 bytes)

### 5.3 Why GCN Outperformed GIN on This Dataset

| Factor | GCN (Mean Pool) | GIN (Sum Pool) |
|---|---|---|
| **Pooling** | Mean → size-invariant | Sum → size-dependent |
| **Graph size range** | Handles 10-node to 20,000-node graphs gracefully | Sum explodes for large graphs, vanishes for small ones |
| **Node features** | 5 sparse structural features are sufficient | MLP overfits on 5 features; needs richer input |
| **Convergence** | Trained all 100 epochs | Early stopping at 38-64 epochs on most runs |
| **Best accuracy** | **87.41%** (Ghidra FCG) | 85.56% (Radare2 FCG) |

---

## 6. Training Configuration

| Parameter | Value |
|---|---|
| **Optimizer** | Adam |
| **Learning rate** | 0.01 |
| **Epochs** | 100 (max) |
| **Batch size** | 64 |
| **Early stopping patience** | 20 epochs |
| **Loss function** | Cross-Entropy |
| **Hidden channels** | 64 |
| **Number of GNN layers** | 3 |
| **Dropout** | 0.5 |
| **GPU** | NVIDIA RTX 5090 |
| **CUDA** | 13.0 |
| **PyTorch** | 2.11 |
| **PyTorch Geometric** | Latest compatible |
| **Random seed** | 42 (for data split) |

**Early stopping:** If validation loss does not improve for 20 consecutive epochs, training halts and the **best checkpoint** (lowest validation loss) is restored for test evaluation.

---

## 7. Results — All 12 Experiments

### 7.1 Complete Results Table

| # | Model | Tool | Graph | Test Acc | Val Loss | Epochs | Status |
|---|---|---|---|---:|---:|---:|---|
| 1 | **GCN** | **Ghidra** | **FCG** | **87.41%** | 0.363 | 100 | 🏆 Best |
| 2 | GIN | Radare2 | FCG | 85.56% | 0.442 | 100 | ✅ |
| 3 | GCN | Ghidra | CFG | 83.70% | 0.411 | 100 | ✅ |
| 4 | GCN | Radare2 | FCG | 82.59% | 0.420 | 98 | ✅ |
| 5 | GCN | Radare2 | CFG | 82.22% | 0.559 | 100 | ✅ |
| 6 | GCN | Angr | FCG | 81.85% | 0.496 | 100 | ✅ |
| 7 | GCN | Angr | CFG | 76.30% | 0.711 | 100 | ✅ |
| 8 | GIN | Ghidra | FCG | 62.96% | 0.716 | 100 | ⚠️ |
| 9 | GIN | Ghidra | CFG | 43.33% | 1.459 | 64 | ⚠️ Early stop |
| 10 | GIN | Angr | CFG | 40.74% | 1.516 | 55 | ⚠️ Early stop |
| 11 | GIN | Radare2 | CFG | 40.74% | 1.511 | 63 | ⚠️ Early stop |
| 12 | GIN | Angr | FCG | 38.89% | 1.420 | 38 | ⚠️ Early stop |

### 7.2 GCN Accuracy Matrix (Best Model)

| | Angr | Ghidra | Radare2 |
|---|:---:|:---:|:---:|
| **FCG** | 81.85% | **87.41%** 🏆 | 82.59% |
| **CFG** | 76.30% | 83.70% | 82.22% |

### 7.3 GIN Accuracy Matrix

| | Angr | Ghidra | Radare2 |
|---|:---:|:---:|:---:|
| **FCG** | 38.89% ⚠️ | 62.96% | **85.56%** |
| **CFG** | 40.74% ⚠️ | 43.33% ⚠️ | 40.74% ⚠️ |

---

## 8. Key Findings

### 8.1 Research Question Answers

1. **✅ ≥85% accuracy target achieved** — GCN on Ghidra FCG reached 87.41%
2. **Ghidra produces the most discriminative graphs** — it consistently yields the highest accuracy across both GCN and both graph types
3. **FCG outperforms CFG** — function-level abstractions capture more meaningful structural patterns than basic-block-level control flow
4. **GCN is empirically superior to GIN** for this domain — mean pooling handles the massive variance in graph sizes (10 to 20,000+ nodes) far better than sum pooling

### 8.2 Decompiler Ranking (by GCN accuracy)

| Rank | Tool | FCG Accuracy | CFG Accuracy | Mean |
|:---:|---|:---:|:---:|:---:|
| 1 | **Ghidra** | 87.41% | 83.70% | **85.56%** |
| 2 | Radare2 | 82.59% | 82.22% | 82.41% |
| 3 | Angr | 81.85% | 76.30% | 79.08% |

---

## 9. What's Complete vs. Remaining

### ✅ Completed

| Task | Status |
|---|---|
| GNN model architectures (GCN + GIN) | ✅ `src/models/gnn_models.py` |
| Training loop with early stopping | ✅ `src/models/train.py` |
| PyG dataset loader with node features | ✅ `src/models/malware_graph_dataset.py` |
| Automated 12-run tmux runner | ✅ `scripts/run_gnn_common.sh` |
| All 12 GNN training runs | ✅ `results/classification_report/gnn_common_results.json` |
| 12 model checkpoints saved | ✅ `models/checkpoints/best_{gcn,gin}_{tool}_{type}.pt` |
| ≥85% accuracy verification | ✅ 87.41% achieved |

### ⬚ Remaining (Evaluation Tasks)

| Task | Status | Notes |
|---|---|---|
| Confusion matrices for each model | Pending | `evaluate.py` exists but needs updating for PE data |
| ROC curves (one-vs-rest) | Pending | Same — evaluate.py still references MalNet-Tiny |
| Traditional ML baselines on PE data | Pending | Phase 3 feature pipeline running now |
| GNN vs ML comparison table | Pending | Requires baselines to complete first |
| Wilcoxon signed-rank test | Pending | Statistical significance test |
| Hyperparameter tuning | Pending | Optional — current defaults already hit target |
| Held-out family generalization test | Pending | Train on 5 families, test on 6th |

---

## 10. File Reference

| File | Purpose |
|---|---|
| [gnn_models.py](file:///home/binary_files/Documents/GitHub/malware-static-analysis/src/models/gnn_models.py) | GCN and GIN architecture definitions |
| [train.py](file:///home/binary_files/Documents/GitHub/malware-static-analysis/src/models/train.py) | Training loop, early stopping, checkpoint saving |
| [malware_graph_dataset.py](file:///home/binary_files/Documents/GitHub/malware-static-analysis/src/models/malware_graph_dataset.py) | PyG dataset loader, node feature computation, train/val/test split |
| [run_gnn_common.sh](file:///home/binary_files/Documents/GitHub/malware-static-analysis/scripts/run_gnn_common.sh) | Automated 12-run tmux training script |
| [gnn_common_results.json](file:///home/binary_files/Documents/GitHub/malware-static-analysis/results/classification_report/gnn_common_results.json) | Raw results JSON with all 12 experiment outputs |
| [evaluate.py](file:///home/binary_files/Documents/GitHub/malware-static-analysis/src/models/evaluate.py) | Confusion matrix, ROC, Wilcoxon test (needs update) |
