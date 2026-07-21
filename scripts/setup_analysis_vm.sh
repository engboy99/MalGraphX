#!/usr/bin/env bash
#
# setup_analysis_vm.sh — provision an isolated Ubuntu VM for STATIC malware
# analysis (decompilation to graphs). CPU-only: this VM handles live samples;
# GPU training runs on the HPC host, which only ever sees .pkl graph files.
#
# See docs/malware_handling_sop.md for the safe-handling procedure this fits into.
#
# Usage (inside the VM, as a normal sudo-capable user):
#     bash scripts/setup_analysis_vm.sh
#
# Idempotent: re-running skips anything already installed.

set -euo pipefail

GHIDRA_VERSION="11.3.1"
GHIDRA_ZIP="ghidra_11.3.1_PUBLIC_20250219.zip"
GHIDRA_URL="https://github.com/NationalSecurityAgency/ghidra/releases/download/Ghidra_${GHIDRA_VERSION}_build/${GHIDRA_ZIP}"
GHIDRA_DIR="$HOME/tools/ghidra_${GHIDRA_VERSION}_PUBLIC"
CONDA_ENV="malware-analysis"
QUARANTINE="$HOME/quarantine"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

say()  { printf '\n\033[1;36m[*] %s\033[0m\n' "$*"; }
ok()   { printf '\033[1;32m[+] %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m[!] %s\033[0m\n' "$*"; }

# --- 1. System packages -----------------------------------------------------
say "Installing system packages (apt)"
sudo apt-get update
sudo apt-get install -y --no-install-recommends \
    build-essential git wget curl unzip ca-certificates \
    openjdk-17-jdk radare2
ok "System packages installed (radare2 $(radare2 -v | head -1))"

# --- 2. Miniconda -----------------------------------------------------------
if ! command -v conda >/dev/null 2>&1 && [ ! -d "$HOME/miniconda3" ]; then
    say "Installing Miniconda"
    wget -q https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh -O /tmp/miniconda.sh
    bash /tmp/miniconda.sh -b -p "$HOME/miniconda3"
    rm -f /tmp/miniconda.sh
    ok "Miniconda installed"
else
    ok "Conda already present"
fi
# shellcheck disable=SC1091
source "$HOME/miniconda3/etc/profile.d/conda.sh" 2>/dev/null || source "$(conda info --base)/etc/profile.d/conda.sh"

# --- 3. Conda environment ---------------------------------------------------
if ! conda env list | grep -q "^${CONDA_ENV} "; then
    say "Creating conda env '${CONDA_ENV}' (Python 3.10)"
    conda create -n "$CONDA_ENV" python=3.10 -y
else
    ok "Conda env '${CONDA_ENV}' already exists"
fi
conda activate "$CONDA_ENV"

# --- 4. Python deps ---------------------------------------------------------
# CPU-only torch: this VM has no GPU (VirtualBox can't pass through the RTX
# 5090). Training happens on the host. The VM only needs the extraction stack.
say "Installing Python dependencies (CPU-only torch)"
pip install --upgrade pip
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install angr
if [ -f "$REPO_ROOT/requirements.txt" ]; then
    # torch is already installed CPU-only above; let pip skip/keep it.
    pip install -r "$REPO_ROOT/requirements.txt"
fi
ok "Python dependencies installed"

# --- 5. Ghidra --------------------------------------------------------------
if [ ! -d "$GHIDRA_DIR" ]; then
    say "Installing Ghidra ${GHIDRA_VERSION}"
    mkdir -p "$HOME/tools"
    wget -q "$GHIDRA_URL" -O "/tmp/${GHIDRA_ZIP}"
    unzip -q "/tmp/${GHIDRA_ZIP}" -d "$HOME/tools/"
    rm -f "/tmp/${GHIDRA_ZIP}"
    ok "Ghidra installed at $GHIDRA_DIR"
else
    ok "Ghidra already installed"
fi

# --- 6. Environment variables ----------------------------------------------
say "Configuring ~/.bashrc"
add_line() { grep -qxF "$1" "$HOME/.bashrc" || echo "$1" >> "$HOME/.bashrc"; }
add_line "source \$HOME/miniconda3/etc/profile.d/conda.sh"
add_line "export GHIDRA_HOME=$GHIDRA_DIR"
ok "GHIDRA_HOME and conda hook added to ~/.bashrc"

# --- 7. Quarantine directory ------------------------------------------------
say "Creating quarantine directory for live samples"
mkdir -p "$QUARANTINE/zips" "$QUARANTINE/binaries"
chmod 700 "$QUARANTINE"
ok "Quarantine ready at $QUARANTINE (chmod 700)"

# --- Done -------------------------------------------------------------------
cat <<EOF

$(ok "Provisioning complete.")

Next steps:
  1. Open a fresh shell (or: source ~/.bashrc) and run:  conda activate ${CONDA_ENV}
  2. Verify tools:   radare2 -v ;  python -c "import angr" ;  echo \$GHIDRA_HOME
  3. Take a VirtualBox snapshot NOW ("clean-configured") — before any sample touches this VM.
  4. Follow docs/malware_handling_sop.md for the download -> air-gap -> extract workflow.

$(warn "This VM is for static analysis of live samples. Keep it network-isolated during analysis and never enable Shared Folders / Clipboard / Drag-and-drop.")
EOF
