#!/bin/bash
# ============================================================
# Phase 3: Feature Extraction + Ablation — All 6 Graph Types
#
# Run inside tmux:
#   tmux new -s phase3
#   bash scripts/run_phase3.sh 2>&1 | tee results/phase3.log
#
# Detach: Ctrl+B then D
# Reattach: tmux attach -t phase3
# ============================================================

set -e

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_DIR"

echo "============================================"
echo "  Phase 3: Feature Extraction Pipeline"
echo "  Uses: data/common_graphs (1800 binaries × 6 types)"
echo "  Started: $(date)"
echo "============================================"

# Activate conda environment
eval "$(conda shell.bash hook)"
conda activate malware-analysis

mkdir -p results/feature_report_pe_v2

python -u src/features/pe_feature_pipeline.py \
    --data-dir  data/common_graphs \
    --manifest  data/common_graphs/common_manifest_labeled.txt \
    --output    results/feature_report_pe_v2

echo ""
echo "============================================"
echo "  Phase 3 Complete!"
echo "  Finished: $(date)"
echo "============================================"
echo ""
echo "  Per-type reports:  results/feature_report_pe_v2/feature_report_<tool>_<type>.md"
echo "  Ablation summary:  results/feature_report_pe_v2/ablation_summary.md"
echo "  Feature matrices:  results/feature_report_pe_v2/feature_matrix_<tool>_<type>.csv"
echo "  Full log:          results/phase3.log"
echo "============================================"
