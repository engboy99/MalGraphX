---
name: pipeline-commands
description: Full per-stage command reference for this repo — extraction, stability analysis, feature engineering, GNN training (multi-class and binary), the rigor/significance pipeline, explainability/family signatures, zero-day/open-set detection, the web prototype, end-to-end orchestrators, and the test suite. Use when the user asks how to run, train, extract, evaluate, or test something in this project.
---

# Pipeline commands

```bash
# Environment
conda activate malware-analysis
pip install -r requirements.txt          # torch/torch-geometric installed separately (see README)

# Extraction (O1) — produces <tool>_<type>_graphs/ pickles
python src/decompiler/batch_runner.py --input data/raw/Dataset/ --output data/processed/ --tools angr radare2 --workers 4

# Stability (O1)
python src/decompiler/stability_analysis.py --processed data/common_graphs \
    --results-csv data/processed/batch_results.csv --output results/stability_report_cfg \
    --graph-type cfg --manifest data/common_graphs/common_manifest_labeled.txt

# Features (O2)
python src/features/pe_feature_pipeline.py --data-dir data/common_graphs \
    --manifest data/common_graphs/common_manifest_labeled.txt --output results/feature_report_pe

# Train one GNN (O3) — multi-class (6-way), on the current rigor manifest
python src/models/train.py --tool ghidra --graph-type fcg --model GIN \
    --epochs 100 --batch_size 64 --processed-dir data/processed \
    --manifest data/processed/balanced_family_manifest_v2.txt --cluster-map data/processed/cluster_map.csv

# Train one GNN in binary mode (Benign vs Malware)
python src/models/train.py --tool ghidra --graph-type fcg --model GCN --binary \
    --hidden-channels 128 --num-layers 2 --processed-dir data/common_graphs \
    --manifest data/common_graphs/common_manifest_labeled.txt

# Full evaluation (O3) — baselines + GNN re-eval, confusion matrices, ROC, Wilcoxon
python src/models/evaluate.py                 # add --skip-gnn or --graph-type ghidra_fcg

# Rigor pipeline (decompiler-comparison significance testing, O1–O3)
python scripts/build_balanced_manifest.py     # manifest v2 + cluster_map.csv + dataset_stats.json
python scripts/make_cv_folds.py --manifest data/processed/balanced_family_manifest_v2.txt --cluster-map data/processed/cluster_map.csv
python src/models/baseline_group_cv.py --feature-dir results/feature_report_pe_v2 \
    --folds results/rigor/cv_fold_assignments.csv --cluster-map data/processed/cluster_map.csv
python scripts/cross_decompiler_eval.py --graph-type fcg --model GCN --seed 0
python scripts/decompiler_significance.py     # Friedman/Nemenyi/Wilcoxon over matched folds
python scripts/dedup_report.py                # leakage audit + dedup-honesty report

# Explainability / family signatures (O4)
python src/explainability/family_signatures.py     # P1, all 6 tool×graph-type combos
python src/explainability/motif_analysis.py        # P2 (null model is the slow step)
python src/explainability/gnn_explainer_runner.py --tools ghidra --graph-type fcg --seeds 0 1 2 3 4  # P3, needs torch+torch_geometric
python src/explainability/validate_signatures.py
python src/explainability/build_signature_cards.py

# Zero-day / open-set detection (P1)
python src/anomaly/run_phase2.py

# Web prototype (O5) — real FastAPI backend, not just a stub
cd webapp/backend && uvicorn app:app --reload --port 8000

# End-to-end orchestrators (Linux/tmux/HPC)
bash scripts/run_stability_all.sh
bash scripts/run_phase3.sh
bash scripts/run_gnn_common.sh        # GNN matrix over all 6 graph types
bash scripts/run_ml_pipeline.sh
```

## Tests

- `tests/test_extractors.py` is a **smoke script, not a pytest suite** — run it directly (`python tests/test_extractors.py`). It hardcodes `/bin/ls` as the input, so it only does anything on Linux.
- `tests/test_group_splits.py` and `tests/test_signatures.py` are Windows-runnable (no torch, no real data — synthetic graphs / manifest fixtures only): `pytest tests/test_group_splits.py -v`, `pytest tests/test_signatures.py -v`.
- `tests/test_anomaly.py` is a real pytest suite needing no GPU/checkpoint: `pytest tests/test_anomaly.py -v`.
- `tests/test_gnn_models.py` currently **fails to collect**: it imports `GAT`, `GATv2`, `GINWithSizeNorm`, and `build_model` from `src/models/gnn_models.py`, but that module only defines `GCN` and `GIN` (`train.py --model` only accepts `GCN`/`GIN` too). This is the same not-yet-implemented-architecture gap the old `README_phase1.md` used to document — verify `gnn_models.py`'s actual contents before assuming GAT/GATv2/build_model are wired up anywhere.
