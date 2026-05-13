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
| O1 | Compare 3 decompiler tools (Angr, Ghidra, Radare2) for stability | 🔄 CFG report ✅. FCG stability analysis running in tmux |
| O2 | Extract and analyze graph-based features | ✅ Complete (36 features on MalNet-Tiny) |
| O3 | Train ML classifiers (traditional + GNN) | ✅ Baselines: 95.9% (XGBoost), GNN: 87.4% (GCN). Evaluation complete, Wilcoxon test done |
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

| Tool | Version | Purpose | How We Use It |
|------|---------|---------|---------------|
| **Ubuntu VM (GPU Server)** | Ubuntu 25.10 | Primary dev environment | RTX 5090 GPU, no sudo access |
| **Miniconda** | — | Python environment manager | `malware-analysis` env (Python 3.10) |
| **Angr** | 9.x | Binary analysis framework | Extract FCG + CFG programmatically |
| **Ghidra** | 11.3.1 | NSA's reverse engineering tool | Extract FCG + CFG via headless mode. Requires JDK 21 |
| **Radare2** | 5.9.8 | Reverse engineering toolkit | Extract FCG + CFG via `r2pipe`. Built from source to `~/.local/bin` |
| **Java** | OpenJDK 21.0.2 | JVM for Ghidra | Local install at `~/tools/jdk-21.0.2` (system only has JDK 17) |
| **PyTorch** | 2.x | Deep learning framework | Train Graph Neural Networks |
| **NetworkX** | 3.x | Graph library | Store and manipulate call graphs |

> [!NOTE]
> **No sudo access** on the GPU server. Radare2 was built from source (`git clone --branch 5.9.8`) and installed to `~/.local/bin`. Java 21 was downloaded as a tarball to `~/tools/jdk-21.0.2`.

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

> [!NOTE]
> **Version compatibility fix:** Radare2 5.9.x uses `offset` instead of `addr` as the function address field in `aflj` JSON output. The CFG extractor uses `func.get('offset', func.get('addr'))` for backward compatibility.

### Batch Runner (`src/decompiler/batch_runner.py`)

For running decompilation on hundreds or thousands of binaries, we built a **batch processing** script. It:
- Takes a directory of binaries and a choice of decompiler(s)
- Supports both **FCG** and **CFG** extraction via the `--graph-type` flag
- Runs the chosen extractor on each binary **in parallel** using multiple workers
- Supports `--skip-existing` to resume interrupted runs without reprocessing
- Supports `--manifest` to ensure all experiments use the exact same binary list
- Supports `--runs N` for intra-tool consistency testing (Level 0 determinism)
- Automatically adds `~/.local/bin` to PATH so worker processes find locally-installed tools (radare2)
- Saves each resulting graph as a `.pkl` (pickle) file
- Logs all results (success/failure, node/edge counts, timing) to CSV

**Key CLI flags:**
```bash
# Full extraction run
python src/decompiler/batch_runner.py \
    --input data/raw/Dataset \          # Input directory
    --tools ghidra \                    # Which decompiler(s)
    --graph-type fcg \                  # fcg or cfg
    --manifest data/processed/balanced_manifest.txt \  # Fixed binary list
    --workers 12 \                      # Parallel workers
    --skip-existing                     # Resume interrupted runs

# Level 0 consistency run (3 repeated runs per binary)
python src/decompiler/batch_runner.py \
    --manifest data/consistency_manifest.csv \
    --output data/processed/consistency_cfg \
    --tools angr ghidra radare2 \
    --graph-type cfg \
    --workers 2 \
    --runs 3
```

### CFG vs FCG — Two Graph Types

Each extractor now supports **two** types of graph extraction:

| Graph Type | Nodes Represent | Edges Represent | Method |
|------------|----------------|-----------------|--------|
| **FCG** (Function Call Graph) | Functions | Function calls (A calls B) | `extract_cg()` |
| **CFG** (Control Flow Graph) | Basic blocks (instruction sequences) | Jumps/branches between blocks | `extract_cfg()` |

This enables the **RQ2 experiment** — comparing whether FCG or CFG representations lead to better classification accuracy.

### GPU Server Batch Run Results

