# Phase 1 Checklist — Decompiler Comparison Rigor Pipeline

Tracks execution of the runbook in `docs/decompiler_comparison_plan.md` §8, on the
Linux box (conda env `malware-analysis`). Update this file as steps complete —
check off items and fill in the actual numbers/paths so the log stays honest
(planned targets vs. what actually happened).

**Last updated:** 2026-07-17

---

## Status at a glance

| # | Step | Status | Notes |
|---|------|--------|-------|
| 0 | Recover/commit Linux-only scripts | ✅ done | `232fbca`, `a01ccc4` |
| 1 | `select_delta_extraction.py` | ✅ done | delta run identified ~1,219 missing jobs (311 binaries) after the `.stem` keying fix |
| 2 | Extraction (`batch_runner.py`, all 6 combos) | ✅ done | angr + radare2 finished first; Ghidra needed a `GHIDRA_HOME` fix, then completed cfg + fcg |
| 3 | `build_balanced_manifest.py` | ✅ done | 1,674 binaries, 279/family — see numbers below |
| 4 | `make_cv_folds.py` | ✅ done | leakage check: PASS |
| 5 | `pe_feature_pipeline.py` (feature extraction + ablation) | ✅ done | all 6 graph types; combined summary written after fixing missing `tabulate` dep |
| 6 | `run_multiseed_gnn.py` (60-run GNN grid) | ✅ done | 60/60 — see hardware note below |
| 7 | `stability_analysis.py` on manifest v2 (cfg + fcg) | ✅ done | rerun after Jaccard normalization fix — see notes below |
| 8 | `baseline_group_cv.py` (E2 traditional ML) | ✅ done | rerun after leak fix — first run's scores were invalid (see notes) |
| 9 | `stability_significance.py` | ✅ done | fcg + cfg, rerun on the fixed similarity data → `results/rigor/stability_significance_{fcg,cfg}.{md,json}` |
| 10 | `decompiler_significance.py` | ✅ done | rerun on corrected step-8 scores → `results/rigor/significance_tests.{md,json}` |
| 11 | `cross_decompiler_eval.py` (E4 transfer matrix) | ✅ done | 4 matrices (GCN/GIN × fcg/cfg, seed 0) → `results/rigor/cross_decompiler/` |
| 12 | `dedup_report.py` + `build_decision_matrix.py` | ✅ done | leakage check PASS; **winner: ghidra, rank-stable** — see notes |
| 13 | Commit `results/rigor/` + `results/*_v2/` | ✅ done | all code fixes + result artifacts + rigor checkpoints committed |

---

## Detail

### Steps 0–4: dataset construction — done

- Fixed a binary-keying bug (`Path.name` vs `Path.stem`) across 6 files that was causing
  `select_delta_extraction.py` to report 0 completed binaries; committed as `a01ccc4`.
- Delta extraction filled in the missing Ghidra work (angr/radare2 were already complete
  from prior runs); `GHIDRA_HOME` had to be corrected from a placeholder path before Ghidra
  extraction would run.
- `build_balanced_manifest.py` output (cluster-aware mode, seed 42, cap 300):

  | Family | Complete | Unique structures | Selected |
  |---|---|---|---|
  | Benign | 831 | 795 | 279 |
  | Locker | 279 | 166 | 279 |
  | Mediyes | 441 | 191 | 279 |
  | Winwebsec | 300 | 244 | 279 |
  | Zbot | 290 | 211 | 279 |
  | Zeroaccess | 300 | 286 | 279 |

  Locker is the bottleneck family (279 complete = target exactly). Total: **1,674 binaries**,
  spanning **1,370 unique WL-hash structures** — 122 clusters contribute >1 selected member
  (round-robin fill for Locker/Mediyes, whose unique-structure counts fall short of 279).
  Report unique-structure counts alongside N in the write-up (`results/rigor/dataset_stats.json`).
- `make_cv_folds.py`: 1,674 binaries × 5 repeats → `results/rigor/cv_fold_assignments.csv`.
  Leakage check passed (no cluster spans folds; every fold has all 6 families).

### Step 5: feature extraction — done

Ran `pe_feature_pipeline.py` against `balanced_family_manifest_v2.txt` for all 6 graph
types → `results/feature_report_pe_v2/`. Added a `--workers` flag (parallelized the
per-graph feature computation; committed `c46b8fd`) since it was single-threaded on a
32-thread box.

Ablation summary (accuracy, XGBoost 5-fold CV):

