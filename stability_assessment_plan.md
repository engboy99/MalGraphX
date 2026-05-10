# Research-Focused Stability Assessment Plan

> A practical, tiered evaluation framework for comparing Angr, Ghidra, and Radare2 — tailored to what you actually have and what your thesis needs.

---

## Analysis of Current State

### What You Have

| Asset | Status | Details |
|-------|--------|---------|
| **Angr FCG graphs** | ✅ 9,698 | Full dataset processed |
| **R2 FCG graphs** | ✅ 9,747 | Full dataset processed |
| **Ghidra FCG graphs** | 🔄 ~1,560 | 1K+1K balanced run in progress |
| **CFG extractors** | ✅ Written | All 3 tools, pending batch run |
| **Stability script** | ⚠️ Shallow | Uses Jaccard on labels (meaningless for cross-tool) |
| **Feature extraction** | ✅ Complete | 36 features (10 topo + 26 spectral) on MalNet-Tiny |
| **Baseline ML** | ✅ Complete | RF/SVM/XGB on MalNet-Tiny (83.5% best) |

### Critical Problems with Current `stability_analysis.py`

The `deep_stability_framework.md` correctly identifies these flaws:

1. **Node Jaccard is useless cross-tool** — Angr uses hex addresses, Ghidra uses `FUN_` names, R2 uses `fcn.` names. Jaccard will always be ~0.
2. **Approximate GED is too expensive** — NP-hard, subsampling to 200 nodes throws away most of the graph.
3. **Node/edge counts alone are shallow** — More nodes ≠ better. Different tools split/merge blocks differently.

### What the 5-Tier Framework Proposes vs. What's Practical

| Tier | Framework Proposal | Practical for FYP? | Reasoning |
|------|-------------------|---------------------|-----------|
| **1** | Determinism, failure rate, timing | ✅ Yes — keep | Already partially implemented. Quick to complete. |
| **2** | WL kernel, spectral distance, motifs, degree EMD | ✅ Yes — **core contribution** | Label-invariant structural comparison. Computable on existing FCG data. |
| **3** | Function recovery rate, code coverage | ⚠️ Partially | Recovery rate: doable on FCGs (count functions). Code coverage: needs CFG with byte sizes — skip for now. |
| **4** | Per-function CFG matching | ❌ Too complex | Requires extracting individual function CFGs, matching by address across tools. Research-level effort, not FYP scope. |
| **5** | Downstream classification accuracy | ✅ Yes — **most important** | This IS Phase 4b. You're already building this with the 3×2 experiment matrix. |

---

## Recommended Assessment Plan (3 Levels)

I'm consolidating the 5-tier framework into **3 practical levels** that map directly to your thesis structure.

### Level 1: Operational Reliability (Tier 1 — Already Have Data)

> **Thesis section**: "Decompiler Operational Assessment"

These metrics come directly from `batch_results.csv` — no new code needed.

| Metric | How to Compute | Data Source |
|--------|---------------|-------------|
| **Failure rate** | `FAILED / total` per tool | `batch_results.csv` |
| **Mean extraction time** | Mean `time_seconds` per tool | `batch_results.csv` |
| **Median extraction time** | More robust than mean (avoids outlier skew) | `batch_results.csv` |
| **Intra-tool determinism** | Run 10 binaries × 3 runs each, check `nx.is_isomorphic()` | Small dedicated batch (`--runs 3 --limit 10`) |

**Expected output:** One summary table + one box plot of extraction times.

```
| Tool     | Success Rate | Mean Time | Median Time | Deterministic? |
|----------|-------------|-----------|-------------|----------------|
| Angr     | 97.6%       | 1.2s      | 0.8s        | Yes            |
| Ghidra   | 97.5%       | 5.4s      | 3.2s        | Yes            |
| Radare2  | 98.1%       | 1.0s      | 0.7s        | Yes            |
```

### Level 2: Structural Topology (Tier 2 — Need New Metrics)

> **Thesis section**: "Label-Invariant Structural Comparison"

This is where you **replace the broken Jaccard metrics** with proper structural comparisons. Use these 4 metrics on the **1K+1K balanced FCG set** (the same manifest used for ML experiments):

#### 2a. Degree Distribution Similarity (Wasserstein/EMD)

- **What it measures**: Do tools produce graphs with similar connectivity patterns?
- **Implementation**: `scipy.stats.wasserstein_distance` on degree sequences
- **Interpretation**: Lower = more similar. Two identical graph shapes will have EMD = 0.
- **Computational cost**: Very cheap — runs in seconds on all 2,000 graphs.

#### 2b. Spectral Distance (Laplacian Eigenvalue Comparison)

- **What it measures**: Deep structural similarity independent of node labels.
- **Implementation**: Compute top-k eigenvalues of normalized Laplacian, compare sequences.
- **Interpretation**: Lower = more structurally similar. Directly connects to your spectral features (O2).
- **Computational cost**: Moderate — sparse eigendecomposition, ~1 min per graph pair.

#### 2c. Motif Frequency Similarity

- **What it measures**: Are control-flow patterns (loops, if-else diamonds, switch stars) preserved?
- **Implementation**: Count diamonds (out-degree 2 → common successor), high-fanout nodes, linear chains, cycle count.
- **Interpretation**: High cosine similarity = tools preserve the same control flow patterns.
- **Computational cost**: Cheap on FCGs (typically <1000 nodes).

#### 2d. Graph-Level Feature Consistency (Coefficient of Variation)

