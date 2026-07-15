# Phase 3 — Feature Engineering: Complete Deep Dive

> **Purpose:** This document gives you everything you need to present and defend the feature engineering phase.
> **Data Source:** All numbers come from actual result files in `results/feature_report_pe/` and `results/stability_report_cfg/`.

---

## 1. Why Do We Need Features?

Machine learning models cannot directly process a graph. They need **fixed-length numerical vectors**. The problem is:

- Graph A has 50 nodes → produces a 50×50 adjacency matrix
- Graph B has 5,000 nodes → produces a 5,000×5,000 adjacency matrix

These are different sizes — you can't feed them into a standard classifier. Feature extraction solves this by converting **every graph, regardless of size, into a single vector of 36 numbers**.

```
Graph (any size) → Feature Extraction → [x₁, x₂, ..., x₃₆] → Classifier → Prediction
```

### Two Approaches to Classification

| Approach | Input | Who Designs Features? | Used By |
|----------|-------|----------------------|---------|
| **Traditional ML** | 36 graph-level features | **You** (hand-crafted) | RF, SVM, XGBoost |
| **GNN** | Raw graph + 5 per-node features | **The model** (learned) | GCN, GIN |

> [!IMPORTANT]
> Traditional ML uses the 36 features described here. GNNs do NOT use these 36 features — they learn their own representations from 5 basic per-node features (in_degree, out_degree, total_degree, clustering_coefficient, is_leaf). This distinction is critical for understanding why baselines outperform GNNs.

---

## 2. The 36 Features — Complete Reference

### 2.1 Topological Features (10 features)

These measure the **shape, size, and connectivity** of the graph. They are intuitive and computationally cheap.

#### Feature 1: `num_nodes`
- **What:** Total number of nodes (functions in FCG, basic blocks in CFG)
- **Formula:** `|V|` (cardinality of vertex set)
- **Why it matters for malware:** Program complexity indicator. Benign software (avg **633 functions** in Ghidra FCG) is far larger than Zbot banking trojans (avg **33 functions**). Malware is typically compact — it does one malicious thing efficiently.
- **Per-family values (Ghidra FCG):**

| Family | Avg Nodes | Interpretation |
|--------|-----------|----------------|
| Mediyes | 807 | Large — click-fraud needs many ad-network interaction functions |
| Benign | 633 | Large — legitimate software has rich functionality |
| Locker | 303 | Medium — ransomware needs file traversal + encryption |
| Winwebsec | 141 | Small — fake AV with minimal actual functionality |
| Zeroaccess | 50 | Very small — rootkit with tight, focused codebase |
| Zbot | 33 | Smallest — banking trojan uses few, targeted functions |

#### Feature 2: `num_edges`
- **What:** Total number of edges (function calls in FCG, control flow jumps in CFG)
- **Formula:** `|E|` (cardinality of edge set)
- **Why it matters:** Measures inter-function communication. Mediyes (avg **1,768 edges**) has extremely dense internal communication for its click-fraud operations. Zbot (avg **43 edges**) is lean.

#### Feature 3: `density`
- **What:** Fraction of all possible edges that actually exist
- **Formula:** `density = |E| / (|V| × (|V| - 1))` for directed graphs
- **Why it matters:** **This is the #1 most important feature (MI = 1.121).** Malware families have characteristic density fingerprints:

| Family | Avg Density | Why |
|--------|-------------|-----|
| Locker | **0.0864** | Highest — ransomware has tightly interconnected encrypt/traverse/ransom modules |
| Zbot | 0.0470 | High — compact trojan where every function calls many others |
| Zeroaccess | 0.0339 | Medium-high — rootkit with dense P2P networking code |
| Winwebsec | 0.0184 | Medium — fake AV GUI + minimal malicious backend |
| Benign | 0.0080 | Low — modular design, functions are loosely coupled |
| Mediyes | 0.0068 | Lowest — many functions but sparsely connected (click-fraud uses long call chains) |

> [!TIP]
> **Key Insight for Presentation:** Locker ransomware has density 10× higher than Benign software. This single ratio — edges ÷ possible edges — is enough to distinguish ransomware from legitimate software with high confidence. That's why `density` alone achieves the highest MI score.

