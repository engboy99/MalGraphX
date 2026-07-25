#!/bin/bash
# ============================================================
# Stability Analysis — All 6 Graph Types (3 tools × CFG/FCG)
#
# Run inside tmux:
#   tmux new -s stability
#   bash scripts/run_stability_all.sh 2>&1 | tee results/stability_all.log
#
# Detach: Ctrl+B then D
# Reattach: tmux attach -t stability
# ============================================================

set -e

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_DIR"

echo "============================================"
echo "  Stability Analysis — All 6 Graph Types"
echo "  Started: $(date)"
echo "============================================"

# Activate conda environment
eval "$(conda shell.bash hook)"
conda activate malware-analysis

MANIFEST="data/common_graphs/common_manifest_labeled.txt"
PROCESSED="data/common_graphs"

# ── CFG Stability ──
echo ""
echo "============================================"
echo "  [1/2] CFG Stability Analysis"
echo "  $(date)"
echo "============================================"
python -u src/decompiler/stability_analysis.py \
    --processed "$PROCESSED" \
    --results-csv data/processed/batch_results.csv \
    --output results/stability_report_cfg_v2 \
    --graph-type cfg \
    --manifest "$MANIFEST"

echo "  CFG stability analysis done."

# ── FCG Stability ──
echo ""
echo "============================================"
echo "  [2/2] FCG Stability Analysis"
echo "  $(date)"
echo "============================================"
python -u src/decompiler/stability_analysis.py \
    --processed "$PROCESSED" \
    --results-csv data/processed/batch_results_fcg.csv \
    --output results/stability_report_fcg_v2 \
    --graph-type fcg \
    --manifest "$MANIFEST"

echo "  FCG stability analysis done."

echo ""
echo "============================================"
echo "  All Stability Analyses Complete!"
echo "  Finished: $(date)"
echo "============================================"
echo ""
echo "  CFG report:  results/stability_report_cfg_v2/stability_report.md"
echo "  FCG report:  results/stability_report_fcg_v2/stability_report.md"
echo "  Full log:    results/stability_all.log"
echo "============================================"
