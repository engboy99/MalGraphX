# Implementation Plan: Static Malware Binary Analysis FYP

## Goal

Build a complete research pipeline that: (1) evaluates decompiler stability across Angr/Ghidra/Radare2 **and measures how each decompiler's output affects downstream ML classification accuracy**, (2) extracts discriminative graph features from malware binaries, (3) trains GNN + traditional ML classifiers for malware family classification at ≥85% accuracy, (4) provides explainable pattern discovery, and (5) delivers a web prototype for binary upload and classification.

---

## User Review Required

> [!IMPORTANT]
> **Last Updated: May 9, 2026.** Per your proposal timeline, you are in the "Generate Control Flow Graphs and Extract Graph Metrics" phase (~week 24 of 36). This plan is **accelerated** to fit remaining ~10 weeks (May–Jul 2026). You'll need to work in parallel rather than sequentially.

> [!NOTE]
> **Dataset:** ✅ Using a local PE malware dataset (`Dataset.rar`, 9,937 binaries, 6 classes) instead of BODMAS/BIG2015. Already extracted to `data/raw/Dataset/`. MalNet-Tiny also available via PyTorch Geometric.

---

## Open Questions

> [!IMPORTANT]
> 1. ~~**How much time remains until final submission?**~~ ✅ **Resolved** — Defense is in July 2026. ~10 weeks remaining.
> 2. ~~**Do you have GPU access?**~~ ✅ **Resolved** — Running directly on GPU server (RTX 5090). Google Colab as backup.
> 3. ~~**Has each team member been assigned specific objectives?**~~ ✅ **Resolved** — Solo project. All objectives handled by one person.
> 4. ~~**Do you have access to a Linux VM or WSL?**~~ ✅ **Resolved** — Now developing directly on the GPU server (Ubuntu VM with RTX 5090).

---

## Development Environment

| Environment | Use | Notes |
|-------------|-----|-------|
| **GPU Server (RTX 5090)** | **Primary** — All development, batch decompilation, GNN training | Ubuntu VM, all tools installed natively. Use `tmux` for long jobs |
| **Google Colab (backup)** | Quick GNN prototyping if needed | Free T4 GPU, 12-hour session limit |

