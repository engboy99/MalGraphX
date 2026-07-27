# Phase 1 Report — Decompiler Comparison (Objective 1)

**Research question:** Which decompiler — angr, Ghidra, or radare2 — produces the most stable and useful graph representations for malware classification?

**Dataset:** 1,674 PE binaries, 6 balanced classes (Benign + 5 MALICIA-derived malware families), 279 samples/class.

---

## 1. End-to-End Pipeline

```
Raw PE binaries (figshare / MALICIA-derived corpus)
        │
        ▼
Extraction — angr, Ghidra, radare2 × {CFG, FCG}   (batch_runner.py, 300s/binary timeout)
        │
        ▼
WL-hash clustering + cluster-aware balanced sampling   (build_balanced_manifest.py)
        │
        ▼
Shared 5×5 StratifiedGroupKFold CV folds   (make_cv_folds.py — identical folds for every tool)
        │
        ├──► E1: Stability analysis (cross-tool graph agreement)
        ├──► O2: Feature engineering (36 features) ──► E2: Traditional ML (RF / SVM / XGBoost)
        ├──► E3: GNN classification (GCN / GIN, 5 seeds)
        ├──► E4: Cross-decompiler transfer (train on A, test on B)
        └──► E5: Dedup / leakage audit
        │
        ▼
Statistical validation (Friedman / Nemenyi / Holm)
        │
        ▼
Weighted multi-criteria decision matrix ──► Final verdict: Ghidra
```

---

## 2. Dataset Construction

**Methodology:** Binaries are kept only if all 3 tools × 2 graph types (6 combinations) extract successfully. Near-duplicate malware graphs are grouped into structural clusters using a Weisfeiler-Lehman graph hash on the angr FCG. Every cluster is kept intact within a single split (train **or** test, never both), and every class is capped at the size of the smallest family, giving a balanced, leakage-safe dataset.

| Family | All-6-complete | Unique structures | Selected | Duplicate rate |
|---|---|---|---|---|
| Benign | 831 | 795 | 279 | 4.3% |
| Locker | 279 | 166 | 279 *(binding)* | 40.5% |
| Mediyes | 441 | 191 | 279 | 56.7% |
| Winwebsec | 300 | 244 | 279 | 18.7% |
| Zbot | 290 | 211 | 279 | 27.2% |
| Zeroaccess | 300 | 286 | 279 | 4.7% |

**Total: 1,674 binaries, 1,370 unique structural clusters.**

---

## 3. Experiment 1 — Decompiler Stability (RQ1)

**Methodology:** For every binary, the graph produced by each pair of tools is compared using Jaccard similarity (node/edge/address overlap), degree-distribution distance, spectral distance, and motif cosine similarity. All node identities are normalized to a common address format before comparison.

**Results:**

| Metric | angr↔ghidra | angr↔radare2 | ghidra↔radare2 |
|---|---|---|---|
| CFG Node Jaccard | 0.381 | 0.364 | **0.727** |
| CFG Edge Jaccard | 0.217 | 0.179 | **0.598** |
| CFG Motif cosine | 0.861 | 0.854 | **0.950** |
| FCG Node Jaccard | 0.263 | 0.142 | **0.325** |
| FCG Edge Jaccard | 0.154 | 0.123 | **0.231** |

**Finding:** Cross-tool agreement is low overall (12–60% edge agreement); Ghidra and radare2 consistently agree with each other far more than either agrees with angr, which is the structural outlier.

| CFG agreement heatmap | FCG agreement heatmap |
|---|---|
| ![CFG Jaccard heatmap](../results/stability_report_cfg_v2/heatmap_jaccard.png) | ![FCG Jaccard heatmap](../results/stability_report_fcg_v2/heatmap_jaccard.png) |

---

## 4. Feature Engineering (Objective 2, reused for E2)

**Methodology:** Each graph is summarized into 36 features — 10 topological (node/edge counts, density, degree statistics, clustering, cycles, centrality) and 26 spectral (20 Laplacian eigenvalues + Heat/Wave Kernel Signatures). Feature usefulness is ranked by Mutual Information, and an ablation study (XGBoost, 5-fold CV) compares topological-only vs. spectral-only vs. combined feature sets.

**Results (ablation accuracy):**

| Graph type | Topological only | Spectral only | Combined |
|---|---|---|---|
| angr_cfg | 0.935 | 0.747 | 0.933 |
| angr_fcg | 0.941 | 0.779 | 0.939 |
| ghidra_cfg | 0.951 | 0.851 | 0.953 |
| **ghidra_fcg** | 0.942 | 0.910 | **0.952** |
| radare2_cfg | 0.947 | 0.832 | 0.943 |
| radare2_fcg | 0.940 | 0.909 | 0.938 |

**Finding:** Topological features alone already carry almost all the discriminative signal (94–95%); spectral features add little on top.

![Top features by Mutual Information — ghidra_fcg](../results/feature_report_pe_v2/feature_importance_barplot_ghidra_fcg.png)

---

## 5. Experiment 2 — Traditional ML Classification (RQ2a)

**Methodology:** Random Forest, SVM, and XGBoost trained on the 36 features using 5×5 repeated StratifiedGroupKFold (25 matched folds per cell, identical folds across all 3 tools). Hyperparameters were selected once by a **pooled search** (`src/models/tune_baselines.py`): each candidate was scored on all 6 decompiler/graph-type matrices and the best *average* was frozen for every tool, so no decompiler benefits from more tuning effort than another. The search ran on a separate seed-999 split, never on the 25 reporting folds.

**Results (macro-F1, mean ± std across 25 folds):**

