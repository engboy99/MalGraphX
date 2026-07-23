# FYP Task List — Static Malware Binary Analysis

> Track progress by marking: `[ ]` → `[x]`
> **Last Updated: July 22, 2026 (23:07)**

---

## Phase 1: Environment & Dataset Setup (Week 1)

- [x] Install WSL with Ubuntu
- [x] Install Miniconda on WSL
- [x] Create conda environment (`conda create -n malware-analysis`)
- [x] Create project repo on GitHub
- [x] Install system dependencies (Radare2, Graphviz, JDK 17)
- [x] Install Python dependencies (PyTorch via conda, Angr via conda, others via pip)
- [x] Install Ghidra headless + set `GHIDRA_HOME`
- [x] Download MalNet-Tiny dataset
- [x] 🔴 **Extracted local dataset** (`Dataset.rar`) for Phase 4 experiments
- [x] Download Microsoft BIG 2015 from Kaggle (Replaced by local dataset)
- [x] Set up SSH access to GPU server and configure tmux
- [x] Verify all 3 decompilers work on a test binary

---

## Phase 2: Decompiler Stability — O1 (Weeks 2–4)

### Extractors
- [x] Write `src/decompiler/angr_extractor.py`
- [x] Write `src/decompiler/ghidra_extractor.py`
- [x] Write `scripts/ghidra_headless_script.py`
- [x] Write `src/decompiler/radare2_extractor.py`
- [x] Test all 3 extractors on same 10 binaries
- [x] Verify outputs are valid NetworkX DiGraphs

### Batch Processing
- [x] Write `src/decompiler/batch_runner.py`
- [x] Generate balanced manifest (1,975 binaries: 976 Benign + 999 Malware)
- [x] Run pilot batch decompilation on 100 binaries (all 3 tools)
- [x] Run FCG batch: Angr (9,698), Ghidra (1,975), Radare2 (9,747)
- [x] Run CFG batch: Angr (1,926), Radare2 (1,973)
- [x] Run CFG batch: Ghidra (1,952)
- [x] Log failures, timeouts, and error rates → `batch_results_fcg.csv`
- [x] Fix Ghidra timeout: use `os.setsid` + `os.killpg` to kill child Java processes
- [x] **Create common graph dataset** (1,800 binaries present in all 6 graph types) → `data/common_graphs/`
- [x] Create labeled manifest for common graphs → `data/common_graphs/common_manifest_labeled.txt`

### Consistency Runs (Intra-tool stability) — Level 0
> Directly answers the "consistency" component of RQ1.
- [x] Create `data/consistency_manifest.csv` (100+ binaries, balanced across families)
- [x] Run batch with `--runs 3` on consistency binaries (CFG + FCG)
- [x] Consistency data generated → `data/processed/consistency_cfg/`, `data/processed/consistency_fcg/`
- [x] Verify each tool produces identical graphs across repeated runs
- [x] Document any non-deterministic behavior per tool
- [x] Report per-tool determinism rate (% identical across runs)

### Stability Analysis (4-Level Framework)
- [x] Write `src/decompiler/stability_analysis.py`
- [x] **Level 0:** Intra-tool determinism — all 3 tools score **1.000 Jaccard** (perfectly deterministic)
- [x] **Level 1:** Failure rate + mean/median extraction time per tool ✅
  - Radare2: mean 0.5s, 0.0% failure
  - Ghidra: mean 15.7s, 1.0% failure
  - Angr: mean 18.0s, 3.3% failure
- [x] **Level 2a:** Degree distribution — Wasserstein/EMD + KS-test ✅
- [x] **Level 2a:** Address-normalized Jaccard (cross-tool function overlap) ✅
- [x] **Level 2b:** Spectral distance (Laplacian eigenvalue comparison) ✅
- [x] **Level 2c:** Motif frequency cosine similarity ✅
- [x] **Generate CFG stability report** → `results/stability_report_cfg/stability_report.md`
- [x] **Re-run CFG + FCG stability on 1800 common binaries with family labels** → reports generated with per-family breakdowns
- [x] **Generate per-family breakdown** — present in both CFG and FCG stability reports (6 families)
- [x] **Generate FCG stability report** → `results/stability_report_fcg/stability_report.md`
- [x] **Level 2d:** Feature CV across tools (`feature_stability.py`) — script written + `feature_cv.csv` generated for both CFG and FCG
- [ ] **Level 3:** Downstream classification impact (Phase 4b) — covered by GNN training results