> [!TIP]
> Keep code **platform-agnostic** — use `pathlib.Path` instead of hardcoded `/` or `\` separators. **Use Conda** for environment management as it handles complex dependencies like Angr and PyTorch-CUDA much better than pip.

### Current Environment Status (Verified May 9, 2026)

| Tool | Version | Status | Location |
|------|---------|--------|----------|
| **Conda env** | `malware-analysis` (Python 3.10) | ✅ Active | `~/miniconda3/envs/malware-analysis` |
| **Angr** | 9.x | ✅ Working | pip (conda env) |
| **Ghidra** | 11.3.1 | ✅ Working | `~/tools/ghidra_11.3.1_PUBLIC` |
| **Radare2** | 6.1.4 | ✅ Working | `~/.local/bin/radare2` |
| **Java** | OpenJDK 21.0.10 | ✅ Installed | `/usr/lib/jvm/java-21-openjdk-amd64` |

### GPU Server Notes
- Use `tmux` sessions for: (1) batch decompilation jobs, (2) GNN training jobs to keep them running in the background.
- Dataset already on disk — no `rsync` needed.
- Run scripts natively — no SLURM queue required.

---

## Graph Types Used

| Graph | Abbreviation | What It Captures | Source | Phase |
|-------|-------------|-------------------|--------|-------|
| **Control Flow Graph** | CFG | Execution paths within a function — nodes are basic blocks, edges are jumps/branches | Generated from PE binaries via Angr (Phase 4c RQ2 experiment) | Phase 4c (RQ2) |
| **Function Call Graph** | FCG / CG | How functions call each other — nodes are functions, edges are call relationships | Pre-built in MalNet-Tiny; also generated from binaries via all 3 decompilers | Phase 2 (O1), Phase 3 (O2), Phase 4 (O3) |

> [!NOTE]
> **Advanced graphs** (DDG, PDG, CPG, ACFG, Hybrid CFG+CG) are discussed in the literature review for academic context but are **not** in scope for implementation. They can be mentioned as future work in the thesis.

---

## Project Directory Structure

```
malware-static-analysis/
├── README.md
├── requirements.txt
├── setup.py
├── .gitignore
│
├── config/
│   └── config.yaml                   # Paths, hyperparams, timeouts
│
├── data/
│   ├── raw/                          # Raw binary samples (gitignored)
│   │   ├── bodmas/
│   │   └── microsoft_big2015/
│   ├── processed/                    # Extracted graphs (NetworkX pickles)
│   │   ├── angr_fcg_graphs/
│   │   ├── ghidra_fcg_graphs/
│   │   └── radare2_fcg_graphs/
│   └── malnet_tiny/                  # Auto-downloaded by PyG
│
├── src/
│   ├── __init__.py
│   │
│   ├── decompiler/                   # Phase 2: O1
│   │   ├── __init__.py
│   │   ├── angr_extractor.py         # CFG + FCG extraction via angr
│   │   ├── ghidra_extractor.py       # FCG extraction via Ghidra headless
│   │   ├── radare2_extractor.py      # FCG extraction via r2pipe
│   │   ├── batch_runner.py           # Parallel batch processing
│   │   └── stability_analysis.py     # Graph comparison metrics
│   │
│   ├── features/                     # Phase 3: O2
│   │   ├── __init__.py
│   │   ├── topological_features.py   # Node/edge counts, degree, clustering
│   │   ├── spectral_features.py      # Eigenvalues, heat/wave kernels
│   │   └── feature_pipeline.py       # Combined feature extraction
│   │
│   ├── models/                       # Phase 4: O3
│   │   ├── __init__.py
│   │   ├── baseline_classifiers.py   # Random Forest, SVM, XGBoost
│   │   ├── gnn_models.py            # GIN, GCN, GAT architectures
│   │   ├── train.py                  # Training loop
│   │   └── evaluate.py              # Metrics computation
│   │
│   ├── explainability/               # Phase 5: O4
│   │   ├── __init__.py
│   │   ├── gnn_explainer.py          # GNNExplainer wrapper
│   │   ├── attention_viz.py          # Attention weight visualization
│   │   └── pattern_discovery.py      # Subgraph motif extraction
│   │
│   └── utils/
│       ├── __init__.py
│       ├── graph_utils.py            # NetworkX ↔ PyG conversion
│       ├── visualization.py          # Graph plotting with Graphviz/matplotlib
│       └── data_loader.py            # Dataset loading utilities
│
├── webapp/                           # Phase 6: O5
│   ├── backend/
│   │   ├── app.py                    # FastAPI main
│   │   ├── routes/
│   │   │   ├── upload.py             # Binary upload endpoint
│   │   │   └── analysis.py           # Classification report endpoint
│   │   └── services/
│   │       └── pipeline.py           # End-to-end analysis pipeline
│   └── frontend/
│       ├── index.html
│       ├── styles.css
│       └── app.js                    # Simple UI for upload & results
│
├── notebooks/                        # Jupyter exploration
│   ├── 01_dataset_exploration.ipynb
│   ├── 02_decompiler_comparison.ipynb
│   ├── 03_feature_analysis.ipynb
│   ├── 04_model_training.ipynb
│   └── 05_explainability.ipynb
│
├── scripts/
│   └── ghidra_headless_script.py     # Ghidra script for headless FCG export
│
├── tests/
│   ├── test_extractors.py
│   ├── test_features.py
│   └── test_models.py
│
└── results/
    ├── stability_report/             # O1 output
    ├── feature_report/               # O2 output
    ├── classification_results/       # O3 output
    ├── explainability_outputs/       # O4 output
    └── figures/                      # Plots for thesis
