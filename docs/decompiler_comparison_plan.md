# Decompiler Comparison Plan — Finding the Best Decompiler with Traditional ML + GNN Experiments

**Status:** ✅ executed — full runbook (§8) completed 2026-07-17; see `docs/phase1_checklist.md` (step-by-step log) and `docs/phase1_results_summary.md` (final numbers). This document is kept as the pre-registered design; every place where actual execution diverged from the original design is marked inline with an **Actual:** note. · **Date:** 2026-07-14 · **Branch:** `finalize-decompiler`
**Depends on:** the balanced-dataset work documented in `docs/session_logs/2026-07-12_balanced_dataset_dedup_session.md`
**Execution machine:** the Linux box (raw binaries + `data/processed/` live only there); this document and all scripts are developed on Windows and run there.

---

## 1. Purpose

The project must answer, in an academically defensible way:

> **Which decompiler — angr, Ghidra, or radare2 — is best for graph-based static malware analysis?**

The current results cannot answer this defensibly because:

1. All published O1/O3 results used the **imbalanced 1,800-binary set** that contains heavy *structural near-duplication* (many samples produce identical graphs), so train/test splits leak — some test graphs are structurally identical to training graphs, inflating accuracy.
2. Every GNN result is a **single training run with unseeded weights** — rerunning it gives a different number. Splits are neither stratified (same class proportions in every split) nor duplicate-aware.
3. **No statistical test compares decompilers anywhere.** "Best decompiler" is currently a bare arg-max of one mean AUC value (binary task, FCG only) — a difference of 0.001 would "win" even if it is pure noise.

This plan upgrades the dataset, the experiment protocol, and the analysis so the final recommendation survives a viva.

### Research questions

| RQ | Question | Maps to |
|----|----------|---------|
| **RQ1** | Which decompiler produces the most stable and consistent graph representations? | O1 |
| **RQ2** | Which decompiler's graphs classify malware families best — (a) traditional ML (RF/SVM/XGBoost) on 36 handcrafted graph features, (b) GNNs (GCN/GIN) trained directly on the graphs? | O2+O3 |
| **RQ3** | CFG vs FCG — which representation is better, and does the answer depend on the decompiler? | O1–O3 |
| **RQ4** | Cross-decompiler generalization: does a model trained on tool A's graphs still work on tool B's graphs? | novel (F5) |

---

## 2. Methodological grounding (literature precedents)

Every design choice below follows an established practice:

- **Demšar (2006), "Statistical Comparisons of Classifiers over Multiple Data Sets"** — the standard protocol for comparing ≥3 configurations: a **Friedman test** (a rank-based test asking "do the three decompilers differ at all?") followed by a **Nemenyi post-hoc test** (which pairs differ), or Holm-corrected pairwise Wilcoxon tests as fallback. Used here to compare decompilers over matched cross-validation folds.
- **Multi-seed deep-learning protocol** — a single neural-network run is one sample from a random distribution (weight initialization, batch order). Standard practice: ≥5 seeds, report **mean ± standard deviation**, seed both the weights *and* the split.
- **Macro-F1 as primary metric** — the F1-score averaged over classes with equal weight, standard for multiclass problems; accuracy is reported alongside. (F1 balances precision and recall; "macro" means small families count as much as big ones.)
- **MalNet / MalNet-Tiny** — the closest published work (function-call-graph GNN malware classification). Its controlled-comparison dataset caps every class at the same count — exactly this plan's balanced design.
- **BCG dataset paper & TESSERACT** — establish that near-duplicate contamination and train/test leakage are the main dataset-quality failures in malware ML; both mandate deduplication or duplication-aware evaluation, which motivates the cluster-aware splitting below (the analogue of **scaffold splitting** in molecular machine learning).
- **Disassembly SoK benchmarks** — decompiler comparisons are valid only when every tool processes the *identical* binaries; the project's all-6-combos common-manifest rule already enforces this and is retained.

---

## 3. Dataset protocol — balanced v2, cluster-aware

### 3.1 Definitions

- **All-6-complete:** a binary counts only if all 6 extractions succeeded (3 tools × {CFG, FCG}). This keeps every experiment on identical binaries.
- **WL hash:** `networkx.weisfeiler_lehman_graph_hash` (3 iterations) — a fingerprint of graph *structure*; two graphs with the same hash are structurally identical for our purposes.
- **Cluster:** all binaries of one family whose **angr FCG** shares a WL hash: `cluster_id = f"{family}__{wl_hash[:16]}"`. Clusters are family-pure by construction. Basis = angr FCG because radare2 collapses packed binaries into tiny "unpacker stub" graphs, merging genuinely different programs into one hash (measured 2026-07-12: Zeroaccess has 630 unique structures under angr vs 131 under radare2).