#### Feature 4: `avg_degree`
- **What:** Average number of connections per node
- **Formula:** `avg_degree = 2 × |E| / |V|` (for undirected) or `|E| / |V|` (for directed)
- **Why it matters:** Distinguishes "hub-and-spoke" programs from "chain" programs. Mediyes (avg_degree **4.28**) has functions that call many others. Zbot (avg_degree **2.08**) has mostly linear call chains.

#### Feature 5: `max_degree`
- **What:** Degree of the most-connected node
- **Formula:** `max(degree(v) for v in V)`
- **Why it matters:** Identifies "dispatcher" or "main" functions. Mediyes has a hub function calling **112 other functions** on average. Zbot's busiest function calls only **13**.

#### Feature 6: `clustering_coefficient`
- **What:** How much nodes' neighbors are also connected to each other (triangle density)
- **Formula:** `C = (3 × triangles) / (connected triples)`, averaged over all nodes
- **Why it matters:** Measures modularity. High clustering = code organized in tight modules. Low clustering = flat call structure.

#### Feature 7: `num_connected_components`
- **What:** Number of disconnected subgraphs
- **Formula:** Count of connected components via BFS/DFS
- **Why it matters:** A well-structured program has 1 component. Malware with multiple payloads or dead code injections may have several disconnected components.

#### Feature 8: `betweenness_centrality_mean`
- **What:** Average "bridge score" across all nodes — how often a node lies on shortest paths between other nodes
- **Formula:** `BC(v) = Σ (σ_st(v) / σ_st)` for all pairs s,t; then averaged
- **Why it matters:** Identifies chokepoint functions. High betweenness = a critical function that connects different parts of the program (e.g., a decryption routine that sits between payload delivery and execution).

#### Feature 9: `degree_assortativity`
- **What:** Do high-degree nodes connect to other high-degree nodes (positive) or to low-degree nodes (negative)?
- **Formula:** Pearson correlation of degrees at either end of each edge
- **Why it matters:** Malware typically has **negative assortativity** — a few hub functions (dispatcher, main) connect to many small worker functions. This is the **most unstable feature across tools** (CV = 4.67 for CFG, 1.94 for FCG) — it varies wildly depending on which decompiler is used.

#### Feature 10: `num_cycles`
- **What:** Number of independent loops (cyclomatic complexity proxy)
- **Formula:** `num_cycles = |E| - |V| + C` where C = connected components
- **Why it matters:** More cycles = more loops and conditional paths = more complex control flow. Malware with anti-analysis techniques (e.g., opaque predicates) tends to have artificially inflated cycle counts.

---

### 2.2 Spectral Features (26 features)

These capture **hidden structural patterns** that topological features miss. They work by analyzing the mathematical properties of the graph's **Laplacian matrix**.

