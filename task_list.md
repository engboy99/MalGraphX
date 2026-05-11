# FYP Task List — Static Malware Binary Analysis

> Track progress by marking: `[ ]` → `[x]`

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
- [ ] Set up SSH access to GPU server and configure tmux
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
- [x] 🔄 Run CFG batch: Ghidra (~1,541/1,975 — in progress)
- [x] Log failures, timeouts, and error rates → `batch_results_fcg.csv`
- [x] Fix Radare2 bug: `func.get('offset')` → `func.get('addr')`
- [x] Fix Ghidra bug: Jython encoding error (em dash in comment)
- [x] Fix Ghidra timeout: use `os.setsid` + `os.killpg` to kill child Java processes

### Consistency Runs (Intra-tool stability) — Level 0
> Directly answers the "consistency" component of RQ1.
- [ ] Create `data/consistency_manifest.csv` (100+ binaries, balanced across families)
- [ ] Run batch with `--runs 3` on 100 binaries to check tool self-consistency
- [ ] Verify each tool produces identical graphs across repeated runs
- [ ] Document any non-deterministic behavior per tool
- [ ] Report per-tool determinism rate (% identical across runs)

### Stability Analysis (4-Level Framework)
- [x] Write `src/decompiler/stability_analysis.py`
- [ ] **Level 0:** Intra-tool determinism test (above consistency runs)
- [x] **Level 1:** Failure rate, mean/median extraction time per tool
- [x] **Level 2a:** Degree distribution — Wasserstein/EMD + KS-test
- [x] **Level 2a:** Address-normalized Jaccard (cross-tool function overlap)
- [x] **Level 2b:** Spectral distance (Laplacian eigenvalue comparison) — 🔄 running
- [x] **Level 2c:** Motif frequency cosine similarity — 🔄 running
- [x] **Level 2d:** Feature CV across tools (`feature_stability.py`) — 🔄 running
- [x] Generate box plots, heatmaps, failure rate charts, per-family breakdown
- [x] Generate FCG stability report → `results/stability_report_fcg/`
- [ ] **Generate CFG stability sub-report** using Phase 4c CFG data → `results/stability_report_cfg/`
- [ ] Run intra-tool determinism test
- [ ] **Level 3:** Downstream classification impact (Phase 4b)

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
- [x] Extract features from MalNet-Tiny graphs
- [x] Run feature importance analysis (correlation, mutual info)
- [x] Generate feature correlation heatmap
- [x] Generate feature distribution plots per malware family
- [x] Write O2 feature importance report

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
- [x] Train Random Forest classifier — **83.50% accuracy**
- [x] Train SVM classifier — **73.24% accuracy**
- [x] Train XGBoost classifier — **83.54% accuracy**
- [x] Run 5-fold cross-validation for all baselines
- [x] Record accuracy, precision, recall, F1 per model → saved to `results/classification_report/baseline_results.csv`

### Track B: Graph Neural Networks
- [x] Write `src/models/gnn_models.py` (GIN + GCN)
- [x] Write `src/models/train.py` (training loop + early stopping)
- [x] Write `src/models/malware_graph_dataset.py` (PyG data loader for PE graphs)
- [ ] Update `train.py` to support PE malware dataset via `malware_graph_dataset.py`
- [ ] Train GIN on PE FCG dataset (GPU server — all 3 decompilers)
- [ ] Train GCN on PE FCG dataset (GPU server — all 3 decompilers)
- [ ] Train GIN on PE CFG dataset (GPU server — all 3 decompilers)
- [ ] Train GCN on PE CFG dataset (GPU server — all 3 decompilers)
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

### Experiment
- [ ] Write `src/models/decompiler_impact_experiment.py`
- [ ] Extract features from Angr graphs using `feature_pipeline.py`
- [ ] Extract features from Ghidra graphs using `feature_pipeline.py`
- [ ] Extract features from Radare2 graphs using `feature_pipeline.py`
- [ ] Train best ML model on Angr features → record accuracy/F1
- [ ] Train best ML model on Ghidra features → record accuracy/F1
- [ ] Train best ML model on Radare2 features → record accuracy/F1
- [ ] Generate decompiler impact comparison table
- [ ] Generate bar chart comparing accuracy per decompiler
- [ ] Run statistical significance test (paired t-test or Wilcoxon)
- [ ] Write O1 decompiler impact report with recommendation

---

## Phase 4c: Graph Representation Impact (CFG vs FCG) — RQ2 (Week 8)

> Answers Research Question 2: "Which graph representations and features best capture discriminative patterns?"

### Setup (GPU Server)
- [ ] Generate FCGs for the SAME 500+ BODMAS binaries using the winning decompiler → `data/processed/optimal_fcgs/`
  *(Note: The CFG dataset for the winning decompiler is already generated in Phase 4b)*

### Experiment
- [ ] Write `src/models/graph_representation_experiment.py`
- [ ] Extract features from FCG dataset using `feature_pipeline.py`
- [ ] Train best ML model on FCG features → record accuracy/F1
- [ ] Compare FCG accuracy against the winning CFG accuracy from Phase 4b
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