We ran all 3 decompilers on **9,937 PE binaries** across 6 classes (Benign + 5 malware families) on the GPU server, producing **all 6 graph types**:

| Decompiler | FCG Graphs | CFG Graphs | Total |
|------------|----------:|----------:|------:|
| **Angr**   | 9,698      | 1,926      | 11,624 |
| **Ghidra** | 1,975      | 1,952      | 3,927  |
| **Radare2**| 9,747      | 1,973      | 11,720 |

### Common Graph Dataset (1,800 Binaries)

To enable a **fair comparison** across all 6 graph types, we computed the **intersection** of binaries that have graphs from all 6 types (3 tools × CFG + FCG). This yielded exactly **1,800 common binaries**, copied to `data/common_graphs/`:

| Family | Count | % |
|--------|------:|---:|
| Benign | 831 | 46.2% |
| Mediyes | 331 | 18.4% |
| Winwebsec | 167 | 9.3% |
| Zeroaccess | 166 | 9.2% |
| Zbot | 159 | 8.8% |
| Locker | 146 | 8.1% |

A labeled manifest (`data/common_graphs/common_manifest_labeled.txt`) maps each binary to its full raw path (which encodes the family label), matching the format expected by the dataset loader. **Note:** This file must be generated locally by cross-referencing `common_manifest.txt` (hash-only) with `balanced_manifest.txt` (full paths with family names). Without it, the GNN dataset loader falls back to labeling everything as class 0 (Benign).

### Stability Analysis (`src/decompiler/stability_analysis.py`)

This script evaluates decompilers on two levels to answer key research questions:

1. **Intra-tool Consistency**: Does the *same tool* produce the *same graph* when run multiple times? (To prove deterministic behavior).
2. **Inter-tool Stability**: Do *different tools* (Angr, Ghidra, R2) produce similar graphs for the *same binary*?

Metrics used:
- **Node/Edge Jaccard similarity** — How much overlap is there in the structures?
- **Node/edge count differences** — Absolute size differences.
- **Graph edit distance** — How many changes are needed to turn one graph into the other?
- **Execution time & Failure rate** — Which tool is fastest and most reliable?

> **Status:** Batch extraction is largely complete. Stability analysis will run once the balanced dataset is finalized.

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

#### PE Binary Baseline Results (1,800 common binaries, 6 classes)

We re-ran the same 3 classifiers on the **1,800 common PE binaries** used for GNN training (6-class task across all 6 graph types):

| Graph Type | Random Forest | SVM | XGBoost |
|------------|:---:|:---:|:---:|
| angr_cfg | 94.44% | 75.56% | **95.28%** |
| angr_fcg | 94.94% | 83.56% | **95.17%** |
| ghidra_cfg | 95.39% | 82.94% | **95.78%** |
| ghidra_fcg | **95.39%** | 83.00% | 95.22% |
| radare2_cfg | 95.50% | 80.50% | **95.94%** 🏆 |
| radare2_fcg | **95.39%** | 83.44% | 95.11% |

**Key findings on PE data:**
- **XGBoost and RF both exceed 94%** on every graph type — much higher than the MalNet-Tiny results (83.5%)
- **SVM remains weakest** (75–84%), consistent with MalNet results
- **Graph type barely matters** for baselines — all tools/types give ~95% with RF/XGBoost
- **Best overall: XGBoost on radare2_cfg → 95.94%** (F1=0.9414)

---

### 6.2 Track B: Graph Neural Networks (✅ Complete)

**File:** `src/models/gnn_models.py`

Unlike traditional ML (which uses our hand-crafted 36 features), GNNs learn directly from the **raw graph structure**. They don't need pre-extracted features — they learn their own! We trained on the **1,800 common binaries** across all 6 graph types (3 tools × CFG/FCG) for a **6-class** classification task.

#### Node Features Used
Since decompiler graphs have no inherent node attributes, we compute 5 structural features per node:
- `in_degree`, `out_degree`, `total_degree` (normalized by max)
- `clustering_coefficient`
- `is_leaf` (out-degree == 0)

#### GCN — Graph Convolutional Network

