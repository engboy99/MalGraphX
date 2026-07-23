doe d

I reviewed all 30 questions against the marked (selected) answers. Here's the tally:

**28 out of 30 marked answers appear correct.**

# Implementation Plan: Static Malware Binary Analysis FYP

## Goal

Build a complete research pipeline that: (1) evaluates decompiler stability across Angr/Ghidra/Radare2 **and measures how each decompiler's output affects downstream ML classification accuracy**, (2) extracts discriminative graph features from malware binaries, (3) trains GNN + traditional ML classifiers for malware family classification at ≥85% accuracy, (4) **identifies unique graph structures per malware family using three independent evidence levels with triangulation** (O4 — family pattern discovery), and (5) delivers a web prototype for binary upload and classification.

---

## User Review Required

> [!IMPORTANT]
> **Last Updated: July 22, 2026.** O1–O3 are complete. O4 (family pattern discovery) code is fully written and ready for execution on the Linux box. O5 (web prototype) is pending.

> [!NOTE]
> **Dataset:** ✅ Using a local PE malware dataset (`Dataset.rar`, 9,937 binaries, 6 classes) instead of BODMAS/BIG2015. Already extracted to `data/raw/Dataset/`. MalNet-Tiny also available via PyTorch Geometric.

> [!NOTE]
> **Dataset Justification (for thesis):** The original proposal listed BODMAS, Microsoft BIG 2015, and MalNet as target datasets. The local PE dataset was substituted because: (1) it provides real Windows PE binaries required for decompiler evaluation (BODMAS raw binaries are not publicly redistributable), (2) it covers 6 well-defined classes suitable for multi-class classification, and (3) MalNet-Tiny is still used for GNN benchmarking, maintaining partial alignment with the proposal. This change should be explicitly justified in the thesis Methodology chapter.

---

## Open Questions

> [!IMPORTANT]
> 1. ~~**How much time remains until final submission?**~~ ✅ **Resolved** — Defense is in July 2026. ~10 weeks remaining.
> 2. ~~**Do you have GPU access?**~~ ✅ **Resolved** — Running directly on GPU server (RTX 5090). Google Colab as backup.
> 3. ~~**Has each team member been assigned specific objectives?**~~ ✅ **Resolved** — Solo project. All objectives handled by one person.
> 4. ~~**Do you have access to a Linux VM or WSL?**~~ ✅ **Resolved** — Now developing directly on the GPU server (Ubuntu VM with RTX 5090).

---

## Development Environment

| Environment                     | Use                                                                     | Notes                                                              |
| ------------------------------- | ----------------------------------------------------------------------- | ------------------------------------------------------------------ |
| **GPU Server (RTX 5090)** | **Primary** — All development, batch decompilation, GNN training | Ubuntu VM, all tools installed natively. Use`tmux` for long jobs |
| **Google Colab (backup)** | Quick GNN prototyping if needed                                         | Free T4 GPU, 12-hour session limit                                 |