| Graph type | Topological only | Spectral only | Combined |
|---|---|---|---|
| angr_cfg | 0.9349 | 0.7473 | 0.9331 |
| angr_fcg | 0.9415 | 0.7790 | 0.9391 |
| ghidra_cfg | 0.9510 | 0.8507 | 0.9528 |
| ghidra_fcg | 0.9421 | 0.9104 | 0.9516 |
| radare2_cfg | 0.9469 | 0.8316 | 0.9427 |
| radare2_fcg | 0.9403 | 0.9092 | 0.9385 |

Finding worth writing up: topological features alone already carry almost all the
discriminative signal (94–95%); the 26 spectral features add little or slightly hurt.

### Step 6: GNN multi-seed grid — done (60/60)

60 runs planned (2 models × 3 tools × 2 graph types × 5 seeds), each up to 100 epochs.
Results: `results/rigor/multiseed_gnn_results.csv`, `results/rigor/multiseed_gnn_summary.md`.
Headline: GIN beats GCN on every graph type; ghidra FCG is the best combo
(F1 0.907 ± 0.018 after per-model GNN tuning on 2026-07-27; pre-tuning 0.887 ± 0.047 —
see the "GNN hyperparameter tuning" addendum below).

**Root cause of the 3 persistent failures — hardware, not a code/data bug.** After ruling
out data-content issues (angr edge/node attrs are plain ints/strings — nothing exotic to
deepcopy), the crashes traced to this machine's i9-14900K: the Intel 13th/14th-gen
"Raptor Lake" elevated-voltage degradation erratum (Intel-acknowledged, affects K/KS SKUs,
fixed via microcode 0x129 + "Intel Default Settings" BIOS profile; qualifies for extended-
warranty RMA). The longest single-threaded hot loops (angr jobs) get scheduled onto the
fastest P-core, which is where the kernel logged the segfaults.

Fix applied:
- `GCN_angr_fcg_seed0` passed on a plain retry (`--retries` flag added to
  `run_multiseed_gnn.py`, default 2).
- `GIN_angr_cfg_seed0`/`seed1` kept failing (8/8 attempts) until pinned off the P-cores
  with `taskset -c 16-31` (E-cores) — passed first try both times. GPU training itself is
  unaffected (RTX 5090); pinning only affects the CPU-side graph conversion.
- `compute_node_features` in `malware_graph_dataset.py` refactored to call `nx.clustering()`
  once in bulk instead of per-node in a loop (numerically verified identical output, and
  faster) — this was the exact call site of every crash, so also reduces future exposure.
- Both fixes committed as `8652979` ("Harden multiseed GNN grid against transient host segfaults").

**Caution for the write-up:** a crash proves a bad run; the *absence* of a crash does not
prove a good one on hardware with a known silent-corruption erratum. Before treating any
of the 60 numbers as final, spot-check 2-3 already-"successful" runs by rerunning them
`taskset -c 16-31` and confirming the metrics reproduce. Long-term: update the Z790 EAGLE AX
BIOS, apply Intel Default Settings, run memtest86+ overnight, and consider the RMA for the
14900K. Any run that ends up feeding final thesis numbers should be pinned to E-cores or
redone on the HPC box.

### Step 7: stability analysis on manifest v2 — done

Both graph types run 2026-07-17 against `balanced_family_manifest_v2.txt` (1,674 binaries,
all 3 tools) → `results/stability_report_fcg_v2/` and `results/stability_report_cfg_v2/`
(each: `stability_report.md`, `per_tool_metrics.csv`, `pairwise_similarity.csv`, 8 plots).

The hardware defect struck again here: an unpinned FCG run segfaulted mid-way through
"Computing per-tool structural metrics" (an earlier attempt had completed, but in the
*base* conda env with newer networkx/pandas). Both canonical runs were therefore done
pinned to E-cores in the proper env:

```bash
taskset -c 16-31 env PYTHONFAULTHANDLER=1 \
    ~/miniconda3/envs/malware-analysis/bin/python src/decompiler/stability_analysis.py ...
```

FCG took ~7 min, CFG ~25 min (pairwise similarity on the larger CFGs dominates).

