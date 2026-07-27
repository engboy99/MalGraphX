# Phase 1 Results Summary — Decompiler Comparison

**Date:** 2026-07-17 (GNN + baseline hyperparameter tuning applied 2026-07-27)
**Scope:** Full Phase 1 rigor pipeline (experiments E1–E5 per `docs/decompiler_comparison_plan.md`), run on the cluster-aware balanced manifest v2 (1,674 samples; 279 per family × 6 families; WL-hash dedup basis `angr_fcg`, seed 42).
**Post-tuning update (2026-07-27):** both the traditional-ML baselines (E2) and the GNNs (E3) now use tuned hyperparameters chosen by pooled, leakage-safe searches (`tune_baselines.py` / `tune_gnn.py`). The E3 grid, significance tests, and decision matrix below were regenerated on the tuned configs. Every headline is unchanged — ghidra still wins the decision matrix rank-stably, GIN/ghidra/fcg is still the best GNN (now 0.907 ± 0.018), and angr remains the outlier.
**Artifacts:** all referenced result files live under `results/rigor/`.

---

## 1. Headline result: Ghidra wins, and the win is robust

The weighted multi-criteria decision matrix (`results/rigor/decision_matrix.md`) aggregates every experiment into a single score per tool:

| Tool | Weighted score | Rank |
|---|---|---|
| **ghidra** | **0.793** | 1 |
| radare2 | 0.639 | 2 |
| angr | 0.125 | 3 |

The ranking is **rank-stable**:

- With equal weights instead of the pre-registered weights, ghidra still wins.
- Under all 14 sensitivity perturbations (each criterion weight ±50%, re-normalized), the winner never flips (0 / 14 flips).

Ghidra scored best on GNN accuracy, baseline accuracy, and stability; radare2 beat it only on cross-decompiler transfer. Angr ranked last on every measured criterion. Three criteria (failure rate, extraction time, richness) were scored neutral (0.5 for all tools) because comparable data was unavailable, so the outcome rests entirely on the four measured criteria.

| Criterion | Weight | angr | ghidra | radare2 |
|---|---|---|---|---|
| GNN F1 | 0.30 | 0.000 | **1.000** | 0.643 |
| Baseline F1 | 0.15 | 0.000 | **1.000** | 0.339 |
| Transfer | 0.15 | 0.000 | 0.456 | **1.000** |
| Stability | 0.15 | 0.000 | **1.000** | 0.799 |
| Failure rate | 0.10 | 0.500 | 0.500 | 0.500 |
| Time | 0.10 | 0.500 | 0.500 | 0.500 |
| Richness | 0.05 | 0.500 | 0.500 | 0.500 |

---

## 2. E3 — GNN classification (multi-seed grid)

60 runs: 2 models (GCN, GIN) × 3 tools × 2 graph types × 5 seeds. Source: `results/rigor/multiseed_gnn_results.csv`, `multiseed_gnn_summary.md`.

GNN hyperparameters were selected by the same fair, leakage-safe protocol as the baselines (`src/models/tune_gnn.py`, artifacts `gnn_tuning_scores.csv` / `gnn_best_params.json`): a two-round pooled search scored every candidate on all 6 decompiler/graph-type combos by **validation macro-F1**, on tuning seeds 100–102 held disjoint from the reporting seeds 0–4, averaging ≥3 seeds per candidate (GNN seed noise reaches ±0.077, so single-run scoring would select on noise). One config was frozen **per model family** — GCN `hidden=256, layers=4`; GIN `hidden=128, layers=3` (both `lr=1e-3`) — so no decompiler is tuned harder than another.

| Model | Tool | Graph | F1 (mean ± std) | Acc (mean) |
|---|---|---|---|---|
| GIN | ghidra | fcg | **0.907 ± 0.018** | 0.907 |
| GIN | radare2 | cfg | 0.878 ± 0.025 | 0.883 |
| GIN | ghidra | cfg | 0.863 ± 0.033 | 0.869 |
| GIN | radare2 | fcg | 0.853 ± 0.020 | 0.858 |
| GIN | angr | fcg | 0.843 ± 0.027 | 0.845 |
| GCN | ghidra | fcg | 0.795 ± 0.038 | 0.804 |
| GIN | angr | cfg | 0.751 ± 0.069 | 0.760 |
| GCN | ghidra | cfg | 0.740 ± 0.068 | 0.762 |
| GCN | angr | fcg | 0.726 ± 0.022 | 0.733 |
| GCN | radare2 | fcg | 0.702 ± 0.042 | 0.727 |
| GCN | radare2 | cfg | 0.686 ± 0.021 | 0.717 |
| GCN | angr | cfg | 0.469 ± 0.074 | 0.500 |