> [!TIP]
> Keep code **platform-agnostic** — use `pathlib.Path` instead of hardcoded `/` or `\` separators. **Use Conda** for environment management as it handles complex dependencies like Angr and PyTorch-CUDA much better than pip.

### Current Environment Status (Verified May 11, 2026)

| Tool                | Version                            | Status       | Location                                                                                |
| ------------------- | ---------------------------------- | ------------ | --------------------------------------------------------------------------------------- |
| **Conda env** | `malware-analysis` (Python 3.10) | ✅ Active    | `~/miniconda3/envs/malware-analysis`                                                  |
| **Angr**      | 9.x                                | ✅ Working   | pip (conda env). Unicorn support disabled (non-critical warning about`unicornlib.so`) |
| **Ghidra**    | 11.3.1                             | ✅ Working   | `~/tools/ghidra_11.3.1_PUBLIC`                                                        |
| **Radare2**   | 5.9.8                              | ✅ Working   | `~/.local/bin/radare2` (built from source — no sudo for apt)                         |
| **Java**      | OpenJDK 21.0.2                     | ✅ Installed | `~/tools/jdk-21.0.2` (local tarball — system only has JDK 17)                        |

> [!WARNING]
> **Environment Fixes Applied (May 11, 2026):**
>
> 1. **Radare2** was not installed. Built v5.9.8 from source (`git clone --branch 5.9.8`) and installed to `~/.local/bin` via `sys/user.sh`.
> 2. **Java 21** was missing. Ghidra 11.3.1 requires JDK 21, but only JDK 17 was system-installed. Downloaded OpenJDK 21.0.2 tarball to `~/tools/jdk-21.0.2`.
> 3. **`ghidra_extractor.py`**: Updated `JAVA_HOME` fallback from `/usr/lib/jvm/java-21-openjdk-amd64` to `~/tools/jdk-21.0.2`.
> 4. **`radare2_extractor.py`**: Fixed function address field — r2 5.9.x uses `offset` instead of `addr` in `aflj` JSON output. Changed to `func.get('offset', func.get('addr'))` for compatibility.
> 5. **`batch_runner.py`**: Added `~/.local/bin` to `PATH` at module level so multiprocessing workers can find `r2`.

### GPU Server Notes

- Use `tmux` sessions for: (1) batch decompilation jobs, (2) GNN training jobs to keep them running in the background.
- Dataset already on disk — no `rsync` needed.
- Run scripts natively — no SLURM queue required.
- **No sudo access** — all tools must be installed to user-space (`~/.local/` or `~/tools/`).

---

## Graph Types Used

| Graph                         | Abbreviation | What It Captures                                                                      | Source                                                                       | Phase                                    |
| ----------------------------- | ------------ | ------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- | ---------------------------------------- |
| **Control Flow Graph**  | CFG          | Execution paths within a function — nodes are basic blocks, edges are jumps/branches | Generated from PE binaries via Angr (Phase 4c RQ2 experiment)                | Phase 4c (RQ2)                           |
| **Function Call Graph** | FCG / CG     | How functions call each other — nodes are functions, edges are call relationships    | Pre-built in MalNet-Tiny; also generated from binaries via all 3 decompilers | Phase 2 (O1), Phase 3 (O2), Phase 4 (O3) |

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
│   ├── explainability/               # Phase 5: O4 — Family Pattern Discovery
│   │   ├── __init__.py
│   │   ├── pattern_utils.py          # ✅ Shared stats engine (Cliff's delta, Holm, motif vectors, null model)
│   │   ├── family_signatures.py      # ✅ P1: per-family feature effect sizes + RF/XGB importances
│   │   ├── motif_analysis.py         # ✅ P2: 22-dim motif vectors + enrichment + null-model check
│   │   ├── gnn_explainer_runner.py   # ✅ P3: GNNExplainer over rigor checkpoints × 5 seeds
│   │   ├── validate_signatures.py    # ✅ Fidelity, stability, cross-tool, held-out sanity floor
│   │   └── build_signature_cards.py  # ✅ Signature cards, triangulation matrix, webapp audit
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
│   ├── test_models.py
│   └── test_signatures.py            # ✅ O4 unit tests (synthetic graphs, no dataset needed)
│
└── results/
    ├── stability_report/             # O1 output
    ├── feature_report/               # O2 output
    ├── classification_results/       # O3 output
    ├── patterns/                     # O4 output (not yet generated)
    │   ├── family_signatures.md/.json    # Signature cards per family
    │   ├── triangulation_matrix.md       # Cross-level agreement table
    │   ├── explanations/{family}/*.png   # GNN explanation subgraph visualizations
    │   ├── webapp_rules_audit.md         # Audit of hard-coded webapp rules
    │   └── pattern_run_meta.json         # Reproducibility metadata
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

| Class                | Train |  Test | Total | % of Dataset |
| -------------------- | ----: | ----: | ----: | -----------: |
| **Benign**     |   700 |   300 | 1,000 |        10.1% |
| **Locker**     |   231 |    99 |   330 |         3.3% |
| **Mediyes**    | 1,015 |   435 | 1,450 |        14.6% |
| **Winwebsec**  | 3,080 | 1,320 | 4,400 |        44.3% |
| **Zbot**       | 1,470 |   630 | 2,100 |        21.1% |
| **Zeroaccess** |   483 |   207 |   690 |         6.9% |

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
- **4-Level Assessment Framework:**
  - **Level 0 — Intra-Tool Consistency (Determinism):** Run each tool 3× on the same 100+ binaries; verify that the same tool produces identical graphs across runs. Report per-tool determinism rate (% of binaries with identical output). *This directly answers the "consistency" component of RQ1.*
  - **Level 1 — Operational:** Failure rate, mean/median extraction time per tool
  - **Level 2a — Degree Distribution:** Wasserstein/EMD distance + KS-test p-value
  - **Level 2a — Address Jaccard:** Normalizes `sub_XXXX`/`FUN_XXXX`/`fcn.XXXX` to hex addresses for cross-tool comparison
  - **Level 2b — Spectral Distance:** L2 distance between top-k Laplacian eigenvalues
  - **Level 2c — Motif Similarity:** Cosine similarity of structural pattern vectors (fan-out, linear chains, leaves, branches, cyclomatic)
  - **Level 2d — Feature CV:** Coefficient of variation of 36 features across tools (`feature_stability.py`)
  - **Level 3 — Downstream Impact:** Classification accuracy per decompiler (Phase 4b)
- Output: Markdown report + CSV tables + box plots + heatmaps + per-family breakdowns
- Supports: `--graph-type fcg|cfg`, `--manifest`, `--results-csv`, `--runs N`

> [!IMPORTANT]
> **RQ1 Alignment:** The proposal defines O1 as evaluating "consistency in Control Flow Graph (CFG) generation." To fully address this:
>
> 1. **Intra-tool consistency** (`--runs 3`) proves each tool is deterministic (prerequisite for any stability claim)
> 2. **Inter-tool stability** (Levels 1–2) measures structural agreement across tools
> 3. **Both FCG and CFG stability** must be reported — run stability metrics on CFG data from Phase 4c in addition to FCG data
> 4. **Level 3** ties stability to practical downstream ML impact

#### [UPDATED] `src/decompiler/batch_runner.py`

- Process all binaries from manifest through decompilers
- Save results to `data/processed/{tool}_{graph_type}_graphs/`
- Log failures and timeouts to `batch_results.csv`
- Supports: `--graph-type fcg|cfg`, `--manifest`, `--tools`, `--runs N` (for consistency testing)

#### Running on GPU Server (via tmux)

```bash
# Start a new tmux session
tmux new -s decompile

