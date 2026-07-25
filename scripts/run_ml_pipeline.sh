#!/bin/bash
# ============================================================
# ML Pipeline Runner Script
# Run inside a tmux session for persistence on shared HPC
#
# Usage:
#   tmux new -s ml_training
#   bash scripts/run_ml_pipeline.sh 2>&1 | tee results/ml_pipeline.log
# ============================================================

set -e

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_DIR"
echo "============================================"
echo "  ML Pipeline — $(date)"
echo "  Project: $PROJECT_DIR"
echo "============================================"

# ── Activate conda environment ──
eval "$(conda shell.bash hook)"
conda activate malware-analysis

# ── Verify GPU ──
echo ""
echo "=== GPU Check ==="
python -c "
import torch
print(f'PyTorch: {torch.__version__}')
print(f'CUDA available: {torch.cuda.is_available()}')
if torch.cuda.is_available():
    print(f'GPU: {torch.cuda.get_device_name(0)}')
    print(f'Compute capability: {torch.cuda.get_device_capability(0)}')
    print(f'CUDA version: {torch.version.cuda}')
else:
    print('WARNING: No GPU detected! Training will be very slow.')
"

# ── Step 1: Stability Analysis (CFG) ──
echo ""
echo "============================================"
echo "  Step 1/5: Stability Analysis — CFG"
echo "============================================"
python src/decompiler/stability_analysis.py \
    --processed data/processed/consistency_cfg \
    --results-csv data/processed/consistency_cfg/batch_results.csv \
    --output results/stability_report_cfg_v2 \
    --graph-type cfg

# ── Step 2: Stability Analysis (FCG) ──
echo ""
echo "============================================"
echo "  Step 2/5: Stability Analysis — FCG"
echo "============================================"
python src/decompiler/stability_analysis.py \
    --processed data/processed/consistency_fcg \
    --results-csv data/processed/consistency_fcg/batch_results.csv \
    --output results/stability_report_fcg_v2 \
    --graph-type fcg

# ── Step 3: GNN Training (all tools × both graph types) ──
echo ""
echo "============================================"
echo "  Step 3/5: GNN Training Matrix"
echo "============================================"

TOOLS=("angr" "ghidra" "radare2")
GRAPH_TYPES=("cfg" "fcg")
MODELS=("GCN" "GIN")

for model in "${MODELS[@]}"; do
    for gtype in "${GRAPH_TYPES[@]}"; do
        for tool in "${TOOLS[@]}"; do
            echo ""
            echo "--- Training $model on $tool $gtype ---"
            python -u src/models/train.py \
                --tool "$tool" \
                --graph-type "$gtype" \
                --model "$model" \
                --epochs 100 \
                --batch_size 64 \
                --processed-dir data/processed \
                --manifest data/processed/balanced_manifest.txt \
                || echo "WARNING: Training $model on $tool $gtype failed, continuing..."
        done
    done
done

# ── Step 4: Generate Decompiler Impact Report ──
echo ""
echo "============================================"
echo "  Step 4/5: Generating Impact Report"
echo "============================================"
python src/models/decompiler_impact_experiment.py --skip-training

# ── Step 5: Summary ──
echo ""
echo "============================================"
echo "  Step 5/5: Pipeline Complete!"
echo "============================================"
echo "  Finished at: $(date)"
echo ""
echo "  Results:"
echo "    - Stability (CFG):  results/stability_report_cfg_v2/"
echo "    - Stability (FCG):  results/stability_report_fcg_v2/"
echo "    - GNN Results:      results/classification_report/gnn_results.json"
echo "    - Impact Matrix:    results/classification_report/decompiler_impact_matrix.md"
echo "    - Checkpoints:      models/checkpoints/"
echo "    - Full log:         results/ml_pipeline.log"
echo "============================================"