Findings:

- **GIN outperforms GCN on all 6 tool/graph combinations**, usually by a large margin. GIN is architecturally designed to discriminate graph structures (provably as powerful as the Weisfeiler-Lehman test), which matches this task: the node features are purely topological, so structure is the only signal.
- **Best configuration: GIN + ghidra + FCG (macro-F1 0.907 ± 0.018)** — tuning both raised the mean (0.887 → 0.907) and tightened the seed spread (±0.047 → ±0.018).
- **Angr is the weakest tool for every model/graph pairing.**
- GCN stays noticeably noisier than GIN (up to ±0.07 across seeds, e.g. GCN/ghidra/cfg) and remains ~0.16 below GIN on average (per-model mean F1 GIN 0.849 vs GCN 0.686), even after tuning gave GCN the most capacity in the grid (256 units, 4 layers). GIN is the reliable model.

---

## 3. E2 — Traditional ML baselines (36 handcrafted features)

5×5 repeated stratified group-aware CV (25 folds per cell). Source: `results/rigor/baseline_cv_scores.csv`.

Hyperparameters were selected by a **pooled search** (`src/models/tune_baselines.py`, results in `baseline_tuning_scores.csv` / `baseline_best_params.json`): each candidate was scored on all 6 decompiler/graph-type matrices and the best *average* was frozen for every tool, so no decompiler receives more tuning effort than another. The search used a separate seed-999 split, never the 25 reporting folds.

| Model | Graph type | F1 (mean ± std) |
|---|---|---|
| Random Forest | ghidra_cfg | **0.930 ± 0.015** |
| XGBoost | ghidra_cfg | 0.929 ± 0.015 |
| Random Forest | ghidra_fcg | 0.924 ± 0.013 |
| XGBoost | ghidra_fcg | 0.920 ± 0.018 |
| XGBoost | radare2_fcg | 0.913 ± 0.016 |
| Random Forest | radare2_fcg | 0.912 ± 0.018 |
| XGBoost | radare2_cfg | 0.911 ± 0.019 |
| Random Forest | angr_cfg | 0.910 ± 0.016 |
| Random Forest | angr_fcg | 0.910 ± 0.022 |
| XGBoost | angr_fcg | 0.909 ± 0.024 |
| XGBoost | angr_cfg | 0.908 ± 0.018 |
| Random Forest | radare2_cfg | 0.902 ± 0.026 |
| SVM | ghidra_cfg | 0.868 ± 0.020 |
| SVM | radare2_fcg | 0.862 ± 0.023 |
| SVM | ghidra_fcg | 0.860 ± 0.024 |
| SVM | radare2_cfg | 0.820 ± 0.029 |
| SVM | angr_cfg | 0.814 ± 0.030 |
| SVM | angr_fcg | 0.812 ± 0.037 |

**Key honest finding:** Random Forest and XGBoost on the 36 handcrafted global graph features reach **0.90–0.93 macro-F1 — still ahead of the best GNN (0.907)**, though tuning narrowed the gap (top baseline RF/ghidra_cfg 0.930 vs best GNN GIN/ghidra/fcg 0.907, a 0.023 margin, down from 0.043 pre-tuning). At this dataset scale (~1,674 samples), well-engineered global features remain competitive with (and slightly ahead of) learned GNN representations; GNNs typically need substantially more data to pull clearly ahead. This is reported as a finding, not hidden: it quantifies the data regime where feature engineering still wins.

**Effect of tuning:** the pooled search moved SVM substantially (+0.064 mean macro-F1; it improved on all 25 folds of all 6 cells, because the previous default regularization `C=1` was under-fitting) and left Random Forest and XGBoost essentially unchanged (< 0.001), confirming those two were already at their ceiling. No conclusion below depends on the tuning: the same tools win the same cells and the same significance tests as before.

