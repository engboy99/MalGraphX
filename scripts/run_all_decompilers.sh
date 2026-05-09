#!/bin/bash
# Automated batch decompilation — run and go to sleep!
# Waits for Angr+R2 to finish, renames CSV, runs Ghidra, merges results.

set -e
cd /home/vboxuser/Documents/GitHub/malware-static-analysis

echo "============================================"
echo "Step 1: Waiting for Angr+R2 job to finish..."
echo "============================================"

# Wait for any existing batch_runner.py to finish
while pgrep -f "batch_runner.py" > /dev/null 2>&1; do
    angr=$(ls data/processed/angr_fcg_graphs/ 2>/dev/null | wc -l)
    r2=$(ls data/processed/radare2_fcg_graphs/ 2>/dev/null | wc -l)
    echo "$(date '+%H:%M:%S') — Angr: $angr | R2: $r2 | Waiting..."
    sleep 60
done

echo "Angr+R2 job finished!"

# Rename the CSV
if [ -f data/processed/batch_results.csv ]; then
    mv data/processed/batch_results.csv data/processed/batch_results_angr_r2.csv
    echo "Renamed CSV → batch_results_angr_r2.csv"
fi

echo ""
echo "============================================"
echo "Step 2: Starting Ghidra (12 workers)..."
echo "============================================"

conda run -n malware-analysis python src/decompiler/batch_runner.py \
    --input data/raw/Dataset/ \
    --output data/processed/ \
    --tools ghidra \
    --workers 12

echo "Ghidra job finished!"

# Rename Ghidra CSV
if [ -f data/processed/batch_results.csv ]; then
    mv data/processed/batch_results.csv data/processed/batch_results_ghidra.csv
    echo "Renamed CSV → batch_results_ghidra.csv"
fi

echo ""
echo "============================================"
echo "Step 3: Merging all results..."
echo "============================================"

# Merge into one combined CSV
head -1 data/processed/batch_results_angr_r2.csv > data/processed/batch_results.csv
tail -n +2 data/processed/batch_results_angr_r2.csv >> data/processed/batch_results.csv
tail -n +2 data/processed/batch_results_ghidra.csv >> data/processed/batch_results.csv

total=$(wc -l < data/processed/batch_results.csv)
echo "Merged! batch_results.csv has $((total - 1)) rows."

echo ""
echo "============================================"
echo "ALL DONE! Summary:"
echo "============================================"
echo "Angr graphs:    $(ls data/processed/angr_fcg_graphs/ | wc -l)"
echo "Ghidra graphs:  $(ls data/processed/ghidra_fcg_graphs/ | wc -l)"
echo "Radare2 graphs: $(ls data/processed/radare2_fcg_graphs/ | wc -l)"
echo "Completed at:   $(date)"