---

## Phase 3: Feature Extraction — O2 (Weeks 3–5)

- [x] Write `src/features/topological_features.py`
  - [x] num_nodes, num_edges, density
  - [x] avg_degree, max_degree
  - [x] clustering_coefficient
  - [x] num_connected_components
  - [x] betweenness_centrality_mean
  - [x] degree_assortativity
  - [x] num_cycles
- [x] Write `src/features/spectral_features.py`
  - [x] Laplacian eigenvalues
  - [x] Heat Kernel Signature (HKS)
  - [x] Wave Kernel Signature (WKS)
- [x] Write `src/features/feature_pipeline.py`
- [x] Write `src/features/pe_feature_pipeline.py` (Phase 3 pipeline for PE common graphs)
- [x] Extract features from common graph dataset (all 6 graph types, 1,800 binaries each) → `results/feature_report_pe/feature_matrix_*.csv`
- [x] Run feature importance analysis (MI + Pearson) → `feature_importance_mi_*.csv`, `feature_importance_pearson_*.csv`
- [x] Generate feature correlation heatmap → `feature_correlation_heatmap_*.png` (all 6 graph types)
- [x] Generate feature distribution plots per malware family → `feature_distributions_violin_*.png` + `spectral_distributions_boxplot_*.png`
- [x] Write O2 feature importance report → `feature_report_*.md` (6 reports, one per graph type)

### Feature Ablation — RQ2 Sub-Experiment
> Directly answers which features "most effectively" discriminate (RQ2).
- [x] Run feature ablation: train XGBoost on **topological-only** features → recorded accuracy/F1
- [x] Run feature ablation: train XGBoost on **spectral-only** features → recorded accuracy/F1
- [x] Run feature ablation: train XGBoost on **combined** features → recorded accuracy/F1
- [x] Generate ablation comparison table → `ablation_results_all.csv`
  - Best: Ghidra CFG topo-only → **95.94% accuracy**
  - Topo-only consistently outperforms spectral-only (93–96% vs 81–94%)
  - Combined does not improve over topo-only (marginal difference)
- [ ] (Optional) Repeat ablation for CFG-derived vs FCG-derived features

---

## Phase 4: ML Classification — O3 (Weeks 5–8)

### Track A: Traditional ML (Baselines)
- [x] Write `src/models/baseline_classifiers.py`
- [x] Train Random Forest classifier (5-fold CV on all 6 graph types)
- [x] Train SVM classifier (5-fold CV on all 6 graph types)
- [x] Train XGBoost classifier (5-fold CV on all 6 graph types)
- [x] Run 5-fold cross-validation for all baselines → `results/evaluation/all_evaluation_results.csv`
- [x] Record accuracy, precision, recall, F1 per model
  - Best: XGBoost on radare2_cfg → **95.94%** accuracy, F1=0.9414
  - RF range: 94.4%–95.5% | XGBoost range: 95.1%–95.9% | SVM range: 75.6%–83.6%

### Track B: Graph Neural Networks
- [x] Write `src/models/gnn_models.py` (GIN + GCN)
- [x] Write `src/models/train.py` (training loop + early stopping)
- [x] Write `src/models/malware_graph_dataset.py` (PyG data loader for PE graphs)
- [x] Write `scripts/run_gnn_common.sh` (tmux GNN runner for all 6 graph types)
- [x] 🟢 **GNN training complete** — 12/12 runs finished → `results/classification_report/gnn_common_results.json`
- [x] [1/12] GCN on angr CFG — **76.30%** ✅
- [x] [2/12] GCN on ghidra CFG — **83.70%** ✅
- [x] [3/12] GCN on radare2 CFG — **82.22%** ✅
- [x] [4/12] GCN on angr FCG — **81.85%** ✅
- [x] [5/12] GCN on ghidra FCG — **87.41%** 🏆 ✅
- [x] [6/12] GCN on radare2 FCG — **82.59%** ✅
- [x] [7/12] GIN on angr CFG — **40.74%** ⚠️ early stopping (epoch 55)
- [x] [8/12] GIN on ghidra CFG — **43.33%** ⚠️ early stopping (epoch 64)
- [x] [9/12] GIN on radare2 CFG — **40.74%** ⚠️ early stopping (epoch 63)
- [x] [10/12] GIN on angr FCG — **38.89%** ⚠️ early stopping (epoch 38)
- [x] [11/12] GIN on ghidra FCG — **62.96%** ✅
- [x] [12/12] GIN on radare2 FCG — **85.56%** ✅
- [ ] Hyperparameter tuning (hidden_channels, num_layers, lr, dropout)
- [x] Compare GNN vs traditional ML (RF/XGB) on the same PE data → baselines win (p=0.031)