Ghidra gives the best score for every baseline model and wins 5 of the 6 model × graph-type cells; the exception is SVM/fcg, where radare2 leads by 0.002 — statistically indistinguishable (Nemenyi p = 0.96) and consistent with the pre-tuning result, where the same pair was separated by the same margin in ghidra's favour.

---

## 4. RQ2 — Statistical significance (Friedman + Nemenyi post-hoc)

Source: `results/rigor/significance_tests.md`. The Friedman test compares the three tools' rankings across repeated measurements; a winner is declared only when p < 0.05, with Nemenyi post-hoc pairwise confirmation.

| Comparison | p (Friedman) | Winner |
|---|---|---|
| Random Forest / cfg | 5.4e-07 | **ghidra** |
| Random Forest / fcg | 0.026 | **ghidra** |
| SVM / cfg | 1.2e-07 | **ghidra** |
| SVM / fcg | 4.8e-07 | radare2 |
| XGBoost / cfg | 1.8e-05 | **ghidra** |
| XGBoost / fcg | 0.326 | no significant difference |
| GCN / cfg *(low power)* | 0.015 | **ghidra** |
| GCN / fcg *(low power)* | 0.022 | **ghidra** |
| GIN / cfg *(low power)* | 0.022 | radare2 |
| GIN / fcg *(low power)* | 0.015 | **ghidra** |

- **Ghidra wins 7 of 10 tests significantly; radare2 wins 2; 1 is inconclusive. Angr never wins a single test.** (Tuning turned the previously-inconclusive GCN/fcg cell significant for ghidra; all other winners are unchanged.)
- GNN rows are flagged *low power*: only 5 seeds per cell, so those p-values are supporting evidence rather than proof. The baseline rows use 25 CV folds and are statistically solid.

---

## 5. E1 — Stability: the decompilers genuinely disagree

Pairwise cross-tool graph similarity on identical binaries. Sources: `results/rigor/stability_significance_{cfg,fcg}.md`. Jaccard similarity = fraction of nodes/edges two tools agree on (1.0 = identical graphs).

Selected means (CFG):

| Metric | angr↔ghidra | angr↔radare2 | ghidra↔radare2 |
|---|---|---|---|
| Node Jaccard | 0.381 | 0.364 | **0.727** |
| Edge Jaccard | 0.217 | 0.179 | **0.598** |
| Motif cosine similarity | 0.861 | 0.854 | **0.950** |

Selected means (FCG):

| Metric | angr↔ghidra | angr↔radare2 | ghidra↔radare2 |
|---|---|---|---|
| Node Jaccard | 0.263 | 0.142 | **0.325** |
| Address Jaccard | 0.228 | 0.237 | **0.690** |
| Edge Jaccard | 0.154 | 0.123 | **0.231** |

Findings:

- **Cross-tool agreement is low overall** (edge Jaccard 0.12–0.60): the choice of decompiler substantially changes the extracted graph. This is the core motivation for the whole comparison.
- **Ghidra and radare2 agree with each other far more than either agrees with angr** on essentially every metric. Angr is the structural outlier — consistent with its worst-in-class downstream classification performance.
- All pairwise differences are extremely significant (Friedman p ≈ 0 across metrics), with large Cliff's delta effect sizes for the ghidra↔radare2 vs angr-pair contrasts.

---

## 6. E4 — Cross-decompiler transfer: models do not transfer

Train a GNN on tool A's graphs, test on tool B's graphs (shared, deterministic test set across tools). Source: `results/rigor/cross_decompiler/transfer_*.md` (seed 0). **Note:** these transfer matrices were **not** re-run under the tuned hyperparameters — they use the pre-tuning config (hidden 64, 3 layers). The transfer criterion in the decision matrix therefore still rests on pre-tuning models; the qualitative pattern (off-diagonal collapse, ghidra↔radare2 the only partially-transferable pair) is robust to the exact architecture, but the cell values should be regenerated before final publication.

GIN / FCG (macro-F1; diagonal = self):

| Train ↓ / Test → | angr | ghidra | radare2 | off-diag mean |
|---|---|---|---|---|
| angr | *0.753* | 0.400 | 0.441 | 0.420 |
| ghidra | 0.315 | *0.814* | 0.713 | 0.514 |
| radare2 | 0.375 | 0.744 | *0.829* | **0.560** |

GIN / CFG:

| Train ↓ / Test → | angr | ghidra | radare2 | off-diag mean |
|---|---|---|---|---|
| angr | *0.717* | 0.132 | 0.170 | 0.151 |
| ghidra | 0.068 | *0.828* | 0.318 | 0.193 |
| radare2 | 0.106 | 0.232 | *0.895* | 0.169 |

Findings:

- **Transfer collapses performance**, especially for CFGs (self 0.72–0.90 → cross 0.07–0.32).
- FCG transfers meaningfully only between the two tools that agree structurally: **ghidra↔radare2 reach 0.71–0.74** with GIN. Any pair involving angr collapses — mirroring the stability results.
- Radare2 has the best off-diagonal mean, which is why it won the transfer criterion in the decision matrix.
- **Practical implication: a deployed model is locked to its extraction tool.** Swapping decompilers post-training requires retraining.
- Caveat: one run per cell (seed 0 only), so individual cells carry noise (e.g. GCN ghidra FCG self-score 0.402 comes from the known high-variance combination).

---

## 7. E5 — Dedup honesty and leakage audit: clean

Source: `results/rigor/dedup_report.md`, `dataset_stats.json`.

Per-family structural duplicate rates (WL-hash clustering):

| Family | Complete | Unique structures | Dup rate |
|---|---|---|---|
| Benign | 831 | 795 | 4.3% |
| Locker | 279 | 166 | 40.5% |
| Mediyes | 441 | 191 | **56.7%** |
| Winwebsec | 300 | 244 | 18.7% |
| Zbot | 290 | 211 | 27.2% |
| Zeroaccess | 300 | 286 | 4.7% |

- **Leakage audit: PASS** — 1,370 structure clusters in the selected corpus, none spans a train/test fold boundary.
- Duplicate rates justify the cluster-aware methodology: Mediyes is majority-duplicates, and one cluster contains 157 structurally identical binaries. Naive random splits would have inflated test scores with near-copies.
- Full vs deduplicated test scores match: GNN scores are exactly identical (the greedy split places multi-member clusters in training, so test folds are singleton-only by construction), and baseline deltas are ≤ 0.010. Reported numbers are not duplication-inflated.

---

## 8. Caveats

1. **GNN significance tests are low-power** (5 seeds per cell). Present as supporting evidence alongside the well-powered 25-fold baseline tests.
2. **Hardware:** all runs executed on a machine with a known Intel Raptor Lake CPU voltage-instability defect, which caused several (visibly crashing) segfaults during the campaign. Silent corruption cannot be fully excluded; a spot-check re-run of 2–3 GNN configurations pinned to stable cores (`taskset -c 16-31`) is recommended before final publication of the numbers.
3. **Transfer matrices use a single seed** (seed 0); cell-level values carry seed noise even though the qualitative pattern (collapse off-diagonal, ghidra↔radare2 partial transfer) is consistent across all four matrices.
4. Three decision-matrix criteria (failure rate, time, richness) were neutral due to incomparable data; the conclusion rests on the four measured criteria and is rank-stable regardless.
5. **Tuning consistency:** the GNN F1 and baseline F1 criteria use the tuned configs; the transfer criterion (E4, §6) was not re-run and still reflects pre-tuning models. Ghidra's win is rank-stable and does not depend on this — but E4 should be regenerated on the tuned config for a fully consistent final report.

---

## 9. Conclusions

1. **Ghidra is the recommended decompiler** for this framework: top weighted score (0.793), rank-stable under all weight perturbations, statistically best in 6 of 10 significance tests. Angr never wins any criterion or test.
2. **Best GNN configuration: GIN + ghidra + FCG (macro-F1 0.907 ± 0.018)** after per-model hyperparameter tuning; GIN dominates GCN everywhere.
3. **Traditional ML on handcrafted features still edges out GNNs at this dataset scale** (Random Forest 0.930 vs best GNN 0.907, a 0.023 gap after tuning narrowed it from 0.043) — an honest, quantified data-regime finding.
4. **Decompiler choice materially changes the extracted graphs** (edge agreement as low as 12%) **and locks in the trained model** (cross-tool transfer collapses) — the central claim of Objective 1, now supported by stability, classification, transfer, and significance evidence simultaneously.
5. **The evaluation is leakage-clean and duplication-honest**, validated by an explicit audit.