```

---

## Proposed Changes — Phase by Phase

---

### Phase 1: Environment & Dataset Setup (Week 1 — ~3 days)

**Goal:** Get the project repo running and data downloaded.

#### [NEW] `requirements.txt`
```
# Core
python>=3.9,<3.12
angr>=9.2
r2pipe>=1.8
networkx>=3.1
numpy>=1.24
pandas>=2.0
scipy>=1.10
matplotlib>=3.7
seaborn>=0.12

# ML
scikit-learn>=1.3
xgboost>=1.7

# GNN
torch>=2.0
torch-geometric>=2.4

# Explainability
captum>=0.6

# Web
fastapi>=0.100
uvicorn>=0.23
python-multipart>=0.0.6

# Visualization
graphviz>=0.20
pyvis>=0.3
```

#### [DONE] `scripts/download_datasets.py`
- Auto-download MalNet-Tiny via PyTorch Geometric
- Verify checksums and print dataset statistics

#### [DONE] Local Malware Dataset (`Dataset.rar`)

Extracted to `data/raw/Dataset/` — **9,937 PE binaries** across **6 classes**:

| Class | Train | Test | Total | % of Dataset |
|-------|------:|-----:|------:|-----------:|
| **Benign** | 700 | 300 | 1,000 | 10.1% |
| **Locker** | 231 | 99 | 330 | 3.3% |
| **Mediyes** | 1,015 | 435 | 1,450 | 14.6% |
| **Winwebsec** | 3,080 | 1,320 | 4,400 | 44.3% |
| **Zbot** | 1,470 | 630 | 2,100 | 21.1% |
| **Zeroaccess** | 483 | 207 | 690 | 6.9% |

> [!WARNING]
> The dataset is **imbalanced** — Winwebsec dominates at ~44%. Consider stratified sampling or class weighting during training.

#### Setup Steps (GPU Server — already completed):
See `setup_hpc_env.md` for the complete guide. Environment is fully configured and verified.

---

### Phase 2: Decompiler Stability Analysis — O1 (Weeks 2–4)

**Goal:** Compare Angr, Ghidra, Radare2 **FCG (Function Call Graph)** outputs for the same binaries, **and later measure how each decompiler's graphs affect downstream ML classification accuracy** (the classification experiment runs in Phase 4b after models are built).

#### [NEW] `src/decompiler/angr_extractor.py`
- Input: Path to a PE binary file
- Process: Load binary with `angr.Project()`, run `CFGFast` to populate knowledge base, extract call graph from `project.kb.functions.callgraph`
- Output: NetworkX DiGraph with nodes (functions) and edges (call relationships)
- Also supports: `extract_cfg()` for basic-block CFGs (used in Phase 4c)
- Handle: Timeouts (5 min max), memory limits, crash recovery

```python
# Core logic sketch — FCG extraction (used for stability comparison & ML)
import angr
import networkx as nx

def extract_cg_angr(binary_path, timeout=300):
    proj = angr.Project(binary_path, auto_load_libs=False)
    proj.analyses.CFGFast()  # Populates the knowledge base
    cg = proj.kb.functions.callgraph
    G = nx.DiGraph()
    for src, dst in cg.edges():
        src_name = proj.kb.functions.get(src).name
        dst_name = proj.kb.functions.get(dst).name
        G.add_edge(src_name, dst_name)
    return G
```

#### [NEW] `src/decompiler/ghidra_extractor.py`
- Input: Path to a PE binary
- Process: Run Ghidra headless via subprocess, execute a Ghidra Python script that exports the **Function Call Graph**
- Output: JSON file → loaded as NetworkX DiGraph

```bash
# Ghidra headless command
$GHIDRA_HOME/support/analyzeHeadless /tmp/ghidra_project proj_name \
  -import binary.exe \
  -postScript ghidra_headless_script.py output.json \
  -deleteProject
```

#### [NEW] `src/decompiler/radare2_extractor.py`
- Input: Path to a PE binary
- Process: Use `r2pipe` to open binary, run `aaa` (analysis), extract **Function Call Graph** with `agCj` (JSON)
- Output: NetworkX DiGraph

```python
import r2pipe
import networkx as nx

