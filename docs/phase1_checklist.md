# Phase 1 Checklist — Decompiler Comparison Rigor Pipeline

Tracks execution of the runbook in `docs/decompiler_comparison_plan.md` §8, on the
Linux box (conda env `malware-analysis`). Update this file as steps complete —
check off items and fill in the actual numbers/paths so the log stays honest
(planned targets vs. what actually happened).

**Last updated:** 2026-07-16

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
| 7 | `stability_analysis.py` on manifest v2 (cfg + fcg) | ⬜ not started | independent of 6, run next |
| 8 | `baseline_group_cv.py` (E2 traditional ML) | ✅ done | 450 fold-scores written |
| 9 | `stability_significance.py` | ⬜ not started | depends on 7 |
| 10 | `decompiler_significance.py` | ⬜ not started | unblocked (6, 8 done) |
| 11 | `cross_decompiler_eval.py` (E4 transfer matrix) | ⬜ not started | unblocked (6, 8 done) |
| 12 | `dedup_report.py` + `build_decision_matrix.py` | ⬜ not started | depends on 9–11 |
| 13 | Commit `results/rigor/` + `results/*_v2/` | ⬜ not started | code is committed; result artifacts + 2 pending code fixes are not yet |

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
(F1 0.887 ± 0.047).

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
- **Both fixes are currently uncommitted** on the Linux box — commit before Step 13.

**Caution for the write-up:** a crash proves a bad run; the *absence* of a crash does not
prove a good one on hardware with a known silent-corruption erratum. Before treating any
of the 60 numbers as final, spot-check 2-3 already-"successful" runs by rerunning them
`taskset -c 16-31` and confirming the metrics reproduce. Long-term: update the Z790 EAGLE AX
BIOS, apply Intel Default Settings, run memtest86+ overnight, and consider the RMA for the
14900K. Any run that ends up feeding final thesis numbers should be pinned to E-cores or
redone on the HPC box.

### Step 8: traditional ML baselines — done

`baseline_group_cv.py` completed cleanly in one run: RF / SVM / XGBoost × 6 graph types ×
25 matched folds = 450 fold-scores → `results/rigor/baseline_cv_scores.csv`. No parallelization
needed here (individual model fits are cheap on this dataset size).

---

## Not yet started

- **Step 7 — stability re-run on manifest v2.**
  ```bash
  python src/decompiler/stability_analysis.py --processed data/processed \
      --results-csv data/processed/batch_results.csv \
      --output results/stability_report_fcg_v2 --graph-type fcg \
      --manifest data/processed/balanced_family_manifest_v2.txt
  python src/decompiler/stability_analysis.py --processed data/processed \
      --results-csv data/processed/batch_results.csv \
      --output results/stability_report_cfg_v2 --graph-type cfg \
      --manifest data/processed/balanced_family_manifest_v2.txt
  ```
- **Step 9 — depends on 7.**
  ```bash
  python scripts/stability_significance.py \
      --similarity results/stability_report_fcg_v2/pairwise_similarity.csv \
      --output results/rigor/stability_significance_fcg.md \
      --out-json results/rigor/stability_significance_fcg.json
  python scripts/stability_significance.py \
      --similarity results/stability_report_cfg_v2/pairwise_similarity.csv \
      --output results/rigor/stability_significance_cfg.md \
      --out-json results/rigor/stability_significance_cfg.json
  ```
- **Step 10 — unblocked (6, 8 done).**
  ```bash
  python scripts/decompiler_significance.py
  ```
- **Step 11 — unblocked (6, 8 done). Light GPU inference only (loads existing checkpoints,
  no training), loops the 3×3 tool matrix internally per (model, graph_type).**
  ```bash
  for model in GCN GIN; do
    for gt in fcg cfg; do
      python scripts/cross_decompiler_eval.py --graph-type $gt --model $model --seed 0
    done
  done
  ```
- **Step 12 — depends on 9–11.**
  ```bash
  python scripts/dedup_report.py
  python scripts/build_decision_matrix.py
  ```
- **Step 13 — commit results.** Nothing under `results/rigor/`, `results/feature_report_pe_v2/`,
  or the new `results/stability_report_*_v2/` has been committed yet. Also commit the two
  pending code fixes from step 6 (`--retries` in `run_multiseed_gnn.py`, bulk `nx.clustering()`
  in `malware_graph_dataset.py`) — currently uncommitted on the Linux box.

## Immediate next actions

1. Run step 7 (stability analysis, both graph types) — CPU only, safe over RustDesk.
2. Run step 10 and step 11 — both unblocked now that 6 and 8 are done; step 11 does brief
   GPU inference (not training), low freeze risk.
3. Run step 9 once step 7 finishes.
4. Run step 12 once 9–11 are done.
5. Spot-check 2-3 of the 60 GNN runs with `taskset -c 16-31` reruns to confirm no silent
   corruption from the CPU hardware defect before treating results as final.
6. Commit code fixes + all `results/` artifacts (step 13).
