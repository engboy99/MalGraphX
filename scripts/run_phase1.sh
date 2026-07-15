#!/usr/bin/env bash
# =============================================================================
# run_phase1.sh — Phase 1: Train all GNN models across all 6 graph configs
#
# Models trained:
#   GCN             (unchanged — retrain for fresh results)
#   GIN             (FIXED: global_mean_pool)
#   GINWithSizeNorm (new secondary experiment)
#   GAT             (new)
#   GATv2           (new)
#
# Graph configs:
#   angr_cfg  angr_fcg  ghidra_cfg  ghidra_fcg  radare2_cfg  radare2_fcg
#
# Total runs: 5 models × 6 configs = 30
#
# Usage:
#   bash scripts/run_phase1.sh                    # all 30
#   bash scripts/run_phase1.sh --models GAT GATv2 # subset
#   bash scripts/run_phase1.sh --skip-existing    # skip if checkpoint exists
#
# Output:
#   models/checkpoints/<model>_<tool>_<graph_type>.pt  (checkpoints)
#   results/classification_report/gnn_results.json     (raw results)
#   results/phase1/phase1_master_table.csv             (comparison table)
# =============================================================================

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

TOOLS=("angr" "ghidra" "radare2")
GRAPH_TYPES=("cfg" "fcg")
MODELS=("GCN" "GIN" "GINWithSizeNorm" "GAT" "GATv2")
SKIP_EXISTING=false
SELECTED_MODELS=()

# Parse CLI args
while [[ $# -gt 0 ]]; do
  case $1 in
    --models) shift; while [[ $# -gt 0 && $1 != --* ]]; do SELECTED_MODELS+=("$1"); shift; done ;;
    --skip-existing) SKIP_EXISTING=true; shift ;;
    *) echo "Unknown arg: $1"; exit 1 ;;
  esac
done

if [[ ${#SELECTED_MODELS[@]} -gt 0 ]]; then
  MODELS=("${SELECTED_MODELS[@]}")
fi

echo "=========================================="
echo "Phase 1 GNN Training"
echo "Models: ${MODELS[*]}"
echo "Skip existing: $SKIP_EXISTING"
echo "=========================================="

TOTAL=0
SUCCESS=0
FAILED=0

for MODEL in "${MODELS[@]}"; do
  for TOOL in "${TOOLS[@]}"; do
    for GT in "${GRAPH_TYPES[@]}"; do
      TOTAL=$((TOTAL + 1))
      CKPT_NAME=""
      case $MODEL in
        GCN)            CKPT_NAME="best_gcn_${TOOL}_${GT}.pt" ;;
        GIN)            CKPT_NAME="best_gin_${TOOL}_${GT}.pt" ;;
        GINWithSizeNorm) CKPT_NAME="best_gin_sizenorm_${TOOL}_${GT}.pt" ;;
        GAT)            CKPT_NAME="gat_${TOOL}_${GT}.pt" ;;
        GATv2)          CKPT_NAME="gatv2_${TOOL}_${GT}.pt" ;;
      esac

      CKPT_PATH="models/checkpoints/${CKPT_NAME}"

      if [[ "$SKIP_EXISTING" == "true" && -f "$CKPT_PATH" ]]; then
        echo "[SKIP] $MODEL on ${TOOL}_${GT} — checkpoint exists: $CKPT_PATH"
        SUCCESS=$((SUCCESS + 1))
        continue
      fi

      echo ""
      echo "--------------------------------------------"
      echo "[$TOTAL] Training: $MODEL on ${TOOL}_${GT}"
      echo "--------------------------------------------"

      if python src/models/train.py \
          --model "$MODEL" \
          --tool "$TOOL" \
          --graph-type "$GT" \
          --epochs 200 \
          --patience 20 \
          --lr 0.01 \
          --hidden-channels 64 \
          --dropout 0.5; then
        SUCCESS=$((SUCCESS + 1))
        echo "[OK] $MODEL ${TOOL}_${GT} complete."
      else
        FAILED=$((FAILED + 1))
        echo "[FAIL] $MODEL ${TOOL}_${GT} — continuing."
      fi
    done
  done
done

echo ""
echo "=========================================="
echo "Phase 1 training complete."
echo "  Total  : $TOTAL"
echo "  Success: $SUCCESS"
echo "  Failed : $FAILED"
echo "=========================================="

echo ""
echo "Compiling master results table..."
python src/models/compile_phase1_results.py