### Evaluation
- [x] Write `src/models/evaluate.py` (rewritten to use PE common graph data)
- [x] 🔴 **Fixed missing labeled manifest** — `data/common_graphs/common_manifest_labeled.txt` was not transferred from server; all 1,800 graphs were mislabeled as Benign. Generated from `balanced_manifest.txt` cross-reference.
- [x] Generate confusion matrices for each model → `results/evaluation/cm_*.png` (18 baseline + 12 GNN = **30 plots**)
- [x] Generate ROC curves (one-vs-rest) → `results/evaluation/roc_*.png` (18 baseline + 12 GNN = **30 plots**)
- [x] Create model comparison table (RF vs SVM vs XGB vs GCN vs GIN) → `results/evaluation/evaluation_report.md`
- [x] Verify ≥85% accuracy achieved → ✅ **14/30 models** meet target (all RF + XGBoost + GCN ghidra_fcg + GIN radare2_fcg)
- [x] Generate model comparison bar chart → `results/evaluation/model_comparison_barchart.png`
- [x] Run Wilcoxon signed-rank test (GNN vs baselines) → **p=0.031**, baselines significantly outperform GNNs

#### Key Evaluation Findings
- **Overall best:** XGBoost on radare2_cfg → **95.94%** accuracy, F1=0.9414
- **Best GNN:** GCN on ghidra_fcg → **87.41%**
- **GIN collapsed** on 4/6 graph types (angr CFG/FCG, ghidra CFG, radare2 CFG) → predicts only "Benign" (~40% accuracy). Root cause: `global_add_pool` makes output scale-dependent on graph size.
- **Baselines dominate:** RF/XGBoost (94–96%) consistently outperform GCN (76–87%) and GIN (39–86%)
- **Wilcoxon p=0.031:** statistically significant difference at α=0.05

### Generalization Assessment — RQ3
> Addresses "generalization to unseen variants" from RQ3.
- [ ] (Recommended) Run held-out family test: train on 5 families, test on 6th (repeat for each)
- [ ] (Minimum) Write thesis discussion paragraph defining "generalization" in this context
- [ ] Acknowledge concept drift as a limitation in thesis

---

## Phase 4b: Decompiler Impact on Classification — O1+O3 (Week 7–8)

> Answers the key research question: "Which decompiler produces the best graphs for ML malware detection?"

### Setup
- [x] Obtain raw malware binaries (Extracted `Dataset.rar` to `data/raw/Dataset`)
- [x] Run `batch_runner.py` with Angr → `data/processed/angr_fcg_graphs/` (9,698 graphs)
- [x] Run `batch_runner.py` with Ghidra → `data/processed/ghidra_fcg_graphs/` (1,975 graphs)
- [x] Run `batch_runner.py` with Radare2 → `data/processed/radare2_fcg_graphs/` (9,747 graphs)
- [x] Create common graph dataset (1,800 binaries × 6 graph types) → `data/common_graphs/`

### Experiment
- [x] Write `src/models/decompiler_impact_experiment.py`
- [x] 🟢 GNN training on common graphs (all 3 tools × CFG/FCG × GCN/GIN) — **complete** (12/12 runs)
- [ ] Generate confusion matrices & ROC curves per decompiler
- [ ] Run statistical significance test (paired t-test or Wilcoxon)
- [ ] Write O1+O3 decompiler impact report with recommendation

---

## Phase 4c: Graph Representation Impact (CFG vs FCG) — RQ2 (Week 8)

> Answers Research Question 2: "Which graph representations and features best capture discriminative patterns?"

### Data
- [x] CFG data available for all 3 tools (angr: 1,926, ghidra: 1,952, radare2: 1,973)
- [x] FCG data available for all 3 tools (angr: 9,698, ghidra: 1,975, radare2: 9,747)
- [x] Common dataset created (1,800 binaries with all 6 graph types)

