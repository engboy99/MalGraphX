# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Undergraduate FYP (University of Ruhuna, supervisor Dr. Kaveen Liyanage): a **graph-based static malware analysis framework**. It extracts graphs from PE binaries using three decompilers, compares decompiler stability, engineers structural features, classifies malware families with both traditional ML and Graph Neural Networks, identifies per-family structural signatures (explainability), adds a zero-day/open-set detection layer, and ships a FastAPI + JS web prototype for single-binary inference.

Work maps onto five supervisor objectives (O1–O5) plus a panel-requested zero-day track (P1):

| Obj | Theme | Code |
|-----|-------|------|
| O1 | Decompiler extraction + stability | `src/decompiler/` |
| O2 | Graph feature engineering | `src/features/` |
| O3 | ML/GNN classification (multi-class + binary) | `src/models/` |
| O4 | Explainability / unique per-family structures | `src/explainability/` |
| P1 | Zero-day / open-set detection (panel-requested) | `src/anomaly/` |
| O5 | Web prototype | `webapp/` |

**Docs are layered and not all equally current — check `results/` and `git log` before trusting a doc's own status header.** `docs/research_overview.md` is the map (four "Phase" tracks: Phase 1 = decompiler comparison/rigor, Phase 2 = pattern discovery, Phase 3 = webapp, Phase 4 = zero-day — **this numbering does not match `src/anomaly/README_phase2.md`'s "Phase 2," which is the zero-day/anomaly track**; don't assume "Phase N" means the same thing across docs). `docs/decompiler_comparison_plan.md` and `docs/family_pattern_discovery_plan.md` both self-label "planning document — no code implemented yet," but their pipelines are actually built and have produced results (`results/rigor/`, `results/patterns/`; see commits like "Add Phase 1 rigor results" and "Phase 5 family signature cards ... after complete GNNExplainer run") — treat the self-labels as stale, not the plans. `docs/FYP_Completion_Plan.md` (base O1–O5 status) and `docs/Final_Evaluation_Master_Plan.md` (extends it: balanced dataset + zero-day) are the supervisor-facing status docs.

## The "6 graph types" mental model

Almost everything is a matrix of **3 decompilers × 2 graph representations**:

- Decompilers: **angr**, **ghidra**, **radare2**
- Graph types: **CFG** (basic-block control flow) and **FCG** (function call graph)

This yields directories like `data/processed/<tool>_<type>_graphs/` (e.g. `ghidra_fcg_graphs/`) and reports like `results/feature_report_pe/feature_report_<tool>_<type>.md`. Each decompiler has its own extractor class (`AngrExtractor`, `GhidraExtractor`, `Radare2Extractor`) exposing `extract_cfg()` and `extract_cg()` (FCG), returning a NetworkX `DiGraph` (or `None` on failure). Graphs are persisted as `.pkl` pickles.

**Fair comparison depends on a shared manifest — and, for the rigor pipeline, on cluster-aware splitting.** Several manifests coexist; pick the one your script's docstring names:
- `data/common_graphs/common_manifest_labeled.txt` — the original 1,800-binary common-manifest set (all 6 extractions succeeded).
- `data/processed/balanced_manifest.txt` — an earlier balanced sample (used by some multiseed/binary-GNN runs).
- `data/processed/balanced_family_manifest_v2.txt` — the current **cluster-aware** balanced manifest (`scripts/build_balanced_manifest.py`), paired with `data/processed/cluster_map.csv` (WL-hash duplicate clusters, keyed on the angr FCG) and `results/rigor/cv_fold_assignments.csv` (one shared 5×5 `StratifiedGroupKFold` assignment used by every decompiler/model so Friedman-test blocks are matched). **A duplicate cluster must never span a train/test split or CV fold** — this is enforced by `src/models/split_utils.py` and was previously a real bug (see commit "Fix baseline CV fold leak"). When adding an experiment on the rigor track, route through `split_utils.py` / `cv_fold_assignments.csv`, not a fresh random split.

Family labels are fixed in `src/models/malware_graph_dataset.py` → `FAMILY_TO_LABEL` (6 classes: Benign, Locker, Mediyes, Winwebsec, Zbot, Zeroaccess). `MalwareGraphDataset` also supports `binary_mode=True`, which collapses labels to `{0: Benign, 1: Malware}` and `num_classes` to 2.

## Pipeline flow

