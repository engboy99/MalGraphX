#!/bin/bash
# ============================================================
# GNN Training on Common Graphs (1800 binaries × 6 graph types)
#
# Run inside tmux:
#   tmux new -s gnn_training
#   bash scripts/run_gnn_common.sh 2>&1 | tee results/gnn_common.log
#
# Detach: Ctrl+B then D
# Reattach: tmux attach -t gnn_training
# ============================================================

set -e

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_DIR"

echo "============================================"
echo "  GNN Training — Common Graphs (1800)"
echo "  Started: $(date)"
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
    print(f'CUDA version: {torch.version.cuda}')
else:
    print('WARNING: No GPU detected! Training will run on CPU.')
"

# ── Configuration ──
DATA_DIR="data/common_graphs"
MANIFEST="data/common_graphs/common_manifest_labeled.txt"
OUTPUT_JSON="results/classification_report/gnn_common_results.json"
EPOCHS=100
BATCH_SIZE=64
PATIENCE=20

TOOLS=("angr" "ghidra" "radare2")
GRAPH_TYPES=("cfg" "fcg")
MODELS=("GCN" "GIN")

# Remove old results file for a clean run
mkdir -p results/classification_report
rm -f "$OUTPUT_JSON"

TOTAL=$((${#MODELS[@]} * ${#GRAPH_TYPES[@]} * ${#TOOLS[@]}))
CURRENT=0

echo ""
echo "=== Training Matrix ==="
echo "  Models:      ${MODELS[*]}"
echo "  Tools:       ${TOOLS[*]}"
echo "  Graph types: ${GRAPH_TYPES[*]}"
echo "  Total runs:  $TOTAL"
echo "  Epochs:      $EPOCHS (patience=$PATIENCE)"
echo "  Batch size:  $BATCH_SIZE"
echo "  Data dir:    $DATA_DIR"
echo "  Manifest:    $MANIFEST ($(wc -l < "$MANIFEST") samples)"
echo "============================================"

for model in "${MODELS[@]}"; do
    for gtype in "${GRAPH_TYPES[@]}"; do
        for tool in "${TOOLS[@]}"; do
            CURRENT=$((CURRENT + 1))
            echo ""
            echo "============================================"
            echo "  [$CURRENT/$TOTAL] $model on $tool $gtype"
            echo "  $(date)"
            echo "============================================"

            python -u src/models/train.py \
                --tool "$tool" \
                --graph-type "$gtype" \
                --model "$model" \
                --epochs $EPOCHS \
                --batch_size $BATCH_SIZE \
                --patience $PATIENCE \
                --processed-dir "$DATA_DIR" \
                --manifest "$MANIFEST" \
                --output-json "$OUTPUT_JSON" \
                || echo "WARNING: [$CURRENT/$TOTAL] $model on $tool $gtype FAILED, continuing..."

            echo "  [$CURRENT/$TOTAL] Done."
        done
    done
done

# ── Summary ──
echo ""
echo "============================================"
echo "  GNN Training Complete!"
echo "  Finished: $(date)"
echo "============================================"
echo ""
echo "  Results JSON: $OUTPUT_JSON"
echo "  Checkpoints:  models/checkpoints/"
echo "  Full log:     results/gnn_common.log"
echo ""

if [ -f "$OUTPUT_JSON" ]; then
    echo "=== Results Summary ==="
    python -c "
import json
with open('$OUTPUT_JSON') as f:
    results = json.load(f)
print(f'{'Model':<6} {'Tool':<9} {'Type':<5} {'Test Acc':>9} {'Epochs':>7}')
print('-' * 40)
for r in sorted(results, key=lambda x: (x['model'], x['graph_type'], x['tool'])):
    print(f\"{r['model']:<6} {r['tool']:<9} {r['graph_type']:<5} {r['test_accuracy']:>9.4f} {r['epochs_trained']:>7}\")
"
fi

echo "============================================"