def extract_cg_r2(binary_path):
    r2 = r2pipe.open(binary_path, flags=['-2'])
    r2.cmd('aaa')            # Analyze all
    cg_json = r2.cmd('agCj')  # Get global call graph as JSON
    cg_data = json.loads(cg_json)
    G = nx.DiGraph()
    for func in cg_data:
        src_name = func.get('name')
        G.add_node(src_name)
        if 'imports' in func:
            for dst_name in func['imports']:
                G.add_edge(src_name, dst_name)
    r2.quit()
    return G
```

#### [UPDATED] `src/decompiler/stability_analysis.py`
- Input: Graphs from all 3 tools for the same binary set (via manifest)
- **3-Level Assessment Framework:**
  - **Level 1 — Operational:** Failure rate, mean/median extraction time per tool
  - **Level 2a — Degree Distribution:** Wasserstein/EMD distance + KS-test p-value
  - **Level 2a — Address Jaccard:** Normalizes `sub_XXXX`/`FUN_XXXX`/`fcn.XXXX` to hex addresses for cross-tool comparison
  - **Level 2b — Spectral Distance:** L2 distance between top-k Laplacian eigenvalues
  - **Level 2c — Motif Similarity:** Cosine similarity of structural pattern vectors (fan-out, linear chains, leaves, branches, cyclomatic)
  - **Level 2d — Feature CV:** Coefficient of variation of 36 features across tools (`feature_stability.py`)
  - **Level 3 — Downstream Impact:** Classification accuracy per decompiler (Phase 4b)
- Output: Markdown report + CSV tables + box plots + heatmaps + per-family breakdowns
- Supports: `--graph-type fcg|cfg`, `--manifest`, `--results-csv`

#### [UPDATED] `src/decompiler/batch_runner.py`
- Process all binaries from manifest through decompilers
- Save results to `data/processed/{tool}_{graph_type}_graphs/`
- Log failures and timeouts to `batch_results.csv`
- Supports: `--graph-type fcg|cfg`, `--manifest`, `--tools`

#### Running on GPU Server (via tmux)
```bash
# Start a new tmux session
tmux new -s decompile

# Run batch decompilation
conda activate malware-analysis
python src/decompiler/batch_runner.py --input data/raw/bodmas/ --output data/processed/ --workers 24

# For GNN training
python src/models/train.py
```

**Expected Output for O1:**
- FCG stability report with 6 label-invariant metrics (`results/stability_report_fcg/`)
- Per-family breakdown showing stability variation across malware families
- Feature stability report showing which of 36 features are tool-dependent vs stable
- Recommendation of the "most stable" decompiler with evidence
- **Key Finding:** Ghidra and R2 agree on 63% of functions; Angr discovers 2-3× more via symbolic execution
- **Decompiler Impact on Classification** results (generated in Phase 4b)

---

### Phase 3: Feature Extraction — O2 (Weeks 3–5, overlaps with Phase 2)

**Goal:** Extract discriminative graph features from Function Call Graphs.

#### [NEW] `src/features/topological_features.py`
Extract per-graph:

| Feature | Description | Library |
|---------|-------------|---------|
| `num_nodes` | Total functions | `networkx` |
| `num_edges` | Total call edges | `networkx` |
| `density` | Edge density | `nx.density()` |
| `avg_degree` | Average node degree | `nx.degree()` |
| `max_degree` | Maximum node degree | manual |
| `clustering_coeff` | Average clustering coefficient | `nx.average_clustering()` |
| `num_connected_components` | Graph fragmentation | `nx.number_weakly_connected_components()` |
| `betweenness_centrality` | Mean betweenness | `nx.betweenness_centrality()` |
| `degree_assortativity` | Degree correlation | `nx.degree_assortativity_coefficient()` |
| `num_cycles` | Cyclomatic complexity proxy (E - N + C) | Manual formula |

#### [NEW] `src/features/spectral_features.py`
- Compute Laplacian eigenvalues of the graph
- Extract Heat Kernel Signature (HKS) and Wave Kernel Signature (WKS)
- These are **size-invariant** — critical for comparing graphs of different sizes

#### [NEW] `src/features/feature_pipeline.py`
- Combine topological + spectral features into a single feature vector per graph
- Output: `features.csv` with shape `(num_samples, num_features)`
- Run feature importance analysis (correlation, mutual information)

**Expected Output for O2:**
- Feature importance ranking (which features discriminate best)
- Feature correlation heatmap
- Feature distribution plots per malware family

---

### Phase 4: ML Classification — O3 (Weeks 5–8)

**Goal:** Train classifiers and achieve ≥85% accuracy.

#### Track A: Traditional ML (on handcrafted features)

#### [NEW] `src/models/baseline_classifiers.py`
```python
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from xgboost import XGBClassifier
from sklearn.model_selection import StratifiedKFold, cross_validate