```
raw PE binaries
   └─ batch_runner.py ──► <tool>_<type>_graphs/*.pkl  (NetworkX DiGraphs) + batch_results.csv
        ├─ stability_analysis.py ──► results/stability_report_{cfg,fcg}[_v2]/   (O1)
        ├─ features/pe_feature_pipeline.py ──► results/feature_report_pe[_v2]/  (O2: 10 topological + 26 spectral feats)
        └─ models/malware_graph_dataset.py (PyG Dataset; binary_mode toggles 6-class vs Benign/Malware)
              ├─ models/train.py ──► models/checkpoints/*.pt + gnn_results.json   (O3 GNN, multi-class or --binary)
              ├─ models/evaluate.py ──► results/evaluation/  (O3 baselines RF/SVM/XGB + GNN re-eval + Wilcoxon)
              ├─ models/decompiler_impact_experiment.py ──► 3×2 impact matrix
              ├─ models/tune_baselines.py / baseline_group_cv.py ──► results/rigor/baseline_cv_scores.csv (RF/SVM/XGB, group-aware CV)
              ├─ scripts/cross_decompiler_eval.py ──► results/rigor/cross_decompiler/ (train tool A, test tool B)
              ├─ scripts/decompiler_significance.py / stability_significance.py / dedup_report.py ──► results/rigor/*.md (Friedman/Nemenyi/Wilcoxon over matched folds)
              ├─ explainability/family_signatures.py (P1) + motif_analysis.py (P2) + gnn_explainer_runner.py (P3) ──► results/patterns/  (O4: per-family signatures, triangulated)
              │      └─ explainability/validate_signatures.py + build_signature_cards.py ──► results/patterns/family_signatures.md/.json, triangulation_matrix.md
              └─ anomaly/run_phase2.py ──► results/phase2/ (P1: zero-day / open-set detectors, LOO AUC)
```

GNN node features are **derived from topology** (in/out degree, total degree, clustering, is_leaf — `NUM_NODE_FEATURES = 5`) since decompiler graphs carry no inherent node features; `train.py` falls back to a constant feature vector when `data.x` is missing.

## Explainability / family signatures (`src/explainability/`, O4)

Three independent evidence levels, combined only when ≥2 agree (triangulation, per `docs/family_pattern_discovery_plan.md`):
- `family_signatures.py` (P1) — per-family one-vs-rest Cliff's delta + Holm-corrected Mann-Whitney on the 36 handcrafted features, plus fold-wise RF/XGBoost importances.
- `motif_analysis.py` (P2) — a 22-dim motif vector (6 size-normalized base motifs + 16-class directed triad census), enrichment tested against degree-preserving null-model randomizations (z ≥ 2).
- `gnn_explainer_runner.py` (P3) — PyG `GNNExplainer` over the rigor checkpoints (all 5 seeds), on correctly-classified test graphs only; explanation subgraphs are fingerprinted with the P2 motif vector.
- `validate_signatures.py` — fidelity, seed stability, cross-tool consistency, held-out sanity floor.
- `build_signature_cards.py` — aggregates into `family_signatures.md/.json` (webapp-loadable) + `triangulation_matrix.md` + an audit of `webapp/backend/app.py::_heuristic_classify`'s hard-coded rules against the discovered signatures.

Discovery runs on **training folds only** and on **cluster representatives** (one binary per WL-hash cluster) to avoid both test leakage and duplicate-inflated statistics; graphs under 10 nodes (radare2 unpacker stubs) are excluded from P2/P3.

## Zero-day / open-set detection (`src/anomaly/`, P1)

Framed as (1) unseen-family generalization (leave-one-family-out) and (2) open-set rejection ("Unknown" instead of a forced wrong label), since literal zero-day detection can't be proven on a fixed corpus. Six modules, combined into a weighted ensemble:

- `isolation_forest.py` — IF on the 36 topological+spectral features
- `deep_svdd.py` — neural hypersphere OOD (`global` and `per_family` modes)
- `mc_dropout.py` — predictive entropy from T=50 stochastic passes on a trained GCN
- `mahalanobis.py` — Mahalanobis distance in GCN penultimate-layer space (per-class Gaussians)
- `ensemble_ood.py` — weighted combination of the above; `generate_alert()` produces the webapp-ready zero-day alert dict; **leave-one-out AUC is the primary metric**
- `novel_clustering.py` — UMAP + HDBSCAN clustering of GCN embeddings to surface novel-family clusters

Imports in `src/anomaly/__init__.py` are lazy (`__getattr__`-based) so heavy optional deps (torch_geometric, umap-learn, hdbscan, plotly) are only pulled in when that specific detector is used. Full details, expected AUC ranges, and output layout: `src/anomaly/README_phase2.md`. Run via `python src/anomaly/run_phase2.py` (supports `--detectors`, `--skip-svdd`, custom `--checkpoint`/`--feature-csv`).

## Commands

The conda env is **`malware-analysis`** (Python 3.10). The heavy `*.sh` runners assume a **Linux GPU/HPC box with conda + tmux** (see `setup_hpc_env.md`, `scripts/setup_analysis_vm.sh`); the local dev machine here is Windows, so on Windows invoke the underlying Python directly rather than the shell scripts.