# Run batch decompilation
conda activate malware-analysis
python src/decompiler/batch_runner.py --input data/raw/bodmas/ --output data/processed/ --workers 24

# Run intra-tool consistency test (3 repeated runs on 100 binaries)
python src/decompiler/batch_runner.py --manifest data/consistency_manifest.csv --tools angr ghidra radare2 --runs 3 --graph-type fcg

# For GNN training
python src/models/train.py
```

**Expected Output for O1:**

- **Intra-tool consistency report:** determinism rate per tool (expected: 100% for Ghidra/R2, possibly <100% for Angr due to symbolic execution heuristics)
- FCG stability report with 6 label-invariant metrics (`results/stability_report_fcg/`)
- **CFG stability sub-report** using Phase 4c CFG data (`results/stability_report_cfg/`)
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

| Feature                      | Description                             | Library                                     |
| ---------------------------- | --------------------------------------- | ------------------------------------------- |
| `num_nodes`                | Total functions                         | `networkx`                                |
| `num_edges`                | Total call edges                        | `networkx`                                |
| `density`                  | Edge density                            | `nx.density()`                            |
| `avg_degree`               | Average node degree                     | `nx.degree()`                             |
| `max_degree`               | Maximum node degree                     | manual                                      |
| `clustering_coeff`         | Average clustering coefficient          | `nx.average_clustering()`                 |
| `num_connected_components` | Graph fragmentation                     | `nx.number_weakly_connected_components()` |
| `betweenness_centrality`   | Mean betweenness                        | `nx.betweenness_centrality()`             |
| `degree_assortativity`     | Degree correlation                      | `nx.degree_assortativity_coefficient()`   |
| `num_cycles`               | Cyclomatic complexity proxy (E - N + C) | Manual formula                              |

#### [NEW] `src/features/spectral_features.py`

- Compute Laplacian eigenvalues of the graph
- Extract Heat Kernel Signature (HKS) and Wave Kernel Signature (WKS)
- These are **size-invariant** — critical for comparing graphs of different sizes

#### [NEW] `src/features/feature_pipeline.py`

- Combine topological + spectral features into a single feature vector per graph
- Output: `features.csv` with shape `(num_samples, num_features)`
- Run feature importance analysis (correlation, mutual information)

#### [NEW] Feature Ablation Experiment — RQ2 Sub-Experiment

> [!IMPORTANT]
> RQ2 asks which features "most effectively capture discriminative patterns." Feature importance ranking alone is insufficient — an ablation study provides direct evidence.

**Methodology:**

1. Train the best-performing baseline model (e.g., XGBoost) on three feature subsets:
   - **Topological-only:** 10 structural features (degree, density, clustering, etc.)
   - **Spectral-only:** ~26 spectral features (eigenvalues, HKS, WKS)
   - **Combined:** All 36 features
2. Use identical 5-fold stratified cross-validation for all three runs
3. Compare accuracy/F1 across subsets → directly answers which feature category matters more
4. Optionally repeat for CFG-derived features vs FCG-derived features

```python
# Ablation experiment sketch
def run_feature_ablation(features_df, labels):
    topo_cols = [c for c in features_df.columns if c.startswith('topo_')]
    spec_cols = [c for c in features_df.columns if c.startswith('spec_')]
    subsets = {
        'Topological Only': features_df[topo_cols],
        'Spectral Only': features_df[spec_cols],
        'Combined (All)': features_df[topo_cols + spec_cols],
    }
    for name, X in subsets.items():
        scores = train_baselines(X, labels)
        print(f"{name}: Accuracy={scores['accuracy']:.3f}, F1={scores['f1']:.3f}")