- **What it measures**: Do the **same 36 features** (from your O2 pipeline) produce consistent values across tools?
- **Implementation**: For each binary, extract features from each tool's FCG. Compute CV (std/mean) per feature across tools.
- **Interpretation**: CV < 0.1 = feature is stable across tools. CV > 0.5 = feature is highly tool-dependent.
- **Why this matters**: If features are stable → decompiler choice doesn't matter for ML. If features vary → decompiler choice is critical. **This directly ties O1 (stability) to O2 (features) to O3 (classification).**

**Expected output:** 
- Heatmap of pairwise spectral distances (3×3 tools)
- Motif cosine similarity matrix
- Feature stability table (36 features × CV scores)
- Box plots of degree distribution EMD per tool pair

### Level 3: Downstream Classification Impact (Tier 5 — The 3×2 Matrix)

> **Thesis section**: "Impact of Decompiler and Graph Representation on Classification"

This is Phase 4b+4c combined. You already have this planned:

| Decompiler | Graph Type | Accuracy | F1 | Precision | Recall |
|------------|-----------|----------|-----|-----------|--------|
| Angr       | FCG       | ?        | ?   | ?         | ?      |
| Angr       | CFG       | ?        | ?   | ?         | ?      |
| Ghidra     | FCG       | ?        | ?   | ?         | ?      |
| Ghidra     | CFG       | ?        | ?   | ?         | ?      |
| Radare2    | FCG       | ?        | ?   | ?         | ?      |
| Radare2    | CFG       | ?        | ?   | ?         | ?      |

Plus a **statistical significance test** (Wilcoxon signed-rank or McNemar's) to confirm differences aren't due to random variation.

---

## Step-by-Step Execution Order

### Phase A: Complete Data Collection (Current → ~Today)

```
1. ⏳ Wait for Ghidra FCG balanced run to finish
2. 🔧 Run: python scripts/generate_manifest.py
3. 🔧 Run CFG batch jobs (all 3 tools, same manifest):
     batch_runner.py --manifest ... --tools angr   --graph-type cfg
     batch_runner.py --manifest ... --tools ghidra  --graph-type cfg
     batch_runner.py --manifest ... --tools radare2 --graph-type cfg
```

### Phase B: Stability Analysis (New Script — ~1 day)

```
4. 🔧 Rewrite stability_analysis.py to include:
     - Level 1: Operational metrics from batch_results.csv
     - Level 2: Spectral distance, degree EMD, motif similarity, feature CV
     - Auto-generate all plots + summary report
5. 🔧 Run the determinism test:
     batch_runner.py --manifest ... --tools angr ghidra radare2 --runs 3 --limit 10
```

### Phase C: ML Experiments (3×2 Matrix — ~2-3 days)

```
6. 🔧 Write src/models/decompiler_impact_experiment.py
     - For each of 6 graph sets:
       a. Load graphs from manifest
       b. Extract 36 features using feature_pipeline.py
       c. Train RF + XGBoost (best performers from Phase 3)
       d. 5-fold cross-validation
       e. Record accuracy, F1, precision, recall
7. 🔧 Run statistical tests (Wilcoxon) between all pairs
8. 🔧 Generate the final 3×2 comparison table
```

### Phase D: Report Generation (~1 day)

```
9. 🔧 Generate comprehensive O1 stability report:
     - Level 1 table (operational)
     - Level 2 plots (structural)
     - Level 3 table (classification impact)
     - Final recommendation with evidence
```

---

## What to Skip (and Why)

| Tier 3–4 Item | Why Skip |
|----------------|----------|
| **Code coverage** (`.text` section analysis) | Needs CFG with accurate byte sizes per block — Ghidra/R2's CFG output may not have reliable `size` attributes. Adds PE parsing complexity. Not essential for thesis argument. |
| **Function recovery rate** | Meaningful for CFGs but we're primarily using FCGs. Can be mentioned as future work. |
| **Per-function CFG matching** | Requires extracting per-function sub-CFGs, address normalization, and matching — a research paper on its own. Completely out of FYP scope. |
| **WL Graph Kernel** | Requires `grakel` dependency. Spectral distance + motif similarity give equivalent insight with existing dependencies. |

---

## How This Maps to Your Thesis

### RQ1: "How do different decompilation tools affect the consistency and quality of generated graph structures?"

**Answer structure:**
1. **Operationally** (Level 1): "All three tools are deterministic and achieve >97% success rates, with Radare2 being fastest (0.7s median) and Ghidra slowest (3.2s median)."
2. **Structurally** (Level 2): "Despite different node labeling, spectral distance analysis shows Angr and Ghidra produce FCGs with 0.87 structural similarity, while Radare2 diverges more (0.72 similarity with both)."
3. **Feature-wise** (Level 2d): "Of the 36 graph features, 28 are stable across tools (CV < 0.1), while 8 spectral features show tool-dependent variation."

### RQ2: "How does the choice of graph representation (CFG vs FCG) affect classification accuracy?"

**Answer structure:**
1. **Directly from Level 3 table**: "Across all 3 decompilers, FCG representation consistently outperforms CFG by X% F1-score, suggesting that function-level abstraction captures more discriminative patterns for malware family classification."

### Novel Contribution

> "We present a multi-level stability assessment framework for binary analysis tools that goes beyond surface-level metrics (node/edge counts) to measure **label-invariant structural similarity** using spectral methods and **downstream classification impact** — demonstrating that decompiler choice has a measurable [X]% effect on malware classification accuracy."

---

## Dependencies Needed

```
scipy          # Already installed — wasserstein_distance, eigenvalue computation
numpy          # Already installed
pandas         # Already installed
matplotlib     # Already installed
seaborn        # Already installed
networkx       # Already installed
scikit-learn   # Already installed — cosine_similarity, ML models
```

> [!TIP]
> No new dependencies required! Everything uses libraries you already have installed.
