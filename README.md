# Static Analysis of Malware Binary Files to Identify Relevant Structural Patterns for Early Detection

> Undergraduate Final Year Project — Department of Computer Engineering, University of Ruhuna

## Overview

This project implements a **graph-based static malware analysis framework** that:
1. **Evaluates decompiler stability** across Angr, Ghidra, and Radare2
2. **Extracts discriminative structural features** from Control Flow Graphs (CFGs) and Call Graphs
3. **Classifies malware families** using traditional ML (Random Forest, SVM) and Graph Neural Networks (GIN, GCN)
4. **Provides explainable results** via GNNExplainer and attention visualization
5. **Delivers a web prototype** for binary upload and classification

## Developer
- Oshada — EG/2021/

**Supervisor:** Dr. Kaveen Liyanage

## Quick Start

```bash
# 1. Clone the repo
git clone <repo-url>
cd malware-static-analysis

# 2. Create conda environment
conda create -n malware-analysis python=3.10 -y
conda activate malware-analysis

# 3. Install dependencies
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
pip install angr
pip install -r requirements.txt

# 4. Download MalNet-Tiny dataset
python scripts/download_datasets.py

# 5. Run the web prototype
cd webapp/backend
uvicorn app:app --reload
```

## Project Structure

```
├── config/              # Configuration files
├── data/                # Datasets (gitignored)
├── src/
│   ├── decompiler/      # O1: Decompiler extractors & stability analysis
│   ├── features/        # O2: Graph feature extraction
│   ├── models/          # O3: ML classifiers (baseline + GNN)
│   ├── explainability/  # O4: GNNExplainer & pattern discovery
│   └── utils/           # Shared utilities
├── webapp/              # O5: Web prototype (FastAPI + frontend)
├── notebooks/           # Jupyter notebooks for exploration
├── scripts/             # Helper scripts
├── tests/               # Unit tests
└── results/             # Output figures, tables, reports
```

## Datasets

| Dataset | Type | Samples | Usage |
|---------|------|---------|-------|
| MalNet-Tiny | Pre-built FCGs | 5,000 | ML training (O2, O3) |
| BODMAS | Raw PE binaries | ~57K | Decompiler stability (O1) |
| Microsoft BIG 2015 | PE features | 9 families | Benchmark comparison |

## License

This project is for academic purposes only. Do not use for malicious activities.