**Jaccard normalization fix (2026-07-17, after first run).** The first v2 reports showed
node/address/edge Jaccard of exactly 0.0000 for every CFG pair involving Ghidra. Root
cause: inconsistent node keying across extractors — angr/radare2 CFG nodes are integer
addresses, Ghidra CFG nodes are zero-padded hex strings from `Address.toString()`
(`'00401874'`, `'EXTERNAL:0000002e'`), and FCG nodes are name strings with different
prefixes (`FUN_`/`fcn.`/`sub_`). Raw set comparison could never match them, and the old
`extract_address` regex mis-read angr/radare2's decimal strings as hex. Fixed
comparison-side in `stability_analysis.py`: new `canonical_node()` normalizes every node
to its integer address (fallback: lowercased label), used by `node_jaccard`,
`edge_jaccard`, `address_jaccard`. No re-extraction needed. Also added a `--workers` flag
(fork-pool over binaries; 14 workers cut the CFG metric phase from ~22 min to ~2.3 min).

Corrected headline numbers (the story inverts — Ghidra agrees *most*, not least):

| Pair | CFG node J (was) | CFG node J (fixed) | FCG addr J (was → fixed) |
|---|---|---|---|
| ghidra↔radare2 | 0.000 | **0.727** | 0.681 → 0.690 |
| angr↔ghidra | 0.000 | 0.381 | 0.057 → 0.228 |
| angr↔radare2 | 0.364 | 0.364 | 0.046 → 0.237 |

Distribution-level metrics (degree Wasserstein, spectral, motif) were unaffected by the
bug and reproduced identically across the reruns (a useful integrity check on this
hardware). Both code changes are **uncommitted** as of this entry.

### Steps 10–11: significance tests + transfer matrix — done (2026-07-17)

**Step 10** (`decompiler_significance.py`, 10 tests, rerun on the corrected step-8 scores):
RQ2a — **ghidra wins 4 of 6 baseline blocks** (RF cfg+fcg, SVM cfg, XGB cfg), radare2 wins
SVM fcg, XGB fcg not significant. RQ2b (GNN, low power n=5) — ghidra wins GCN-cfg and
GIN-fcg, radare2 wins GIN-cfg; angr ranks last in every block.

**Leak found & fixed in `baseline_group_cv.py` (2026-07-17).** The first step-8 run's
scores (RF/XGB "1.000 F1 on every CFG fold") were invalid: the merge with
`cv_fold_assignments.csv` duplicates every binary once per repeat (5×), and training used
`tr = ~te` — so each test binary's exact feature vector sat in training via the other 4
repeats, and RF/XGB memorized it. Fixed to train within-repeat only
(`tr = (repeat == r) & (fold != f)`). The fix surfaced a second latent bug: with the
outlier duplicates gone from training, a test-fold outlier's z-score can exceed float32
after `StandardScaler`, crashing tree `predict()` — fixed by adding a
`FunctionTransformer(np.clip(X, -1e30, 1e30))` step after the scaler in all 3 pipelines
(`baseline_classifiers.py`). Corrected honest scores: RF 0.90–0.93, XGB 0.91–0.93,
SVM 0.73–0.82 (mean F1, real fold variance). Both fixes uncommitted as of this entry.

**Step 11** (`cross_decompiler_eval.py`, seed 0, 4 matrices): checkpoints do NOT transfer
across decompilers — e.g. GIN-fcg self-F1 0.75–0.83 vs off-diagonal means 0.42–0.56, and
GIN-cfg off-diagonals collapse to 0.07–0.32. ghidra↔radare2 is the most transferable pair
(GIN-fcg 0.71/0.74), matching the stability finding that those two produce the most
similar graphs; angr transfers worst. Script gained a `--workers` flag (parallel test-graph
materialization) and now builds each tool's test set once instead of 3× (uncommitted).

### Step 8: traditional ML baselines — done

`baseline_group_cv.py` completed cleanly in one run: RF / SVM / XGBoost × 6 graph types ×
25 matched folds = 450 fold-scores → `results/rigor/baseline_cv_scores.csv`. No parallelization
needed here (individual model fits are cheap on this dataset size).

---

## Not yet started