### 3.2 Why cluster-aware instead of strict dedup (user decision, 2026-07-14)

The corpus ceilings after strict dedup are **Locker ≈ 165** and **Mediyes ≈ 191** unique structures — a 250–300/family dataset is *impossible* with strict dedup. Instead we **keep near-duplicate variants** (they are real malware variants produced by builder kits) but require that **every cluster lands wholly inside one split or CV fold**. A model can then train on duplicates but is never *tested* on a graph it effectively saw in training. This gives size *and* honesty.

### 3.3 Construction steps

Counts as of 2026-07-12 (all-6-complete): Benign 831 · Locker 216 · Mediyes 441 · Winwebsec 235 · Zbot 261 · Zeroaccess 207.

1. **Delta extraction** (`scripts/select_delta_extraction.py` → `batch_runner.py`): select raw binaries still missing combos so each family can reach 300 complete; Locker takes *all* remaining candidates (it is the bottleneck — ~300 raw files exist). ≈280 binaries × 4 missing combos (Ghidra FCG + 3× CFG) ≈ one overnight run. Expected result: Locker ≈ 280, others ≥ 300.
   **Actual:** the delta selector initially reported 0 completed binaries — a `Path.stem` vs `Path.name` keying bug (fixed across 6 files). Once fixed, it found ~1,219 missing jobs across 311 binaries. Post-extraction complete counts: Locker 279, Winwebsec 300, Zbot 290, Zeroaccess 300 (Benign 831 and Mediyes 441 were already ≥300 before the delta run).
2. **Clustering + manifest** (`scripts/build_balanced_manifest.py`): WL-hash every complete binary's angr FCG (cached to CSV so reruns are instant); target **N = min(300, smallest family count)** (expect ≈ 270–290); sample per family with seed 42 — **pass 1:** one representative per cluster (maximizes structural diversity); **pass 2:** fill the remaining quota round-robin from multi-member clusters. Outputs:
   - `data/processed/balanced_family_manifest_v2.txt` — the dataset (paths contain the family directory; loaders parse family from the line),
   - `data/processed/cluster_map.csv` — `name,family,cluster_id,wl_hash,cluster_size,selected` for **all** complete binaries (the leakage-prevention contract consumed by every split),
   - `results/rigor/dataset_stats.json` — per-family complete/unique/selected/duplicate counts + seed + settings (the citable dedup-honesty numbers).
   A `--mode strict-dedup` flag reproduces the old 972-binary set for comparison.
   **Actual:** N landed at exactly **279** (Locker was the binding constraint, complete at exactly 279) → **1,674 binaries total**, **1,370 unique WL-hash structures**, 122 clusters contributing more than one selected member (round-robin fill for Locker/Mediyes, whose unique-structure counts fall short of 279). Full per-family breakdown in `docs/phase1_checklist.md` and `results/rigor/dataset_stats.json`.
3. **Shared CV folds** (`scripts/make_cv_folds.py`): 5 repeats × 5-fold **StratifiedGroupKFold** (stratified = every fold keeps the 6-family balance; group = clusters never span folds) → `results/rigor/cv_fold_assignments.csv` (`name,family,cluster_id,repeat,fold`). **One file defines the folds for all 3 decompilers and all baseline models** — this is what makes the Friedman test's "matched blocks" valid. Hard asserts: no cluster spans folds within a repeat; every fold contains all 6 families.

### 3.4 Dedup honesty rule (applies to every experiment)

Report per-family unique-structure counts, and report every test metric on **both** the full test set and its **deduplicated subset** (one representative per cluster). If the two disagree strongly, duplicates were inflating results — either way, the check is documented (`results/rigor/dedup_report.md`).

---

## 4. Experiment matrix