```

**Expected Output for O2:**

- Feature importance ranking (which features discriminate best)
- Feature correlation heatmap
- Feature distribution plots per malware family
- **Feature ablation results table** (topological-only vs spectral-only vs combined)
- **Cross-graph-type feature comparison** (do the same features discriminate differently on CFGs vs FCGs?)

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

#### GNN Training Results (May 12, 2026) — 1,800 Common Binaries, 6-Class

| Model | Tool    | Graph | Test Accuracy       | Epochs | Notes           |
| ----- | ------- | ----- | ------------------- | ------ | --------------- |
| GCN   | Ghidra  | FCG   | **87.41%** 🏆 | 100    | Best overall    |
| GIN   | Radare2 | FCG   | **85.56%**    | 100    | Best GIN result |
| GCN   | Ghidra  | CFG   | 83.70%              | 100    |                 |
| GCN   | Radare2 | CFG   | 82.22%              | 100    |                 |
| GCN   | Radare2 | FCG   | 82.59%              | 98     |                 |
| GCN   | Angr    | FCG   | 81.85%              | 100    |                 |
| GCN   | Angr    | CFG   | 76.30%              | 100    |                 |
| GIN   | Ghidra  | FCG   | 62.96%              | 100    |                 |
| GIN   | Ghidra  | CFG   | 43.33%              | 64     | Early stopping  |
| GIN   | Angr    | CFG   | 40.74%              | 55     | Early stopping  |
| GIN   | Radare2 | CFG   | 40.74%              | 63     | Early stopping  |
| GIN   | Angr    | FCG   | 38.89%              | 38     | Early stopping  |

> [!NOTE]
> **GIN Early Stopping & GCN vs GIN Analysis:**
> GIN performed poorly on most configurations, with early stopping triggered when validation loss failed to improve for 20 consecutive epochs (patience=20). Root causes:
>
> 1. **Sparse node features** — Only 5 structural features (in-degree, out-degree, degree, clustering, is_leaf). GIN's injective aggregation requires richer node labels to be effective.
> 2. **Pooling mismatch** — GIN uses `global_add_pool` (sum), while GCN uses `global_mean_pool` (average). With graph sizes ranging from 2 to 20,000+ nodes, sum pooling makes representations scale-dependent, destabilizing learning.
> 3. **Architecture fit** — GIN is designed for graph isomorphism testing and excels on benchmarks with categorical node features. Structural-only features from decompiler graphs don't play to its strengths.
>
> **Conclusion:** GCN is the better architecture for this task. Ghidra consistently produces the best graphs for classification across both models.

#### Generalization Assessment — RQ3 Sub-Experiment

> [!NOTE]
> RQ3 specifically asks about "generalization to unseen variants." Standard cross-validation only tests in-distribution performance. To address this:

**Approach 1 — Held-Out Family Test (Recommended):**

- Train on 5 of the 6 classes, evaluate on the held-out class
- Repeat for each class (leave-one-family-out cross-validation)
- This tests whether the model can identify a malware family it has never seen
- Expected outcome: performance will drop — document and discuss **why** and **by how much**

**Approach 2 — Thesis Discussion (Minimum):**

- If time is limited, explicitly define in the thesis what "generalization" means in this context: *generalizing to unseen samples from known families* (not to entirely new families)
- Acknowledge temporal concept drift as a limitation (the dataset is a snapshot)
- Cite relevant literature on concept drift in malware detection (e.g., Pendlebury et al., BODMAS paper)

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
| ---------- | -------- | -------- | --------- | ------ | ---------------- | ------------ |
| Angr       | 87.2%    | 0.86     | 0.88      | 0.85   | 487/500          | 2.6%         |
| Ghidra     | 89.1%    | 0.88     | 0.90      | 0.87   | 495/500          | 1.0%         |
| Radare2    | 82.4%    | 0.81     | 0.83      | 0.80   | 462/500          | 7.6%         |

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

### Phase 5: Family Pattern Discovery — O4 (Weeks 8–9)

**Goal:** Move from *"the classifier says this is Zbot"* to *"Zbot binaries share **this** structural fingerprint, here is the statistical evidence, and here is the part of the graph the model actually looks at."*

> [!IMPORTANT]
> **Full plan:** See `docs/family_pattern_discovery_plan.md` for the complete research design, including literature grounding, anti-leakage rules, and reproducibility protocol.
> **Simplified explanation:** See `docs/family_pattern_discovery_explained.md`.

> [!NOTE]
> **Status (July 22, 2026):** All 6 scripts + shared utils + unit tests are **written and committed**. No script has been **executed** yet — the pipeline depends on upstream decompiler-comparison artifacts (manifest v2, cluster map, feature matrices, GNN rigor checkpoints).

#### Core Approach — Three Evidence Levels with Triangulation

A claim that "family X has unique structure Y" is only made when **at least two independent evidence levels agree**. One level alone is reported as tentative.

**P1 — Feature-level signatures** ("Which numbers stand out?")

- For each family, one-vs-rest comparison on each of the 36 graph features
- Uses Cliff's delta effect size + Holm-corrected Mann-Whitney U test
- A feature enters a family's signature only if: **|delta| ≥ 0.33** AND **corrected p < 0.05** AND **same sign in every CV fold**
- Also computes fold-wise RF/XGBoost one-vs-rest importances (mean ± std)
- *This closes a known gap: the feature pipeline currently only has global rankings, not per-family ones*

**P2 — Motif-level signatures** ("Which small shapes keep appearing?")

- 22-dimensional motif vector per graph: 6 base motifs (from stability pipeline) + 16 directed triad census types
- Same enrichment test as P1 (Cliff's delta + Holm + fold-sign consistency)
- **Null-model check:** each candidate motif is compared against degree-preserving randomized graphs (~20 edge-swap randomizations). A motif is only a *structural* signature if z-score ≥ 2; otherwise it's just "explained by size/degree"
- Graphs below 10 nodes are excluded (these are usually radare2 packer stubs, not real malware code)

**P3 — GNN explanation signatures** ("What does the AI actually look at?")

- Runs PyG's GNNExplainer (epochs=200) over the best rigor checkpoint per tool across all 5 seeds
- For every correctly-classified test graph: extracts the top-k explanation subgraph, then characterizes it with the P2 motif vector
- Per family: reports the dominant explanation motif profile + **coverage** (fraction of graphs whose explanation matches at cosine ≥ 0.8)
- High coverage = the model uses one consistent structure; low coverage = heterogeneous cues (also a finding)

**Triangulation table** — The final output per family lines up all three levels:

| Family     | P1 says                  | P2 says                        | P3 says                                       | Verdict                                |
| ---------- | ------------------------ | ------------------------------ | --------------------------------------------- | -------------------------------------- |
| Zeroaccess | high density, max-degree | star triads enriched over null | explainer selects hub subgraphs, coverage 0.9 | **Confirmed "dense star" (3/3)** |
| Zbot       | high betweenness         | no motif survives null model   | mixed explanations, coverage 0.4              | Tentative — feature-level only (1/3)  |

#### Anti-Leakage Rules (Non-Negotiable)

| Rule                                        | What it prevents                                                               |
| ------------------------------------------- | ------------------------------------------------------------------------------ |
| **Discovery on training data only**   | Circular reasoning — can't "discover" patterns on data you also test on       |
| **Cluster-representative statistics** | Duplicate inflation — 100 identical builder-kit graphs count as 1 observation |
| **Minimum graph size (10 nodes)**     | Packer-stub artifacts — tiny graphs describe the packer, not the family       |

#### Implemented Scripts (all ✅ written, none executed)

| # | File                                                  | What it does                                                                                                                                                                                                            |
| - | ----------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0 | [DONE]`src/explainability/pattern_utils.py`         | Shared statistical engine: Cliff's delta, Holm correction, 22-dim motif vectors, degree-preserving null model, split discipline helpers, run-meta stamping. Pure numpy/scipy/networkx — works on Windows without torch |
| 1 | [DONE]`src/explainability/family_signatures.py`     | P1: per-family one-vs-rest effect sizes on 36 features, fold-wise RF/XGB importances, pre-registered inclusion rule                                                                                                     |
| 2 | [DONE]`src/explainability/motif_analysis.py`        | P2: builds 22-dim motif vectors, runs enrichment tests, performs null-model z-score check with parallel workers                                                                                                         |
| 3 | [DONE]`src/explainability/gnn_explainer_runner.py`  | P3: runs PyG Explainer over rigor checkpoints × 5 seeds, extracts explanation motif fingerprints, records raw fidelity data                                                                                            |
| 4 | [DONE]`src/explainability/validate_signatures.py`   | §5 validation: fidelity (Wilcoxon), seed stability (Jaccard), cross-tool consistency, held-out nearest-centroid sanity floor                                                                                           |
| 5 | [DONE]`src/explainability/build_signature_cards.py` | §6 outputs: aggregates P1/P2/P3 into signature cards, builds triangulation matrix, audits webapp heuristic rules                                                                                                       |
| 6 | [DONE]`tests/test_signatures.py`                    | Unit tests on synthetic graphs: planted motifs detected, null model rejects size-only effects, inclusion thresholds enforced                                                                                            |

#### Validation Protocol (Pre-Registered — §5 of plan)

| Check                                  | How it works                                                                                  | Pass criterion                                                             |
| -------------------------------------- | --------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| **Fidelity**                     | Mask explanation subgraph → measure confidence drop vs. masking random subgraph of same size | Explanation drop significantly exceeds random (Wilcoxon, Holm-corrected)   |
| **Stability across seeds**       | Jaccard overlap of top-k explanation nodes across 5 seed checkpoints                          | Reported as mean ± std per family; low stability is disclosed, not hidden |
| **Cross-decompiler consistency** | Repeat P1 + P2 independently on angr, Ghidra, radare2 graphs                                  | Signature is "decompiler-robust" if it passes in ≥2 of 3 tools            |
| **Held-out sanity floor**        | Nearest-centroid classifier using only signature features on untouched test set               | Must beat 16.7% chance by a wide, reported margin                          |
| **External alignment**           | Compare against literature + hard-coded webapp heuristic rules                                | Each rule marked confirmed / refuted / refined with measured stats         |

#### Execution Runbook (Linux box — after decompiler-comparison pipeline)

| # | Step                                                         | Est. runtime  | Depends on                  |
| - | ------------------------------------------------------------ | ------------- | --------------------------- |
| 0 | `pytest tests/test_signatures.py -v` (Windows gate)        | seconds       | nothing — run first        |
| 1 | `family_signatures.py` (×3 tools × 2 graph types)        | minutes       | feature matrix v2, CV folds |
| 2 | `motif_analysis.py` (null model is the slow part)          | ~1 h CPU      | manifest v2, cluster map    |
| 3 | `gnn_explainer_runner.py` (smoke run first, then full)     | few GPU-hours | rigor checkpoints           |
| 4 | `validate_signatures.py`                                   | ~1 h          | steps 1–3                  |
| 5 | `build_signature_cards.py` → commit `results/patterns/` | minutes       | step 4                      |

#### Expected Outputs (all under `results/patterns/`)

| File                                 | What it contains                                                                                                                                                                  |
| ------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `family_signatures.md` + `.json` | One signature card per family: distinctive features, enriched motifs, GNN explanation pattern, fidelity/stability scores, plain-language description. The JSON is webapp-loadable |
| `triangulation_matrix.md`          | Cross-level agreement table (confirmed when ≥2/3 levels agree)                                                                                                                   |
| `explanations/{family}/*.png`      | Top explanation-subgraph visualizations per family                                                                                                                                |
| `webapp_rules_audit.md`            | Confirmed/refuted/refined verdict for each hard-coded webapp rule                                                                                                                 |
| `pattern_run_meta.json`            | Seeds, checkpoints, manifest/cluster-map paths, git hash, thresholds                                                                                                              |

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
>
> - **O4:** Use GNNExplainer out-of-the-box (no custom motif discovery) — still publishable
> - **O5:** Build a minimal CLI tool or Jupyter dashboard instead of a full web app — still demonstrates the pipeline

| Priority | Objective                                | Weeks | Effort |         Can Be Simplified?         |
| :------: | ---------------------------------------- | :----: | :----: | :--------------------------------: |
|   🔴 1   | **O1** — Decompiler Stability     |  1–4  |  High  |      No — core contribution      |
|   🔴 2   | **O2** — Feature Extraction       |  3–5  | Medium |           No — feeds O3           |
|   🔴 3   | **O3** — ML Classification        |  5–8  |  High  |         No — core results         |
|   🟡 4   | **O4** — Family Pattern Discovery |  8–9  | Medium | Code written ✅, execution pending |
|   🟢 5   | **O5** — Web Prototype            | 9–10 |  Low  |    Yes — Jupyter/CLI fallback    |
|    —    | **Thesis & Defense**               | 10–12 |  High  |                 No                 |

---

## Accelerated Solo Timeline (Remaining ~10 Weeks)

> [!TIP]
> All work is now done on the **GPU Server (RTX 5090)**. Use `tmux` sessions for long-running jobs.

| Week | Dates           |          Focus          | Key Tasks                                                                                                                                                                                 |                                Milestone                                |
| :--: | --------------- | :---------------------: | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | :---------------------------------------------------------------------: |
| 1 ✅ | Apr 28 – May 4 |     **Setup**     | ~~Setup env, install Angr/Ghidra/R2, create repo, download MalNet-Tiny~~                                                                                                                 |                          ✅ Environment ready                          |
| 2 ✅ | May 5 – 11     |      **O1**      | ~~Write & test extractors. Set up GPU server environment~~                                                                                                                               |    ✅ All 3 extractors verified. Dataset (9,937 binaries) extracted    |
|  3  | May 12 – 18    |      **O1**      | Run batch decompilation (all 3 tools × 9,937 binaries) via tmux. Write stability_analysis.py.**Run intra-tool consistency test** (`--runs 3` on 100 binaries)                    |             Batch decompilation + consistency test complete             |
|  4  | May 19 – 25    |    **O1 + O2**    | Compute stability metrics (FCG + CFG), generate O1 report incl. consistency results. Write topological + spectral feature extractors                                                      | **O1 stability report DONE** (incl. determinism + CFG sub-report) |
|  5  | May 26 – Jun 1 |    **O2 + O3**    | Extract features from dataset. Train RF/SVM/XGBoost baselines.**Run feature ablation** (topo-only vs spectral-only vs combined)                                                     |         **O2 COMPLETE** — feature importance + ablation         |
|  6  | Jun 2 – 8      |      **O3**      | Implement GIN + GCN models. Start GNN training on RTX 5090                                                                                                                                |                          GNN training started                          |
|  7  | Jun 9 – 15     |    **O3 + O1**    | Hyperparameter tuning.**Run decompiler impact experiment** (train same model on Angr/Ghidra/R2 FCGs separately). Evaluate all models. Optional: held-out family generalization test |           **O3 COMPLETE** + **O1 impact results**           |
| 8 ✅ | Jun 16 – 22    | **RQ2 + O4 code** | **Run CFG vs FCG experiment** (Phase 4c). O4 code fully written (P1/P2/P3 + validation + signature cards). Unit tests written                                                       |           **RQ2 ANSWERED** + **O4 code COMPLETE**           |
|  8b  | Jul 21 – 27    | **O4 execution** | Run unit tests (Windows gate). Execute P1→P2→P3→validate→build cards on Linux box. Commit`results/patterns/`                                                                        |                  **O4 COMPLETE** (with results)                  |
|  9  | Jun 23 – 29    |      **O5**      | Build minimal web prototype (FastAPI + simple frontend) or Jupyter dashboard                                                                                                              |                  **O5 COMPLETE** — working demo                  |
|  10  | Jun 30 – Jul 6 |    **Thesis**    | Write results, discussion, conclusion chapters. Generate all figures and tables                                                                                                           |                             Draft complete                             |
|  11  | Jul 7 – 13     |    **Thesis**    | Review, revise, format. Record demo video. Prepare defense slides                                                                                                                         |                            Thesis submitted                            |
|  12  | Jul 14 – 20    |    **Defense**    | Practice presentation, dry runs, final revisions                                                                                                                                          |                            **DEFENSE**                            |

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

# O4 pattern discovery — §8 gate (must pass on Windows before Linux execution)
python -m pytest tests/test_signatures.py -v
```

### ML Evaluation

- **5-fold cross-validation** on common dataset for all models
- **Hold-out test set** (group-aware 70/15/15 split, seed 42) for final reported metrics
- **Statistical significance**: Wilcoxon signed-rank test between GNN vs baseline F1 scores

### O4 Pattern Discovery Verification

- **Fidelity test**: explanation masking drops confidence more than random masking (Wilcoxon, Holm-corrected)
- **Stability test**: Jaccard overlap of top-k explanation nodes across 5 seed checkpoints
- **Cross-tool test**: signature passes inclusion rule in ≥2 of 3 decompilers → labeled "decompiler-robust"
- **Held-out sanity floor**: nearest-centroid classifier using only signature features beats 16.7% chance
- **External alignment**: compare signatures against literature + webapp heuristic rules → each rule confirmed/refuted/refined

### Prototype Verification

- Upload a known malware binary → verify correct family prediction
- Upload a benign binary → verify it's classified as benign
- Check that graph visualization renders correctly in browser
- Test with binaries of varying sizes (small, medium, large)

### Manual Verification

- Cross-check decompiler CFGs visually in Ghidra GUI for ~5 binaries
- Verify explainer highlights match known malware behaviors from literature
- Supervisor review of thesis chapters