**How it works (simple):**
1. Each node starts with 5 structural features
2. In each **layer**, every node collects information from its neighbors
3. After 3 layers, all node representations are **averaged** (`global_mean_pool`) to get a single graph-level vector
4. A final linear layer maps this to 6 class probabilities

```
Node Features → [GCNConv → ReLU] × 3 → Global Mean Pool → Dropout → Linear → 6 classes
```

#### GIN — Graph Isomorphism Network

GIN uses a **learnable MLP** at each layer and **sums** node representations (`global_add_pool`). Theoretically more powerful than GCN, but in practice struggled on this dataset due to the sparse node features and scale-dependent sum pooling.

```
Node Features → [GINConv(MLP) → ReLU] × 3 → Global Add Pool → Linear → ReLU → Dropout → Linear → 6 classes
```

#### GNN Training Results (May 12, 2026)

All 12 runs completed (RTX 5090, CUDA 13.0, PyTorch 2.11). Split: 70% train / 15% val / 15% test, patience=20:

| Model | Tool | Graph | Test Accuracy |
|-------|------|-------|:-------------:|
| **GCN** | **Ghidra** | **FCG** | **87.41%** 🏆 |
| GIN | Radare2 | FCG | 85.56% |
| GCN | Ghidra | CFG | 83.70% |
| GCN | Radare2 | FCG | 82.59% |
| GCN | Radare2 | CFG | 82.22% |
| GCN | Angr | FCG | 81.85% |
| GCN | Angr | CFG | 76.30% |
| GIN | Ghidra | FCG | 62.96% |
| GIN | Ghidra | CFG | 43.33% ⚠️ |
| GIN | Angr/Radare2 | CFG | ~40% ⚠️ |
| GIN | Angr | FCG | 38.89% ⚠️ |

> ⚠️ Early stopping triggered on GIN CFG runs — validation loss never improved after ~40–65 epochs. Root cause: sparse 5-feature node vectors + scale-dependent `global_add_pool` with highly variable graph sizes.

**Key findings:**
- ✅ **≥85% accuracy target achieved** (GCN/Ghidra/FCG: 87.41%)
- **GCN outperforms GIN** on this dataset significantly
- **Ghidra produces the best graphs** for ML classification
- **FCG outperforms CFG** consistently across tools
- Results saved to `results/classification_report/gnn_common_results.json`

---

### 6.3 Phase 4 Evaluation Results (✅ Complete)

**File:** `src/models/evaluate.py`

The evaluation pipeline generates all artifacts needed for the thesis. It runs baselines (5-fold CV) and evaluates GNN checkpoints, producing confusion matrices, ROC curves, and a statistical comparison.

#### Evaluation Artifacts Generated

| Artifact | Count | Location |
|----------|------:|----------|
| Confusion matrices | 30 | `results/evaluation/cm_*.png` |
| ROC curves (one-vs-rest) | 30 | `results/evaluation/roc_*.png` |
| Comparison bar chart | 1 | `results/evaluation/model_comparison_barchart.png` |
| Full comparison report | 1 | `results/evaluation/evaluation_report.md` |
| Combined results CSV | 1 | `results/evaluation/all_evaluation_results.csv` |

#### Full 5-Model Comparison (All 6 Graph Types)

| Model | angr CFG | angr FCG | ghidra CFG | ghidra FCG | radare2 CFG | radare2 FCG |
|-------|:---:|:---:|:---:|:---:|:---:|:---:|
| **XGBoost** | 95.28% | 95.17% | **95.78%** | 95.22% | **95.94%** 🏆 | 95.11% |
| **Random Forest** | 94.44% | 94.94% | 95.39% | **95.39%** | 95.50% | **95.39%** |
| **SVM** | 75.56% | 83.56% | 82.94% | 83.00% | 80.50% | 83.44% |
| **GCN** | 76.30% | 81.85% | 83.70% | **87.41%** | 82.22% | 82.59% |
| **GIN** | 40.74% ⚠️ | 38.89% ⚠️ | 43.33% ⚠️ | 62.96% | 40.74% ⚠️ | 85.56% |

#### Accuracy Target Check (≥85%)

✅ **14/30 models** meet the ≥85% target:
- All 6 Random Forest models (94.4–95.5%)
- All 6 XGBoost models (95.1–95.9%)
- GCN on ghidra_fcg (87.41%)
- GIN on radare2_fcg (85.56%)