- **Step 12 — done (2026-07-17).** `dedup_report.md` (leakage check: PASS) and
  `decision_matrix.{md,csv,json}`. **Winner: ghidra (0.793) > radare2 (0.672) > angr
  (0.125), rank-stable** under equal weights and all ±50% single-weight perturbations.
  (Scores refreshed 2026-07-25 after the pooled baseline hyperparameter search; only
  radare2's total moved, 0.692 → 0.672, and the ranking is unchanged. Refreshed again
  2026-07-27 after the GNN tuning + E3 re-run: radare2 0.672 → 0.639 as tuned GIN widened
  ghidra's GNN-F1 lead; still rank-stable, winner unchanged.)
  Caveats for the write-up: (a) the 3 operational criteria (failure_rate 0.10, time 0.10,
  richness 0.05 — 25% of total weight) had no comparable data (`batch_results.csv` only
  retains the last delta run = ghidra rows; richness is an unwired stub) and were scored
  neutral 0.5 for all tools, so the verdict rests on the 4 performance criteria;
  (b) fixed a bias in `build_decision_matrix.py` where a single-tool criterion gave that
  tool 0.5 and the others 0.0 — ghidra had been getting +0.05 for merely being the only
  tool with timing data (winner unchanged either way). Fix uncommitted as of this entry.
- **Step 13 — commit results.** Nothing under `results/rigor/`, `results/feature_report_pe_v2/`,
  or the new `results/stability_report_*_v2/` has been committed yet. (The two step-6 code
  fixes are now committed: `8652979`.)

## Spot-check (silent-corruption audit) — done (2026-07-17)

Three grid runs re-trained from scratch, E-core-pinned, and compared to the recorded
JSONs:

| Run | Grid F1 | Re-run F1 | Verdict |
|---|---|---|---|
| GCN_angr_fcg_seed0 (originally crashed, passed on retry) | 0.5802 | 0.5812 | reproduces |
| GIN_ghidra_fcg_seed0 (headline best combo) | 0.8135 | 0.8214 | reproduces |
| GIN_angr_cfg_seed1 (needed E-core pinning) | 0.6335 | 0.5472 / 0.5947 (2 reruns) | see below |

The GIN_angr_cfg discrepancy is genuine same-seed training instability, not corruption:
three same-seed runs span 0.547–0.634, consistent with the combo's across-seed spread
(0.633–0.813, ±0.077 — the noisiest cell in the grid). GPU scatter non-determinism
compounds over 100 epochs in this unstable optimization landscape. **Write-up rule:**
always quote GIN_angr_cfg (and angr-CFG results generally) with their std; single-run
numbers from that cell are not meaningful. No evidence of silent corruption in the grid.

## Phase 1 runbook: complete

All steps 0–13 done. Code fixes along the way: `8652979` (retries + bulk clustering),
`06bbea8` (Jaccard normalization + stability --workers), `e7ad150` (baseline CV leak +
float32 clip + transfer-eval --workers), `a98aca6` (decision-matrix neutrality).

Rule of thumb for every remaining CPU-bound run on this box: prefix with
`taskset -c 16-31` (see step 6/7 hardware notes).

## GNN hyperparameter tuning + E3 re-run (addendum, 2026-07-27)

The E3 grid was originally trained at hand-picked defaults (hidden 64, 3 layers). A pooled,
leakage-safe search (`src/models/tune_gnn.py`, analogue of `tune_baselines.py`) then chose
the architecture per model family:

- **Protocol:** validation macro-F1; tuning seeds 100–102 disjoint from reporting seeds 0–4;
  ≥3 seeds averaged per candidate (GNN seed noise ±0.077 would otherwise pick the winner);
  one config frozen per model, scored on all 6 combos so no tool is tuned harder.
  Findings recorded in `gnn_best_params.json` / `gnn_tuning_scores.csv`.
- **Two rounds** (round-1 grid backed up under `results/rigor/gnn_tuning_round1/`): round-1
  winners landed on the grid's max corner, so round-2 extended to hidden∈{128,256},
  layers∈{3,4}. Winners: **GCN 256/4-layers, GIN 128/3-layers** (both lr 1e-3). GIN was a
  flat plateau (tie-break kept the simplest near-best); GCN wanted more capacity but stays
  noisy (±0.115) and well below GIN, so the search was stopped rather than chasing further.
- **Applied** via train.py's per-model `gnn_best_params.json` resolution, then the 60-run E3
  grid was regenerated (`rm -rf results/rigor/gnn_runs` first, since the runner skips
  existing JSONs), followed by `decompiler_significance.py` and `build_decision_matrix.py`.
- **Impact:** best cell GIN/ghidra/fcg 0.887±0.047 → **0.907±0.018**; GCN/fcg significance
  flipped inconclusive → ghidra (ghidra now wins 7/10 tests); decision matrix radare2
  0.672 → 0.639. **No headline changed** — ghidra wins rank-stably, angr stays the outlier.
  Committed in `2bba0cf` (code + refreshed results + 60 retrained checkpoints).
- **Known gap:** the cross-decompiler transfer matrices (E4, step 9) were **not** re-run on
  the tuned config; the transfer criterion in the refreshed decision matrix still reflects
  pre-tuning models. Ghidra's win does not depend on it, but E4 should be regenerated on the
  tuned config for a fully consistent final report.