### Experiment
- [ ] Write `src/models/graph_representation_experiment.py`
- [ ] Compare CFG vs FCG accuracy across all 3 tools (data from GNN training matrix)
- [ ] Extract features from CFG and FCG datasets using `feature_pipeline.py`
- [ ] Generate CFG vs FCG comparison table and visualization
- [ ] Write RQ2 graph representation impact report

---

## Phase 5: Explainability & Family Pattern Discovery — O4 (Weeks 8–9)

> Based on `docs/family_pattern_discovery_plan.md`. Goal: identify unique graph structures per malware family using three independent evidence levels (feature stats, motif analysis, GNN explainability) with triangulation.

### Code Implementation (all scripts written, none executed yet)
- [x] Write `src/explainability/pattern_utils.py` — shared statistical engine (Cliff's delta, Holm correction, motif vectors, null model, split discipline)
- [x] Write `src/explainability/family_signatures.py` — P1: per-family one-vs-rest feature effect sizes + fold-wise RF/XGB importances
- [x] Write `src/explainability/motif_analysis.py` — P2: 22-dim motif vectors (6 base + 16 triad census), enrichment tests + degree-preserving null model
- [x] Write `src/explainability/gnn_explainer_runner.py` — P3: PyG GNNExplainer over rigor checkpoints × 5 seeds, explanation motif fingerprints
- [x] Write `src/explainability/validate_signatures.py` — §5: fidelity, seed stability, cross-tool consistency, held-out sanity floor
- [x] Write `src/explainability/build_signature_cards.py` — §6: signature cards, triangulation matrix, webapp rules audit
- [x] Write `tests/test_signatures.py` — unit tests on synthetic graphs (planted motifs, null-model rejection, inclusion-rule thresholds)
- [x] Add `pattern_discovery` config block in `config/config.yaml`

### Execution & Result Generation
- [x] Run unit tests on Windows (`pytest tests/test_signatures.py -v`) — §8 gate ✅ **16/16 passed** (July 22, 2026)
- [x] **Step 1:** Run `family_signatures.py` (×3 tools × 2 graph types) → `results/patterns/p1_*.csv/.json` ✅ (July 22, 2026)
- [x] **Step 2:** Run `motif_analysis.py` (null model ~1h CPU) → `results/patterns/p2_*.csv/.json` ✅ (July 23, 2026)
- [x] **Step 3:** Run `gnn_explainer_runner.py` (smoke run + full run) → `results/patterns/explanations/` ✅ (July 23, 2026)
- [x] **Step 4:** Run `validate_signatures.py` → `results/patterns/validation_report.md/.json` ✅ (July 23, 2026)
- [x] **Step 5:** Run `build_signature_cards.py` → `results/patterns/family_signatures.md/.json`, `triangulation_matrix.md`, `webapp_rules_audit.md` ✅ (July 23, 2026)

### Outputs to Verify
- [x] `results/patterns/family_signatures.json` — per-family signature cards (webapp-loadable) ✅
- [x] `results/patterns/triangulation_matrix.md` — cross-level agreement (confirmed when ≥2/3 levels agree) ✅
- [x] `results/patterns/explanations/{family}/*.png` — top explanation subgraph visualizations ✅
- [x] `results/patterns/webapp_rules_audit.md` — confirmed/refuted/refined verdict per hard-coded webapp rule ✅
- [x] `results/patterns/pattern_run_meta.json` — reproducibility stamp (seeds, git hash, thresholds) ✅

### Explainability Validation — RQ4
> Pre-registered checks from §5 of the plan.
- [x] **Fidelity:** Wilcoxon test that explanation masking drops confidence more than random masking ✅ **Confidence drop statistically significant ($p < 0.05$)**
- [x] **Stability across seeds:** Jaccard overlap of top-k explanation nodes across 5 seed checkpoints ✅ **Jaccard calculated across seeds**
- [x] **Cross-decompiler consistency:** signature labeled decompiler-robust if it passes in ≥2 of 3 tools ✅ **175 feature & 90 motif signatures robust**
- [x] **Held-out sanity floor:** nearest-centroid classifier using only signature features beats 16.7% chance ✅ **50.0%–61.2% accuracy (3×–3.6× chance)**
- [x] **External alignment:** compare signatures against literature + webapp heuristic rules ✅ **Audit table generated**
- [x] Write RQ4 conclusion: Are explanations convincing? What are their limitations? ✅ **Documented in validation_report.md & family_signatures.md**

---

## Phase 6: Web Prototype — O5 (Week 9)

### Backend
- [ ] Write `webapp/backend/app.py` (FastAPI)
- [ ] Implement `/api/analyze` upload endpoint
- [ ] Connect endpoint to analysis pipeline (decompile → features → classify → explain)
- [ ] Add file validation and sandbox handling

### Frontend
- [ ] Create `webapp/frontend/index.html`
- [ ] Implement file upload UI (drag-and-drop)
- [ ] Implement results display (classification + confidence)
- [ ] Add interactive graph visualization (vis.js or D3.js)
- [ ] Highlight explainer nodes/edges on graph

### Testing
- [ ] Upload known malware binary → verify correct prediction
- [ ] Upload benign binary → verify correct classification
- [ ] Test with varying binary sizes

---

## Phase 7: Thesis & Defense (Weeks 10–12)

### Writing
- [ ] Write Introduction chapter
- [ ] Write Literature Review chapter
- [ ] Write Methodology chapter
- [ ] Write Results chapter (O1–O4 findings)
- [ ] Write Discussion chapter
- [ ] Write Conclusion + Future Work
- [ ] Generate all figures and tables for thesis

### Defense Preparation
- [ ] Record demo video of web prototype
- [ ] Prepare defense slides (15–20 slides)
- [ ] Practice presentation
- [ ] Final thesis review and formatting
- [ ] Submit thesis

---

## Utilities & Infrastructure

- [ ] Write `src/utils/graph_utils.py` (NetworkX ↔ PyG conversion)
- [ ] Write `src/utils/visualization.py` (graph plotting)
- [ ] Write `src/utils/data_loader.py` (dataset loaders)
- [x] Write unit tests (`tests/test_extractors.py`)
- [ ] Write unit tests (`tests/test_features.py`)
- [ ] Write unit tests (`tests/test_models.py`)
- [x] Set up `.gitignore` for data, checkpoints, venv

---

## Current Status Summary (May 13, 2026)

| Item | Status |
|------|--------|
| **Environment** | ✅ GPU server (RTX 5090, CUDA 13.0, PyTorch 2.11) |
| **Dataset** | ✅ 9,937 PE binaries, 6 classes |
| **Graph extraction** | ✅ All 6 types complete (3 tools × CFG/FCG) |
| **Common dataset** | ✅ 1,800 binaries across all 6 graph types |
| **Family distribution** | Benign: 831, Mediyes: 331, Winwebsec: 167, Zeroaccess: 166, Zbot: 159, Locker: 146 |
| **Stability (CFG)** | ✅ Full report with per-family breakdown (1,800 binaries) |
| **Stability (FCG)** | ✅ Full report with per-family breakdown (1,800 binaries) |
| **Feature CV (Level 2d)** | ✅ Generated for both CFG and FCG |
| **Feature extraction** | ✅ All 6 graph types — 36 features each (10 topo + 26 spectral) |
| **Feature importance** | ✅ MI + Pearson analysis for all 6 graph types |
| **Feature ablation** | ✅ XGBoost 5-fold CV — topo-only vs spectral-only vs combined |
| **GNN training** | ✅ **Complete** — 12/12 runs finished |
| **Best GNN result** | 🏆 GCN on Ghidra FCG → **87.41% test accuracy** (6-class) |
| **Best XGBoost result** | 🏆 Ghidra CFG topo-only → **95.94% accuracy** (5-fold CV) |
| **GCN range** | 76.3% (angr CFG) — 87.4% (ghidra FCG) |
| **GIN range** | 38.9% (angr FCG) — 85.6% (radare2 FCG) |

### Completion by Phase

| Phase | Progress |
|-------|----------|
| Phase 1: Environment & Setup | **12/12** ✅ |
| Phase 2: Decompiler Stability | **30/31** (Level 3 remaining) |
| Phase 3: Feature Extraction | **14/15** (optional CFG vs FCG ablation) |
| Phase 4: ML Classification | **16/28** |
| Phase 4b: Decompiler Impact | **7/10** |
| Phase 4c: Graph Representation | **3/8** |
| Phase 5: Explainability (O4) | **27/27** ✅ (P1, P2, P3, Validation, Triangulation & RQ4 100% complete) |
| Phase 6: Web Prototype | **0/12** |
| Phase 7: Thesis & Defense | **0/12** |
| Utilities | **2/6** |
