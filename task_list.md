# FYP Task List — Static Malware Binary Analysis

> Track progress by marking: `[ ]` → `[x]`
> **Last Updated: May 12, 2026**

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
- [ ] 🔄 **Re-run CFG + FCG stability on 1800 common binaries with family labels** — running in background (`results/stability_all.log`)
- [ ] **Generate per-family breakdown** (was "Unknown" — will be correct after re-run completes)
- [ ] **Generate FCG stability report** → `results/stability_report_fcg/stability_report.md`
- [ ] **Level 2d:** Feature CV across tools (`feature_stability.py`) — script not yet written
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
- [ ] Extract features from MalNet-Tiny graphs
- [ ] Run feature importance analysis (correlation, mutual info)
- [ ] Generate feature correlation heatmap
- [ ] Generate feature distribution plots per malware family
- [ ] Write O2 feature importance report

### Feature Ablation — RQ2 Sub-Experiment
> Directly answers which features "most effectively" discriminate (RQ2).
- [ ] Run feature ablation: train XGBoost on **topological-only** features → record accuracy/F1
- [ ] Run feature ablation: train XGBoost on **spectral-only** features → record accuracy/F1
- [ ] Run feature ablation: train XGBoost on **combined** features → record accuracy/F1
- [ ] Generate ablation comparison table
- [ ] (Optional) Repeat ablation for CFG-derived vs FCG-derived features

---

## Phase 4: ML Classification — O3 (Weeks 5–8)

### Track A: Traditional ML (Baselines)
- [x] Write `src/models/baseline_classifiers.py`
- [ ] Train Random Forest classifier
- [ ] Train SVM classifier
- [ ] Train XGBoost classifier
- [ ] Run 5-fold cross-validation for all baselines
- [ ] Record accuracy, precision, recall, F1 per model → saved to `results/classification_report/baseline_results.csv`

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
- [ ] Compare GNN vs traditional ML (RF/XGB) on the same PE data

### Evaluation
- [x] Write `src/models/evaluate.py`
- [ ] Generate confusion matrices for each model
- [ ] Generate ROC curves (one-vs-rest)
- [ ] Create model comparison table (RF vs SVM vs XGB vs GCN vs GIN)
- [ ] Verify ≥85% accuracy achieved
- [ ] Run Wilcoxon signed-rank test (GNN vs baselines)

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
- [x] 🔄 GNN training on common graphs (all 3 tools × CFG/FCG × GCN/GIN) — running in tmux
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

## Phase 5: Explainability — O4 (Weeks 8–9)

- [ ] Write `src/explainability/gnn_explainer.py`
- [ ] Run GNNExplainer on best model for each family
- [ ] Extract top-k important nodes and edges per family
- [ ] Write `src/explainability/pattern_discovery.py`
- [ ] Identify recurring subgraph motifs per family
- [ ] Write `src/explainability/attention_viz.py` (if using GAT)
- [ ] Generate per-family subgraph visualizations
- [ ] Compare discovered patterns with literature (e.g., ransomware "star")
- [ ] Write O4 pattern catalog

### Explainability Validation — RQ4
> Provides research-quality evidence that explanations are "convincing" (RQ4).
- [ ] Select 5–10 case study samples (1–2 per family with known behavior from literature)
- [ ] Document known malware behavior for each case study sample
- [ ] Run GNNExplainer on case studies → assess alignment with known behavior
- [ ] Generate case study validation table (`Sample | Family | Known Behavior | Highlighted Subgraph | Alignment?`)
- [ ] Implement `compute_fidelity()` — measure confidence drop when important subgraph is masked
- [ ] Report mean fidelity ± std per family
- [ ] (Optional) Run explanation stability test: GNNExplainer 5× with different seeds, measure Jaccard overlap
- [ ] Write RQ4 conclusion: Are explanations convincing? What are their limitations?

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
- [ ] Write unit tests (`tests/test_extractors.py`)
- [ ] Write unit tests (`tests/test_features.py`)
- [ ] Write unit tests (`tests/test_models.py`)
- [ ] Set up `.gitignore` for data, checkpoints, venv

---

## Current Status Summary (May 12, 2026)

| Item | Status |
|------|--------|
| **Environment** | ✅ GPU server (RTX 5090, CUDA 13.0, PyTorch 2.11) |
| **Dataset** | ✅ 9,937 PE binaries, 6 classes |
| **Graph extraction** | ✅ All 6 types complete (3 tools × CFG/FCG) |
| **Common dataset** | ✅ 1,800 binaries across all 6 graph types |
| **Family distribution** | Benign: 831, Mediyes: 331, Winwebsec: 167, Zeroaccess: 166, Zbot: 159, Locker: 146 |
| **Stability report (CFG)** | ✅ Generated |
| **GNN training** | ✅ **Complete** — 12/12 runs finished |
| **Best result** | 🏆 GCN on Ghidra FCG → **87.41% test accuracy** (6-class) |
| **GCN range** | 76.3% (angr CFG) — 87.4% (ghidra FCG) |
| **GIN range** | 38.9% (angr FCG) — 85.6% (radare2 FCG). Most runs hit early stopping due to sparse features + sum pooling mismatch |

