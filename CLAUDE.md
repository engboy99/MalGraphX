# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Undergraduate FYP: a **graph-based static malware analysis framework**. It extracts graphs from PE binaries using three decompilers, compares decompiler stability, engineers structural features, and classifies malware families with both traditional ML and Graph Neural Networks — plus a web prototype for single-binary inference.

The work is organized around five objectives that map directly onto the source tree:

| Obj | Theme | Code |
|-----|-------|------|
| O1 | Decompiler extraction + stability | `src/decompiler/` |
| O2 | Graph feature engineering | `src/features/` |
| O3 | ML/GNN classification | `src/models/` |
| O4 | Explainability / pattern discovery | (planned; see `implementation_plan.md`) |
| O5 | Web prototype | `webapp/` |

## The "6 graph types" mental model

Almost everything is a matrix of **3 decompilers × 2 graph representations**:

- Decompilers: **angr**, **ghidra**, **radare2**
- Graph types: **CFG** (basic-block control flow) and **FCG** (function call graph)

This yields directories like `data/processed/<tool>_<type>_graphs/` (e.g. `ghidra_fcg_graphs/`) and reports like `results/feature_report_pe_v2/feature_report_<tool>_<type>.md`. Each decompiler has its own extractor class (`AngrExtractor`, `GhidraExtractor`, `Radare2Extractor`) exposing `extract_cfg()` and `extract_cg()` (FCG), returning a NetworkX `DiGraph` (or `None` on failure). Graphs are persisted as `.pkl` pickles.

**Fair comparison depends on a shared manifest.** `scripts/generate_manifest.py` produces a manifest of binaries that *every* tool successfully processed, so all 6 experiments train/evaluate on the identical sample set. Manifests live alongside data (e.g. `data/processed/balanced_manifest.txt`, `data/common_graphs/common_manifest_labeled.txt`) and are passed to nearly every script via `--manifest`. When adding an experiment, route through the manifest rather than globbing a graph directory.

Family labels are fixed in `src/models/malware_graph_dataset.py` → `FAMILY_TO_LABEL` (6 classes: Benign, Locker, Mediyes, Winwebsec, Zbot, Zeroaccess).

## Pipeline flow

```
raw PE binaries
   └─ batch_runner.py ──► <tool>_<type>_graphs/*.pkl  (NetworkX DiGraphs) + batch_results.csv
        ├─ stability_analysis.py ──► results/stability_report_{cfg,fcg}/   (O1)
        ├─ features/pe_feature_pipeline.py ──► results/feature_report_pe_v2/  (O2: 10 topological + 26 spectral feats)
        └─ models/malware_graph_dataset.py (PyG Dataset)
              ├─ models/train.py ──► models/checkpoints/*.pt + gnn_results.json   (O3 GNN)
              ├─ models/evaluate.py ──► results/evaluation/  (O3 baselines RF/SVM/XGB + GNN re-eval)
              └─ models/decompiler_impact_experiment.py ──► 3×2 impact matrix
```

GNN node features are **derived from topology** (in/out degree, total degree, clustering, is_leaf — `NUM_NODE_FEATURES = 5`) since decompiler graphs carry no inherent node features; `train.py` falls back to a constant feature vector when `data.x` is missing.

## Commands

The conda env is **`malware-analysis`** (Python 3.10). The heavy `*.sh` runners assume a **Linux GPU/HPC box with conda + tmux** (see `setup_hpc_env.md`); the local dev machine here is Windows, so on Windows invoke the underlying Python directly rather than the shell scripts.

```bash
# Environment
conda activate malware-analysis
pip install -r requirements.txt          # torch/torch-geometric installed separately (see README)

# Extraction (O1) — produces <tool>_<type>_graphs/ pickles
python src/decompiler/batch_runner.py --input data/raw/Dataset/ --output data/processed/ --tools angr radare2 --workers 4

# Stability (O1)
python src/decompiler/stability_analysis.py --processed data/common_graphs \
    --results-csv data/processed/batch_results.csv --output results/stability_report_cfg_v2 \
    --graph-type cfg --manifest data/common_graphs/common_manifest_labeled.txt

# Features (O2)
python src/features/pe_feature_pipeline.py --data-dir data/common_graphs \
    --manifest data/common_graphs/common_manifest_labeled.txt --output results/feature_report_pe_v2

# Train one GNN (O3)
python src/models/train.py --tool ghidra --graph-type fcg --model GIN \
    --epochs 100 --batch_size 64 --processed-dir data/processed --manifest data/processed/balanced_manifest.txt

# Full evaluation (O3) — baselines + GNN re-eval, confusion matrices, ROC
python src/models/evaluate.py                 # add --skip-gnn or --graph-type ghidra_fcg

# Web prototype (O5)
cd webapp/backend && uvicorn app:app --reload --port 8000

# End-to-end orchestrators (Linux/tmux/HPC)
bash scripts/run_stability_all.sh
bash scripts/run_phase3.sh
bash scripts/run_gnn_common.sh        # GNN matrix over all 6 graph types
bash scripts/run_ml_pipeline.sh
```

### Tests
`tests/test_extractors.py` is a **smoke script, not a pytest suite** — run it directly (`python tests/test_extractors.py`). It hardcodes `/bin/ls` as the input, so it only does anything on Linux.

## Important conventions & gotchas

- **`train.py` uses bare imports** (`from gnn_models import GCN`, `from malware_graph_dataset import ...`). These resolve only because Python puts the script's own directory (`src/models/`) on `sys.path[0]`. Always launch it as `python src/models/train.py` from the project root — importing it as a module will break. Other entry points instead insert the project root onto `sys.path` and import via `from src...`.
- **Ghidra needs `GHIDRA_HOME`** exported (the extractor raises if unset) and shells out to `support/analyzeHeadless` running `scripts/ghidra_headless_{script,cfg}.py`. It also falls back to a hardcoded `JAVA_HOME` if none is set. Angr and radare2 are pip/`~/.local/bin` installed; `batch_runner.py` prepends `~/.local/bin` to PATH for workers.
- **Config is centralized in `config/config.yaml`** (paths, decompiler timeouts/modes, stability metrics, feature lists, training hyperparameters, webapp limits). Prefer reading from it over re-hardcoding.
- **`.gitignore` excludes all data and artifacts**: `data/`, binaries (`*.exe/.dll/.bin`), and `*.pkl`/`*.pt`/`*.pth` — *except* checkpoints under `models/checkpoints/`. Do not commit datasets, binaries, or loose graph pickles. Several reference docs (`*.docx`, `*.pptx`, `proposal_text.txt`, `Dike.md`, `project_walkthrough.md`, internal planning docs) are also gitignored.
- **The webapp inference path uses radare2 only** (`upload → validate → decompile (Radare2) → extract features → classify`), not all three decompilers.
- Batch extraction is multiprocessing-based with a **per-binary 300s timeout** (`config.decompiler.timeout_seconds` / `TIMEOUT_SECONDS`); failures are recorded as rows in `batch_results.csv` rather than aborting the run.

## Reference docs

`implementation_plan.md` is the authoritative phase-by-phase plan; `feature_engineering_deep_dive.md` details the 36-feature set; `project_report.md` / `project_walkthrough.md` give the full writeup. README has dataset descriptions (MalNet-Tiny, BODMAS, Microsoft BIG 2015).