For the full per-stage command reference (extraction, stability, features, GNN training, rigor pipeline, explainability, zero-day detection) and the test suite notes, see the `pipeline-commands` skill.

## Important conventions & gotchas

- **`train.py` uses bare imports** (`from gnn_models import GCN`, `from malware_graph_dataset import ...`). These resolve only because Python puts the script's own directory (`src/models/`) on `sys.path[0]`. Always launch it as `python src/models/train.py` from the project root — importing it as a module will break. Other entry points instead insert the project root onto `sys.path` and import via `from src...`.
- **`global_mean_pool` is the correct pooling in `gnn_models.py`** (both GCN and GIN). `global_add_pool` (summed embeddings, biased toward large benign graphs) was a fixed bug — if you see it reintroduced, that's a regression, not a style choice.
- **Binary vs multi-class checkpoints are named differently**: `models/checkpoints/best_<model>_<tool>_<graph_type>.pt` (6-class) vs `..._binary.pt` (Benign/Malware), plus `..._rigor_seed<N>.pt` for the multi-seed rigor runs; controlled by `train.py --binary` / `--checkpoint-suffix` / `--seed`.
- **Ghidra needs `GHIDRA_HOME`** exported (the extractor raises if unset) and shells out to `support/analyzeHeadless` running `scripts/ghidra_headless_{script,cfg}.py`. It also falls back to a hardcoded `JAVA_HOME` if none is set. Angr and radare2 are pip/`~/.local/bin` installed; `batch_runner.py` prepends `~/.local/bin` to PATH for workers.
- **Config is centralized in `config/config.yaml`** (paths, decompiler timeouts/modes, stability metrics, feature lists, training hyperparameters, `explainability.*`/`pattern_discovery.*`, webapp limits) — but most of the rigor and explainability scripts take their own CLI args instead of reading it, so don't assume changing `config.yaml` affects them; check the script's `argparse` defaults.
- **`.gitignore` excludes all data and artifacts**: `data/`, binaries (`*.exe/.dll/.bin`), `*.zip`/`*.7z`/`*.rar` (including large graph-bundle exports dropped at repo root, e.g. `cfg_graphs.zip`), and `*.pkl`/`*.pt`/`*.pth` — *except* checkpoints under `models/checkpoints/`. Do not commit datasets, binaries, or loose graph pickles. Several reference/report files (`*.docx`, `*.pptx`, `proposal_text.txt`, `Dike.md`, `project_walkthrough.md`, internal planning docs) are also gitignored — but `project_report.html`/`.md` (multi-MB generated writeups) **are** tracked at repo root; be careful not to blow up diffs by regenerating them casually.
- **Live malware handling has a dedicated SOP**: `docs/malware_handling_sop.md` — samples fetched via `scripts/fetch_malwarebazaar.py` (MalwareBazaar, needs `MB_AUTH_KEY`) are Windows PE files analyzed statically only, on an isolated Ubuntu VM/HPC box, never on the dev laptop or the webapp host; never execute a sample.
- **The webapp inference path uses radare2 only** (`upload → validate → decompile (Radare2) → extract features → classify`), not all three decompilers, and its classifier (`_classify_features` in `webapp/backend/app.py`) tries a saved `models/checkpoints/xgboost_radare2_cfg.pkl` pipeline first and **falls back to a hand-written heuristic scorer** (`_heuristic_classify`) if no pickle exists — check which path is actually active before trusting webapp output as "the model's" prediction. `build_signature_cards.py` produces `webapp_rules_audit.md`, which cross-checks that heuristic's hard-coded rules against the discovered family signatures.
- Batch extraction is multiprocessing-based with a **per-binary 300s timeout** (`config.decompiler.timeout_seconds` / `TIMEOUT_SECONDS`); failures are recorded as rows in `batch_results.csv` rather than aborting the run.

## Reference docs

`docs/research_overview.md` — single map of all four phases (read first). `docs/Final_Evaluation_Master_Plan.md` extends `docs/FYP_Completion_Plan.md` (base O1–O5 status). `docs/decompiler_comparison_plan.md` (rigor/significance-testing methodology) and `docs/family_pattern_discovery_plan.md` (O4 explainability methodology) are the detailed plans behind the Commands above, each with a matching `docs/phase{1,2}_checklist.md` execution log and `docs/phase1_results_summary.md`. `docs/zero_day_research_evaluation.md` and `docs/webapp_report_plan.md` cover the P1 and O5 tracks respectively. `feature_engineering_deep_dive.md` details the 36-feature set; `project_report.md` / `project_walkthrough.md` give the full writeup; `src/anomaly/README_phase2.md` covers the zero-day detector internals. README has dataset descriptions (MalNet-Tiny, BODMAS, Microsoft BIG 2015); `docs/malware_handling_sop.md` covers live-sample handling.
