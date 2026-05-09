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
- [ ] Set up tmux session for batch decompilation on GPU server
- [x] Run pilot batch decompilation on 100 binaries (all 3 tools)
- [ ] Run full batch decompilation on all 9,937 binaries (GPU server)
- [ ] Log failures, timeouts, and error rates

### Consistency Runs (Intra-tool stability)
- [ ] Run batch with `--runs 3` on 200 binaries to check tool self-consistency
- [ ] Verify each tool produces identical graphs across repeated runs
- [ ] Document any non-deterministic behavior per tool

### Stability Analysis
- [x] Write `src/decompiler/stability_analysis.py`
- [ ] Compute node/edge count differences (inter-tool)
- [ ] Compute Jaccard similarity between tool pairs (inter-tool)
- [ ] Compute graph edit distance approximation (inter-tool)
- [ ] Compute intra-tool consistency metrics (repeated runs)
- [ ] Measure execution time per tool
- [ ] Generate box plots, heatmaps, and failure rate charts
- [ ] Write O1 stability report with recommendation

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
- [ ] Set up tmux session for GNN training on GPU server
- [ ] Train GIN on MalNet-Tiny (GPU server)
- [ ] Train GCN on MalNet-Tiny (GPU server)
- [ ] Hyperparameter tuning

### Evaluation
- [x] Write `src/models/evaluate.py`
- [ ] Generate confusion matrices for each model
- [ ] Generate ROC curves (one-vs-rest)
- [ ] Create model comparison table (RF vs SVM vs XGB vs GCN vs GIN)
- [ ] Verify ≥85% accuracy achieved
- [ ] Run Wilcoxon signed-rank test (GNN vs baselines)

---

## Phase 4b: Decompiler Impact on Classification — O1+O3 (Week 7–8)

> Answers the key research question: "Which decompiler produces the best graphs for ML malware detection?"

### Setup (GPU Server)
- [x] Obtain raw malware binaries (Extracted `Dataset.rar` to `data/raw/Dataset`)
- [ ] Run `batch_runner.py` with Angr on all binaries → `data/processed/angr_fcg_graphs/`
- [ ] Run `batch_runner.py` with Ghidra on all binaries → `data/processed/ghidra_fcg_graphs/`
- [ ] Run `batch_runner.py` with Radare2 on all binaries → `data/processed/radare2_fcg_graphs/`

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