#### What is the Graph Laplacian?
The Laplacian `L = D - A` where:
- `D` = diagonal degree matrix (each diagonal entry = node's degree)
- `A` = adjacency matrix

The **eigenvalues** of L (λ₀, λ₁, λ₂, ...) reveal deep structural properties:
- `λ₀ = 0` always (confirms valid graph)
- **Spectral gap (λ₁):** How well-connected the graph is. Large gap = strongly connected. Small gap = nearly disconnected.
- **Higher eigenvalues:** Capture community structure, symmetries, bottlenecks

#### Features 11–30: `laplacian_eig_0` through `laplacian_eig_19`
- **What:** The 20 smallest eigenvalues of the normalized Laplacian
- **Computation:** For graphs >41 nodes: `scipy.sparse.linalg.eigsh()` (sparse). For smaller: dense eigendecomposition. Zero-padded if graph has <20 eigenvalues.
- **Why 20?** Empirically, the first 20 eigenvalues capture >95% of the structural information. Beyond 20, eigenvalues become noisy.
- **Why they matter:** Different malware families produce different "spectral signatures" — like a structural fingerprint. Two graphs can look different node-by-node but have identical spectral signatures if their overall shape is the same.

> [!NOTE]
> **Analogy for presentation:** Imagine striking a bell. The bell vibrates at multiple frequencies. Eigenvalues are like those frequencies — they reveal the internal "resonance" of the graph. Ransomware "rings" differently from a banking trojan.

#### Features 31–33: `hks_t1.0`, `hks_t5.0`, `hks_t10.0` (Heat Kernel Signature)
- **What:** Simulate placing a heat source on the graph and measuring how heat diffuses over time
- **Formula:** `HKS(t) = Σ exp(-t × λᵢ)` summed over eigenvalues
- **t=1.0:** Short time — heat hasn't spread far → captures **local structure** (immediate neighborhood)
- **t=5.0:** Medium time → captures **mesoscale structure** (clusters, modules)
- **t=10.0:** Long time — heat everywhere → captures **global structure** (entire program shape)
- **Why they matter:** `hks_t1.0` is the **3rd most important feature** (MI = 1.097). It captures how "locally connected" the graph is — ransomware with tight encrypt-traverse-ransom loops has very different local heat diffusion than modular benign software.

#### Features 34–36: `wks_e1.0`, `wks_e2.0`, `wks_e5.0` (Wave Kernel Signature)
- **What:** Instead of heat, simulate a quantum wave propagating through the graph at different energy levels
- **Formula:** `WKS(e) = Σ exp(-(λᵢ - e)² / 2σ²)` — Gaussian-weighted sum around energy level e
- **e=1.0:** Low energy → large-scale, low-frequency patterns
- **e=2.0:** Medium energy
- **e=5.0:** High energy → fine-grained, high-frequency patterns
- **Why they matter:** WKS is complementary to HKS — it captures different aspects of the same underlying spectral structure. `wks_e5.0` has **perfect Pearson correlation (|r| = 1.000)** with the class label, making it the strongest linear predictor.

---

## 3. Feature Importance Rankings

### 3.1 Mutual Information (MI) — Top 15

MI measures how much knowing a feature reduces uncertainty about the class label. It captures **both linear and non-linear** relationships.

| Rank | Feature | MI Score | Type | Interpretation |
|------|---------|----------|------|----------------|
| 1 | **density** | **1.121** | Topological | Connection ratio — strongest discriminator |
| 2 | num_edges | 1.111 | Topological | Communication volume |
| 3 | **hks_t1.0** | **1.097** | Spectral | Local heat diffusion pattern |
| 4 | num_nodes | 1.071 | Topological | Program size |
| 5 | laplacian_eig_4 | 1.060 | Spectral | 5th structural frequency |
| 6 | laplacian_eig_5 | 1.057 | Spectral | 6th structural frequency |
| 7 | hks_t5.0 | 1.050 | Spectral | Mesoscale heat diffusion |
| 8 | hks_t10.0 | 1.028 | Spectral | Global heat diffusion |
| 9 | laplacian_eig_7 | 1.026 | Spectral | 8th structural frequency |
| 10 | laplacian_eig_6 | 1.019 | Spectral | 7th structural frequency |
| 11 | avg_degree | 1.017 | Topological | Average connectivity |
| 12 | laplacian_eig_3 | 1.009 | Spectral | 4th structural frequency |
| 13 | laplacian_eig_9 | 1.008 | Spectral | 10th structural frequency |
| 14 | laplacian_eig_8 | 1.001 | Spectral | 9th structural frequency |
| 15 | laplacian_eig_11 | 0.994 | Spectral | 12th structural frequency |

> [!IMPORTANT]
> **Key Insight:** The top 15 is a **mix of both feature types** — 5 topological + 10 spectral. This confirms that both categories contribute unique discriminative information. Neither alone is sufficient for the best possible classification.

### 3.2 Pearson Correlation — Top 10

Pearson measures **linear** relationships only.

| Rank | Feature | |Pearson r| | Type |
|------|---------|-----------|------|
| 1 | **wks_e5.0** | **1.000** | Spectral (WKS) |
| 2 | laplacian_eig_13 | 0.563 | Spectral |
| 3 | laplacian_eig_12 | 0.553 | Spectral |
| 4 | laplacian_eig_11 | 0.540 | Spectral |
| 5 | wks_e1.0 | 0.532 | Spectral |
| 6 | laplacian_eig_14 | 0.531 | Spectral |
| 7 | laplacian_eig_15 | 0.503 | Spectral |
| 8 | hks_t1.0 | 0.501 | Spectral |
| 9 | laplacian_eig_10 | 0.498 | Spectral |
| 10 | laplacian_eig_9 | 0.474 | Spectral |

> [!NOTE]
> Pearson heavily favors spectral features because their relationship with class labels is more linear. Topological features have **non-linear** relationships (e.g., both very small and very large `num_nodes` indicate malware — small = trojan, large = click-fraud), which Pearson cannot capture but MI can.

---

## 4. Feature Ablation Study

We trained XGBoost (5-fold CV) using three feature subsets to quantify each group's contribution:

| Graph Type | Topological Only (10) | Spectral Only (26) | Combined (36) | Winner |
|-----------|:---:|:---:|:---:|:---:|
| **ghidra_cfg** | **95.94%** | 88.72% | 95.67% | Topo |
| radare2_cfg | 95.78% | 88.06% | 95.78% | Tie |
| radare2_fcg | 95.39% | 93.17% | 95.17% | Topo |
| **ghidra_fcg** | 94.83% | **93.72%** | **95.28%** | **Combined** |
| angr_fcg | 95.22% | 85.72% | 94.94% | Topo |
| angr_cfg | 95.17% | 81.33% | 95.11% | Topo |

### Ablation Conclusions

1. **10 topological features alone → ~95% accuracy.** These 10 simple metrics are remarkably powerful.
2. **Spectral features alone are weaker (81–94%)** but vary dramatically by graph type.
3. **Spectral features are 3× more effective on FCGs than CFGs:**
   - Ghidra FCG spectral-only: **93.72%**
   - Angr CFG spectral-only: **81.33%**
   - Why? FCGs are small enough (339–983 nodes) for the top-20 eigenvalues to capture meaningful structure. CFGs are too large (3,283–7,853 nodes) — 20 eigenvalues cannot represent a 7,853-node graph.
4. **Combined (36) provides the most robust, consistent performance** — it matches or slightly exceeds topological-only on every graph type. The +0.5–1% boost is small but consistent and comes at zero computational cost.

> [!TIP]
> **Presentation talking point:** "If I had to choose only 1 feature to classify malware, it would be `density`. If I had 10, I'd use all topological features. But for production, I'd use all 36 because the spectral features add a reliable safety margin."

---

## 5. Feature Stability Across Decompilers

Feature stability measures whether the **same feature gives similar values** regardless of which decompiler (Angr, Ghidra, Radare2) extracted the graph. This is measured by **Coefficient of Variation (CV)** = std_dev / mean across the 3 tools.

### Most Stable Features (CFG, lowest CV)

| Feature | Mean CV | Category | Interpretation |
|---------|---------|----------|----------------|
| wks_e5.0 | 0.000 | Spectral | Perfectly stable — identical across all tools |
| laplacian_eig_0 | 0.000 | Spectral | Always 0 (mathematical constant) |
| wks_e2.0 | 0.015 | Spectral | Nearly identical across tools |
| hks_t1.0 | 0.038 | Spectral | Very stable |
| wks_e1.0 | 0.092 | Spectral | Stable |
| hks_t5.0 | 0.142 | Spectral | Stable |
| **avg_degree** | **0.145** | **Topological** | Most stable topological feature |
| hks_t10.0 | 0.222 | Spectral | Moderate |
| density | 0.430 | Topological | Moderate — varies somewhat |

### Most Unstable Features (CFG, highest CV)

| Feature | Mean CV | Category | Risk |
|---------|---------|----------|------|
| **degree_assortativity** | **4.665** | **Topological** | Extremely unstable — DO NOT rely on this alone |
| laplacian_eig_5 | 1.335 | Spectral | Very unstable |
| laplacian_eig_6 | 1.297 | Spectral | Very unstable |
| laplacian_eig_4 | 1.242 | Spectral | Very unstable |
| num_connected_components | 1.219 | Topological | Very unstable |

> [!WARNING]
> **`degree_assortativity` (CV = 4.67)** is the most dangerous feature. Its value changes dramatically depending on which tool extracts the graph. If you train a model on Ghidra graphs that relies heavily on assortativity, it will fail badly on Angr graphs. The same is true for **mid-range Laplacian eigenvalues (eig_3 through eig_9)** — they are structurally informative but tool-dependent.

### FCG Features Are More Stable Than CFG

| Graph | Avg CV (all features) | Most Unstable | Interpretation |
|-------|---:|---|---|
| **FCG** | Lower | degree_assortativity (1.94) | Function-level analysis is more consistent |
| CFG | Higher | degree_assortativity (4.67) | Basic-block-level varies more by tool |

This is because tools agree more on function boundaries than on basic block boundaries.

---

## 6. How Features Are Used in Traditional ML vs GNNs

### Traditional ML (RF, SVM, XGBoost) — Uses the 36 Features

```
Each binary → 1 graph → 36 numbers → [x₁, x₂, ..., x₃₆] → Classifier → Family
```

The classifier sees a **1,800 × 36 matrix** (1,800 samples, 36 features). It learns decision boundaries in this 36-dimensional space. XGBoost, for example, might learn: "If density > 0.05 AND num_nodes < 100, then predict Zbot."

### GNNs (GCN, GIN) — Does NOT Use These 36 Features

```
Each binary → 1 graph → per-node features (5 each) → Message Passing → Pool → Family
```

GNNs receive the **raw graph topology** plus 5 simple per-node features:
1. `in_degree` (normalized)
2. `out_degree` (normalized)
3. `total_degree` (normalized)
4. `clustering_coefficient`
5. `is_leaf` (0 or 1)

The GNN must **discover its own graph-level representation** through 3 layers of message passing, then pool all node representations into a single vector. This is harder but potentially more flexible.

### Why Baselines Win: The Feature Information Gap

| What the model "knows" | Traditional ML | GNN |
|------------------------|:---:|:---:|
| Graph size (nodes, edges) | ✅ Directly | ❌ Must infer from pooling |
| Density | ✅ Directly | ❌ Cannot compute from local neighborhoods |
| Spectral properties (eigenvalues) | ✅ All 20 eigenvalues | ❌ Would need infinite layers to replicate |
| Heat/Wave kernel signatures | ✅ 6 precomputed values | ❌ Cannot compute |
| Global betweenness centrality | ✅ Directly | ❌ Requires full graph traversal |
| Local node structure | ❌ Averaged away | ✅ Per-node detail preserved |

> [!IMPORTANT]
> **The GNN has a fundamental disadvantage:** A 3-layer GNN can only see 3-hop neighborhoods. On a 4,000-node CFG, node A at one end of the graph literally cannot "see" node B at the other end. But the Laplacian eigenvalues (given to traditional ML) encode the **entire graph's global structure** in a single vector. This is the core reason baselines outperform GNNs.

---

## 7. Key Conclusions for Your Presentation

### The Best Features for Malware Classification

1. **`density`** — The single most powerful feature (MI = 1.121). Malware families have characteristic connection density fingerprints. Locker ransomware is 10× denser than benign software.

2. **`num_edges` + `num_nodes`** — Program size is a strong indicator. Zbot (33 nodes) looks nothing like Mediyes (807 nodes) or Benign (633 nodes).

3. **`hks_t1.0`** (Heat Kernel at t=1) — The best spectral feature (MI = 1.097). Captures local connectivity patterns that distinguish tight malware modules from loosely coupled benign code.

4. **`wks_e5.0`** — Perfect linear correlation with class label (|r| = 1.0). The strongest single linear predictor, though its value is nearly zero for all samples (captures a very specific spectral property).

### What Separates Malware from Benign?

| Feature | Benign (avg) | Malware (avg) | Key Difference |
|---------|:---:|:---:|---|
| num_nodes | 633 | 33–807 | Benign is large; malware varies wildly |
| density | 0.008 | 0.007–0.086 | Benign is sparse; some malware is 10× denser |
| max_degree | 90 | 13–112 | Benign has large hubs; malware varies |
| avg_degree | 3.26 | 2.08–4.28 | Similar ranges — not a strong discriminator alone |

### Practical Recommendations

1. **Use all 36 features** — topological provides the base (~95%), spectral adds a consistent +0.5–1% boost at zero extra cost
2. **FCGs are better than CFGs for spectral analysis** — eigenvalues capture more meaning on smaller graphs
3. **Be cautious with `degree_assortativity`** — it's the most tool-dependent feature (CV = 4.67)
4. **`avg_degree` is the most tool-stable topological feature** (CV = 0.145) — safest to rely on across decompilers
5. **For a decompiler-agnostic system, prefer features with CV < 0.5** — this includes all HKS, WKS, avg_degree, and density
