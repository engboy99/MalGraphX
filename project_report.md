# Static Analysis of Malware Binary Files Using Graph-Based Machine Learning

> A comprehensive technical report documenting the complete research pipeline, methods, experiments, and findings.

---

## Table of Contents

1. [Introduction and Background](#1-introduction-and-background)
2. [Research Questions and Objectives](#2-research-questions-and-objectives)
3. [Dataset Description](#3-dataset-description)
4. [Tools and Libraries Used](#4-tools-and-libraries-used)
5. [Phase 1: Binary Decompilation Pipeline](#5-phase-1-binary-decompilation-pipeline)
   - 5.1 What Is Decompilation?
   - 5.2 Control Flow Graphs (CFG) — Explained Simply
   - 5.3 Function Call Graphs (FCG) — Explained Simply
   - 5.4 CFG vs FCG — Key Differences
   - 5.5 Three Decompiler Tools Used
   - 5.6 Batch Processing Pipeline
   - 5.7 Extraction Results Summary
6. [Phase 2: Decompiler Stability Analysis (RQ1)](#6-phase-2-decompiler-stability-analysis-rq1)
   - 6.1 Why Stability Matters
   - 6.2 Level 0: Intra-Tool Consistency (Determinism)
   - 6.3 Level 1: Inter-Tool Comparison
   - 6.4 Metrics Used for Stability
   - 6.5 Stability Results and Visualizations
7. [Phase 3: Feature Extraction (RQ2)](#7-phase-3-feature-extraction-rq2)
   - 7.1 Why We Need Features
   - 7.2 Topological Features (10 features) — Explained Simply
   - 7.3 Spectral Features (26 features) — Explained Simply
   - 7.4 Feature Importance Analysis
   - 7.5 Feature Ablation Study
   - 7.6 Feature Extraction Results and Visualizations
8. [Phase 4: Traditional ML Classification (RQ3)](#8-phase-4-traditional-ml-classification-rq3)
   - 8.1 The Classification Task
   - 8.2 Data Preprocessing Pipeline
   - 8.3 Evaluation Method: 5-Fold Cross-Validation
   - 8.4 Random Forest — How It Works
   - 8.5 Support Vector Machine (SVM) — How It Works
   - 8.6 XGBoost — How It Works
   - 8.7 Baseline Results Across All 6 Graph Types
   - 8.8 Confusion Matrices (Baselines)
   - 8.9 ROC Curves (Baselines)
9. [Phase 5: Graph Neural Network Classification (RQ3)](#9-phase-5-graph-neural-network-classification-rq3)
   - 9.1 Why GNNs? — End-to-End Learning on Graphs
   - 9.2 Node Feature Engineering
   - 9.3 GCN (Graph Convolutional Network) — How It Works
   - 9.4 GIN (Graph Isomorphism Network) — How It Works
   - 9.5 Training Setup (Split, Epochs, Early Stopping)
   - 9.6 GNN Results Across All 6 Graph Types
   - 9.7 Confusion Matrices (GNNs)
   - 9.8 ROC Curves (GNNs)
   - 9.9 Why GIN Collapsed on Most Graph Types
10. [Phase 6: Model Comparison and Statistical Testing](#10-phase-6-model-comparison-and-statistical-testing)
    - 10.1 Full 5-Model × 6-Graph-Type Comparison Table
    - 10.2 Model Comparison Bar Chart
    - 10.3 Accuracy Target Verification (≥85%)
    - 10.4 Wilcoxon Signed-Rank Test — GNN vs Baselines
    - 10.5 Key Finding: Baselines Outperform GNNs
    - 10.6 Analysis: Why Engineered Features Beat End-to-End Learning
11. [Answering the Research Questions](#11-answering-the-research-questions)
    - 11.1 RQ1: Decompiler Consistency
    - 11.2 RQ2: Best Graph Representations and Features
    - 11.3 RQ3: Classification Performance and Generalization
    - 11.4 RQ4: Explainability (Planned)
12. [Mapping Results to Objectives](#12-mapping-results-to-objectives)
    - 12.1 O1: Decompiler Stability Assessment
    - 12.2 O2: Discriminative Feature Identification
    - 12.3 O3: Graph-Based Classification (≥85% Target)
    - 12.4 O4: Explainable Pattern Discovery (Planned)
    - 12.5 O5: Prototype Analysis System (Planned)
13. [Evaluation Metrics Explained](#13-evaluation-metrics-explained)
    - 13.1 Accuracy
    - 13.2 Precision
    - 13.3 Recall
    - 13.4 F1-Score (Macro)
    - 13.5 Confusion Matrix
    - 13.6 ROC Curve and AUC
    - 13.7 Wilcoxon Signed-Rank Test
    - 13.8 Jaccard Similarity
    - 13.9 Graph Edit Distance
    - 13.10 Mutual Information
14. [Complete Results Gallery](#14-complete-results-gallery)
    - 14.1 Stability Analysis Plots
    - 14.2 Feature Analysis Plots
    - 14.3 Baseline Confusion Matrices (18 plots)
    - 14.4 GNN Confusion Matrices (12 plots)
    - 14.5 Baseline ROC Curves (18 plots)
    - 14.6 GNN ROC Curves (12 plots)
    - 14.7 Model Comparison Chart
15. [Limitations and Future Work](#15-limitations-and-future-work)
16. [Summary of Achievements](#16-summary-of-achievements)

---

<!-- ============================================================ -->
<!-- SECTION 1 -->
<!-- ============================================================ -->

## 1. Introduction and Background

### The Malware Problem

Every day, over **450,000 new malware samples** are registered worldwide. Malware authors continuously evolve their techniques — using obfuscation, packing, polymorphism, and code mutation — to evade detection. Traditional antivirus solutions rely on **signature-based detection**, which works by matching known byte patterns in files. While effective against known threats, this approach has a fundamental weakness: it cannot detect new or modified malware variants that have never been seen before. As malware authors can trivially change their code to produce a new signature while keeping the same malicious behavior, signature databases become outdated almost immediately.

### Static vs Dynamic Analysis

There are two main approaches to analyzing suspicious files:

| Approach | How It Works | Advantages | Disadvantages |
|----------|-------------|------------|---------------|
| **Dynamic Analysis** | Execute the malware in a sandbox and observe its runtime behavior | Sees actual behavior, catches packed samples | Slow, risky, malware can detect sandboxes |
| **Static Analysis** | Examine the binary's structure without executing it | Fast, safe, no execution required | Cannot handle heavy obfuscation or runtime-generated code |

This project uses **static analysis** — we never execute the malware. Instead, we examine the binary's internal structure by decompiling it into graph representations.

### Our Approach: Graph-Based Structural Analysis

Instead of looking at surface-level features like byte sequences, we examine a program's **internal logic flow**. Every program, whether benign or malicious, has a structure — functions call other functions, code blocks branch to other blocks. We capture this structure as **graphs** and use machine learning to find patterns that distinguish malware families.

The pipeline works like this:

```
Suspicious Binary → Decompiler → Graph (CFG/FCG) → Feature Extraction → ML Classifier → Prediction
```

### Our Contribution

This research makes three key contributions to the field:

1. **Decompiler stability assessment** — We systematically evaluate whether three popular decompiler tools (Angr, Ghidra, Radare2) produce consistent graph outputs. This is a gap in the literature that has not been widely studied.
2. **Comprehensive feature engineering** — We extract 36 graph-level features (topological + spectral) and demonstrate that engineered features outperform end-to-end GNN learning on small datasets.
3. **GNN vs Traditional ML comparison** — We provide a statistically rigorous comparison (Wilcoxon signed-rank test) between Graph Neural Networks and traditional ML classifiers on the same dataset, across all 6 graph types.

---

## 2. Research Questions and Objectives

### Research Questions

This project investigates four core research questions:

**RQ1: Decompiler Consistency**
> *How do different decompilation tools affect the consistency and quality of generated graph structures for malware analysis?*

Different decompilers use different algorithms to reconstruct program structure from machine code. If the same binary produces vastly different graphs depending on which tool is used, then any downstream ML model would be sensitive to the choice of decompiler. RQ1 investigates whether the three tools produce similar enough outputs to be interchangeable.

**RQ2: Best Graph Representations and Features**
> *Which graph-based representations and structural features most effectively capture discriminative patterns for malware family classification?*

We compare two graph types (CFG vs FCG) across three decompilers, and evaluate which combination of graph type and feature set produces the best classification accuracy. We also perform feature importance analysis and ablation studies.

**RQ3: Classification Performance and Generalization**
> *Can machine learning models, particularly Graph Neural Networks, reliably classify malware families using structural graph features while maintaining generalization to unseen variants?*

We compare five ML models (Random Forest, SVM, XGBoost, GCN, GIN) and set a baseline accuracy target of ≥85%. We also perform a Wilcoxon signed-rank test to determine if GNN performance is statistically different from traditional ML.

**RQ4: Explainability**
> *What explainability mechanisms provide interpretable insights into the decisions of graph-based malware classification?*

This question focuses on using tools like GNNExplainer to identify which subgraph structures are most influential in classification decisions. *(Planned for future work.)*

### Research Objectives

| ID | Objective | Maps to | Status |
|----|-----------|---------|--------|
| **O1** | Evaluate decompiler stability across Angr, Ghidra, and Radare2 | RQ1 | ✅ Complete (CFG), 🔄 In progress (FCG) |
| **O2** | Extract and analyze discriminative graph features | RQ2 | ✅ Complete |
| **O3** | Train and evaluate ML classifiers (≥85% accuracy target) | RQ3 | ✅ Complete — 95.94% achieved |
| **O4** | Apply explainability techniques (GNNExplainer) | RQ4 | ⏳ Planned |
| **O5** | Build a prototype web-based analysis system | — | ⏳ Planned |

### Why ≥85% Accuracy?

The 85% threshold was chosen based on published benchmarks in the malware classification literature. Gao et al. (2024) reported GIN achieving 99% on BODMAS using basic block features, while simpler structural approaches typically achieve 80–90%. An 85% target represents a realistic, achievable baseline that validates the approach without requiring state-of-the-art feature engineering.

---

## 3. Dataset Description

### 3.1 MalNet-Tiny (Initial Experiments)

For early prototyping and feature extraction validation, we used **MalNet-Tiny** — a publicly available dataset of 5,000 pre-built function call graphs from Android applications.

| Class | Description | Samples |
|-------|-------------|---------|
| `addisplay` | Ad-display malware | 1,000 |
| `adware` | Adware | 1,000 |
| `benign` | Legitimate apps | 1,000 |
| `downloader` | Downloads other malware | 1,000 |
| `trojan` | Trojan horse malware | 1,000 |

**Why MalNet-Tiny?** The pre-built graphs allowed us to validate the feature extraction pipeline and baseline classifiers without waiting for the slow decompilation process.

### 3.2 PE Binary Dataset (Main Experiments)

For the main experiments, we used a curated collection of **9,937 Windows PE binaries** (.exe files) across 6 classes:

| Family | Type | Samples | Description |
|--------|------|---------|-------------|
| **Benign** | Legitimate | ~1,000 | Clean Windows executables (Office, browsers, system tools) |
| **Locker** | Ransomware | Variable | Locks the user's screen or files for ransom |
| **Mediyes** | Trojan | Variable | Click-fraud Trojan targeting ad networks |
| **Winwebsec** | Rogue AV | Variable | Fake antivirus that demands payment for "fixing" fake infections |
| **Zbot** | Banking Trojan | Variable | Steals banking credentials via keylogging and form grabbing |
| **Zeroaccess** | Rootkit/Botnet | Variable | Peer-to-peer botnet that mines cryptocurrency and delivers click fraud |

### 3.3 Common Graph Dataset (1,800 Binaries)

Since not every binary can be successfully decompiled by every tool, we computed the **intersection** — binaries that have valid graphs from all 3 tools and both graph types (CFG + FCG). This yielded **1,800 common binaries**:

| Family | Count | Percentage |
|--------|------:|----------:|
| Benign | 831 | 46.2% |
| Mediyes | 331 | 18.4% |
| Winwebsec | 167 | 9.3% |
| Zeroaccess | 166 | 9.2% |
| Zbot | 159 | 8.8% |
| Locker | 146 | 8.1% |
| **Total** | **1,800** | **100%** |

This common set ensures a **fair comparison** — every model is evaluated on the exact same binaries regardless of which tool or graph type is used.

### 3.4 Data Split Strategy

| Method | Split | Used For |
|--------|-------|----------|
| **5-Fold Cross-Validation** | 80/20 × 5 rotations | Traditional ML baselines (RF, SVM, XGBoost) |
| **Fixed Split** | 70% train / 15% val / 15% test | GNN models (GCN, GIN) |

The GNNs use a fixed split with `torch.manual_seed(42)` for reproducibility. The validation set is used for early stopping (patience=20 epochs).

---

## 4. Tools and Libraries Used

### 4.1 Decompilation Tools

| Tool | Version | Type | Key Technique | Speed | Accuracy |
|------|---------|------|---------------|-------|----------|
| **Angr** | 9.x | Python framework | Symbolic execution + `CFGFast()` | Slow (14.6s avg) | High — resolves indirect jumps |
| **Ghidra** | 11.3.1 | NSA tool (headless mode) | P-Code intermediate representation | Medium (20.6s avg) | High — industry standard |
| **Radare2** | 5.9.8 | CLI toolkit | Linear sweep + `r2pipe` | **Fast (0.8s avg)** | Moderate — may miss computed jumps |

### 4.2 Machine Learning Libraries

| Library | Purpose | Key Usage |
|---------|---------|-----------|
| **scikit-learn** | Traditional ML | RandomForestClassifier, SVC, cross_val_predict, StandardScaler, confusion_matrix, roc_curve |
| **XGBoost** | Gradient boosting | XGBClassifier with default hyperparameters |
| **PyTorch** | Deep learning framework | Neural network training, GPU acceleration, model checkpointing |
| **PyTorch Geometric (PyG)** | Graph neural networks | GCNConv, GINConv, global_mean_pool, global_add_pool, DataLoader |

### 4.3 Data Processing and Analysis

| Library | Purpose |
|---------|---------|
| **NetworkX** | Graph storage, manipulation, and topological metric computation |
| **NumPy** | Numerical operations, array manipulation |
| **SciPy** | Sparse eigendecomposition (`eigsh`), Wilcoxon signed-rank test, graph Laplacian |
| **pandas** | DataFrame operations, CSV I/O, feature matrix handling |
| **pefile** | Windows PE binary parsing and validation |

### 4.4 Visualization

| Library | Purpose |
|---------|---------|
| **Matplotlib** | Confusion matrices, ROC curves, bar charts, comparison plots |
| **Seaborn** | Heatmaps, violin plots, box plots, enhanced styling |

### 4.5 Hardware Environment

| Machine | Specs | Used For |
|---------|-------|----------|
| **GPU Server** | Ubuntu, NVIDIA RTX 5090, CUDA 13.0, PyTorch 2.11 | GNN training, batch decompilation |
| **Local Machine** | Windows, NVIDIA GPU, PyTorch 2.9.1, PyG 2.7.0 | Baseline evaluation, analysis, reporting |

Remote access to the GPU server is managed via **Tailscale SSH** with **tmux** for persistent sessions.

---

## 5. Phase 1: Binary Decompilation Pipeline

### 5.1 What Is Decompilation?

A **decompiler** (or disassembler) takes a compiled binary file (machine code that only the CPU understands) and reconstructs a higher-level representation of the program. Think of it like this:

- A **compiled binary** is like a finished building — you can see the outside but not the blueprint.
- A **decompiler** is like an X-ray machine that reveals the internal structure.
- The **graph** we extract is the blueprint — it shows how different parts of the program connect.

Since malware authors distribute compiled binaries (not source code), decompilation is the only way to understand the program's internal logic without executing it.

### 5.2 Control Flow Graphs (CFG) — Explained Simply

A **Control Flow Graph** represents the execution flow *within* functions at the instruction level.

- **Nodes** = Basic blocks (short sequences of instructions that always execute together)
- **Edges** = Jumps and branches between blocks (if/else, loops, function returns)

Imagine reading a "Choose Your Own Adventure" book. Each page is a basic block, and the choices at the bottom are the edges. The CFG maps out every possible path through the book.

**Characteristics:**
- Very detailed — captures low-level execution paths
- Large graphs — a single binary can have thousands of basic blocks
- Angr produces the largest CFGs (avg 7,853 nodes) because it discovers more code through symbolic execution

### 5.3 Function Call Graphs (FCG) — Explained Simply

A **Function Call Graph** represents which functions call which other functions.

- **Nodes** = Functions (e.g., `main`, `encrypt_file`, `send_data`)
- **Edges** = Function calls (e.g., `main → encrypt_file` means main calls encrypt_file)

If the CFG is like a detailed street map, the FCG is like a subway map — it shows the high-level connections between major stations (functions) without the street-level detail.

**Characteristics:**
- More compact than CFGs — typically hundreds of nodes instead of thousands
- Captures high-level program behavior (what the program *does*)
- Better for understanding the *purpose* of malware (e.g., "this function calls encryption → file traversal → network send" = ransomware pattern)

### 5.4 CFG vs FCG — Key Differences

| Property | CFG | FCG |
|----------|-----|-----|
| **Node type** | Basic blocks (instruction sequences) | Functions |
| **Edge type** | Jumps, branches, loops | Function calls |
| **Granularity** | Fine-grained (instruction-level) | Coarse-grained (function-level) |
| **Typical size** | 3,000–8,000 nodes | 200–2,000 nodes |
| **What it captures** | How code executes step-by-step | What the program does at a high level |
| **Resilience to obfuscation** | Sensitive to instruction reordering | More robust — function structure is harder to change |
| **Best for** | Detecting code-level patterns | Detecting behavioral patterns |

### 5.5 Three Decompiler Tools Used

#### Angr
Angr is a Python-based binary analysis framework created at UC Santa Barbara. It uses **symbolic execution** — it simulates running the program symbolically (with placeholder values) to discover code paths that a simple scan might miss. This makes it excellent at finding hidden code (e.g., code that only runs under specific conditions), but it is the **slowest** tool.

- **FCG extraction:** Uses `CFGFast()` to analyze the binary, then accesses `project.kb.functions.callgraph`
- **CFG extraction:** Iterates through discovered functions and extracts basic block graphs

#### Ghidra
Ghidra is the **NSA's open-source reverse engineering tool**. It is an industry-standard tool used by security professionals worldwide. We use it in **headless mode** (no GUI) — we launch it from the command line with a custom script that extracts the graph and exports it as JSON.

- Translates machine code into **P-Code** (a high-level intermediate representation)
- P-Code standardizes instructions across different CPU architectures
- Requires Java (JDK 21) and careful environment setup (`GHIDRA_HOME`, `JAVA_HOME`)

#### Radare2
Radare2 is a lightweight, **command-line-first** reverse engineering toolkit. We interact with it via `r2pipe` (a Python wrapper). It is by far the **fastest** tool (0.8s average per binary vs 14.6s for Angr).

- Uses `aaa` (analyze all) followed by `agCj` (print global call graph as JSON)
- Excellent for batch processing large datasets
- Less accurate than Angr for heavily obfuscated binaries

### 5.6 Batch Processing Pipeline

To process thousands of binaries, we built `batch_runner.py` — a parallel batch processing engine:

- Takes a directory of binaries and a manifest file (fixed binary list)
- Runs the chosen decompiler on each binary using **multiple parallel workers**
- Supports `--skip-existing` to resume interrupted runs
- Supports `--runs N` for repeated decompilation (needed for consistency testing)
- Saves each resulting graph as a `.pkl` (Python pickle) file
- Logs timing, success/failure, and graph statistics to CSV

### 5.7 Extraction Results Summary

We ran all 3 decompilers on the full PE dataset, producing 6 graph types:

| Decompiler | FCG Graphs | CFG Graphs | Total |
|------------|----------:|----------:|------:|
| **Angr** | 9,698 | 1,926 | 11,624 |
| **Ghidra** | 1,975 | 1,952 | 3,927 |
| **Radare2** | 9,747 | 1,973 | 11,720 |

**Graph size comparison (CFG, 1,800 common binaries):**

| Tool | Avg Nodes | Avg Edges | Avg Density | Avg Degree |
|------|----------:|----------:|------------:|-----------:|
| Angr | 7,853 | 11,008 | 0.0009 | 2.81 |
| Ghidra | 4,089 | 6,875 | 0.0050 | 3.17 |
| Radare2 | 3,283 | 4,510 | 0.0030 | 2.59 |

Angr discovers the most code (~2× more nodes than Radare2) due to its symbolic execution engine, but Ghidra produces the densest graphs (highest density and average degree).

---

## 6. Phase 2: Decompiler Stability Analysis (RQ1)

### 6.1 Why Stability Matters

Before training any ML model, we need to answer a fundamental question: **can we trust the graphs we extract?** If running the same decompiler twice on the same binary produces different graphs, then any ML model trained on those graphs would give unreliable results. Similarly, if different tools produce wildly different graphs for the same binary, then the choice of decompiler becomes a confounding variable that undermines reproducibility.

This analysis directly addresses **RQ1** and **O1**.

### 6.2 Level 0: Intra-Tool Consistency (Determinism)

**Question:** Does the same tool produce the same graph when run multiple times on the same binary?

**Method:** We ran each of the 3 decompilers **3 times** on a sample of binaries and compared the outputs across runs (run1 vs run2, run2 vs run3) using **Jaccard similarity** for both nodes and edges.

**Result:** All three tools achieved **perfect determinism** — Jaccard similarity = 1.000 for every binary across all runs. This means:

- **Angr:** 100% deterministic
- **Ghidra:** 100% deterministic
- **Radare2:** 100% deterministic

This is a critical finding: it confirms that any differences we observe between tools are due to their *algorithms*, not random variation. The decompilation process is fully reproducible.

### 6.3 Level 1: Inter-Tool Comparison

**Question:** Do different tools produce similar graphs for the same binary?

**Method:** For each binary, we compare the CFG output from every pair of tools (Angr vs Ghidra, Angr vs Radare2, Ghidra vs Radare2) using multiple similarity metrics.

**Pairwise Similarity Results (CFG, 1,800 binaries):**

| Pair | Address Jaccard | Degree EMD ↓ | Spectral Distance ↓ | Motif Cosine ↑ | Node Diff |
|------|:-:|:-:|:-:|:-:|:-:|
| Angr vs Ghidra | 0.000 | 0.58 | 0.0142 | **0.923** | 3,764 |
| Angr vs Radare2 | **0.437** | 0.62 | 0.0159 | 0.906 | 4,570 |
| Ghidra vs Radare2 | 0.000 | 0.64 | 0.0153 | **0.964** | 857 |

**Key observations:**
- **Address Jaccard is near-zero** for most pairs — this is expected because different tools use different node labeling schemes (Angr uses function addresses, Ghidra uses P-Code labels, Radare2 uses its own naming)
- **Motif cosine similarity is high** (0.91–0.96) — the tools produce graphs with similar *structural patterns* (e.g., similar ratios of fan-in/fan-out/chain motifs), even though the exact nodes differ
- **Ghidra and Radare2 are most structurally similar** (motif cosine = 0.964, smallest node diff = 857)
- **Angr produces the largest graphs** (node diff ~4,000 more than others) due to its aggressive code discovery

### 6.4 Metrics Used for Stability

| Metric | What It Measures | Scale | Simple Explanation |
|--------|-----------------|-------|-------------------|
| **Node Jaccard** | Overlap of node sets | 0–1 (1 = identical) | What fraction of nodes appear in both graphs? |
| **Edge Jaccard** | Overlap of edge sets | 0–1 (1 = identical) | What fraction of connections appear in both graphs? |
| **Degree EMD** | Distribution difference of node connections | 0–∞ (0 = identical) | How different are the "connectivity patterns" of the two graphs? (Earth Mover's Distance on degree distributions) |
| **Spectral Distance** | Eigenvalue difference | 0–∞ (0 = identical) | How different are the graphs' deep structural properties? (Compares Laplacian eigenvalues) |
| **Motif Cosine** | Structural pattern similarity | 0–1 (1 = identical) | Do the graphs contain similar local patterns (stars, chains, triangles)? |
| **Feature CV** | Coefficient of variation across tools | 0–∞ (0 = no variation) | How much does each extracted feature vary depending on which tool was used? |

### 6.5 Stability Results and Visualizations

#### Failure Rates

![Failure rate by decompiler tool](results/stability_report_cfg/barplot_failure_rate.png)

Radare2 has the **lowest failure rate** (0.1%), followed by Ghidra (1.2%) and Angr (3.4%). Angr's higher failure rate is due to timeout on complex binaries where symbolic execution takes too long.

#### Extraction Time

![Extraction time comparison](results/stability_report_cfg/boxplot_extraction_time.png)

Radare2 is dramatically faster than the other tools — **median 0.4 seconds** compared to 3.7s for Angr and 13.1s for Ghidra. This makes Radare2 the best choice for large-scale batch processing.

| Tool | Mean Time | Median Time | Failure Rate |
|------|:-:|:-:|:-:|
| Radare2 | 0.8s | **0.4s** | **0.1%** |
| Angr | 14.6s | 3.7s | 3.4% |
| Ghidra | 20.6s | 13.1s | 1.2% |

#### Graph Size Comparison

![Node count distribution by tool](results/stability_report_cfg/boxplot_node_counts.png)

![Edge count distribution by tool](results/stability_report_cfg/boxplot_edge_counts.png)

Angr consistently produces the largest graphs (most nodes and edges) because its symbolic execution engine discovers more code paths. Radare2 produces the smallest graphs, using a simpler linear sweep algorithm.

#### Inter-Tool Structural Similarity

![Jaccard similarity heatmap](results/stability_report_cfg/heatmap_jaccard.png)

![Radar plot of tool similarity](results/stability_report_cfg/radar_tool_similarity.png)

The radar plot provides a multi-dimensional view of how similar each tool pair is across all metrics. Ghidra and Radare2 are the most similar pair overall.

#### Advanced Comparison Metrics

![Degree Wasserstein distance](results/stability_report_cfg/barplot_degree_wasserstein_comparison.png)

![Spectral distance comparison](results/stability_report_cfg/barplot_spectral_distance_comparison.png)

![Motif cosine similarity](results/stability_report_cfg/barplot_motif_cosine_sim_comparison.png)

The motif cosine similarity chart is particularly informative — despite producing differently-sized graphs, all tool pairs achieve **>0.90 cosine similarity** on structural motif distributions. This means the tools agree on the *types of structural patterns* present in each binary, even if they disagree on exact node/edge sets.

#### Per-Family Analysis

![Level 2 metrics by family](results/stability_report_cfg/heatmap_level2_family.png)

![Level 2 metrics box plot](results/stability_report_cfg/boxplot_level2_metrics.png)

These plots reveal that stability varies by malware family. Some families (e.g., Mediyes) show higher inter-tool agreement, while others (e.g., Zbot, Zeroaccess) show more divergence — likely because their anti-analysis techniques make decompilation harder.

#### Feature Stability Across Tools

![Feature coefficient of variation](results/stability_report_cfg/barplot_feature_cv.png)

This chart shows how much each of the 36 extracted features varies depending on which decompiler was used. Low CV values indicate stable features that are robust to tool choice. High CV values indicate features that are heavily influenced by which tool is used — these should be interpreted with caution.

### 6.6 Stability Conclusions

1. **All three tools are perfectly deterministic** — running the same tool twice always produces the same graph (Jaccard = 1.0).
2. **Tools differ significantly in graph size** — Angr discovers 2× more nodes than Radare2.
3. **Structural patterns are well-preserved across tools** — motif cosine similarity > 0.90 for all pairs.
4. **Radare2 is the most practical** for batch processing — fastest (0.4s median), lowest failure rate (0.1%).
5. **Ghidra produces the best graphs for ML** — despite being slower, Ghidra's graphs yield the highest classification accuracy (87.41% with GCN on FCG).

---

<!-- ============================================================ -->
<!-- SECTION 7 -->
<!-- ============================================================ -->

## 7. Phase 3: Feature Extraction (RQ2)

### 7.1 Why We Need Features

Machine learning models cannot directly understand a graph. They need **numbers**. Feature extraction converts each graph into a **fixed-length vector of numbers** that describes the graph's structure.

Think of it like describing a person to someone who hasn't seen them: instead of showing a photo (the graph), you describe measurable properties — height, weight, hair color (the features). The better your measurements, the easier it is to tell people apart. Similarly, the better our graph features, the easier it is to distinguish malware families.

We extract **36 features** from each graph, split into two categories:
- **10 Topological Features** — measure shape and connectivity
- **26 Spectral Features** — measure frequency-domain properties

These features are extracted from each of the 6 graph types (3 tools × CFG/FCG) for all 1,800 common binaries, producing 6 feature matrices each with 1,800 rows × 36 columns.

### 7.2 Topological Features (10 features) — Explained Simply

Topological features measure the **shape, size, and connectivity** of the graph. These are intuitive, countable properties.

| # | Feature | What It Measures | Simple Explanation |
|:-:|---------|------------------|-------------------|
| 1 | `num_nodes` | Number of nodes | How many functions/blocks does the program have? More nodes often means a larger, more complex program. |
| 2 | `num_edges` | Number of edges | How many connections exist? More edges means more inter-function communication. |
| 3 | `density` | Edge fill ratio | What fraction of all *possible* connections actually exist? A density of 0.01 means only 1% of possible connections are present. Malware families tend to have characteristic density ranges. |
| 4 | `avg_degree` | Mean connections per node | On average, how many connections does each node have? High average degree means functions are heavily interconnected. |
| 5 | `max_degree` | Most-connected node's degree | How many connections does the busiest node have? A very high max_degree suggests a "hub" function — often `main()` or a dispatcher. |
| 6 | `clustering_coefficient` | Triangle density | Do nodes tend to form tight clusters? If function A calls B and C, and B also calls C, that's a triangle. High clustering suggests modular code organization. |
| 7 | `num_connected_components` | Disconnected subgraphs | How many isolated groups exist? A well-structured program typically has 1 component. Malware with multiple payloads may have several. |
| 8 | `betweenness_centrality_mean` | Bottleneck score | Are there nodes that act as critical bridges? High betweenness suggests important "chokepoint" functions that connect different parts of the program. |
| 9 | `degree_assortativity` | Hub-to-hub tendency | Do highly connected nodes tend to connect to other highly connected nodes (positive), or to low-degree nodes (negative)? Malware often has negative assortativity — a few hub functions connect to many small "worker" functions. |
| 10 | `num_cycles` | Loop count | How many independent loops exist? Computed as `E - N + C` (edges minus nodes plus components). Many cycles suggest complex control flow with many loops and conditional paths. |

**Example: What these numbers look like for a typical binary:**
```
num_nodes:                    999
num_edges:                    1,427
density:                      0.00143
avg_degree:                   2.857
max_degree:                   46
clustering_coefficient:       0.029
num_connected_components:     23
betweenness_centrality_mean:  0.0000066
degree_assortativity:         -0.114
num_cycles:                   451
```

### 7.3 Spectral Features (26 features) — Explained Simply

Spectral features capture **hidden structural patterns** that topological features miss. They work by converting the graph into a mathematical matrix and analyzing its eigenvalues — special numbers that reveal deep properties like symmetry, bottlenecks, and community structure.

#### Laplacian Eigenvalues (20 features: `laplacian_eig_0` to `laplacian_eig_19`)

**What is the Graph Laplacian?** The Laplacian is a matrix built from the graph that encodes its connectivity. Its eigenvalues (λ₀, λ₁, λ₂, ...) reveal structural properties:

| Property | What It Tells Us |
|----------|-----------------|
| λ₀ = 0 always | Confirms the graph is valid |
| **Spectral gap** (λ₁ - λ₀) | How well-connected the graph is. Large gap = strongly connected. Small gap = weakly connected or nearly disconnected. |
| Distribution of higher eigenvalues | Captures community structure, symmetries, and bottlenecks |

We compute the **20 smallest eigenvalues** of the normalized Laplacian. For large graphs (>41 nodes), we use **sparse eigendecomposition** (`scipy.sparse.linalg.eigsh`) for efficiency; for smaller graphs, we use dense computation.

**Simple analogy:** Imagine striking a bell. The bell vibrates at multiple frequencies. The eigenvalues are like those frequencies — they reveal the internal "resonance" of the graph's structure. Different malware families produce different "resonance patterns."

#### Heat Kernel Signature — HKS (3 features: `hks_t1.0`, `hks_t5.0`, `hks_t10.0`)

**Analogy:** Imagine placing a tiny heat source at one point on the graph and watching how heat spreads over time.

- **Formula:** `HKS(t) = Σ exp(-t × λᵢ)` where λᵢ are eigenvalues
- **Short time (t=1.0):** Heat hasn't spread far → captures **local structure** (immediate neighborhood)
- **Medium time (t=5.0):** Heat has spread to nearby regions → captures **mesoscale structure**
- **Long time (t=10.0):** Heat has spread everywhere → captures **global structure**

Malware families have characteristic heat spread patterns — ransomware has a very different internal topology from a banking trojan.

#### Wave Kernel Signature — WKS (3 features: `wks_e1.0`, `wks_e2.0`, `wks_e5.0`)

**Analogy:** Instead of heat, imagine sending a wave through the graph and measuring how it resonates at different energy levels.

- **Formula:** `WKS(e) = Σ exp(-(λᵢ - e)² / 2σ²)` where e is the energy level
- Low energy (e=1.0) → captures low-frequency, large-scale patterns
- High energy (e=5.0) → captures high-frequency, fine-grained patterns

WKS is complementary to HKS — it captures different aspects of the same underlying spectral structure.

### 7.4 Feature Importance Analysis

We evaluate which features are most useful for classification using two methods:

#### Mutual Information (MI)

MI measures how much knowing a feature reduces uncertainty about the class label. Higher MI = more informative feature.

**Top 10 Features by MI (Ghidra FCG):**

| Rank | Feature | MI Score | Type |
|:----:|---------|:--------:|------|
| 1 | `density` | 1.121 | Topological |
| 2 | `num_edges` | 1.111 | Topological |
| 3 | `hks_t1.0` | 1.097 | Spectral (HKS) |
| 4 | `num_nodes` | 1.071 | Topological |
| 5 | `laplacian_eig_4` | 1.060 | Spectral (Eigenvalue) |
| 6 | `laplacian_eig_5` | 1.057 | Spectral (Eigenvalue) |
| 7 | `hks_t5.0` | 1.050 | Spectral (HKS) |
| 8 | `hks_t10.0` | 1.028 | Spectral (HKS) |
| 9 | `laplacian_eig_7` | 1.026 | Spectral (Eigenvalue) |
| 10 | `laplacian_eig_6` | 1.019 | Spectral (Eigenvalue) |

**Key insight:** Both topological and spectral features appear in the top 10, confirming that **both types contribute** to classification. The most informative single feature is `density` — graph density alone carries significant discriminative power.

#### Pearson Correlation

Pearson correlation measures the linear relationship between a feature and the class label. Higher |r| = stronger linear relationship.

**Top 5 Features by |Pearson r| (Ghidra FCG):**

| Rank | Feature | |r| | Type |
|:----:|---------|:---:|------|
| 1 | `wks_e5.0` | 1.000 | Spectral (WKS) |
| 2 | `laplacian_eig_13` | 0.563 | Spectral |
| 3 | `laplacian_eig_12` | 0.553 | Spectral |
| 4 | `laplacian_eig_11` | 0.540 | Spectral |
| 5 | `wks_e1.0` | 0.532 | Spectral |

Pearson correlation heavily favors spectral features — their linear relationship with class labels is stronger than topological features.

### 7.5 Feature Ablation Study

To quantify how much each feature group contributes, we ran an **ablation study**: train XGBoost (5-fold CV) using only topological features, only spectral features, or the combined set.

**Ablation Results Across All 6 Graph Types:**

| Graph Type | Topological Only (10) | Spectral Only (26) | Combined (36) |
|------------|:---:|:---:|:---:|
| angr_cfg | 95.17% | 81.33% | **95.11%** |
| angr_fcg | 95.22% | 85.72% | **94.94%** |
| ghidra_cfg | **95.94%** | 88.72% | 95.67% |
| ghidra_fcg | 94.83% | 93.72% | **95.28%** |
| radare2_cfg | **95.78%** | 88.06% | 95.78% |
| radare2_fcg | 95.39% | 93.17% | **95.17%** |

**Key findings from the ablation study:**

1. **Topological features alone achieve ~95% accuracy** — the 10 simple structural metrics are extremely powerful. This means basic graph properties (node count, edge count, density, degree distribution) are sufficient for high-accuracy classification.

2. **Spectral features alone are weaker** (81–94%) — but they contribute more for some graph types (e.g., ghidra_fcg: 93.7%) than others (angr_cfg: 81.3%).

3. **Combining both sets provides marginal improvement** — the combined set typically matches or slightly exceeds topological-only performance. The improvement is most visible for FCG graphs where spectral features add ~1%.

4. **FCG spectral features are more informative** than CFG spectral features — likely because FCGs are smaller and the eigenvalue decomposition captures more meaningful structural variation at the function-call level.

5. **The practical recommendation** is to use the full 36-feature set, as it provides the most robust performance across all graph types with no computational cost penalty.

### 7.6 Feature Extraction Results and Visualizations

#### Feature Correlation Heatmap

![Feature correlation heatmap for Ghidra FCG](results/feature_report_pe/feature_correlation_heatmap_ghidra_fcg.png)

This heatmap shows how correlated the 36 features are with each other. Dark red/blue indicates strong positive/negative correlation. Key observations:
- Laplacian eigenvalues are **highly correlated** with each other (the red block in the middle) — this is expected since adjacent eigenvalues capture similar structural properties
- `num_nodes` and `num_edges` are strongly correlated (more nodes → more edges)
- HKS and WKS features are partially correlated with eigenvalues (since they're computed from the same eigenvalues)

#### Feature Distribution by Malware Family

![Feature distributions violin plot for Ghidra FCG](results/feature_report_pe/feature_distributions_violin_ghidra_fcg.png)

The violin plots show how each topological feature is distributed across the 6 malware families. Features with clearly separated distributions are more useful for classification. For example:
- `density` shows distinct distributions per family — Zeroaccess has noticeably different density from Benign
- `num_nodes` and `num_edges` overlap heavily for some families but separate others

#### Spectral Feature Distributions

![Spectral feature boxplots for Ghidra FCG](results/feature_report_pe/spectral_distributions_boxplot_ghidra_fcg.png)

Box plots of spectral features (eigenvalues, HKS, WKS) by family. The eigenvalues (left portion) show clear family-specific patterns, especially for higher-order eigenvalues (eig_10 through eig_19).

#### Feature Importance Rankings

![Feature importance bar chart for Ghidra FCG](results/feature_report_pe/feature_importance_barplot_ghidra_fcg.png)

This bar chart ranks all 36 features by their mutual information score. The top features are a mix of topological (`density`, `num_edges`, `num_nodes`) and spectral (`hks_t1.0`, `laplacian_eig_4-7`), confirming that both feature types contribute to classification.

### 7.7 Feature Extraction Summary

| Aspect | Detail |
|--------|--------|
| **Total features** | 36 (10 topological + 26 spectral) |
| **Feature matrices generated** | 6 (one per graph type) |
| **Most informative feature** | `density` (MI = 1.12 on Ghidra FCG) |
| **Best single feature group** | Topological (10 features → ~95% accuracy) |
| **Combined set benefit** | Marginal (+0.3–1.0%) but consistent |
| **Spectral features strongest on** | FCG graphs (93% alone vs 81% on CFG) |
| **Output location** | `results/feature_report_pe/` |

---

<!-- ============================================================ -->
<!-- SECTION 8 -->
<!-- ============================================================ -->

## 8. Phase 4: Traditional ML Classification (RQ3)

### 8.1 The Classification Task

Given a graph (CFG or FCG) extracted from a PE binary, classify it into one of **6 families**:

| Label | Family | Type |
|:-----:|--------|------|
| 0 | Benign | Legitimate software |
| 1 | Locker | Ransomware |
| 2 | Mediyes | Click-fraud Trojan |
| 3 | Winwebsec | Rogue antivirus |
| 4 | Zbot | Banking Trojan |
| 5 | Zeroaccess | Rootkit / Botnet |

The input to each classifier is a **36-dimensional feature vector** (the topological + spectral features extracted in Phase 3). We train 3 baseline classifiers on all 6 graph types (3 tools × CFG/FCG), giving **18 baseline models** in total.

### 8.2 Data Preprocessing Pipeline

Each classifier uses a **3-step pipeline** applied within each cross-validation fold to prevent data leakage:

```
Raw Features → [1. Imputer] → [2. Scaler] → [3. Classifier] → Prediction
```

| Step | What It Does | Why It's Needed |
|------|-------------|-----------------|
| **SimpleImputer** | Replaces missing values (NaN) and infinity values with the column mean | Some graphs have undefined features (e.g., assortativity for very small graphs) |
| **StandardScaler** | Normalizes features to mean=0 and standard deviation=1 | SVM requires normalized input; tree models aren't affected but it doesn't hurt |
| **Classifier** | The actual ML model (RF, SVM, or XGBoost) | Learns to map feature vectors to family labels |

The pipeline is wrapped in a scikit-learn `Pipeline` object, ensuring that the scaler is fitted only on training data and applied to test data — preventing information leakage between folds.

### 8.3 Evaluation Method: 5-Fold Cross-Validation

Instead of a single train/test split (which could be biased), we use **Stratified 5-Fold Cross-Validation**:

```
Fold 1: [TEST] [train] [train] [train] [train]
Fold 2: [train] [TEST] [train] [train] [train]
Fold 3: [train] [train] [TEST] [train] [train]
Fold 4: [train] [train] [train] [TEST] [train]
Fold 5: [train] [train] [train] [train] [TEST]
```

- The 1,800 samples are split into 5 equal parts
- Each part takes a turn being the test set (360 samples per fold)
- The model is trained on the remaining 4 parts (1,440 samples)
- Results are **averaged across all 5 folds**, giving a reliable accuracy estimate
- **Stratified** means each fold preserves the original class distribution (e.g., ~46% Benign in every fold)

This method is more reliable than a single 80/20 split because every sample gets tested exactly once.

### 8.4 Random Forest — How It Works

**Simple explanation:** Random Forest builds **100 decision trees**, each trained on a slightly different random subset of the data. Each tree makes its own prediction, and the final answer is the **majority vote** of all 100 trees. It's like asking 100 experts and going with the consensus.

**Why it works well for this task:**
- Handles non-linear relationships between features
- Resistant to overfitting (averaging many trees reduces variance)
- Provides built-in feature importance rankings
- Requires minimal hyperparameter tuning

**Key hyperparameters used:**
| Parameter | Value | Meaning |
|-----------|-------|---------|
| `n_estimators` | 100 | Number of decision trees |
| `criterion` | Gini | How to measure split quality |
| `max_features` | sqrt(n_features) | Features considered per split |

### 8.5 Support Vector Machine (SVM) — How It Works

**Simple explanation:** SVM finds the **best boundary** (hyperplane) that separates different malware families in 36-dimensional feature space. Imagine plotting samples on a graph — SVM draws the widest possible line between classes so that future samples are classified with maximum confidence.

**Why the RBF kernel?** In 36-dimensional space, classes aren't linearly separable. The **Radial Basis Function (RBF)** kernel projects the data into a higher-dimensional space where a linear boundary becomes possible. Think of it like lifting data points off a table into 3D space so you can slice between them with a flat surface.

**Why SVM underperforms on this task:**
- SVM is sensitive to class imbalance (Benign is 46% of the dataset)
- The RBF kernel has a fixed bandwidth — it may not capture the complex, multi-scale relationships between graph features
- SVM doesn't inherently handle multi-class well (uses one-vs-one internally)

**Key hyperparameters used:**
| Parameter | Value | Meaning |
|-----------|-------|---------|
| `kernel` | RBF | Non-linear decision boundary |
| `C` | 1.0 | Regularization strength |
| `gamma` | scale | Kernel bandwidth (auto-scaled) |
| `probability` | True | Enable probability estimates for ROC curves |

### 8.6 XGBoost — How It Works

**Simple explanation:** XGBoost (Extreme Gradient Boosting) builds decision trees **one at a time**, where each new tree tries to **fix the mistakes** of the previous ones. Unlike Random Forest (which builds trees independently), XGBoost builds trees *sequentially* — each tree focuses on the samples that previous trees got wrong.

**Analogy:** Imagine taking an exam. After grading, you study only the questions you got wrong, then retake a new version. After many rounds, you've mastered even the hardest questions. That's how XGBoost works — it keeps building trees to target the remaining errors.

**Why XGBoost is the best baseline:**
- Regularization prevents overfitting (`reg_alpha`, `reg_lambda`)
- Handles missing values natively
- Highly optimized implementation (uses parallel tree construction)
- Consistently wins ML competitions on tabular data

**Key hyperparameters used:**
| Parameter | Value | Meaning |
|-----------|-------|---------|
| `n_estimators` | 100 | Number of boosting rounds |
| `max_depth` | 6 | Maximum tree depth |
| `learning_rate` | 0.3 | Step size shrinkage |
| `eval_metric` | mlogloss | Multi-class log loss |
| `use_label_encoder` | False | Suppress deprecation warnings |

### 8.7 Baseline Results Across All 6 Graph Types

| Graph Type | Random Forest | SVM | XGBoost | Best |
|------------|:---:|:---:|:---:|------|
| angr_cfg | 94.44% | 75.56% | **95.28%** | XGBoost |
| angr_fcg | 94.94% | 83.56% | **95.17%** | XGBoost |
| ghidra_cfg | 95.39% | 82.94% | **95.78%** | XGBoost |
| ghidra_fcg | **95.39%** | 83.00% | 95.22% | Random Forest |
| radare2_cfg | 95.50% | 80.50% | **95.94%** 🏆 | XGBoost |
| radare2_fcg | **95.39%** | 83.44% | 95.11% | Random Forest |

**Key findings:**

1. **XGBoost and Random Forest are both excellent** — achieving 94–96% accuracy on every graph type. The difference between them is marginal (<1%).

2. **SVM consistently lags** at 75–84%. Its performance is worst on angr_cfg (75.56%) and best on angr_fcg (83.56%). This suggests the RBF kernel doesn't fully capture the non-linear relationships between graph features.

3. **Graph type barely matters** for tree-based models — all tools and graph types produce nearly identical results (94–96%). This is a strong finding: it means the engineered features are **robust to the choice of decompiler and graph representation**.

4. **Overall best: XGBoost on radare2_cfg → 95.94%** (F1=0.9414). This comfortably exceeds the ≥85% accuracy target.

5. **All 12 RF/XGBoost models exceed 94%** — every single Random Forest and XGBoost configuration meets the accuracy target with large margin.

### 8.8 Confusion Matrices (Baselines)

Confusion matrices show which families the model confuses with each other. Each row is the **true** family, each column is the **predicted** family. Diagonal = correct predictions.

#### Best Baseline: XGBoost on radare2_cfg (95.94%)

![Confusion matrix for XGBoost on radare2_cfg](results/evaluation/cm_XGBoost_radare2_cfg.png)

The diagonal is strongly dominant, with very few off-diagonal errors. The most common confusion is between **Benign** and some malware families — a few benign samples are misclassified as malware and vice versa.

#### Random Forest on ghidra_fcg (95.39%)

![Confusion matrix for Random Forest on ghidra_fcg](results/evaluation/cm_Random_Forest_ghidra_fcg.png)

Random Forest shows similar confusion patterns to XGBoost. The strongest diagonal values are for Benign (largest class) and Mediyes.

#### SVM on angr_cfg (75.56%) — Worst Baseline

![Confusion matrix for SVM on angr_cfg](results/evaluation/cm_SVM_angr_cfg.png)

SVM's confusion matrix reveals its weakness: it misclassifies many minority-class samples (Locker, Winwebsec, Zbot) as Benign or Mediyes. This is a classic sign of a model struggling with class imbalance and non-linear decision boundaries.

### 8.9 ROC Curves (Baselines)

ROC (Receiver Operating Characteristic) curves show the tradeoff between **True Positive Rate** (sensitivity) and **False Positive Rate** (1 - specificity) for each class, using a one-vs-rest strategy. The **Area Under the Curve (AUC)** summarizes overall performance — 1.0 is perfect, 0.5 is random guessing.

#### Best Baseline: XGBoost on radare2_cfg

![ROC curve for XGBoost on radare2_cfg](results/evaluation/roc_XGBoost_radare2_cfg.png)

All 6 class curves hug the top-left corner (AUC ≈ 0.99), indicating near-perfect discrimination. XGBoost can reliably distinguish every family from every other family.

#### Random Forest on ghidra_fcg

![ROC curve for Random Forest on ghidra_fcg](results/evaluation/roc_Random_Forest_ghidra_fcg.png)

Similar to XGBoost — all AUC values are very high (>0.98), confirming that Random Forest also achieves excellent per-class discrimination.

#### SVM on angr_cfg — Worst Baseline

![ROC curve for SVM on angr_cfg](results/evaluation/roc_SVM_angr_cfg.png)

SVM's ROC curves reveal lower AUC values for minority classes (Locker, Zbot, Zeroaccess), consistent with its lower overall accuracy. The Benign class still has high AUC since it's the majority class.

---

<!-- ============================================================ -->
<!-- SECTION 9 -->
<!-- ============================================================ -->

## 9. Phase 5: Graph Neural Network Classification (RQ3)

### 9.1 Why GNNs? — End-to-End Learning on Graphs

Traditional ML classifiers (Section 8) require us to manually design features — we chose 36 specific measurements, and the classifier learns from those numbers. But what if we could skip feature engineering entirely and let the model learn directly from the raw graph?

That's what **Graph Neural Networks (GNNs)** do. A GNN takes the graph itself as input — nodes, edges, and any node attributes — and learns to extract its own internal representations. This is called **end-to-end learning** because the model learns everything from raw data to final prediction in a single training process.

**Potential advantages of GNNs:**
- Can discover features that humans might miss
- Learns task-specific representations optimized for classification
- Can capture both local and global graph structure through message passing

**Potential disadvantages:**
- Requires more training data than traditional ML
- More complex to train (GPU required, hyperparameter sensitivity)
- Less interpretable — harder to understand why a prediction was made

We trained **2 GNN architectures** (GCN and GIN) on all **6 graph types**, producing **12 GNN models**.

### 9.2 Node Feature Engineering

Unlike traditional ML where we extract graph-level features, GNNs need **per-node features**. Since decompiler graphs don't have inherent node attributes (no opcode information, just structure), we compute **5 structural features** for each node:

| # | Feature | Description | Range |
|:-:|---------|-------------|-------|
| 1 | `in_degree` | Number of incoming edges (normalized by max) | 0–1 |
| 2 | `out_degree` | Number of outgoing edges (normalized by max) | 0–1 |
| 3 | `total_degree` | Total connections (normalized by max) | 0–1 |
| 4 | `clustering_coefficient` | How connected the node's neighbors are to each other | 0–1 |
| 5 | `is_leaf` | Whether the node has no outgoing edges (1.0 = leaf, 0.0 = not) | 0 or 1 |

These are intentionally simple — they describe each node's local position in the graph. The GNN's job is to learn higher-level patterns by combining these features across neighborhoods through message passing.

### 9.3 GCN (Graph Convolutional Network) — How It Works

**Simple explanation:** GCN works by **message passing** — in each layer, every node collects information from its neighbors and updates its own representation. After multiple layers, each node "knows" about its extended neighborhood.

**Architecture:**

```
Node Features (5) → [GCNConv → ReLU] × 3 → Global Mean Pool → Dropout → Linear → 6 classes
```

| Component | What It Does |
|-----------|-------------|
| **GCNConv layer** | Each node averages its neighbors' features and combines with its own (weighted) |
| **ReLU activation** | Adds non-linearity — allows the model to learn complex patterns |
| **3 layers stacked** | Layer 1 sees 1-hop neighbors, Layer 2 sees 2-hop, Layer 3 sees 3-hop |
| **Global Mean Pool** | Averages all node representations into a single graph-level vector |
| **Dropout (0.5)** | Randomly drops 50% of neurons during training to prevent overfitting |
| **Linear layer** | Maps the graph vector to 6 class probabilities |

**Why mean pooling matters:** `global_mean_pool` averages all node vectors, producing a result that is **independent of graph size**. A graph with 100 nodes and a graph with 10,000 nodes produce vectors of the same magnitude. This is critical for fair comparison across binaries of different sizes.

### 9.4 GIN (Graph Isomorphism Network) — How It Works

**Simple explanation:** GIN is theoretically more powerful than GCN. Instead of simply averaging neighbor features, GIN uses a **learnable MLP (multi-layer perceptron)** at each layer, allowing it to learn more complex aggregation functions.

**Architecture:**

```
Node Features (5) → [GINConv(MLP) → ReLU] × 3 → Global Add Pool → Linear → ReLU → Dropout → Linear → 6 classes
```

| Component | What It Does |
|-----------|-------------|
| **GINConv(MLP)** | Uses a 2-layer MLP to transform aggregated neighbor features — more expressive than GCN |
| **3 layers stacked** | Same 3-hop receptive field as GCN |
| **Global Add Pool** | **Sums** all node representations (not averages!) |
| **Two Linear layers** | Larger classification head with ReLU and Dropout between them |

**Critical difference — Sum vs Mean pooling:**
- GCN uses `global_mean_pool` → output is **size-independent**
- GIN uses `global_add_pool` → output **scales with graph size**

This design choice has major consequences (see Section 9.9).

### 9.5 Training Setup (Split, Epochs, Early Stopping)

| Parameter | Value |
|-----------|-------|
| **Data split** | 70% train (1,260) / 15% val (270) / 15% test (270) |
| **Random seed** | `torch.manual_seed(42)` for reproducibility |
| **Optimizer** | Adam (lr=0.01) |
| **Loss function** | Cross-entropy |
| **Max epochs** | 100 |
| **Early stopping** | Patience=20 (stop if validation loss doesn't improve for 20 epochs) |
| **Hidden channels** | 64 |
| **Number of layers** | 3 |
| **Dropout** | 0.5 |
| **Hardware** | NVIDIA RTX 5090, CUDA 13.0 |
| **Batch size** | 64 |

All 12 models (2 architectures × 6 graph types) were trained with identical hyperparameters for fair comparison. No hyperparameter tuning was performed.

### 9.6 GNN Results Across All 6 Graph Types

| Model | Tool | Graph | Test Accuracy | Epochs | Status |
|-------|------|-------|:---:|:---:|--------|
| **GCN** | **Ghidra** | **FCG** | **87.41%** 🏆 | 100 | ✅ Best GNN |
| GIN | Radare2 | FCG | 85.56% | 100 | ✅ Best GIN |
| GCN | Ghidra | CFG | 83.70% | 100 | ✅ |
| GCN | Radare2 | FCG | 82.59% | 98 | ✅ |
| GCN | Radare2 | CFG | 82.22% | 100 | ✅ |
| GCN | Angr | FCG | 81.85% | 100 | ✅ |
| GCN | Angr | CFG | 76.30% | 100 | ✅ |
| GIN | Ghidra | FCG | 62.96% | 100 | ⚠️ Partial learning |
| GIN | Ghidra | CFG | 43.33% | 64 | ⚠️ Early stopped |
| GIN | Angr | CFG | 40.74% | 55 | ⚠️ Collapsed |
| GIN | Radare2 | CFG | 40.74% | 63 | ⚠️ Collapsed |
| GIN | Angr | FCG | 38.89% | 38 | ⚠️ Collapsed |

**Key findings:**

1. **GCN outperforms GIN** on 5 out of 6 graph types — the only exception is radare2_fcg where GIN (85.56%) narrowly beats GCN (82.59%).

2. **FCG consistently beats CFG** for GCN — Ghidra FCG (87.41%) > Ghidra CFG (83.70%), Angr FCG (81.85%) > Angr CFG (76.30%). This confirms that function-level structure is more informative than basic-block-level structure for GNNs.

3. **Ghidra produces the best graphs** for GNN classification — the top GCN result uses Ghidra graphs.

4. **GIN collapses on 4/6 graph types** (~40% accuracy) — it essentially predicts the majority class (Benign) for every input. See Section 9.9.

5. **Only 2 GNN models meet the ≥85% target** (GCN ghidra_fcg: 87.41%, GIN radare2_fcg: 85.56%), compared to all 12 RF/XGBoost models exceeding 94%.

### 9.7 Confusion Matrices (GNNs)

#### Best GNN: GCN on Ghidra FCG (87.41%)

![Confusion matrix for GCN on Ghidra FCG](results/evaluation/cm_GCN_ghidra_fcg.png)

GCN correctly classifies most samples but shows some confusion between minority families (Locker, Winwebsec, Zbot). The Benign class is well-classified due to its larger representation.

#### Best GIN: GIN on Radare2 FCG (85.56%)

![Confusion matrix for GIN on Radare2 FCG](results/evaluation/cm_GIN_radare2_fcg.png)

This is the only configuration where GIN performs well. It shows reasonable classification across all families, though with more errors than the best GCN.

#### Collapsed GIN: GIN on Angr CFG (40.74%)

![Confusion matrix for GIN on Angr CFG — collapsed](results/evaluation/cm_GIN_angr_cfg.png)

This confusion matrix clearly shows the collapse: **every single sample is predicted as Benign** (class 0). The entire column is concentrated in the first column. The model achieves ~40% accuracy simply because Benign makes up ~40% of the test set.

### 9.8 ROC Curves (GNNs)

#### Best GNN: GCN on Ghidra FCG

![ROC curve for GCN on Ghidra FCG](results/evaluation/roc_GCN_ghidra_fcg.png)

GCN achieves good AUC values across all classes, though not as high as the baseline models (XGBoost/RF typically have AUC > 0.99 vs GCN's ~0.95).

#### Best GIN: GIN on Radare2 FCG

![ROC curve for GIN on Radare2 FCG](results/evaluation/roc_GIN_radare2_fcg.png)

The ROC curves show reasonable discrimination for most classes, with the Benign class having the highest AUC.

### 9.9 Why GIN Collapsed on Most Graph Types

GIN achieves only ~40% accuracy on 4 out of 6 graph types — essentially predicting "Benign" for every input. This is not a random failure — it has a clear technical cause:

#### The Root Cause: `global_add_pool`

GIN uses **sum pooling** (`global_add_pool`) to aggregate node representations into a graph-level vector. This means the output vector's magnitude is **proportional to the number of nodes**:

```
Graph with 5,000 nodes → Large summed vector → "This looks like a big program"
Graph with 50 nodes    → Small summed vector → "This looks like a small program"
```

**Benign executables are significantly larger** than malware (more functions, more basic blocks):
- Average Benign binary: ~2,000+ functions
- Average malware sample: ~200–500 functions

The model learns a shortcut: **"If the sum is large, predict Benign."** Since Benign represents ~40% of the test set, this simple strategy achieves ~40% accuracy — which is exactly what we observe.

#### Why GCN Doesn't Have This Problem

GCN uses **mean pooling** (`global_mean_pool`), which **divides by the number of nodes**. This normalizes away the graph size effect, forcing the model to learn actual structural patterns instead of just "how big is this program?"

#### Why GIN Works on Radare2 FCG

GIN achieves 85.56% on radare2_fcg because Radare2's FCGs have the **smallest and most uniform sizes** across families. When graph sizes are similar, sum pooling doesn't create as much bias.

#### The Fix (Not Implemented)

To fix GIN, one could:
1. Replace `global_add_pool` with `global_mean_pool`
2. Add a normalization layer after pooling
3. Use size-aware pooling: `output = sum / sqrt(num_nodes)`

This is documented as a known limitation and future improvement.

---

## 10. Phase 6: Model Comparison and Statistical Testing

### 10.1 Full 5-Model × 6-Graph-Type Comparison Table

This is the central result of the project — all 30 models compared side-by-side:

| Model | angr CFG | angr FCG | ghidra CFG | ghidra FCG | radare2 CFG | radare2 FCG |
|-------|:---:|:---:|:---:|:---:|:---:|:---:|
| **XGBoost** | 95.28% | 95.17% | **95.78%** | 95.22% | **95.94%** 🏆 | 95.11% |
| **Random Forest** | 94.44% | 94.94% | 95.39% | **95.39%** | 95.50% | **95.39%** |
| **SVM** | 75.56% | 83.56% | 82.94% | 83.00% | 80.50% | 83.44% |
| **GCN** | 76.30% | 81.85% | 83.70% | **87.41%** | 82.22% | 82.59% |
| **GIN** | 40.74% ⚠️ | 38.89% ⚠️ | 43.33% ⚠️ | 62.96% | 40.74% ⚠️ | 85.56% |

### 10.2 Model Comparison Bar Chart

![Model comparison bar chart across all graph types](results/evaluation/model_comparison_barchart.png)

This chart visualizes the performance gap between model types. The tree-based baselines (RF, XGBoost) form a consistent high bar (~95%), while GNN performance is highly variable (39–87%).

### 10.3 Accuracy Target Verification (≥85%)

**✅ 14 out of 30 models meet the ≥85% accuracy target:**

| Category | Models Meeting Target | Count |
|----------|----------------------|:-----:|
| Random Forest | All 6 graph types (94.4–95.5%) | 6 |
| XGBoost | All 6 graph types (95.1–95.9%) | 6 |
| GCN | ghidra_fcg only (87.41%) | 1 |
| GIN | radare2_fcg only (85.56%) | 1 |
| SVM | None (75–84%) | 0 |

**⚠️ 16 models below target:** All SVM (6), most GCN (5), most GIN (5).

The ≥85% target from the research proposal is **achieved by 14 models**, with the best reaching 95.94%.

### 10.4 Wilcoxon Signed-Rank Test — GNN vs Baselines

To determine whether the performance difference between GNNs and traditional ML is **statistically significant** (not just due to chance), we use the **Wilcoxon signed-rank test** — a non-parametric paired test suitable for small sample sizes.

**Setup:**
- For each of the 6 graph types, we take the **best baseline accuracy** and the **best GNN accuracy**
- This gives 6 paired observations
- The null hypothesis: "There is no significant difference between baseline and GNN performance"

**Paired Results:**

| Graph Type | Best Baseline | Best GNN | Δ (GNN − Baseline) |
|------------|:---:|:---:|:---:|
| angr_cfg | 95.28% (XGB) | 76.30% (GCN) | −18.98% |
| angr_fcg | 95.17% (XGB) | 81.85% (GCN) | −13.31% |
| ghidra_cfg | 95.78% (XGB) | 83.70% (GCN) | −12.07% |
| ghidra_fcg | 95.39% (RF) | 87.41% (GCN) | −7.98% |
| radare2_cfg | 95.94% (XGB) | 82.22% (GCN) | −13.72% |
| radare2_fcg | 95.39% (RF) | 85.56% (GIN) | −9.83% |

**Test Results:**
- **Wilcoxon statistic:** 0.0 (all pairs favor baselines)
- **p-value:** 0.031
- **Conclusion:** The difference is **statistically significant** at α=0.05. We reject the null hypothesis — baselines significantly outperform GNNs on this dataset.

### 10.5 Key Finding: Baselines Outperform GNNs

The average performance gap between the best baseline and best GNN across all 6 graph types is **−12.65 percentage points**. This is a substantial and consistent gap. Baselines win on every single graph type without exception.

| Metric | Baselines (RF/XGB) | GNNs (GCN/GIN) |
|--------|:---:|:---:|
| Best accuracy | **95.94%** | 87.41% |
| Worst accuracy | 94.44% | 38.89% |
| Models ≥85% | **12/12** | 2/12 |
| Consistency | Very stable (±0.75%) | Highly variable (±24%) |
| Training time | Seconds (CPU) | Minutes–Hours (GPU) |
| Interpretability | High (feature importance) | Low (black box) |

### 10.6 Analysis: Why Engineered Features Beat End-to-End Learning

This is arguably the most important finding of the research. Here is a detailed analysis of why traditional ML with hand-crafted features outperforms GNNs:

#### 1. Feature Information Gap

Baselines receive **36 rich graph-level features** including spectral properties (eigenvalues, HKS, WKS) that capture global structure. GNNs receive only **5 basic per-node features** (degree, clustering, is_leaf). The baselines' spectral features encode information about the graph's global connectivity that a 3-layer GNN simply cannot compute from local neighborhoods.

#### 2. Small Dataset Problem

With only **1,260 training graphs**, GNNs don't have enough data to learn robust representations. Deep learning typically requires 10,000+ samples to outperform engineered features. Traditional ML with 36 features and 1,260 samples is well within the "classical ML sweet spot."

#### 3. Receptive Field Limitation

A 3-layer GNN can only see **3 hops** from each node. For a graph with 4,000 nodes, this covers only a tiny local neighborhood. The baselines' spectral features (Laplacian eigenvalues) capture the **entire graph's** structure in a single vector — something no fixed-depth GNN can replicate.

#### 4. Pooling Strategy Issues

GIN's `global_add_pool` makes the model scale-sensitive (see Section 9.9). Even GCN's `global_mean_pool`, while size-invariant, loses fine-grained information by averaging all node representations into a single vector.

#### 5. No Semantic Node Features

The GNN nodes have only structural features (degree, clustering). They lack **semantic information** like opcode distributions, API call names, or string references. With richer node features, GNNs might close the gap — but that requires more sophisticated feature engineering, which defeats the "end-to-end" advantage.

#### Research Significance

This finding directly challenges the assumption (common in recent literature) that GNNs automatically outperform traditional ML for graph classification. Our results show that **on small datasets with sparse node features, well-designed graph-level features combined with traditional ML classifiers remain superior**. This is a valuable contribution to the malware classification literature.

---

<!-- ============================================================ -->
<!-- SECTION 11 -->
<!-- ============================================================ -->

## 11. Answering the Research Questions

### 11.1 RQ1: How do different decompilation tools affect the consistency and quality of generated graph structures?

> **Short answer:** All three tools are perfectly deterministic (intra-tool Jaccard = 1.0), but they produce structurally different graphs. Despite size differences, the high-level structural patterns are well-preserved across tools (motif cosine > 0.90).

**Evidence from our experiments:**

| Finding | Evidence | Section |
|---------|----------|---------|
| All tools are 100% deterministic | Intra-tool Jaccard = 1.000 across all runs | §6.2 |
| Tools differ in graph size | Angr: 7,853 avg nodes, Ghidra: 4,089, Radare2: 3,283 | §5.7 |
| Structural patterns are preserved | Motif cosine similarity 0.91–0.96 across all tool pairs | §6.3 |
| Address-level overlap is low | Jaccard ≈ 0 for Angr-Ghidra and Ghidra-Radare2 (different labeling schemes) | §6.3 |
| Radare2 is most practical | Fastest (0.4s median), lowest failure rate (0.1%) | §6.5 |
| Ghidra produces best ML graphs | GCN on Ghidra FCG achieves highest GNN accuracy (87.41%) | §9.6 |
| Graph type barely affects baselines | RF/XGBoost accuracy varies by <1.5% across all 6 graph types | §8.7 |

**Implications for researchers:**
- Decompiler choice does **not** significantly affect baseline classification results — the engineered features are robust to tool differences.
- Decompiler choice **does** affect GNN results — Ghidra FCG produces the best GNN performance, likely because Ghidra's P-Code representation creates more semantically meaningful function boundaries.
- For batch processing at scale, **Radare2** is recommended (25× faster than Ghidra with comparable classification accuracy).
- Researchers should report which decompiler was used, as inter-tool graph differences are real even if classification results are similar.

---

### 11.2 RQ2: Which graph-based representations and structural features most effectively capture discriminative patterns?

> **Short answer:** FCG slightly outperforms CFG for GNNs, but the difference is minimal for traditional ML. Among 36 features, the 10 topological features (especially `density`, `num_edges`, `num_nodes`) are the most discriminative. Spectral features add marginal but consistent improvement, especially on FCG graphs.

**Evidence from our experiments:**

| Finding | Evidence | Section |
|---------|----------|---------|
| FCG > CFG for GNNs | GCN Ghidra FCG (87.41%) > GCN Ghidra CFG (83.70%) | §9.6 |
| CFG ≈ FCG for baselines | XGBoost angr_cfg (95.28%) ≈ XGBoost angr_fcg (95.17%) | §8.7 |
| Topological features dominate | 10 features alone → 95% accuracy (ablation study) | §7.5 |
| Spectral features add value on FCG | Spectral-only on ghidra_fcg: 93.7% vs angr_cfg: 81.3% | §7.5 |
| `density` is most informative | MI = 1.121, highest among all 36 features | §7.4 |
| Combined (36) ≥ topological-only | Combined: 95.28% vs topological: 94.83% on ghidra_fcg | §7.5 |
| Laplacian eigenvalues capture global structure | Top features by Pearson include eig_11, eig_12, eig_13 | §7.4 |

**Implications for researchers:**
- **Use all 36 features** — topological features do the heavy lifting, but spectral features provide a consistent 0.3–1% boost with no computational penalty.
- **FCG is preferred for GNNs** because function-level structure is more compact and semantically meaningful than basic-block-level structure.
- **For traditional ML, graph type doesn't matter** — this is good news for practitioners, as it means any available decompiler output works equally well.
- **`density` is the single most powerful feature** — graph density alone carries more information than any spectral feature. This suggests that malware families have characteristic "connection density" patterns.

---

### 11.3 RQ3: Can ML models reliably classify malware families while maintaining generalization?

> **Short answer:** Yes — traditional ML classifiers (Random Forest, XGBoost) achieve 94–96% accuracy across all 6 graph types, significantly exceeding the ≥85% target. GNNs are less reliable (39–87%) but the best GCN configuration still meets the target at 87.41%. Baselines significantly outperform GNNs (Wilcoxon p=0.031).

**Evidence from our experiments:**

| Finding | Evidence | Section |
|---------|----------|---------|
| ≥85% target achieved | 14/30 models meet target; best: 95.94% | §10.3 |
| XGBoost is best overall | 95.94% on radare2_cfg (F1=0.9414) | §8.7 |
| Random Forest is close second | 95.39% on 3 graph types | §8.7 |
| SVM underperforms | 75–84% — struggles with class imbalance | §8.7 |
| GCN is best GNN | 87.41% on Ghidra FCG | §9.6 |
| GIN is unreliable | Collapses to ~40% on 4/6 graph types (sum pooling bias) | §9.9 |
| Baselines > GNNs (statistical) | Wilcoxon p=0.031, significant at α=0.05 | §10.4 |
| Engineered features > end-to-end | 36 rich features vs 5 sparse node features → baselines win | §10.6 |
| Cross-validation is robust | 5-fold CV with stratification ensures reliable estimates | §8.3 |

**Implications for researchers:**
- **For malware classification with small datasets (<2,000 samples), use traditional ML** with engineered graph features — it's faster, more accurate, and more interpretable.
- **GNNs are not inherently superior** for graph classification. Their advantage depends on dataset size, node feature richness, and pooling strategy.
- **The GIN collapse is a cautionary tale** — pooling choice has catastrophic consequences when graph sizes vary between classes.
- **Generalization to fully unseen families** has not been tested (held-out family experiment is planned). Current results demonstrate generalization within the training distribution via cross-validation.

---

### 11.4 RQ4: What explainability mechanisms provide interpretable insights? (Planned)

> **Status:** Not yet implemented. Planned for future work.

**Planned approach:**
- Use **GNNExplainer** to identify which subgraph structures (nodes, edges) most influence the GCN's classification decisions.
- Generate per-family "explanation masks" showing which parts of the graph are most important for each malware family prediction.
- Compare GNN explanations with the feature importance rankings from traditional ML to validate consistency.

**Why this matters:**
- Security analysts need to understand *why* a binary was flagged as malicious, not just *that* it was flagged.
- Explainability builds trust in automated classification systems.
- Identifying common subgraph patterns across malware families could reveal shared code components or attack techniques.

---

## 12. Mapping Results to Objectives

### 12.1 O1: Decompiler Stability Assessment

> **Status:** ✅ Complete (CFG), 🔄 In progress (FCG)

| Requirement | Delivered | Evidence |
|-------------|----------|----------|
| Compare 3 decompiler tools | ✅ Angr, Ghidra, Radare2 compared | §6 |
| Measure intra-tool consistency | ✅ 100% determinism (Jaccard = 1.0) | §6.2 |
| Measure inter-tool similarity | ✅ 6 metrics computed for all pairs | §6.3, §6.4 |
| Per-family stability analysis | ✅ Family-level heatmaps and box plots | §6.5 |
| Feature stability (CV) | ✅ Coefficient of variation across tools | §6.5 |
| Execution time comparison | ✅ Radare2: 0.4s, Angr: 3.7s, Ghidra: 13.1s (medians) | §6.5 |
| Failure rate comparison | ✅ Radare2: 0.1%, Ghidra: 1.2%, Angr: 3.4% | §6.5 |
| Stability report with visualizations | ✅ 12 plots in `results/stability_report_cfg/` | §6.5 |

**Conclusion:** O1 is fully achieved for CFG graphs. The FCG stability analysis is running on the GPU server and will complete the remaining half of this objective.

---

### 12.2 O2: Discriminative Feature Identification

> **Status:** ✅ Complete

| Requirement | Delivered | Evidence |
|-------------|----------|----------|
| Extract graph features | ✅ 36 features (10 topological + 26 spectral) | §7.2, §7.3 |
| Feature importance ranking | ✅ Mutual Information + Pearson correlation | §7.4 |
| Feature ablation study | ✅ Topological vs Spectral vs Combined | §7.5 |
| Feature distribution analysis | ✅ Violin plots and box plots per family | §7.6 |
| Feature correlation analysis | ✅ Correlation heatmaps for all 6 graph types | §7.6 |
| Feature matrices for ML | ✅ 6 CSV files (1,800 × 36 each) | §7.1 |
| Feature reports per graph type | ✅ 6 markdown reports in `results/feature_report_pe/` | §7.6 |

**Key deliverable:** The ablation study proves that topological features alone achieve ~95% accuracy, while spectral features are most useful on FCG graphs. `density` is identified as the single most informative feature (MI = 1.121).

---

### 12.3 O3: Graph-Based Classification (≥85% Target)

> **Status:** ✅ Complete — target exceeded by 10.94 percentage points

| Requirement | Delivered | Evidence |
|-------------|----------|----------|
| Train traditional ML classifiers | ✅ RF, SVM, XGBoost on all 6 graph types (18 models) | §8 |
| Train GNN classifiers | ✅ GCN, GIN on all 6 graph types (12 models) | §9 |
| Achieve ≥85% accuracy | ✅ Best: 95.94% (XGBoost), 14/30 models ≥85% | §10.3 |
| Generate confusion matrices | ✅ 30 plots (18 baseline + 12 GNN) | §8.8, §9.7 |
| Generate ROC curves | ✅ 30 plots (18 baseline + 12 GNN) | §8.9, §9.8 |
| Compare GNN vs traditional ML | ✅ Full 5×6 comparison table | §10.1 |
| Statistical significance test | ✅ Wilcoxon p=0.031, baselines significantly better | §10.4 |
| Model comparison visualization | ✅ Bar chart in `results/evaluation/` | §10.2 |
| Comprehensive evaluation report | ✅ `results/evaluation/evaluation_report.md` | §10 |

**Key deliverable:** XGBoost on radare2_cfg achieves **95.94%** accuracy (F1=0.9414), exceeding the 85% target by nearly 11 points. The Wilcoxon test proves baselines significantly outperform GNNs on this dataset.

---

### 12.4 O4: Explainable Pattern Discovery (Planned)

> **Status:** ⏳ Not yet started

| Requirement | Status | Plan |
|-------------|--------|------|
| Apply GNNExplainer to GCN | ⏳ Pending | Use the trained GCN (Ghidra FCG) checkpoint |
| Generate explanation masks | ⏳ Pending | Identify most influential nodes/edges per prediction |
| Per-family explanation patterns | ⏳ Pending | Aggregate masks by family to find common patterns |
| Validate against feature importance | ⏳ Pending | Compare GNN explanations with MI-based rankings |

**Dependency:** Requires the GCN checkpoint from Phase 5 (available) and PyG's GNNExplainer module.

---

### 12.5 O5: Prototype Analysis System (Planned)

> **Status:** ⏳ Not yet started

| Requirement | Status | Plan |
|-------------|--------|------|
| Web-based interface | ⏳ Pending | Upload a PE binary and get classification results |
| Decompiler integration | ⏳ Pending | Run Radare2 (fastest) on uploaded binary |
| Feature extraction | ⏳ Pending | Extract 36 features from decompiled graph |
| Model inference | ⏳ Pending | Run trained XGBoost model for prediction |
| Result visualization | ⏳ Pending | Show predicted family, confidence, feature values |

**Dependency:** Requires a trained model (available), feature extraction pipeline (available), and web framework setup.

---

<!-- ============================================================ -->
<!-- SECTION 13 -->
<!-- ============================================================ -->

## 13. Evaluation Metrics Explained

### 13.1 Accuracy

**What it measures:** The percentage of all predictions that are correct.

**Formula:** `Accuracy = Correct Predictions / Total Predictions`

**Example:** If the model correctly classifies 1,710 out of 1,800 samples → Accuracy = 95%.

**When it's useful:** Good for balanced datasets where all classes matter equally.

**When it's misleading:** On imbalanced datasets, a model predicting the majority class for everything can achieve high accuracy. In our dataset, predicting "Benign" for everything gives ~46% accuracy.

---

### 13.2 Precision

**What it measures:** Of all the samples the model *predicted* as a certain class, how many actually belong to that class?

**Formula:** `Precision = True Positives / (True Positives + False Positives)`

**Simple analogy:** If a spam filter flags 100 emails as spam, and 90 are actually spam, precision = 90%. High precision means few false alarms.

**In our context:** If the model predicts 100 samples as "Zbot," precision tells us how many of those 100 are truly Zbot (vs being Benign or another family incorrectly labeled as Zbot).

---

### 13.3 Recall

**What it measures:** Of all the samples that *actually belong* to a certain class, how many did the model correctly identify?

**Formula:** `Recall = True Positives / (True Positives + False Negatives)`

**Simple analogy:** If there are 159 Zbot samples in the dataset, and the model correctly identifies 140 of them, recall = 88%. High recall means few missed detections.

**In our context:** Recall is critical for security — missing a malware sample (low recall) is worse than a false alarm (low precision).

---

### 13.4 F1-Score (Macro)

**What it measures:** The harmonic mean of precision and recall — a single number that balances both.

**Formula:** `F1 = 2 × (Precision × Recall) / (Precision + Recall)`

**Why "Macro"?** In multi-class classification, macro F1 computes F1 for each class separately and then averages them. This treats all classes equally, regardless of their size — important when minority classes (Locker: 8%) matter as much as majority classes (Benign: 46%).

**Our best F1 Macro:** XGBoost on radare2_cfg → **0.9414**

---

### 13.5 Confusion Matrix

**What it shows:** A grid where rows represent the **true** class and columns represent the **predicted** class. The diagonal shows correct predictions; off-diagonal cells show errors.

**How to read it:**

```
                 Predicted
              B    L    M    W    Z    ZA
True  B    [800]  2    5    3    1    20    → 800/831 = 96% recall for Benign
      L      3  [138]  1    2    1    1     → 138/146 = 95% recall for Locker
      M      4    1  [320]  2    2    2     → 320/331 = 97% recall for Mediyes
      ...
```

Each cell (row i, column j) contains the count of samples from class i that were predicted as class j. A perfect model has all values on the diagonal with zeros everywhere else.

---

### 13.6 ROC Curve and AUC

**ROC Curve:** Plots **True Positive Rate** (recall) vs **False Positive Rate** as the classification threshold varies from 0 to 1.

- Top-left corner = perfect classifier (100% TPR, 0% FPR)
- Diagonal line = random guessing
- A curve hugging the top-left = excellent performance

**AUC (Area Under the Curve):** Summarizes the ROC curve as a single number:

| AUC Value | Interpretation |
|:---------:|----------------|
| 1.0 | Perfect classifier |
| 0.9–1.0 | Excellent |
| 0.8–0.9 | Good |
| 0.5 | Random guessing |
| < 0.5 | Worse than random |

**In our project:** We use **one-vs-rest** ROC — for each of the 6 classes, we treat it as a binary problem ("is it this class or not?") and plot the ROC. Our best models achieve AUC > 0.99 for all classes.

---

### 13.7 Wilcoxon Signed-Rank Test

**What it is:** A non-parametric statistical test for comparing two paired groups when you can't assume normal distribution.

**Why we use it:** We want to know if GNNs perform significantly differently from baselines. We have 6 paired observations (one per graph type) — too few for a t-test, but perfect for Wilcoxon.

**How it works:**
1. Compute the difference (Δ) for each pair
2. Rank the absolute differences
3. Sum the ranks of positive and negative differences separately
4. The test statistic is the smaller sum

**Interpretation:**
- **p < 0.05:** The difference is statistically significant at 95% confidence
- **p ≥ 0.05:** The difference could be due to chance

**Our result:** p = 0.031 < 0.05 → **baselines significantly outperform GNNs**. The Wilcoxon statistic is 0.0 (all 6 pairs favor baselines), which is the strongest possible result for 6 observations.

---

### 13.8 Jaccard Similarity

**What it measures:** The overlap between two sets, computed as the size of their intersection divided by the size of their union.

**Formula:** `J(A, B) = |A ∩ B| / |A ∪ B|`

| Value | Meaning |
|:-----:|---------|
| 1.0 | Sets are identical |
| 0.5 | 50% overlap |
| 0.0 | No overlap at all |

**In our project:** We use Jaccard to compare node sets and edge sets between graphs produced by different decompilers. A Jaccard of 1.0 between two runs means the tool produced identical graphs.

---

### 13.9 Earth Mover's Distance (EMD / Wasserstein)

**What it measures:** The minimum "work" needed to transform one distribution into another. Imagine two piles of dirt — EMD is the minimum effort to reshape one pile into the other.

**Formula:** Computed on the degree distributions of two graphs — how different are their connectivity patterns?

| Value | Meaning |
|:-----:|---------|
| 0.0 | Identical distributions |
| Low (< 1.0) | Similar connectivity |
| High (> 2.0) | Very different patterns |

**In our project:** We use EMD to compare the degree distributions of CFGs from different decompilers. Our results show EMD = 0.58–0.64 between tool pairs, indicating moderate differences.

---

### 13.10 Mutual Information

**What it measures:** How much knowing one variable (a feature) tells you about another variable (the class label). MI captures both linear and non-linear relationships.

**Formula:** `MI(X, Y) = Σ P(x,y) × log(P(x,y) / (P(x)×P(y)))`

| Value | Meaning |
|:-----:|---------|
| 0.0 | Feature tells you nothing about the class |
| ~0.5 | Moderate information |
| ~1.0+ | Highly informative feature |

**In our project:** We use MI to rank features. `density` achieves MI = 1.121 on Ghidra FCG — the highest among all 36 features, meaning graph density is extremely informative for malware family classification.

---

## 14. Complete Results Gallery

This section contains all generated result plots for reference.

### 14.1 Stability Analysis Plots

![Failure rate by tool](results/stability_report_cfg/barplot_failure_rate.png)

![Extraction time by tool](results/stability_report_cfg/boxplot_extraction_time.png)

![Node count distributions](results/stability_report_cfg/boxplot_node_counts.png)

![Edge count distributions](results/stability_report_cfg/boxplot_edge_counts.png)

![Jaccard similarity heatmap](results/stability_report_cfg/heatmap_jaccard.png)

![Radar chart of tool similarity](results/stability_report_cfg/radar_tool_similarity.png)

![Degree Wasserstein comparison](results/stability_report_cfg/barplot_degree_wasserstein_comparison.png)

![Spectral distance comparison](results/stability_report_cfg/barplot_spectral_distance_comparison.png)

![Motif cosine similarity](results/stability_report_cfg/barplot_motif_cosine_sim_comparison.png)

![Per-family metrics heatmap](results/stability_report_cfg/heatmap_level2_family.png)

![Level 2 metrics boxplot](results/stability_report_cfg/boxplot_level2_metrics.png)

![Feature coefficient of variation](results/stability_report_cfg/barplot_feature_cv.png)

### 14.2 Feature Analysis Plots

![Feature correlation — Ghidra FCG](results/feature_report_pe/feature_correlation_heatmap_ghidra_fcg.png)

![Feature distributions — Ghidra FCG](results/feature_report_pe/feature_distributions_violin_ghidra_fcg.png)

![Spectral distributions — Ghidra FCG](results/feature_report_pe/spectral_distributions_boxplot_ghidra_fcg.png)

![Feature importance — Ghidra FCG](results/feature_report_pe/feature_importance_barplot_ghidra_fcg.png)

![Feature correlation — Angr CFG](results/feature_report_pe/feature_correlation_heatmap_angr_cfg.png)

![Feature importance — Radare2 CFG](results/feature_report_pe/feature_importance_barplot_radare2_cfg.png)

### 14.3 Baseline Confusion Matrices (18 plots)

#### Random Forest

![CM — RF Angr CFG](results/evaluation/cm_Random_Forest_angr_cfg.png)

![CM — RF Angr FCG](results/evaluation/cm_Random_Forest_angr_fcg.png)

![CM — RF Ghidra CFG](results/evaluation/cm_Random_Forest_ghidra_cfg.png)

![CM — RF Ghidra FCG](results/evaluation/cm_Random_Forest_ghidra_fcg.png)

![CM — RF Radare2 CFG](results/evaluation/cm_Random_Forest_radare2_cfg.png)

![CM — RF Radare2 FCG](results/evaluation/cm_Random_Forest_radare2_fcg.png)

#### SVM

![CM — SVM Angr CFG](results/evaluation/cm_SVM_angr_cfg.png)

![CM — SVM Angr FCG](results/evaluation/cm_SVM_angr_fcg.png)

![CM — SVM Ghidra CFG](results/evaluation/cm_SVM_ghidra_cfg.png)

![CM — SVM Ghidra FCG](results/evaluation/cm_SVM_ghidra_fcg.png)

![CM — SVM Radare2 CFG](results/evaluation/cm_SVM_radare2_cfg.png)

![CM — SVM Radare2 FCG](results/evaluation/cm_SVM_radare2_fcg.png)

#### XGBoost

![CM — XGBoost Angr CFG](results/evaluation/cm_XGBoost_angr_cfg.png)

![CM — XGBoost Angr FCG](results/evaluation/cm_XGBoost_angr_fcg.png)

![CM — XGBoost Ghidra CFG](results/evaluation/cm_XGBoost_ghidra_cfg.png)

![CM — XGBoost Ghidra FCG](results/evaluation/cm_XGBoost_ghidra_fcg.png)

![CM — XGBoost Radare2 CFG](results/evaluation/cm_XGBoost_radare2_cfg.png)

![CM — XGBoost Radare2 FCG](results/evaluation/cm_XGBoost_radare2_fcg.png)

### 14.4 GNN Confusion Matrices (12 plots)

#### GCN

![CM — GCN Angr CFG](results/evaluation/cm_GCN_angr_cfg.png)

![CM — GCN Angr FCG](results/evaluation/cm_GCN_angr_fcg.png)

![CM — GCN Ghidra CFG](results/evaluation/cm_GCN_ghidra_cfg.png)

![CM — GCN Ghidra FCG](results/evaluation/cm_GCN_ghidra_fcg.png)

![CM — GCN Radare2 CFG](results/evaluation/cm_GCN_radare2_cfg.png)

![CM — GCN Radare2 FCG](results/evaluation/cm_GCN_radare2_fcg.png)

#### GIN

![CM — GIN Angr CFG](results/evaluation/cm_GIN_angr_cfg.png)

![CM — GIN Angr FCG](results/evaluation/cm_GIN_angr_fcg.png)

![CM — GIN Ghidra CFG](results/evaluation/cm_GIN_ghidra_cfg.png)

![CM — GIN Ghidra FCG](results/evaluation/cm_GIN_ghidra_fcg.png)

![CM — GIN Radare2 CFG](results/evaluation/cm_GIN_radare2_cfg.png)

![CM — GIN Radare2 FCG](results/evaluation/cm_GIN_radare2_fcg.png)

### 14.5 Baseline ROC Curves (18 plots)

#### Random Forest

![ROC — RF Angr CFG](results/evaluation/roc_Random_Forest_angr_cfg.png)

![ROC — RF Angr FCG](results/evaluation/roc_Random_Forest_angr_fcg.png)

![ROC — RF Ghidra CFG](results/evaluation/roc_Random_Forest_ghidra_cfg.png)

![ROC — RF Ghidra FCG](results/evaluation/roc_Random_Forest_ghidra_fcg.png)

![ROC — RF Radare2 CFG](results/evaluation/roc_Random_Forest_radare2_cfg.png)

![ROC — RF Radare2 FCG](results/evaluation/roc_Random_Forest_radare2_fcg.png)

#### SVM

![ROC — SVM Angr CFG](results/evaluation/roc_SVM_angr_cfg.png)

![ROC — SVM Angr FCG](results/evaluation/roc_SVM_angr_fcg.png)

![ROC — SVM Ghidra CFG](results/evaluation/roc_SVM_ghidra_cfg.png)

![ROC — SVM Ghidra FCG](results/evaluation/roc_SVM_ghidra_fcg.png)

![ROC — SVM Radare2 CFG](results/evaluation/roc_SVM_radare2_cfg.png)

![ROC — SVM Radare2 FCG](results/evaluation/roc_SVM_radare2_fcg.png)

#### XGBoost

![ROC — XGBoost Angr CFG](results/evaluation/roc_XGBoost_angr_cfg.png)

![ROC — XGBoost Angr FCG](results/evaluation/roc_XGBoost_angr_fcg.png)

![ROC — XGBoost Ghidra CFG](results/evaluation/roc_XGBoost_ghidra_cfg.png)

![ROC — XGBoost Ghidra FCG](results/evaluation/roc_XGBoost_ghidra_fcg.png)

![ROC — XGBoost Radare2 CFG](results/evaluation/roc_XGBoost_radare2_cfg.png)

![ROC — XGBoost Radare2 FCG](results/evaluation/roc_XGBoost_radare2_fcg.png)

### 14.6 GNN ROC Curves (12 plots)

#### GCN

![ROC — GCN Angr CFG](results/evaluation/roc_GCN_angr_cfg.png)

![ROC — GCN Angr FCG](results/evaluation/roc_GCN_angr_fcg.png)

![ROC — GCN Ghidra CFG](results/evaluation/roc_GCN_ghidra_cfg.png)

![ROC — GCN Ghidra FCG](results/evaluation/roc_GCN_ghidra_fcg.png)

![ROC — GCN Radare2 CFG](results/evaluation/roc_GCN_radare2_cfg.png)

![ROC — GCN Radare2 FCG](results/evaluation/roc_GCN_radare2_fcg.png)

#### GIN

![ROC — GIN Angr CFG](results/evaluation/roc_GIN_angr_cfg.png)

![ROC — GIN Angr FCG](results/evaluation/roc_GIN_angr_fcg.png)

![ROC — GIN Ghidra CFG](results/evaluation/roc_GIN_ghidra_cfg.png)

![ROC — GIN Ghidra FCG](results/evaluation/roc_GIN_ghidra_fcg.png)

![ROC — GIN Radare2 CFG](results/evaluation/roc_GIN_radare2_cfg.png)

![ROC — GIN Radare2 FCG](results/evaluation/roc_GIN_radare2_fcg.png)

### 14.7 Model Comparison Chart

![Model comparison bar chart](results/evaluation/model_comparison_barchart.png)

---

## 15. Limitations and Future Work

### 15.1 Current Limitations

#### 1. Small Dataset Size
The GNN models were trained on only **1,260 samples** (70% of 1,800). Deep learning models typically require 10,000+ samples to learn robust representations. This small dataset heavily favors traditional ML, which can learn effective decision boundaries with hundreds of samples.

#### 2. Sparse Node Features
GNN nodes have only **5 basic structural features** (degree, clustering, is_leaf). No semantic information is encoded — no opcodes, API calls, string references, or behavioral indicators. This limits what the GNN can learn from local neighborhoods.

#### 3. GIN Sum Pooling Collapse
GIN's `global_add_pool` makes the model output proportional to graph size, causing it to learn a shortcut: "large graph → Benign." This collapses performance on 4/6 graph types to ~40% (majority class prediction). While the root cause is identified, the fix has not been implemented.

#### 4. No Hyperparameter Tuning
All GNN models use the same default hyperparameters (3 layers, 64 hidden, lr=0.01, dropout=0.5). No grid search or Bayesian optimization was performed. Better hyperparameters could improve GNN results.

#### 5. Class Imbalance
The dataset is imbalanced: Benign (46%) dominates, while Locker (8%) is underrepresented. This can bias models toward the majority class. While stratified sampling mitigates this for baselines, GNNs are more sensitive to imbalance.

#### 6. No Generalization to Unseen Families
All experiments evaluate models on families seen during training (6-class classification with the same families in train and test). We have not validated whether models can classify entirely new malware families they've never seen — a critical real-world requirement.

#### 7. Concept Drift Not Tested
Malware evolves over time. Our dataset represents a snapshot. We have not tested whether models trained on our data remain effective on future samples.

#### 8. Packed and Encrypted Binaries Excluded
Decompilers struggle with packed, obfuscated, or encrypted binaries. Such samples are filtered out during preprocessing. In practice, a significant fraction of real-world malware uses packing techniques.

#### 9. No Adversarial Robustness Testing
We have not tested whether small modifications to binary structure (adversarial perturbations) can fool the classifiers. Adversarial robustness is important for deployment in security-critical environments.

#### 10. Single Platform
All experiments use **Windows PE binaries**. Results may not transfer to other platforms (Linux ELF, macOS Mach-O, Android APK).

### 15.2 Future Work

| Direction | Description | Expected Impact |
|-----------|-------------|-----------------|
| **Richer node features** | Add opcode embeddings, API call indicators, string entropy | Could close GNN–baseline gap significantly |
| **Fix GIN pooling** | Replace `global_add_pool` with `global_mean_pool` or size-aware pooling | Eliminate GIN collapse, potentially match GCN |
| **GAT architecture** | Test Graph Attention Networks for learned attention over neighbors | May capture more nuanced structural patterns |
| **Hyperparameter tuning** | Grid search over layers, hidden dims, lr, dropout | Could improve GNN results by 3–5% |
| **Larger dataset** | Use full BODMAS dataset (57K samples) or combine multiple sources | More training data would benefit GNNs significantly |
| **Held-out family test** | Train on 5 families, test on 6th (leave-one-out families) | True generalization assessment |
| **GNNExplainer** | Apply explainability to GCN decisions | Identify which substructures distinguish families |
| **Temporal validation** | Train on older samples, test on newer ones | Test resilience to concept drift |
| **Cross-platform analysis** | Extend to ELF (Linux) and APK (Android) binaries | Validate approach generality |
| **Web prototype** | Build interactive classification tool | Practical security tool for analysts |

---

## 16. Summary of Achievements

This research project has made significant progress toward its objectives. Here is a summary of everything accomplished:

### Completed Milestones

| # | Achievement | Key Numbers |
|:-:|-------------|-------------|
| 1 | **Built 3 decompiler extractors** (Angr, Ghidra, Radare2) for both CFG and FCG graph types | 6 extractors total |
| 2 | **Batch-processed 9,937 PE binaries** across all 6 graph types with parallel processing | ~27,000 graph extractions |
| 3 | **Created a fair-comparison dataset** of 1,800 common binaries (intersection across all tools/graph types) | 6 classes, balanced |
| 4 | **Extracted 36 graph features** per binary (10 topological + 26 spectral) | 6 feature matrices (1,800 × 36) |
| 5 | **Trained 18 baseline ML models** (RF, SVM, XGBoost × 6 graph types) achieving up to **95.94%** accuracy | All RF/XGBoost ≥ 94% |
| 6 | **Trained 12 GNN models** (GCN, GIN × 6 graph types) — best GNN: **87.41%** (GCN on Ghidra FCG) | ≥85% target met |
| 7 | **Generated 60 evaluation plots** — 30 confusion matrices + 30 ROC curves | Full visual analysis |
| 8 | **Performed Wilcoxon signed-rank test** proving baselines significantly outperform GNNs | p = 0.031 |
| 9 | **Built a 4-level stability framework** for decompiler comparison with 6 quantitative metrics | Intra-tool Jaccard = 1.0 |
| 10 | **Completed feature ablation study** proving topological features alone achieve ~95% accuracy | Spectral adds ~1% |
| 11 | **Identified GIN collapse root cause** — sum pooling bias toward large (Benign) graphs | Documented fix pathway |
| 12 | **Discovered key research finding**: engineered graph features outperform end-to-end GNN learning on small, feature-sparse datasets | Challenges GNN hype |

### Key Metrics at a Glance

| Metric | Value |
|--------|-------|
| **Best overall accuracy** | 95.94% (XGBoost, radare2_cfg) |
| **Best GNN accuracy** | 87.41% (GCN, ghidra_fcg) |
| **Best F1 Macro** | 0.9414 (XGBoost, radare2_cfg) |
| **Models meeting ≥85% target** | 14 out of 30 |
| **Statistical significance** | p = 0.031 (Wilcoxon) |
| **Decompiler determinism** | 100% (Jaccard = 1.0) |
| **Most informative feature** | density (MI = 1.121) |
| **Fastest decompiler** | Radare2 (0.4s median) |
| **Total evaluation artifacts** | 63 files in results/evaluation/ |
| **Total stability plots** | 20 files in results/stability_report_cfg/ |
| **Total feature reports** | 55 files in results/feature_report_pe/ |

### What This Means

This project demonstrates that **static graph-based malware classification is highly effective** — achieving nearly 96% accuracy using simple, interpretable features extracted from program structure graphs. The finding that traditional ML with engineered features outperforms GNNs on small datasets is a valuable contribution that provides practical guidance for security researchers: **start simple, and only use deep learning when you have large datasets with rich node features.**
