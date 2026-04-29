import os
import urllib.request
import tarfile
import zipfile
from pathlib import Path
import sys

def download_file(url, dest_path):
    """Downloads a file with a basic progress indicator."""
    if os.path.exists(dest_path):
        print(f"[+] File {dest_path} already exists. Skipping download.")
        return

    print(f"[*] Downloading {url} to {dest_path}...")
    try:
        urllib.request.urlretrieve(url, dest_path, reporthook=progress_bar)
        print(f"\n[+] Successfully downloaded {dest_path}")
    except Exception as e:
        print(f"\n[-] Failed to download {url}: {e}")
        sys.exit(1)

def progress_bar(block_num, block_size, total_size):
    """Simple progress bar for urlretrieve."""
    downloaded = block_num * block_size
    if total_size > 0:
        percent = downloaded * 100 / total_size
        sys.stdout.write(f"\r    Progress: {percent:.1f}% ({downloaded / (1024*1024):.1f} MB / {total_size / (1024*1024):.1f} MB)")
    else:
        sys.stdout.write(f"\r    Downloaded: {downloaded / (1024*1024):.1f} MB")
    sys.stdout.flush()

def extract_archive(file_path, extract_to):
    """Extracts tar.gz or zip files."""
    print(f"[*] Extracting {file_path} to {extract_to}...")
    try:
        if str(file_path).endswith(".tar.gz") or str(file_path).endswith(".tgz"):
            with tarfile.open(file_path, "r:gz") as tar:
                tar.extractall(path=extract_to)
        elif str(file_path).endswith(".zip"):
            with zipfile.ZipFile(file_path, 'r') as zip_ref:
                zip_ref.extractall(extract_to)
        print(f"[+] Extraction complete.")
    except Exception as e:
        print(f"[-] Extraction failed: {e}")

def main():
    # Setup directories
    project_root = Path(__file__).parent.parent
    data_dir = project_root / "data"
    raw_dir = data_dir / "raw"
    malnet_dir = raw_dir / "malnet_tiny"
    
    # Create necessary directories
    malnet_dir.mkdir(parents=True, exist_ok=True)

    print("="*50)
    print("   Malware Analysis - Dataset Downloader")
    print("="*50)

    # 1. Download MalNet-Tiny (Graphs)
    # The official URL for the tiny subset
    malnet_tiny_url = "http://malnet.cc.gatech.edu/graph-data/malnet-graphs-tiny.tar.gz"
    malnet_archive = raw_dir / "malnet-graphs-tiny.tar.gz"
    
    print("\n[1] Preparing MalNet-Tiny Dataset...")
    if not (malnet_dir / "malnet-graphs-tiny").exists():
        download_file(malnet_tiny_url, malnet_archive)
        extract_archive(malnet_archive, malnet_dir)
    else:
        print("[+] MalNet-Tiny is already extracted and ready.")

    print("\n[!] IMPORTANT DATASET NOTES:")
    print("--------------------------------------------------")
    print("1. BODMAS Dataset:")
    print("   The BODMAS dataset requires explicit permission from the authors.")
    print("   Please email the authors via the official repository to get access.")
    print("   Once obtained, place the raw binaries in: data/raw/bodmas/")
    print("\n2. Microsoft BIG 2015:")
    print("   This dataset is hosted on Kaggle.")
    print("   You must accept the competition rules and download it manually from:")
    print("   https://www.kaggle.com/c/malware-classification/data")
    print("   Place the contents in: data/raw/ms_big_2015/")
    print("="*50)

if __name__ == "__main__":
    main()