⚠️ **16/30 below target:** All SVM (75–84%), most GCN (76–84%), most GIN (39–63%)

#### Wilcoxon Signed-Rank Test (GNN vs Baselines)

To determine whether the performance difference between GNNs and traditional ML is statistically significant:

| Graph Type | Best Baseline | Best GNN | Δ |
|------------|:---:|:---:|:---:|
| angr_cfg | 95.28% | 76.30% | −18.98% |
| angr_fcg | 95.17% | 81.85% | −13.31% |
| ghidra_cfg | 95.78% | 83.70% | −12.07% |
| ghidra_fcg | 95.39% | 87.41% | −7.98% |
| radare2_cfg | 95.94% | 82.22% | −13.72% |
| radare2_fcg | 95.39% | 85.56% | −9.83% |

- **Wilcoxon statistic:** 0.0
- **p-value:** 0.031
- **Result:** Baselines **significantly** outperform GNNs at α=0.05

#### Why GNNs Underperform

1. **Sparse node features:** Only 5 basic structural features per node (degree, clustering, is_leaf). No semantic information (opcodes, API calls). Baselines get 36 rich graph-level features including spectral properties.
2. **GIN's `global_add_pool` is scale-dependent:** Sum pooling makes the output proportional to graph size. Since Benign binaries are larger, GIN learns to predict "Benign" for large graphs → collapses to ~40% accuracy (majority class).
3. **Small dataset for deep learning:** Only 1,260 training graphs. GNNs typically need 10K+ samples.
4. **No hyperparameter tuning:** Default architecture (3 layers, 64 hidden, lr=0.01) used for all runs.
5. **3-hop bottleneck:** A 3-layer GNN can only capture local structure (3-hop neighborhood), while baselines get global features (eigenvalues, spectral signatures) in a single vector.

> **Research significance:** This is a valuable finding — it shows that hand-crafted graph-level features (topological + spectral) outperform end-to-end GNN learning on small datasets with sparse node attributes. This directly answers RQ3 and contrasts with literature claims of GNN superiority.

---

## 7. Project File Structure

```
malware-static-analysis/
│
├── data/
│   ├── raw/
│   │   ├── malnet_tiny/              # MalNet-Tiny dataset (5,000 edgelist files)
│   │   └── Dataset/                  # Local PE binary dataset (9,937 binaries)
│   │       ├── Benign/               #   1,000 benign Windows executables
│   │       └── Virus/                #   8,937 malware (Locker, Mediyes, Winwebsec, Zbot, Zeroaccess)
│   │
│   └── processed/
│       ├── angr_fcg_graphs/          # 9,698 FCG .pkl files from Angr
│       ├── ghidra_fcg_graphs/        # 1,560+ FCG .pkl files from Ghidra (running)
│       ├── radare2_fcg_graphs/       # 9,747 FCG .pkl files from Radare2
│       ├── *_cfg_graphs/             # CFG .pkl files (pending — extractors ready)
│       ├── balanced_manifest.txt     # Fixed 1K+1K binary list for experiments
│       └── logs/                     # Batch run logs and CSVs
│
├── src/
│   ├── decompiler/
│   │   ├── angr_extractor.py         # Extract FCG + CFG using Angr
│   │   ├── ghidra_extractor.py       # Extract FCG + CFG using Ghidra (headless)
│   │   ├── radare2_extractor.py      # Extract FCG + CFG using Radare2
│   │   ├── batch_runner.py           # Parallel batch runner (--manifest, --graph-type)
│   │   └── stability_analysis.py     # Compare decompiler outputs
│   │
│   ├── features/
│   │   ├── __init__.py
│   │   ├── topological_features.py   # 10 structural graph features
│   │   ├── spectral_features.py      # 26 spectral graph features
│   │   └── feature_pipeline.py       # End-to-end extraction + analysis
│   │
│   └── models/
│       ├── baseline_classifiers.py   # RF, SVM, XGBoost with 5-fold CV
│       ├── gnn_models.py             # GCN and GIN architectures
│       ├── train.py                  # GNN training loop + early stopping
│       └── evaluate.py               # Confusion matrices, ROC, statistics
│
├── scripts/
│   ├── ghidra_headless_script.py     # Ghidra headless: FCG extraction
│   ├── ghidra_headless_cfg.py        # Ghidra headless: CFG extraction (basic blocks)
│   ├── generate_manifest.py          # Generate balanced 1K+1K manifest from results
│   ├── run_all_decompilers.sh        # Orchestrate full batch run (all 3 tools)
│   └── run_ghidra_balanced.sh        # Run Ghidra on balanced 1K+1K subset
│
├── tests/
│   └── test_extractors.py            # Unit tests for decompiler extractors
│
├── results/
│   ├── feature_report/               # Feature extraction outputs (O2)
│   ├── classification_report/        # ML baseline results (O3)
│   └── stability_report/             # Decompiler comparison results (O1)
│
├── README.md
├── implementation_plan.md            # Detailed phase-by-phase plan
├── project_walkthrough.md            # This file
├── task_list.md                      # Progress tracking
├── requirements.txt
└── .gitignore
```