def train_baselines(X, y):
    models = {
        'RandomForest': RandomForestClassifier(n_estimators=200, random_state=42),
        'SVM': SVC(kernel='rbf', probability=True, random_state=42),
        'XGBoost': XGBClassifier(n_estimators=200, random_state=42),
    }
    results = {}
    for name, model in models.items():
        cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
        scores = cross_validate(model, X, y, cv=cv,
                                scoring=['accuracy', 'precision_macro', 'recall_macro', 'f1_macro'])
        results[name] = scores
    return results
```

#### Track B: Graph Neural Networks (directly on graphs)

#### [NEW] `src/models/gnn_models.py`
```python
import torch
import torch.nn.functional as F
from torch_geometric.nn import GINConv, GCNConv, global_mean_pool
from torch_geometric.datasets import MalNetTiny
from torch_geometric.loader import DataLoader

class GINClassifier(torch.nn.Module):
    def __init__(self, in_channels, hidden_channels, num_classes, num_layers=3):
        super().__init__()
        self.convs = torch.nn.ModuleList()
        self.convs.append(GINConv(torch.nn.Sequential(
            torch.nn.Linear(in_channels, hidden_channels),
            torch.nn.ReLU(),
            torch.nn.Linear(hidden_channels, hidden_channels)
        )))
        for _ in range(num_layers - 1):
            self.convs.append(GINConv(torch.nn.Sequential(
                torch.nn.Linear(hidden_channels, hidden_channels),
                torch.nn.ReLU(),
                torch.nn.Linear(hidden_channels, hidden_channels)
            )))
        self.classifier = torch.nn.Linear(hidden_channels, num_classes)

    def forward(self, x, edge_index, batch):
        for conv in self.convs:
            x = conv(x, edge_index)
            x = F.relu(x)
        x = global_mean_pool(x, batch)
        return self.classifier(x)
```

#### [NEW] `src/models/train.py`
- Training loop with early stopping
- Log metrics per epoch (loss, accuracy, F1)
- Save best model checkpoint

#### [NEW] `src/models/evaluate.py`
- Generate confusion matrix
- Compute per-class precision, recall, F1
- Plot ROC curves (one-vs-rest for multiclass)
- Compare Traditional ML vs GNN performance in a summary table

**Expected Output for O3:**
- Model comparison table (RF vs SVM vs XGBoost vs GCN vs GIN)
- Confusion matrices for each model
- ROC curves
- Statement on whether ≥85% accuracy is achieved

---

### Phase 4b: Decompiler Impact on Classification — O1+O3 Cross-Experiment (Week 7–8)

**Goal:** Directly measure how the choice of decompiler affects final malware classification accuracy.

> [!IMPORTANT]
> This is the **key novel experiment** that ties O1 (decompiler stability) to O3 (classification). Instead of just comparing graph structures, we answer: *"Does it actually matter which decompiler you use for ML-based malware detection?"*

#### Methodology

**Setup (on GPU Server):**
1. Use the local malware dataset (`data/raw/Dataset/`) — 9,937 PE binaries across 6 classes (Benign + 5 malware families)
2. Run `batch_runner.py` with **all 3 decompilers** to produce 3 separate graph datasets:
   - `data/processed/angr_fcg_graphs/` — graphs extracted by Angr
   - `data/processed/ghidra_fcg_graphs/` — graphs extracted by Ghidra
   - `data/processed/radare2_fcg_graphs/` — graphs extracted by Radare2
3. Extract the **same features** from each set using `feature_pipeline.py`
4. Train the **same ML model** (e.g., best-performing model from Phase 4) on each set independently
5. Compare the final classification metrics

#### [NEW] `src/models/decompiler_impact_experiment.py`
```python
import pandas as pd
from pathlib import Path
from src.features.feature_pipeline import extract_features
from src.models.baseline_classifiers import train_baselines

