# Setting up the Conda Environment on the University GPU Server

Since the university "HPC" is actually a single Ubuntu machine with an RTX 5090, the setup is much simpler than a traditional cluster. There are no SLURM queues, no module systems, and no separate scratch drives to worry about.

You will just connect via SSH, install Miniconda natively, and run your scripts (ideally inside a `tmux` session so they don't stop if you disconnect).

Here is the step-by-step guide.

---

## Step 1: Connect to the Server

Connect to the machine via SSH over Tailscale from your laptop. Ensure your laptop is logged into the correct Tailscale account (e.g., `olivergraze1212@`) or that the machine has been shared with your account.

**Hostname:** `blackbox-z790-eagle-ax`

```bash
ssh binary_files@100.94.100.63
```

## Step 2: Set up a Tmux Session

Since your training and decompilation scripts will run for hours, you should use `tmux`. This keeps your programs running even if your SSH connection drops or you close your laptop.

```bash
# Start a new tmux session named 'malware'
tmux new -s malware

# (To detach and leave it running in the background: press Ctrl+B, then D)
# (To reattach later: tmux attach -t malware)
```

## Step 3: Install Miniconda

If Miniconda isn't already installed on the server, install it in your home directory.

```bash
wget https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh
bash Miniconda3-latest-Linux-x86_64.sh
# Close and reopen your terminal, or run:
source ~/.bashrc
```

## Step 4: Create and Activate the Conda Environment

Create your environment normally.

```bash
conda create -n malware-analysis python=3.10 -y
conda activate malware-analysis
```

## Step 5: Install Dependencies

With the environment activated, install the dependencies. The **RTX 5090** requires modern CUDA versions (CUDA 11.8+). The CUDA 12.1 version we are using is perfect for it.

```bash
# 1. Install PyTorch with CUDA 12.1 support via pip (more reliable for massive downloads)
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

# 2. Install Angr (Binary analysis framework)
pip install angr

# 3. Install remaining Python packages from requirements.txt
pip install -r requirements.txt
```

## Step 6: Install Ghidra Headless

Since you will be running batch decompilation on the server, you need Ghidra installed there as well. Ghidra requires Java (JDK 17).

```bash
# 1. Install Java 17 (Required for Ghidra)
sudo apt update
sudo apt install -y openjdk-17-jdk unzip wget

# 2. Download and Extract Ghidra
wget https://github.com/NationalSecurityAgency/ghidra/releases/download/Ghidra_11.3.1_build/ghidra_11.3.1_PUBLIC_20250219.zip
unzip ghidra_*.zip -d ~/tools/
rm ghidra_*.zip

# 3. Set the GHIDRA_HOME environment variable
echo 'export GHIDRA_HOME=~/tools/ghidra_11.3.1_PUBLIC' >> ~/.bashrc
source ~/.bashrc
```

## Step 7: Transferring Datasets & Code

You can use `scp` or `rsync` from your laptop (WSL) to push your code and datasets to the server.

```bash
# Run this from your laptop's WSL terminal to sync files TO the server
rsync -avz ~/malware-static-analysis/ binary_files@100.94.100.63:~/malware-static-analysis/
rsync -avz ~/data/malnet_tiny/ binary_files@100.94.100.63:~/malware-static-analysis/data/malnet_tiny/
```

---

## Running Your Scripts

Instead of submitting SLURM jobs, you just run your Python scripts directly inside your `tmux` session.

**For Batch Decompilation:**
Since you are on a single machine, you can utilize all its CPU cores (likely 24-32 threads depending on the CPU paired with the 5090).
```bash
conda activate malware-analysis
python scripts/run_batch_decompilation.py --workers 24 --config config/config.yaml
```

**For GNN Training:**
The script will automatically detect and use your RTX 5090.
```bash
conda activate malware-analysis
python src/models/train.py --config config/config.yaml
```

> [!TIP]
> **Monitoring GPU Usage:** While your GNN is training, open a second SSH connection to the server and run:
> ```bash
> watch -n 1 nvidia-smi
> ```
> This will show you exactly how much VRAM and processing power your RTX 5090 is using in real-time.