---

## 8. What's Left To Do

### In Progress (Updated May 13, 2026)

| Task | Status |
|------|--------|
| FCG + CFG Stability Analysis | 🔄 Running in tmux (`stability` session) |

### The 3×2 GNN Result Matrix (RQ1 + RQ2) ✅ Complete

All 6 cells use the **same 1,800-binary common dataset** — results from GNN training:

| | Angr | Ghidra | Radare2 |
|---|:---:|:---:|:---:|
| **FCG (GCN)** | 81.85% | **87.41%** 🏆 | 82.59% |
| **CFG (GCN)** | 76.30% | 83.70% | 82.22% |

### Future Phases

| Phase | Description | Key Deliverables |
|-------|-------------|------------------|
| **5** | Explainability with GNNExplainer | Per-family subgraph visualizations |
| **6** | Web prototype (FastAPI + HTML) | Upload binary → get classification + graph viz |
| **7** | Thesis writing & defense | Chapters, figures, slides, demo video |

---

## Summary of Key Achievements

1. **Built 3 decompiler extractors** that convert any PE binary into a NetworkX graph (both FCG and CFG)
2. **Batch-processed 9,937 PE binaries** — all 6 graph types complete: Angr FCG (9,698), Ghidra FCG (1,975), Radare2 FCG (9,747), Angr CFG (1,926), Ghidra CFG (1,952), Radare2 CFG (1,973)
3. **Created common graph dataset** — 1,800 binaries with all 6 graph types in `data/common_graphs/`
4. **Extracted 36 graph features** (10 topological + 26 spectral) from 5,000 MalNet-Tiny samples
5. **Trained 3 baseline ML models** achieving up to **83.5% accuracy** on 5-class malware classification
6. **Trained GCN + GIN** on all 6 graph type combinations (12 runs total). Best result: **GCN on Ghidra FCG → 87.41%** (6-class, 1,800 binaries). ✅ ≥85% target achieved
7. **Complete Phase 4 evaluation pipeline** — 30 confusion matrices, 30 ROC curves, model comparison table, bar chart, and Wilcoxon signed-rank test (p=0.031)
8. **Traditional ML baselines outperform GNNs** — XGBoost (95.9%) significantly beats GCN (87.4%) with p=0.031. Key insight: engineered graph-level features (spectral + topological) are more effective than end-to-end GNN learning on small datasets with sparse node features
9. **Built a 4-level stability framework** with metrics: failure rate, extraction time, address Jaccard, Wasserstein EMD, spectral distance, motif cosine similarity, and intra-tool consistency
10. **CFG stability report** generated (`results/stability_report_cfg/`); FCG stability analysis running
11. **Fixed critical bugs** in Radare2 (`offset` vs `addr` field compatibility), Ghidra (`JAVA_HOME` pointing to JDK 21.0.2), batch runner (PATH propagation), and labeled manifest (missing family labels causing GNN mislabeling)
12. **GIN vs GCN finding**: GCN significantly outperforms GIN on this dataset due to sparse node features and scale-dependent sum pooling in GIN (GIN collapses to majority-class prediction on 4/6 graph types)