def run_decompiler_impact_experiment():
    decompilers = ['angr', 'ghidra', 'radare2']
    results = {}

    for tool in decompilers:
        graph_dir = Path(f'data/processed/{tool}_fcg_graphs/')
        # Extract features from this tool's graphs
        X, y = extract_features(graph_dir)
        # Train the same model on each tool's output
        scores = train_baselines(X, y)
        results[tool] = scores

    # Generate comparison table
    comparison = pd.DataFrame({
        tool: {
            'Accuracy': scores['best_model']['test_accuracy'].mean(),
            'F1': scores['best_model']['test_f1_macro'].mean(),
            'Precision': scores['best_model']['test_precision_macro'].mean(),
            'Recall': scores['best_model']['test_recall_macro'].mean(),
        }
        for tool, scores in results.items()
    }).T
    return comparison
```

#### Expected Results Table (Example)

| Decompiler | Accuracy | F1 Score | Precision | Recall | Graphs Extracted | Failure Rate |
|------------|----------|----------|-----------|--------|------------------|-------------|
| Angr       | 87.2%    | 0.86     | 0.88      | 0.85   | 487/500          | 2.6%        |
| Ghidra     | 89.1%    | 0.88     | 0.90      | 0.87   | 495/500          | 1.0%        |
| Radare2    | 82.4%    | 0.81     | 0.83      | 0.80   | 462/500          | 7.6%        |

> [!TIP]
> This table alone is a **very strong thesis contribution**. It provides actionable guidance for future researchers on which decompiler to use for ML-based malware analysis. If one tool consistently produces graphs that lead to higher classification accuracy, that is a significant finding.

#### Where This Runs
- **GPU Server:** Run on the full 9,937 binaries in a `tmux` session. This is CPU-heavy (decompilation) + GPU-heavy (if using GNN), so the RTX 5090 machine is ideal.
- Test on a small subset first (e.g., `--limit 10`) to verify the pipeline works end-to-end.

---

### Phase 4c: Graph Representation Impact on Classification (CFG vs FCG) — RQ2 Experiment (Week 8)

**Goal:** Directly measure how the choice of graph representation (CFG vs FCG) affects final malware classification accuracy, to answer Research Question 2.

> [!IMPORTANT]
> To ensure a scientifically valid experiment, this comparison MUST be done using the exact same dataset of binaries and the exact same "winning" decompiler from Phase 2.

#### Methodology

**Setup (on GPU Server):**
1. Pick the best decompiler from Phase 2 (e.g., Angr).
2. Use the same local malware dataset (`data/raw/Dataset/`) used in Phase 4b.
3. Run `angr_extractor.py`'s `extract_cfg()` on all binaries to produce Basic Block CFGs → `data/processed/angr_cfg_graphs/`
4. **Reuse** the winning decompiler's FCG data already generated in Phase 4b (e.g., `data/processed/angr_fcg_graphs/`).
5. Extract the **same features** from the CFG set using `feature_pipeline.py`.
6. Train the **same ML model** on the CFG features.
7. Compare CFG accuracy against the FCG accuracy already computed in Phase 4b.

#### [NEW] `src/models/graph_representation_experiment.py`
- Extracts features from the CFG dataset and trains the best ML model, then compares against Phase 4b's FCG results for the winning decompiler.

---

### Phase 5: Explainability — O4 (Weeks 7–9, overlaps with Phase 4)

**Goal:** Make the GNN's decisions interpretable.

#### [NEW] `src/explainability/gnn_explainer.py`
```python
from torch_geometric.explain import Explainer, GNNExplainer

