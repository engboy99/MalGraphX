# VM Environment Setup Guide (VirtualBox)

This guide outlines the process for setting up an isolated VirtualBox Virtual Machine (VM) for static malware decompilation. 

By isolating the decompilation process (using Angr, Ghidra, and Radare2) inside a VM with **no network access**, we ensure that malware samples never touch the host machine. Once the Control Flow Graphs (CFGs) are extracted as safe `.pkl` files, they are transferred to the host machine via a VirtualBox Shared Folder for downstream stability analysis and Machine Learning (ML) training.

---

## 1. Host Machine Preparation

Before configuring the VM, prepare the shared folders on your host machine (the HPC). These folders act as the secure bridge to transfer results out of the VM.

```bash
# On the HPC Host Machine
mkdir -p ~/malware-shared/results
mkdir -p ~/malware-shared/data
```

## 2. VM Creation & OS Installation

Use the VirtualBox GUI to create a new VM.

1. **Download OS:** Download the **Ubuntu 24.04.2 LTS Live Server** ISO from the official Ubuntu website.
2. **Create VM:**
   - **Name:** `MalwareAnalysisVM`
   - **Type:** Linux / Ubuntu (64-bit)
   - **Base Memory:** 16384 MB (16 GB)
   - **Processors:** 12 CPUs
   - **Disk Size:** 60 GB (Dynamically allocated)
3. **Configure VM Settings (Before Booting):**
   - **Network:** Adapter 1 set to **NAT** (required temporarily for downloading tools).
   - **Shared Folders:** 
     - Add `~/malware-shared/results` (Auto-mount, mount point: `/shared/results`)
     - Add `~/malware-shared/data` (Auto-mount, mount point: `/shared/data`)
   - **Advanced:** Ensure Drag'n'Drop and Shared Clipboard are **Disabled**.
   - **USB/Audio:** Disable to reduce attack surface.
4. **Install Ubuntu Server:**
   - Boot the VM and follow the installation wizard.
   - **Username:** `analyst`
   - **Hostname:** `malware-vm`
   - **Install OpenSSH Server:** Yes.
   - **Snaps:** Skip all.
   - Reboot when finished and remove the ISO.

## 3. Install Guest Additions

Guest Additions are required for the shared folders to mount properly.

```bash
# Inside the VM
sudo apt update
sudo apt install -y build-essential dkms linux-headers-$(uname -r)

# Insert the Guest Additions CD via VirtualBox GUI (Devices -> Insert Guest Additions CD image)
# Then mount and install:
sudo mount /dev/cdrom /mnt
sudo /mnt/VBoxLinuxAdditions.run

# Add user to the shared folder group
sudo usermod -aG vboxsf analyst
sudo reboot
```

After rebooting, verify that `/shared/results` is accessible.

## 4. Install System Dependencies

With the network still enabled (NAT), install the required system packages.

```bash
# Inside the VM
sudo apt update
sudo apt install -y \
    python3.10 python3.10-venv python3.10-dev python3-pip \
    openjdk-21-jdk \
    git build-essential pkg-config unzip wget curl

# Verify Java version (Required for Ghidra)
java -version  # Should output openjdk 21
```

## 5. Install Decompilation Frameworks

### Install Radare2 (from source)
```bash
# Inside the VM
git clone --depth 1 https://github.com/radareorg/radare2.git ~/radare2-src
cd ~/radare2-src
sys/install.sh
cd ~
rm -rf ~/radare2-src

r2 -v # Verify installation
```

### Install Ghidra
```bash
# Inside the VM
wget -q https://github.com/NationalSecurityAgency/ghidra/releases/download/Ghidra_12.0.4_build/ghidra_12.0.4_PUBLIC_20260303.zip -O /tmp/ghidra.zip
sudo unzip -q /tmp/ghidra.zip -d /opt/
rm /tmp/ghidra.zip

# Set Environment Variables
echo 'export GHIDRA_HOME=/opt/ghidra_12.0.4_PUBLIC' >> ~/.bashrc
echo 'export JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64' >> ~/.bashrc
source ~/.bashrc
```

## 6. Project & Python Environment Setup

```bash
# Inside the VM
# Clone your project repository
git clone https://github.com/YOUR_USERNAME/malware-static-analysis.git ~/malware-static-analysis
cd ~/malware-static-analysis

# Set up Python Virtual Environment
python3 -m venv venv
source venv/bin/activate

# Install VM-specific requirements (No PyTorch/GPU packages needed here)
pip install --upgrade pip
pip install -r requirements_vm.txt
```

## 7. Download Malware Dataset

Download the dataset while the network is still enabled. **Never download malware to the host machine.**

```bash
# Inside the VM
cd ~/malware-static-analysis
source venv/bin/activate

# Example: Download DikeDataset benign samples
python scripts/download_dike_benign.py --count 200

# Verify download
ls data/raw/benign/ | wc -l
```

## 8. Network Lockdown (CRITICAL)

Once all tools and datasets are downloaded, the VM must be isolated.

1. Shut down the VM: `sudo shutdown -h now`
2. In the VirtualBox GUI on the Host:
   - Select the VM -> **Settings** -> **Network**
   - Change Adapter 1 from "NAT" to **"Not attached"**
   - Click OK.
3. Take a snapshot of this clean state:
   - **Machine** -> **Take Snapshot** -> Name it `Clean_State_Ready`.

## 9. Running the Extraction Workflow

Start the VM. It now has zero network access. Malware samples are trapped inside, and only `.pkl` graph files can leave via the shared folder.

```bash
# Inside the VM (No Network)
cd ~/malware-static-analysis
source venv/bin/activate

# Extract CFGs using Angr (Output to shared folder)
python src/decompiler/batch_runner.py \
    --input data/raw/benign \
    --output /shared/results/processed \
    --tools angr \
    --workers 10

# Extract CFGs using Ghidra (Use fewer workers due to memory usage)
python src/decompiler/batch_runner.py \
    --input data/raw/benign \
    --output /shared/results/processed \
    --tools ghidra \
    --workers 4

# Extract CFGs using Radare2
python src/decompiler/batch_runner.py \
    --input data/raw/benign \
    --output /shared/results/processed \
    --tools radare2 \
    --workers 8
```

## 10. Post-Extraction (On the Host Machine)

The extracted graph files will automatically appear on your HPC Host machine in the `~/malware-shared/results/processed/` directory.

You can now use the host machine's resources (including the RTX 5090 GPU) to run the stability analysis and train the Graph Neural Networks (GNNs).

```bash
# On the HPC Host Machine
cd ~/malware-static-analysis

# Run deep stability analysis on the extracted graphs
python src/decompiler/stability_analysis.py \
    --processed ~/malware-shared/results/processed \
    --results-csv ~/malware-shared/results/processed/batch_results.csv \
    --output results/stability_report/

# Proceed to ML Training...
```