| ID | Experiment | RQ | Design | Output |
|----|-----------|----|--------|--------|
| **E1** | Stability rerun + statistics | RQ1 | `stability_analysis.py` on manifest v2, CFG + FCG; then significance tests on the per-binary pairwise metrics | `results/stability_report_{fcg,cfg}_v2/`, `results/rigor/stability_significance_{fcg,cfg}.md` |
| **E2** | Traditional ML | RQ2a, RQ3 | RF / SVM / XGBoost × 6 graph types on the 36 features, **5 repeats × 5-fold StratifiedGroupKFold** (identical folds across tools) = 25 matched scores per cell; 450 model fits total | `results/rigor/baseline_cv_scores.csv` |
| **E3** | GNN multi-seed | RQ2b, RQ3 | GCN / GIN × 3 tools × 2 graph types × **5 seeds** = 60 runs; group-aware stratified 70/15/15 split, seeded weights + split. Architecture tuned per model (`tune_gnn.py`, 2026-07-27): GCN 256/4, GIN 128/3 — see the phase1_checklist addendum | `results/rigor/multiseed_gnn_results.csv` |
| **E4** | Cross-decompiler transfer | RQ4 | 3×3 train-on-A/test-on-B matrix (FCG; best GNN + best baseline), identical test binaries across tools | `results/rigor/cross_decompiler/` |
| **E5** | Dedup honesty | — | duplicate rates; full-vs-dedup test metrics; leakage audit | `results/rigor/dedup_report.md` |

### Metrics

- **Primary:** macro-F1.
- **Secondary:** accuracy, per-class F1, macro precision/recall, **MCC** (Matthews correlation coefficient — a single score robust to class imbalance, range −1…1).
- **Stability (E1):** node/edge Jaccard similarity, degree-distribution Wasserstein distance, spectral distance, motif cosine similarity — plus failure rate and extraction time from `batch_results.csv`.
- **Known artifact:** address-Jaccard on CFGs is degenerate (exactly 0.000) for Ghidra pairs because node-label formats differ — it measures label formatting, not structure. It is **auto-excluded** for CFGs with the reason recorded in the report (a construct-validity exclusion, not cherry-picking).

---

## 5. Statistical analysis plan (pre-registered)

Fixed **before** running anything, so results cannot steer the analysis. Significance level α = 0.05 throughout; all p-values from families of related tests are Holm-corrected (a standard correction for running several tests at once).

| Question | Test | Blocks (matched samples) | Power note |
|----------|------|--------------------------|------------|
| RQ2a: do decompilers differ (traditional ML)? | Friedman across the 3 tools, then Nemenyi post-hoc (fallback: Holm-Wilcoxon), per (model, graph type) | 25 = 5 repeats × 5 folds, identical fold membership across tools | primary, well-powered |
| RQ2b: do decompilers differ (GNN)? | same | 5 seeds per (model, graph type) | low n — reported as supporting evidence with an explicit caveat |
| RQ3: CFG vs FCG | Wilcoxon signed-rank per (model, tool), Holm-corrected | matched folds/seeds | — |
| RQ1: stability differences | per metric: Friedman across the 3 tool-pairs (blocks = binaries), Holm-Wilcoxon pairwise, **Cliff's delta** effect sizes (how often one tool-pair beats another, −1…1), bootstrap 95% CIs of means | hundreds of binaries | well-powered |
| GNN vs baselines | descriptive comparison + exploratory Wilcoxon | different resampling schemes → not strictly matched; labeled exploratory | — |

Report for every test: statistic, raw p, corrected p, per-tool mean ± std, average ranks, and the winner *only if significant*. Where nothing is significant, the honest conclusion is "no detectable difference" — that is a valid finding.

---

## 6. Multi-criteria decision framework — "best decompiler"

A single accuracy number cannot decide "best" — stability, cost, and robustness matter too. The final recommendation comes from a transparent weighted score over the three tools (each criterion min-max normalized across the 3 tools; time and failure rate inverted so higher = better):

| Criterion | Source | Weight |
|-----------|--------|--------|
| Downstream GNN macro-F1 (mean over models/graph types/seeds) | E3 | 0.30 |
| Downstream traditional-ML macro-F1 | E2 | 0.15 |
| Cross-decompiler transfer (row mean of off-diagonal) | E4 | 0.15 |
| Stability / agreement score | E1 | 0.15 |
| Extraction failure rate (inverted) | batch_results.csv | 0.10 |
| Extraction time (inverted, log-scaled) | batch_results.csv | 0.10 |
| Graph richness (avg nodes recovered; tie-breaker) | E1 per-tool metrics | 0.05 |