def explain_prediction(model, data):
    explainer = Explainer(
        model=model,
        algorithm=GNNExplainer(epochs=200),
        explanation_type='model',
        node_mask_type='attributes',
        edge_mask_type='object'
    )
    explanation = explainer(data.x, data.edge_index, batch=data.batch)
    return explanation  # Contains node_mask, edge_mask
```

#### [NEW] `src/explainability/pattern_discovery.py`
- For each malware family, aggregate top-k important subgraphs from GNNExplainer
- Identify recurring motifs (e.g., "star" topology in ransomware, "chain" in trojans)
- Output: Family → motif mapping with visualization

#### [NEW] `src/explainability/attention_viz.py`
- If using GAT: extract attention weights from each layer
- Visualize as heatmaps overlaid on graph structures
- Fallback approach if GNNExplainer results are noisy

**Expected Output for O4:**
- Per-family subgraph visualizations with highlighted important nodes/edges
- Catalog of discovered structural motifs
- Comparison with known patterns from literature (e.g., ransomware "star" topology)

---

### Phase 6: Web Prototype — O5 (Weeks 9–11)

**Goal:** Build a proof-of-concept web interface.

#### Architecture

```mermaid
graph LR
    A["User Browser"] -->|Upload .exe/.dll| B["FastAPI Backend"]
    B -->|1. Decompile| C["Angr Extractor"]
    C -->|2. Extract Features| D["Feature Pipeline"]
    D -->|3. Classify| E["Trained GNN Model"]
    E -->|4. Explain| F["GNNExplainer"]
    F -->|5. Report| B
    B -->|JSON Response| A
```

#### [NEW] `webapp/backend/app.py`
```python
from fastapi import FastAPI, UploadFile, File
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="Malware Binary Analyzer")

@app.post("/api/analyze")
async def analyze_binary(file: UploadFile = File(...)):
    # 1. Save uploaded binary to temp sandbox
    # 2. Run decompiler → extract FCG
    # 3. Extract features
    # 4. Run classifier
    # 5. Run explainer
    # 6. Return classification + graph visualization data
    return {
        "filename": file.filename,
        "predicted_family": "Ransomware",
        "confidence": 0.94,
        "graph_stats": {...},
        "explanation": {...}  # Important subgraph data
    }