| Model | Best graph type | F1 |
|---|---|---|
| **Random Forest** | ghidra_cfg | **0.930 ± 0.015** |
| XGBoost | ghidra_cfg | 0.929 ± 0.015 |
| Random Forest | ghidra_fcg | 0.924 ± 0.013 |
| SVM | ghidra_cfg | 0.868 ± 0.020 |

**Finding:** Ghidra gives the best score for every baseline model, and wins 5 of the 6 model × graph-type cells — the exception is SVM/fcg, where radare2 edges it by 0.002 (statistically indistinguishable, Nemenyi p = 0.96). Random Forest/XGBoost (0.90–0.93) still edge out the best GNN (0.907 after tuning) at this dataset scale, though the margin narrowed to ~0.02.

---

## 6. Experiment 3 — GNN Classification (RQ2b)

**Methodology:** GCN and GIN, trained on raw graphs with 5 topology-derived node features, across 3 tools × 2 graph types × 5 random seeds (60 runs total), group-aware 70/15/15 split. Architecture hyperparameters were tuned per model family by a pooled, leakage-safe search (`tune_gnn.py`; validation macro-F1, tuning seeds 100–102 disjoint from the reporting seeds, ≥3-seed averaging): **GCN hidden=256/layers=4, GIN hidden=128/layers=3** (both lr=1e-3).

**Results (macro-F1, mean ± std over 5 seeds):**

| Model | Tool | Graph | F1 |
|---|---|---|---|
| **GIN** | **ghidra** | **fcg** | **0.907 ± 0.018** |
| GIN | radare2 | cfg | 0.878 ± 0.025 |
| GIN | ghidra | cfg | 0.863 ± 0.033 |
| GIN | angr | cfg | 0.751 ± 0.069 |
| GCN | ghidra | cfg | 0.740 ± 0.068 |
| GCN | angr | cfg | 0.469 ± 0.074 |

**Finding:** GIN outperforms GCN on every combination; angr is the weakest tool under every model. Tuning lifted the best cell from 0.887 ± 0.047 to 0.907 ± 0.018 (higher and tighter); GCN gains capacity but stays noisy (±0.07) and ~0.16 below GIN on average.

![GNN F1 across all 6 graph types](../results/rigor/report_figures/gnn_f1_by_combo.png)

---

## 7. Experiment 4 — Cross-Decompiler Transfer (RQ4)

**Methodology:** A GNN trained on tool A's training graphs is tested, without retraining, on tool B's version of the identical test binaries — repeated for every tool pair.

**Results:** transfer performance collapses relative to self-performance in almost every case, except between Ghidra and radare2 (the two structurally closest tools), which retain partial transferability.

![Cross-decompiler transfer heatmap — GIN, FCG](../results/rigor/report_figures/transfer_heatmap_gin_fcg.png)

**Finding:** A trained model is effectively locked to its extraction tool; swapping decompilers requires retraining. *(These transfer matrices use the pre-tuning architecture; the collapse pattern is architecture-robust, but the cells should be regenerated on the tuned config for the final report.)*

---

## 8. Experiment 5 — Deduplication & Leakage Audit

**Methodology:** Verify that no structural cluster spans a train/test fold boundary, and compare scores computed on the full test set vs. a deduplicated version of it.

**Results:** Leakage audit — **PASS**. GNN scores were identical between full and deduplicated test sets; baseline ML scores differed by at most 0.010. The reported numbers are not inflated by near-duplicate samples.

---

## 9. Statistical Validation

**Methodology:** Friedman test (do the 3 tools differ across matched folds/seeds?) → Nemenyi post-hoc test (which pairs differ) → Holm correction (adjusts for running 10 tests at once).

| Comparison | p-value | Winner |
|---|---|---|
| Random Forest / cfg | 5.4×10⁻⁷ | **ghidra** |
| SVM / cfg | 1.2×10⁻⁷ | **ghidra** |
| XGBoost / cfg | 1.8×10⁻⁵ | **ghidra** |
| GIN / fcg | 0.015 | **ghidra** |
| GIN / cfg | 0.022 | radare2 |
| SVM / fcg | 4.8×10⁻⁷ | radare2 |

**Finding:** Ghidra wins 7 of 10 significance tests, radare2 wins 2, 1 is inconclusive. Angr never wins a single test. (Tuning turned the GCN/fcg cell significant for ghidra.)

---

## 10. Final Verdict — Weighted Multi-Criteria Decision Matrix

**Methodology:** Each tool is scored on 7 criteria (GNN F1, baseline F1, transfer, stability, failure rate, extraction time, graph richness), min-max normalized and combined using pre-registered weights. Robustness confirmed under equal weighting and 14 individual ±50% weight perturbations (0 rank flips).

| Tool | Weighted score | Rank |
|---|---|---|
| **Ghidra** | **0.793** | 1st |
| radare2 | 0.639 | 2nd |
| angr | 0.125 | 3rd |

![Final decision matrix scores](../results/rigor/report_figures/decision_matrix_scores.png)

---

## 11. Conclusion

**Ghidra is the recommended decompiler** for this framework — top weighted score, rank-stable under all sensitivity checks, and statistically best in the majority of significance tests. Best overall configuration: **GIN + Ghidra + FCG (macro-F1 0.907 ± 0.018)** after per-model hyperparameter tuning. Traditional ML on handcrafted features (Random Forest, 0.930) still edges out GNNs at this dataset scale, by a narrower ~0.02 margin. Decompiler choice materially changes both the extracted graph and the trained model's portability.

---

## 12. Limitations

- GNN significance tests are based on 5 seeds (lower statistical power than the 25-fold baseline tests).
- Cross-decompiler transfer matrices use a single seed.
- 3 of 7 decision-matrix criteria (failure rate, extraction time, richness) had no comparable data and were scored neutral for all tools.
- Dataset spans one corpus era (MALICIA-derived, ~2012); results may not generalize to modern malware.