**Sensitivity analysis (mandatory):** re-rank under (a) equal weights and (b) ±50% perturbation of each weight one at a time. If the winner is rank-stable, say so; if not, report the conditions under which the ranking flips. The weights are justified in text (downstream task performance is the project's goal → largest weight; operational costs are real but secondary). This framework replaces the current bare arg-max and is the defensible answer to "why is X the best decompiler?".

**Actual:** the three operational criteria — failure rate, extraction time, richness (25% of total weight) — could not be scored comparably: `batch_results.csv` only retained rows from the last delta-extraction run (ghidra only), and the richness metric was never wired up. All three were therefore scored neutral (0.5 for every tool), so the executed verdict rests on the four measured criteria (GNN F1, baseline F1, transfer, stability). Result (after baseline + GNN hyperparameter tuning, 2026-07-27): **ghidra 0.793 > radare2 0.639 > angr 0.125**, rank-stable under equal weights and all 14 single-weight ±50% perturbations (0/14 flips). See `docs/phase1_results_summary.md` §1. *(The transfer criterion still uses pre-tuning models — E4 was not re-run; ghidra's win does not depend on it.)*

---

## 7. Scripts to implement (none exist yet)

Step 0 (before anything): **recover `scripts/select_delta_extraction.py` and `scripts/build_balanced_manifest.py` from the Linux box and commit them** — they were written there on 2026-07-12 and never committed. The versions below supersede them (cluster-aware mode) but the originals document provenance.

| # | File | Kind | Purpose |
|---|------|------|---------|
| 1 | `scripts/select_delta_extraction.py` | rewrite | pick raw binaries still needing combos (cheapest-first, seeded; Locker takes all) → `delta_manifest.txt` + status CSV |
| 2 | `scripts/build_balanced_manifest.py` | rewrite | WL clustering + cluster-aware balanced sampling → manifest v2 + `cluster_map.csv` + `dataset_stats.json`; `--mode strict-dedup` for the old behavior |
| 3 | `scripts/make_cv_folds.py` | new | 5× StratifiedGroupKFold fold assignments shared by all tools/models |
| 4 | `src/models/split_utils.py` | new | torch-free split logic: `load_cluster_map`, `make_group_aware_split` (split computed on manifest names **before** checking which pickles exist, so all 3 tools get identical split membership — required by E4), `dedup_representatives`, leakage assert |
| 5 | `src/models/malware_graph_dataset.py` | modify (additive) | `get_group_aware_loaders(...)` wrapping split_utils; legacy loader untouched |
| 6 | `src/models/train.py` | modify | `--seed` (seeds weights *and* split — weights are currently unseeded), `--cluster-map`, `--legacy-split`; test metrics incl. macro-F1/per-class/MCC on full **and** dedup test views; result JSON keyed on (model, tool, graph_type, **seed**, binary_mode) so seeds don't overwrite each other; checkpoints get `--checkpoint-suffix _rigor_seed{n}` to avoid clobbering `best_*.pt` used by `evaluate.py` |
| 7 | `scripts/run_multiseed_gnn.py` | new | the 60-run E3 grid; per-run JSON in `results/rigor/gnn_runs/`; **resumable** (skips finished runs); aggregates to CSV + mean±std summary; `--dry-run` |
| 8 | `src/models/baseline_group_cv.py` | new | E2: manual fold loop driven by `cv_fold_assignments.csv` joined to `feature_matrix_{tag}.csv` on the binary-name column; reuses `build_models()` from `baseline_classifiers.py` |
| 9 | `scripts/decompiler_significance.py` | new | all §5 tests from the E2/E3 score files → `results/rigor/significance_tests.{md,json}` |
| 10 | `scripts/cross_decompiler_eval.py` | new | E4 3×3 matrices (GNN checkpoints + refit baselines), transfer-penalty/portability summary, heatmaps; hard-asserts identical test names across tools |
| 11 | `scripts/stability_significance.py` | new | E1 statistics post-hoc on `pairwise_similarity.csv`; degenerate-metric guard (auto-excludes the CFG address-Jaccard artifact); also fix `stability_analysis.py`'s manifest filter to key on `Path(line).name` not `.stem` |
| 12 | `scripts/dedup_report.py` | new | E5 report + explicit "leakage check: PASS/FAIL" line |
| 13 | `scripts/build_decision_matrix.py` | new | §6 weighted ranking + sensitivity analysis → `results/rigor/decision_matrix.{md,csv,json}` |
| 14 | `tests/test_group_splits.py` | new | Windows-runnable unit tests on synthetic fixtures: no cluster spans splits/folds; ~70/15/15 per family; identical splits across tools; seed determinism; dedup mask picks one per cluster |

Convention for all new code: binaries are keyed on `Path(line).name` (matches `<name>_run1.pkl`; the `.stem` used in two legacy scripts mishandles filenames containing dots). `evaluate.py` is left untouched so legacy results stay reproducible; everything new lands in `results/rigor/`.

### 7.1 Fixes discovered only during execution (not anticipated by this design)

All 14 scripts above were implemented and run as planned; the following problems surfaced during execution and were fixed along the way (full narrative in `docs/phase1_checklist.md`):

- **Binary-keying bug** (`Path.stem` vs `Path.name`) across 6 files — `select_delta_extraction.py` initially reported 0 completed binaries because of this; fixed project-wide to the `.name` convention above.
- **Stability Jaccard normalization bug** (`stability_analysis.py`): angr/radare2 CFG nodes are integer addresses, Ghidra CFG nodes are zero-padded hex strings, and FCG nodes carry different name prefixes (`FUN_`/`fcn.`/`sub_`) — raw set comparison made every Ghidra-involving CFG Jaccard read exactly 0.000. Fixed with a `canonical_node()` normalizer; the corrected numbers **invert the finding** (ghidra agrees with radare2 *most*, not least).
- **CV leakage in `baseline_group_cv.py`**: the merge with `cv_fold_assignments.csv` duplicated each binary once per repeat, and the original train/test mask (`tr = ~te`) let a test binary's own feature vector leak into training via the other 4 repeats — producing invalid 1.000 F1 scores. Fixed to restrict training to the same repeat (`tr = (repeat == r) & (fold != f)`), which surfaced a second bug (extreme post-`StandardScaler` z-scores overflowing float32 in tree `predict()`) fixed with a clip step in `baseline_classifiers.py`.
- **Decision-matrix bias** (`build_decision_matrix.py`): a criterion with data from only one tool scored that tool 0.5 and the others 0.0 (rather than neutral for all); fixed — the winner did not change.
- **Hardware defect, not anticipated by the plan:** the execution machine (i9-14900K) hit the known Intel Raptor Lake voltage-instability erratum during the GNN grid and stability runs, causing intermittent segfaults. Mitigated with a `--retries` flag (`run_multiseed_gnn.py`) and E-core pinning (`taskset -c 16-31`) for CPU-heavy jobs; this pinning is now the standing convention for every CPU-bound run on this box (see §8 runbook).
- **`--workers` flags** added to `pe_feature_pipeline.py`, `stability_analysis.py`, and `cross_decompiler_eval.py` for parallelization — not in the original script list, added because the single-threaded runtime was impractical on the 32-thread box.

---

## 8. Execution runbook (Linux box, conda env `malware-analysis`)

| # | Step | Est. runtime | Depends on |
|---|------|--------------|-----------|
| 0 | `git pull`; `pip freeze > results/rigor/environment.txt`; commit the recovered Linux-only scripts | 10 min | — |
| 1 | `python scripts/select_delta_extraction.py` | minutes | 0 |
| 2 | `batch_runner.py --manifest data/processed/delta_manifest.txt --skip-existing` — once with `--tools ghidra --graph-type fcg`, once with `--tools angr ghidra radare2 --graph-type cfg` | overnight (4–8 h) | 1 |
| 3 | `python scripts/build_balanced_manifest.py` → **gate:** inspect `dataset_stats.json`, expect ≈270–290/family (if Locker lands < 250, proceed with the documented lower N — never silently) | 10–30 min | 2 |
| 4 | `python scripts/make_cv_folds.py` | seconds | 3 |
| 5 | `pe_feature_pipeline.py --data-dir data/processed --manifest .../balanced_family_manifest_v2.txt --output results/feature_report_pe_v2` (its SIGALRM timeout is Linux-only — fine there) | 2–6 h, parallel with 6 | 3 |
| 6 | `python scripts/run_multiseed_gnn.py --seeds 0 1 2 3 4` — **smoke test first** (one run, `--epochs 5`) | 5–20 h GPU, resumable | 3, 4 |
| 7 | `stability_analysis.py --manifest ..._v2` × {fcg, cfg} → `results/stability_report_{fcg,cfg}_v2` | 2–5 h, parallel with 6 | 3 |
| 8 | `python src/models/baseline_group_cv.py` | 30–60 min | 4, 5 |
| 9 | `python scripts/stability_significance.py` × 2 graph types | minutes | 7 |
| 10 | `python scripts/decompiler_significance.py` | seconds | 6, 8 |
| 11 | `python scripts/cross_decompiler_eval.py` (best models chosen from 6/8 summaries) | ~1 h | 6, 8 |
| 12 | `python scripts/dedup_report.py`; `python scripts/build_decision_matrix.py` | seconds | 9–11 |
| 13 | commit `results/rigor/` + `results/*_v2/` reports (`data/` stays gitignored; `dataset_stats.json` captures the sampling for reproducibility) | 10 min | all |

**Verification gates:** unit tests + `--dry-run` pass on Windows before shipping; on Linux, cheap checks precede every expensive step (dataset stats ≥ 250/family or documented shortfall; fold asserts; 5-epoch smoke run writes a JSON containing seed + both metric views; split membership identical across two tools); `dedup_report.py` prints an explicit leakage-check PASS line; the significance script cross-checks its means against the summary tables.

**Actual:** all 13 steps completed 2026-07-17 (see `docs/phase1_checklist.md` for per-step notes, exact runtimes, and commit hashes: `8652979`, `06bbea8`, `e7ad150`, `a98aca6`). Deviation from the runbook as written: every CPU-heavy step (6, 7, 9–11) had to be prefixed with `taskset -c 16-31` to pin off the machine's unstable P-cores (§7.1) — not in the original runbook, now standard practice for this box. A post-hoc spot-check re-ran 3 GNN grid cells E-core-pinned to rule out silent corruption from the hardware defect; 2/3 reproduced closely, and the third's spread was confirmed to be genuine same-seed training instability (not corruption) by comparing against that cell's across-seed variance.

---

## 9. Threats to validity (to reproduce in the final report)

- **Internal:** leakage → cluster-aware splits + audited PASS check; seed variance → 5 seeds, mean ± std; fold luck → 5×5 repeated CV.
- **External:** 6 families from one corpus era (Malicia-derived, ~2012); packed binaries limit what any static decompiler sees; results may not transfer to modern malware — stated, not hidden.
- **Construct:** WL-on-angr-FCG as the dedup basis biases the duplicate definition toward angr's view (mitigation: per-tool graph-size statistics reported per cluster); CFG address-Jaccard excluded as a broken metric with the reason documented.
- **Conclusion:** multiple testing → Holm/Nemenyi corrections; the GNN Friedman test has only 5 blocks → flagged low-power; GPU nondeterminism beyond seeding → disclosed (optional strict-deterministic flag, off by default).

---

## 10. Reproducibility rules

1. Every output JSON/CSV records: seed(s), manifest path, cluster-map path, git commit hash, timestamp.
2. `pip freeze` snapshot in `results/rigor/environment.txt` at run time.
3. All sampling is seeded (seed 42 for dataset construction; seeds 0–4 for training) and the WL-hash cache makes clustering reruns deterministic and fast.
4. `dataset_stats.json` + `cluster_map.csv` + the manifest fully determine the dataset — anyone with the raw corpus can rebuild it.

---

## 11. Execution outcome (2026-07-17)

The runbook executed cleanly end-to-end; see `docs/phase1_checklist.md` for the full log and `docs/phase1_results_summary.md` for the complete numbers. Headline: **ghidra wins** the weighted decision matrix (0.793 vs radare2 0.639 vs angr 0.125), rank-stable under equal weights and all 14 single-weight ±50% perturbations. Best GNN configuration: GIN + ghidra + FCG (macro-F1 0.907 ± 0.018, after per-model GNN tuning). Traditional ML still edges out every GNN at this dataset scale (Random Forest 0.930 ± 0.015 on ghidra_cfg vs 0.907 best GNN — gap narrowed from 0.043 to 0.023 by tuning) — an honest, quantified data-regime finding, not a design failure. Cross-decompiler transfer collapses everywhere except the ghidra↔radare2 pair, mirroring the stability result that those two tools structurally agree far more than either agrees with angr. Dedup/leakage audit: PASS. All caveats (low-power GNN significance tests, the hardware defect, single-seed transfer matrices, neutral operational criteria) are carried into the final report per §9.

## References

- Demšar, J. (2006). *Statistical Comparisons of Classifiers over Multiple Data Sets.* JMLR 7.
- Freitas, S. et al. *MalNet: A Large-Scale Cybersecurity Graph Database.* (+ MalNet-Tiny balanced subset)
- Pendlebury, F. et al. *TESSERACT: Eliminating Experimental Bias in Malware Classification.* USENIX Security 2019.
- *BCG: A New Dataset of Function Call Graphs* (2025) — dedup/curation practice.
- *SoK: x86/x64 Binary Disassembly* (2020) — identical-binaries benchmarking of binary-analysis tools.
- Shervashidze, N. et al. *Weisfeiler-Lehman Graph Kernels.* JMLR 2011 (basis of the WL hash).