```

#### [NEW] `webapp/frontend/`
- Simple HTML/CSS/JS dashboard (no React needed for a prototype)
- File upload drag-and-drop zone
- Results panel: classification label, confidence bar, feature table
- Interactive graph visualization using `vis.js` or `D3.js`
- Highlighted nodes/edges showing the explainer output

**Expected Output for O5:**
- Working demo where you upload a binary and get a classification report
- Screenshots/screen recordings for thesis

---

### Phase 7: Documentation & Defense (Weeks 11–12)

- Complete thesis chapters (results, discussion, conclusion)
- Generate all figures and tables
- Prepare defense presentation (15–20 slides)
- Record a demo video of the web prototype

---

## Solo Execution Priority

Since you're working alone, objectives must be tackled **sequentially** with strategic overlap. The dependency chain is:

```
O1 (Decompiler Stability) → O2 (Feature Extraction) → O3 (Classification) → O4 (Explainability) → O5 (Prototype)
```

> [!WARNING]
> **Scoping for solo work:** With one person and ~12 weeks, O1–O3 are the core research deliverables. O4 and O5 should be kept minimal but functional. If time is tight:
> - **O4:** Use GNNExplainer out-of-the-box (no custom motif discovery) — still publishable
> - **O5:** Build a minimal CLI tool or Jupyter dashboard instead of a full web app — still demonstrates the pipeline

| Priority | Objective | Weeks | Effort | Can Be Simplified? |
|:--------:|-----------|:-----:|:------:|:---:|
| 🔴 1 | **O1** — Decompiler Stability | 1–4 | High | No — core contribution |
| 🔴 2 | **O2** — Feature Extraction | 3–5 | Medium | No — feeds O3 |
| 🔴 3 | **O3** — ML Classification | 5–8 | High | No — core results |
| 🟡 4 | **O4** — Explainability | 8–9 | Medium | Yes — use GNNExplainer defaults |
| 🟢 5 | **O5** — Web Prototype | 9–10 | Low | Yes — Jupyter/CLI fallback |
| — | **Thesis & Defense** | 10–12 | High | No |

---

## Accelerated Solo Timeline (Remaining ~10 Weeks)

> [!TIP]
> All work is now done on the **GPU Server (RTX 5090)**. Use `tmux` sessions for long-running jobs.

| Week | Dates | Focus | Key Tasks | Milestone |
|:---:|-------|:-----:|-----------|:---------:|
| 1 ✅ | Apr 28 – May 4 | **Setup** | ~~Setup env, install Angr/Ghidra/R2, create repo, download MalNet-Tiny~~ | ✅ Environment ready |
| 2 ✅ | May 5 – 11 | **O1** | ~~Write & test extractors. Set up GPU server environment~~ | ✅ All 3 extractors verified. Dataset (9,937 binaries) extracted |
| 3 | May 12 – 18 | **O1** | Run batch decompilation (all 3 tools × 9,937 binaries) via tmux. Write stability_analysis.py | Batch decompilation complete |
| 4 | May 19 – 25 | **O1 + O2** | Compute stability metrics, generate O1 report. Write topological + spectral feature extractors | **O1 stability report DONE** |
| 5 | May 26 – Jun 1 | **O2 + O3** | Extract features from dataset. Train RF/SVM/XGBoost baselines | **O2 COMPLETE** — feature importance |
| 6 | Jun 2 – 8 | **O3** | Implement GIN + GCN models. Start GNN training on RTX 5090 | GNN training started |
| 7 | Jun 9 – 15 | **O3 + O1** | Hyperparameter tuning. **Run decompiler impact experiment** (train same model on Angr/Ghidra/R2 FCGs separately). Evaluate all models | **O3 COMPLETE** + **O1 impact results** |
| 8 | Jun 16 – 22 | **RQ2 + O4** | **Run CFG vs FCG experiment** (Phase 4c) using winning decompiler. Run GNNExplainer on best model, visualize per-family important subgraphs | **RQ2 ANSWERED** + **O4 COMPLETE** |
| 9 | Jun 23 – 29 | **O5** | Build minimal web prototype (FastAPI + simple frontend) or Jupyter dashboard | **O5 COMPLETE** — working demo |
| 10 | Jun 30 – Jul 6 | **Thesis** | Write results, discussion, conclusion chapters. Generate all figures and tables | Draft complete |
| 11 | Jul 7 – 13 | **Thesis** | Review, revise, format. Record demo video. Prepare defense slides | Thesis submitted |
| 12 | Jul 14 – 20 | **Defense** | Practice presentation, dry runs, final revisions | **DEFENSE** |

---

## Verification Plan

### Automated Tests
```bash
# Unit tests for each module
pytest tests/ -v

# Verify decompiler outputs are valid graphs
python -m pytest tests/test_extractors.py

# Verify feature extraction produces expected shape
python -m pytest tests/test_features.py

# Verify model training converges
python -m pytest tests/test_models.py
```

### ML Evaluation
- **5-fold cross-validation** on MalNet-Tiny for all models
- **Hold-out test set** (20% of data, stratified) for final reported metrics
- **Statistical significance**: Wilcoxon signed-rank test between GNN vs baseline F1 scores

### Prototype Verification
- Upload a known malware binary → verify correct family prediction
- Upload a benign binary → verify it's classified as benign
- Check that graph visualization renders correctly in browser
- Test with binaries of varying sizes (small, medium, large)

### Manual Verification
- Cross-check decompiler CFGs visually in Ghidra GUI for ~5 binaries
- Verify explainer highlights match known malware behaviors from literature
- Supervisor review of thesis chapters
