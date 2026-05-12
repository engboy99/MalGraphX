# tmux Session Guide for ML Pipeline on HPC

## 🔴 Critical: Fix PyTorch First

Your current `malware-analysis` conda env has **PyTorch 2.5.1+cu121**, which does **NOT** support the RTX 5090 (Blackwell, sm_120). You'll get `RuntimeError: no kernel image available` during GPU training.

**Fix it before starting training:**

```bash
conda activate malware-analysis

# Uninstall old PyTorch
pip uninstall torch torchvision torchaudio -y

# Install PyTorch 2.11+ with CUDA 13.0 (matches your driver 580.142)
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu130

# Reinstall torch-geometric for the new PyTorch version
pip install torch_geometric
pip install pyg_lib torch_scatter torch_sparse torch_cluster -f https://data.pyg.org/whl/torch-2.11.0+cu130.html

# Verify
python -c "import torch; print(torch.__version__); print(torch.cuda.is_available()); print(torch.cuda.get_device_capability(0))"
# Should print: True and (12, 0)
```

---

## tmux Cheat Sheet

### Create a New Session
```bash
tmux new -s ml_training
```
This creates a named session called `ml_training`. Even if your SSH disconnects, the session keeps running.

### Detach from Session (leave it running)
Press: `Ctrl+B`, then `D`

### Re-attach to Session (come back later)
```bash
tmux attach -t ml_training
```

### List All Sessions
```bash
tmux ls
```

### Kill a Session
```bash
tmux kill-session -t ml_training
```

### Split Panes (monitor multiple things)
- Horizontal split: `Ctrl+B`, then `"`
- Vertical split: `Ctrl+B`, then `%`
- Switch panes: `Ctrl+B`, then arrow keys

### Scroll Up (view history)
Press: `Ctrl+B`, then `[`, then use arrow keys. Press `q` to exit scroll mode.

---

## Running the ML Pipeline

### Option A: Run the Full Pipeline Script
```bash
# 1. Create tmux session
tmux new -s ml_training

# 2. Navigate to project
cd ~/Documents/GitHub/malware-static-analysis

# 3. Run the pipeline (logs to file AND screen)
bash scripts/run_ml_pipeline.sh 2>&1 | tee results/ml_pipeline.log

# 4. Detach (Ctrl+B, then D) — training continues in background
```

### Option B: Run Steps Individually
```bash
# 1. Create tmux session
tmux new -s ml_training

# 2. Activate environment
conda activate malware-analysis
cd ~/Documents/GitHub/malware-static-analysis

# 3. Run stability analysis first (CFG)
python src/decompiler/stability_analysis.py \
    --processed data/processed/consistency_cfg \
    --results-csv data/processed/consistency_cfg/batch_results.csv \
    --output results/stability_report_cfg \
    --graph-type cfg

# 4. Run stability analysis (FCG)
python src/decompiler/stability_analysis.py \
    --processed data/processed/consistency_fcg \
    --results-csv data/processed/consistency_fcg/batch_results.csv \
    --output results/stability_report_fcg \
    --graph-type fcg

# 5. Train GNN models (example: GCN on angr CFG)
python -u src/models/train.py --tool angr --graph-type cfg --model GCN --epochs 100

# 6. Repeat for other combinations...
```

---

## Monitoring Progress

### From Another SSH Session (without interrupting training)
```bash
# Check if session is running
tmux ls

# Peek at the output without attaching
tmux capture-pane -t ml_training -p | tail -20

# Watch the log file in real-time
tail -f ~/Documents/GitHub/malware-static-analysis/results/ml_pipeline.log

# Check GPU usage
watch -n 2 nvidia-smi
```

### Monitor GPU in a Split Pane
```bash
# Inside tmux, split horizontally
# Press Ctrl+B, then "
# In the new pane:
watch -n 5 nvidia-smi
# Switch back: Ctrl+B, then Up Arrow
```

---

## Typical Workflow on Shared HPC

```
You (SSH) ──► tmux new -s ml_training ──► Run pipeline
                    │
                    ▼
              Ctrl+B, D  (detach)
                    │
                    ▼
              Close SSH / Go home
                    │
                    ▼  (next day)
              SSH back in
                    │
                    ▼
              tmux attach -t ml_training  (see results!)
```

> [!IMPORTANT]
> tmux sessions survive SSH disconnects but **NOT server reboots**. If the HPC is restarted, you'll need to re-run from where you left off. The pipeline script uses `--skip-existing` logic where possible.
