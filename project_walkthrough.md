# Project Walkthrough — Static Malware Analysis Using Graph-Based ML

> A detailed, simple explanation of everything implemented so far in this Final Year Project.

---

## Table of Contents

1. [What Is This Project About?](#1-what-is-this-project-about)
2. [The Big Picture — How It All Connects](#2-the-big-picture--how-it-all-connects)
3. [Phase 1: Environment & Dataset Setup](#3-phase-1-environment--dataset-setup)
4. [Phase 2: Decompiler Extraction Pipeline](#4-phase-2-decompiler-extraction-pipeline)
5. [Phase 3: Feature Extraction](#5-phase-3-feature-extraction)
6. [Phase 4: ML Classification](#6-phase-4-ml-classification)
7. [Project File Structure](#7-project-file-structure)
8. [What's Left To Do](#8-whats-left-to-do)

---

## 1. What Is This Project About?

### The Problem
Every day, hundreds of thousands of new malware samples appear. Traditional antivirus software uses **signatures** (patterns) to detect known malware, but this fails for new or modified variants. We need a smarter approach.

### Our Solution
Instead of looking at what malware "looks like" on the surface, we look at **how it behaves internally** by examining its **program structure**. Specifically, we:

1. **Decompile** malware binaries to extract their internal **call graphs** (which functions call which other functions).
2. **Convert** those call graphs into **numerical features** (numbers that describe the graph's shape and structure).
3. **Train machine learning models** on these features to automatically classify whether a binary is malicious and what type of malware it is.

### Research Objectives

| ID | Objective | Status |
|----|-----------|--------|
| O1 | Compare 3 decompiler tools (Angr, Ghidra, Radare2) for stability | Scripts written ✅, GPU experiments pending |
| O2 | Extract and analyze graph-based features | ✅ Complete |
| O3 | Train ML classifiers (traditional + GNN) | Traditional ML ✅, GNN scripts written |
| O4 | Explain model decisions using GNNExplainer | Pending |
| O5 | Build a web prototype for binary analysis | Pending |

---

## 2. The Big Picture — How It All Connects

```
┌─────────────────┐     ┌──────────────────┐     ┌──────────────────┐     ┌────────────────┐
│  Malware Binary  │────▶│  Decompiler       │────▶│  Call Graph       │────▶│  Feature Vector │
│  (PE/ELF file)   │     │  (Angr/Ghidra/R2) │     │  (NetworkX graph) │     │  (36 numbers)   │
└─────────────────┘     └──────────────────┘     └──────────────────┘     └────────┬───────┘
                                                                                    │
                                                                                    ▼
                                                                          ┌────────────────┐
                                                                          │  ML Classifier  │
                                                                          │  (RF/SVM/XGB/   │
                                                                          │   GCN/GIN)      │
                                                                          └────────┬───────┘
                                                                                    │
                                                                                    ▼
                                                                          ┌────────────────┐
                                                                          │  Prediction:    │
                                                                          │  "trojan" (95%) │
                                                                          └────────────────┘
```

**In simple terms:**
- We take a suspicious file → break it open to see its internal structure → measure that structure with numbers → feed those numbers to a trained model → get a prediction.

---

## 3. Phase 1: Environment & Dataset Setup

### What We Set Up
We prepared the development environment with all necessary tools and downloaded the dataset we would use for training.

### Tools Installed

| Tool | Purpose | How We Use It |
|------|---------|---------------|
| **WSL + Ubuntu** | Linux environment on Windows | Run Linux-only tools like Angr and Radare2 |
| **Miniconda** | Python environment manager | Isolate project dependencies in `malware-analysis` env |
| **Angr** | Binary analysis framework | Extract call graphs from binaries programmatically |
| **Ghidra** | NSA's reverse engineering tool | Extract call graphs via headless (no-GUI) mode |
| **Radare2** | Reverse engineering toolkit | Extract call graphs via `r2pipe` Python interface |
| **PyTorch** | Deep learning framework | Train Graph Neural Networks |
| **NetworkX** | Graph library | Store and manipulate call graphs |

### Dataset: MalNet-Tiny

MalNet-Tiny is a **pre-built dataset** of 5,000 function call graphs from Android malware and benign apps. Each graph is stored as an `.edgelist` file (a simple text file listing connections between functions).

**Why we chose this dataset:**
- Pre-built graphs mean we can skip the slow decompilation step for initial ML experiments
- 5 balanced classes (1,000 samples each) — good for classification
- Used in published research, so our results can be compared

**Class distribution:**

| Class | Description | Samples |
|-------|-------------|---------|
| `addisplay` | Ad-display malware | 1,000 |
| `adware` | Adware | 1,000 |
| `benign` | Legitimate apps | 1,000 |
| `downloader` | Downloads other malware | 1,000 |
| `trojan` | Trojan horse malware | 1,000 |

**Directory structure of the dataset:**
```
data/raw/malnet_tiny/malnet-graphs-tiny/
├── addisplay/
│   └── kuguo/
│       ├── 00BA0B26...CAF.edgelist
│       ├── 010A0663...32D.edgelist
│       └── ... (1000 files)
├── adware/
│   └── airpush/
├── benign/
│   └── benign/
├── downloader/
│   └── jiagu/
└── trojan/
    └── artemis/
```

Each `.edgelist` file looks like this:
```
0 1
0 5
1 2
1 3
3 4
```
This means: node 0 calls node 1, node 0 calls node 5, node 1 calls node 2, etc. This forms a **directed graph** (a call graph).

---

## 4. Phase 2: Decompiler Extraction Pipeline

### What Is a Decompiler?
A **decompiler** (or disassembler) is a tool that takes a compiled binary file (machine code) and reconstructs a higher-level view of it — in our case, we reconstruct the **function call graph** (FCG).

Think of it like this:
- A **binary file** is like a finished building — you can see the outside but not the blueprint.
- A **decompiler** is like an X-ray machine that reveals the internal structure.
- A **call graph** is the blueprint we extract — it shows which rooms (functions) connect to which other rooms.

### Three Extractors We Built

We built three separate extractor scripts, one for each decompiler tool. Each takes a binary file as input and outputs a NetworkX directed graph.

#### 4.1 Angr Extractor (`src/decompiler/angr_extractor.py`)

**What Angr does:** Angr is a Python-based binary analysis framework. It uses **symbolic execution** and static analysis to understand binaries.

**How our extractor works:**
1. Load the binary into Angr (without loading external libraries for speed)
2. Run `CFGFast()` — Angr's fast control-flow analysis
3. Access the **knowledge base** (`project.kb.functions.callgraph`) to get the call graph
4. Convert each function call into a NetworkX edge (e.g., `main → printf`)

**Key code:**
```python
project = angr.Project(binary_path, load_options={'auto_load_libs': False})
project.analyses.CFGFast()
cg = project.kb.functions.callgraph  # The call graph

nx_graph = nx.DiGraph()
for src, dst in cg.edges():
    src_name = project.kb.functions.get(src).name
    dst_name = project.kb.functions.get(dst).name
    nx_graph.add_edge(src_name, dst_name)
```

#### 4.2 Ghidra Extractor (`src/decompiler/ghidra_extractor.py`)

**What Ghidra does:** Ghidra is the NSA's reverse-engineering tool. It's very powerful but normally requires a GUI. We use it in **headless mode** (no GUI, command-line only).

**How our extractor works:**
1. Create a temporary Ghidra project directory
2. Run `analyzeHeadless` with our custom Python script (`scripts/ghidra_headless_script.py`)
3. The script runs inside Ghidra's environment and exports the call graph as JSON
4. Our Python code reads that JSON and builds a NetworkX graph

**Why this is more complex:** Ghidra doesn't have a native Python API. We have to:
- Launch a separate process (`subprocess.run`)
- Pass data between Ghidra and our Python code via a temporary JSON file
- Handle environment variables like `GHIDRA_HOME` and `JAVA_HOME`

#### 4.3 Radare2 Extractor (`src/decompiler/radare2_extractor.py`)

**What Radare2 does:** Radare2 (r2) is a lightweight, fast reverse-engineering toolkit. We interface with it via `r2pipe` (a Python wrapper).

**How our extractor works:**
1. Open the binary with `r2pipe.open()`
2. Run `aaa` (analyze all) to perform full analysis
3. Run `agCj` (print global call graph in JSON format)
4. Parse the JSON and build a NetworkX graph

**Key code:**
```python
r2 = r2pipe.open(binary_path, flags=['-2'])
r2.cmd('aaa')           # Analyze all
cg_json = r2.cmd('agCj') # Get global call graph as JSON
cg_data = json.loads(cg_json)
```

### Batch Runner (`src/decompiler/batch_runner.py`)

For running decompilation on hundreds or thousands of binaries, we built a **batch processing** script. It:
- Takes a directory of binaries and a choice of decompiler
- Runs the chosen extractor on each binary
- Saves each resulting graph as a `.graphml` file
- Logs any failures, timeouts, or errors
- Designed to run on the GPU server via `tmux` for long-running jobs

### Stability Analysis (`src/decompiler/stability_analysis.py`)

This script evaluates decompilers on two levels to answer key research questions:

1. **Intra-tool Consistency**: Does the *same tool* produce the *same graph* when run multiple times? (To prove deterministic behavior).
2. **Inter-tool Stability**: Do *different tools* (Angr, Ghidra, R2) produce similar graphs for the *same binary*?

Metrics used:
- **Node/Edge Jaccard similarity** — How much overlap is there in the structures?
- **Node/edge count differences** — Absolute size differences.
- **Graph edit distance** — How many changes are needed to turn one graph into the other?
- **Execution time & Failure rate** — Which tool is fastest and most reliable?

#### How to run the analysis (GPU Server)

**Step 1: The small consistency test (30 binaries, 3 runs each)**
```bash
python src/decompiler/batch_runner.py --input data/raw/bodmas/ --limit 30 --runs 3 --workers 24
```

**Step 2: The large stability/feature dataset (500 binaries, 1 run each)**
*(Run in a different output folder or after backing up consistency results)*
```bash
python src/decompiler/batch_runner.py --input data/raw/bodmas/ --limit 500 --runs 1 --workers 24
```

**Step 3: Generate the comprehensive markdown report**
```bash
python src/decompiler/stability_analysis.py --processed data/processed --output results/stability_report
```

> **Status:** The scripts are fully written and support intra/inter comparisons. The actual data generation on the GPU server is pending access to the BODMAS dataset.

---

## 5. Phase 3: Feature Extraction

### Why Do We Need Features?

Machine learning models can't directly understand a graph. They need **numbers**. Feature extraction converts each graph into a **fixed-length vector of numbers** that describes the graph's structure.

Think of it like describing a person to someone who hasn't seen them: instead of showing a photo (the graph), you describe measurable properties — height, weight, hair color (the features).

### Two Types of Features We Extract

We extract **36 features** from each graph, split into two categories:

---

### 5.1 Topological Features (10 features)

**File:** `src/features/topological_features.py`

These measure the **shape and connectivity** of the graph. Think of them as "structural statistics."

| # | Feature | What It Measures | Simple Explanation |
|---|---------|------------------|--------------------|
| 1 | `num_nodes` | Number of functions | How many functions does the program have? |
| 2 | `num_edges` | Number of calls | How many function-to-function calls exist? |
| 3 | `density` | Edge fill ratio | What fraction of all possible connections actually exist? (0 = sparse, 1 = fully connected) |
| 4 | `avg_degree` | Mean connections per node | On average, how many other functions does each function call or get called by? |
| 5 | `max_degree` | Most-connected node | How many connections does the busiest function have? (high = likely a "hub" function) |
| 6 | `clustering_coefficient` | Triangle density | Do functions tend to call each other in clusters/groups? |
| 7 | `num_connected_components` | Disconnected parts | How many isolated groups of functions exist? |
| 8 | `betweenness_centrality_mean` | Bottleneck score | Are there functions that act as critical bridges between parts of the program? |
| 9 | `degree_assortativity` | Hub-to-hub connection tendency | Do highly connected functions tend to call other highly connected functions? |
| 10 | `num_cycles` | Loop count (cyclomatic complexity) | How many independent loops exist? Formula: `E - N + C` where E=edges, N=nodes, C=components |

**Example output for one graph:**
```
num_nodes:                    999
num_edges:                    1427
density:                      0.00143
avg_degree:                   2.857
max_degree:                   46
clustering_coefficient:       0.029
num_connected_components:     23
betweenness_centrality_mean:  0.0000066
degree_assortativity:         -0.114
num_cycles:                   451
```

---

### 5.2 Spectral Features (26 features)

**File:** `src/features/spectral_features.py`

These capture **frequency-domain** properties of the graph — patterns that topological features miss, like symmetry and bottlenecks.

#### Laplacian Eigenvalues (20 features)

**What is the Laplacian?** The graph Laplacian is a matrix that encodes the graph's structure. Its eigenvalues (special numbers derived from the matrix) reveal deep structural properties.

- We compute the **20 smallest eigenvalues** of the normalized Laplacian.
- The **first eigenvalue is always ~0** (tells us the graph is connected).
- The **spectral gap** (difference between 1st and 2nd eigenvalue) indicates how well-connected the graph is.
- These are stored as `laplacian_eig_0` through `laplacian_eig_19`.

**Implementation detail:** For large graphs (>41 nodes), we use **sparse eigendecomposition** (`scipy.sparse.linalg.eigsh`) which is much faster than computing the full matrix. For small graphs, we fall back to dense computation.

#### Heat Kernel Signature — HKS (3 features)

**Analogy:** Imagine placing a heat source on the graph and watching how heat spreads. HKS measures how much heat remains at different time scales.

- **Formula:** `HKS(t) = Σ exp(-t × λᵢ)` where `λᵢ` are eigenvalues and `t` is the time parameter.
- We compute at 3 time scales: `t = 1.0, 5.0, 10.0`
- **Short time (t=1.0):** Captures local structure
- **Long time (t=10.0):** Captures global structure

#### Wave Kernel Signature — WKS (3 features)

**Analogy:** Instead of heat, imagine sending a wave through the graph. WKS measures how the wave resonates at different energy levels.

- **Formula:** `WKS(e) = Σ exp(-(λᵢ - e)² / 2σ²)` where `e` is the energy level.
- We compute at 3 energy levels: `e = 1.0, 2.0, 5.0`
- Captures structural patterns at different frequency scales.

---

### 5.3 The Feature Pipeline (`src/features/feature_pipeline.py`)

This is the **main orchestrator** that ties everything together. It:

1. **Loads** all 5,000 MalNet-Tiny graphs from `.edgelist` files
2. **Extracts** all 36 features (10 topological + 26 spectral) for each graph
3. **Saves** the complete feature matrix as `results/feature_report/feature_matrix.csv` (5000 rows × 39 columns — 36 features + label + family + hash)
4. **Runs feature importance analysis:**
   - Pearson correlation with the target label
   - Mutual information scores
5. **Generates visualizations:**
   - Feature correlation heatmap
   - Feature distribution violin plots per malware type
   - Spectral feature boxplots per malware type
   - Feature importance bar chart (top 20 by mutual information)
6. **Writes** the O2 feature importance report

### Key Findings from Feature Analysis

**Most informative feature:** `laplacian_eig_9` (MI score: 1.01)
- The 10th smallest Laplacian eigenvalue is the single best predictor of malware type.
- This makes sense: spectral properties capture deep structural differences between malware families.

**Top features by Mutual Information:**

| Rank | Feature | MI Score |
|------|---------|----------|
| 1 | laplacian_eig_9 | 1.0122 |
| 2 | laplacian_eig_17 | 0.8863 |
| 3 | wks_e1.0 | 0.6825 |
| 4 | hks_t10.0 | 0.6506 |
| 5 | laplacian_eig_7 | 0.6238 |

**Key insight:** Spectral features (eigenvalues, HKS, WKS) dominate the top rankings, suggesting that the **frequency-domain structure** of call graphs is more discriminative than simple counts (num_nodes, num_edges, etc.).

### Generated Output Files

| File | Description |
|------|-------------|
| `feature_matrix.csv` | 5,000 × 39 matrix of all features + labels |
| `feature_importance_mi.csv` | All features ranked by mutual information |
| `feature_importance_pearson.csv` | All features ranked by Pearson correlation |
| `feature_correlation_heatmap.png` | Heatmap showing which features are correlated |
| `feature_distributions_violin.png` | How each topological feature varies by malware type |
| `spectral_distributions_boxplot.png` | How spectral features vary by malware type |
| `feature_importance_barplot.png` | Top 20 features by mutual information |
| `feature_importance_report.md` | Summary report with tables and findings |

---

## 6. Phase 4: ML Classification

### Goal
Train machine learning models to **automatically classify** a binary's call graph into one of 5 categories: `addisplay`, `adware`, `benign`, `downloader`, or `trojan`.

---

### 6.1 Track A: Traditional ML Baselines (✅ Complete)

**File:** `src/models/baseline_classifiers.py`

We trained 3 traditional ML models using the 36 extracted features:

#### Models Used

| Model | How It Works (Simple) |
|-------|----------------------|
| **Random Forest** | Builds 100 decision trees, each making a prediction. The final answer is the majority vote. Like asking 100 experts and going with the consensus. |
| **SVM** (Support Vector Machine) | Finds the best boundary (hyperplane) that separates different malware types in 36-dimensional feature space. Uses the RBF kernel to handle non-linear boundaries. |
| **XGBoost** | Builds decision trees one at a time, where each new tree tries to fix the mistakes of the previous ones. Very powerful and often wins ML competitions. |

#### Data Processing Pipeline

Each model uses a **3-step pipeline** (applied within each cross-validation fold to prevent data leakage):

```
Raw Features → [1. Imputer] → [2. Scaler] → [3. Classifier] → Prediction
```

1. **SimpleImputer** — Replaces missing values (NaN) and infinity values with the column mean
2. **StandardScaler** — Normalizes features to have mean=0 and std=1 (important for SVM)
3. **Classifier** — The actual ML model

#### Evaluation Method: 5-Fold Cross-Validation

Instead of a single train/test split, we use **5-fold cross-validation**:

```
Fold 1: [TEST] [train] [train] [train] [train]
Fold 2: [train] [TEST] [train] [train] [train]
Fold 3: [train] [train] [TEST] [train] [train]
Fold 4: [train] [train] [train] [TEST] [train]
Fold 5: [train] [train] [train] [train] [TEST]
```

- The data is split into 5 equal parts
- Each part takes a turn being the test set
- Results are averaged across all 5 folds
- This gives us a much more reliable accuracy estimate

#### Results

| Model | Accuracy | Precision | Recall | F1 Score |
|-------|----------|-----------|--------|----------|
| **Random Forest** | **83.50%** | 84.00% | 83.50% | 83.41% |
| **SVM** | 73.24% | 74.73% | 73.24% | 73.19% |
| **XGBoost** | **83.54%** | 83.80% | 83.54% | 83.44% |

**Key findings:**
- **XGBoost** and **Random Forest** perform nearly identically (~83.5% accuracy)
- **SVM** lags behind at ~73% — likely because graph features have complex non-linear relationships that the RBF kernel doesn't fully capture
- All models were trained on **5,000 samples** with **36 features** each
- Results are saved to `results/classification_report/baseline_results.csv`

---

### 6.2 Track B: Graph Neural Networks (Scripts Written, Training Pending)

**File:** `src/models/gnn_models.py`

Unlike traditional ML (which uses our hand-crafted 36 features), GNNs learn directly from the **raw graph structure**. They don't need pre-extracted features — they learn their own!

#### GCN — Graph Convolutional Network

**How it works (simple):**
1. Each node starts with some initial features
2. In each **layer**, every node collects information from its neighbors (like asking your friends what they know)
3. After 3 layers, each node has information from its 3-hop neighborhood
4. All node representations are **averaged** (`global_mean_pool`) to get a single graph-level vector
5. A final linear layer maps this vector to 5 class probabilities

```
Node Features → [GCNConv → ReLU] × 3 → Global Mean Pool → Dropout → Linear → 5 classes
```

#### GIN — Graph Isomorphism Network

**How it works (simple):**
GIN is theoretically more powerful than GCN. Instead of simple averaging, it uses a **learnable MLP** (small neural network) at each layer to combine neighbor information. This allows it to distinguish graph structures that GCN cannot.

```
Node Features → [GINConv(MLP) → ReLU] × 3 → Global Add Pool → Linear → ReLU → Dropout → Linear → 5 classes
```

**Key difference from GCN:** Uses `global_add_pool` instead of `global_mean_pool` (summing preserves more structural information than averaging).

---

### 6.3 Training Script (`src/models/train.py`)

This script handles the complete training loop for GNN models:

- **Dataset:** Loads MalNet-Tiny directly via PyTorch Geometric
- **Split:** 80% train / 10% validation / 10% test
- **Early stopping:** Training stops if validation loss doesn't improve for 20 epochs (prevents overfitting)
- **Checkpointing:** Best model weights are saved to `models/checkpoints/best_gcn.pt` or `best_gin.pt`

**Usage:**
```bash
python src/models/train.py --model GCN --epochs 100 --lr 0.01
python src/models/train.py --model GIN --epochs 100 --lr 0.01
```

> **Status:** Scripts are written and ready. Actual training requires GPU server access.

---

### 6.4 Evaluation Script (`src/models/evaluate.py`)

This script generates evaluation artifacts for both baseline and GNN models:

- **Confusion matrices** — Shows which classes get confused with each other
- **ROC curves** (one-vs-rest) — Shows the tradeoff between true positives and false positives for each class
- **Wilcoxon signed-rank test** — Statistical test to determine if GNNs are significantly better than baselines

All outputs are saved to `results/evaluation/`.

---

## 7. Project File Structure

```
malware-static-analysis/
│
├── data/
│   └── raw/malnet_tiny/          # MalNet-Tiny dataset (5000 edgelist files)
│
├── src/
│   ├── decompiler/
│   │   ├── angr_extractor.py     # Extract call graphs using Angr
│   │   ├── ghidra_extractor.py   # Extract call graphs using Ghidra (headless)
│   │   ├── radare2_extractor.py  # Extract call graphs using Radare2
│   │   ├── batch_runner.py       # Run any extractor on many binaries
│   │   └── stability_analysis.py # Compare decompiler outputs
│   │
│   ├── features/
│   │   ├── __init__.py
│   │   ├── topological_features.py  # 10 structural graph features
│   │   ├── spectral_features.py     # 26 spectral graph features
│   │   └── feature_pipeline.py      # End-to-end extraction + analysis
│   │
│   └── models/
│       ├── baseline_classifiers.py  # RF, SVM, XGBoost with 5-fold CV
│       ├── gnn_models.py            # GCN and GIN architectures
│       ├── train.py                 # GNN training loop + early stopping
│       └── evaluate.py              # Confusion matrices, ROC, statistics
│
├── scripts/
│   └── ghidra_headless_script.py    # Runs inside Ghidra to export call graphs
│
├── tests/
│   └── test_extractors.py           # Unit tests for decompiler extractors
│
├── results/
│   ├── feature_report/
│   │   ├── feature_matrix.csv              # 5000 × 39 feature matrix
│   │   ├── feature_importance_mi.csv       # Mutual information rankings
│   │   ├── feature_importance_pearson.csv   # Pearson correlation rankings
│   │   ├── feature_correlation_heatmap.png  # Correlation heatmap
│   │   ├── feature_distributions_violin.png # Violin plots by class
│   │   ├── spectral_distributions_boxplot.png
│   │   ├── feature_importance_barplot.png   # Top 20 features bar chart
│   │   └── feature_importance_report.md     # O2 summary report
│   │
│   ├── classification_report/
│   │   └── baseline_results.csv    # RF/SVM/XGBoost accuracy results
│   │
│   └── stability_report/          # (Will contain O1 results)
│
├── README.md
├── task_list.md                    # Progress tracking
├── requirements.txt
└── .gitignore
```

---

## 8. What's Left To Do

### Immediate Next Steps

| Task | Phase | What's Needed |
|------|-------|---------------|
| Train GCN on MalNet-Tiny | Phase 4B | GPU server + tmux |
| Train GIN on MalNet-Tiny | Phase 4B | GPU server + tmux |
| Generate confusion matrices & ROC curves | Phase 4 Eval | Run `evaluate.py` after GNN training |
| Run decompiler stability experiments | Phase 2 | GPU server + 500+ raw binaries |

### Future Phases

| Phase | Description | Key Deliverables |
|-------|-------------|------------------|
| **4b** | Test how decompiler choice affects ML accuracy | Comparison table: Angr vs Ghidra vs Radare2 |
| **4c** | Compare CFG vs FCG representations (RQ2) | CFG vs FCG accuracy comparison using winning decompiler |
| **5** | Explainability with GNNExplainer | Per-family subgraph visualizations |
| **6** | Web prototype (FastAPI + HTML) | Upload binary → get classification + graph viz |
| **7** | Thesis writing & defense | Chapters, figures, slides, demo video |

---

## Summary of Key Achievements

1. **Built 3 decompiler extractors** that can convert any binary into a NetworkX graph
2. **Extracted 36 graph features** (10 topological + 26 spectral) from 5,000 malware samples
3. **Discovered** that spectral features (especially Laplacian eigenvalues) are the most discriminative for malware classification
4. **Trained 3 baseline ML models** achieving up to **83.5% accuracy** on 5-class malware classification
5. **Designed 2 GNN architectures** (GCN and GIN) ready for training on the GPU server
6. **Built a complete evaluation pipeline** for generating publication-quality plots and statistical tests
