"""
Generate a fixed manifest from successfully extracted Ghidra FCG graphs.

This ensures all 6 experiments (3 decompilers × 2 graph types)
use the EXACT same set of binaries for a fair comparison.

Usage:
    python scripts/generate_manifest.py

How it works:
    1. Scans data/processed/ghidra_fcg_graphs/ for successful .pkl files
    2. Maps each graph back to its original binary path in data/raw/Dataset/
    3. Selects up to 1000 Benign + 1000 Virus binaries
    4. Writes the manifest to data/processed/balanced_manifest.txt

Output: data/processed/balanced_manifest.txt
"""

import os
import random
from pathlib import Path

random.seed(42)  # Reproducible selection

RAW_DIR = Path('data/raw/Dataset')
GHIDRA_DIR = Path('data/processed/ghidra_fcg_graphs')
OUTPUT = Path('data/processed/balanced_manifest.txt')


def find_all_binaries(directory):
    """Find all PE binaries in a directory (recursively)."""
    skip_ext = {'.txt', '.md', '.csv', '.json', '.yaml', '.yml', '.log',
                '.py', '.sh', '.bat', '.ps1', '.gitignore', '.pkl', '.png',
                '.jpg', '.pdf', '.html', '.css', '.js'}
    binaries = {}
    for root, dirs, files in os.walk(directory):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for fname in files:
            if Path(fname).suffix.lower() not in skip_ext:
                stem = Path(fname).stem
                binaries[stem] = os.path.join(root, fname)
    return binaries


def detect_class(binary_path):
    """Detect benign vs virus from path."""
    rel = Path(binary_path).relative_to(RAW_DIR)
    return rel.parts[0] if len(rel.parts) > 0 else 'Unknown'


def main():
    # Build mapping: binary stem -> full path
    all_binaries = find_all_binaries(RAW_DIR)
    print(f"Total binaries in dataset: {len(all_binaries)}")

    # Find which binaries have successful Ghidra FCG graphs
    ghidra_successes = set()
    for pkl in GHIDRA_DIR.glob('*.pkl'):
        # filename is like: binaryname_run1.pkl
        stem = pkl.name.rsplit('_run', 1)[0]
        ghidra_successes.add(stem)

    print(f"Successful Ghidra FCG graphs: {len(ghidra_successes)}")

    # Map back to binary paths and split by class
    benign = []
    virus = []
    for stem in sorted(ghidra_successes):
        if stem in all_binaries:
            path = all_binaries[stem]
            cls = detect_class(path)
            if cls == 'Benign':
                benign.append(path)
            elif cls == 'Virus':
                virus.append(path)

    print(f"\nGhidra FCG successes by class:")
    print(f"  Benign: {len(benign)}")
    print(f"  Virus:  {len(virus)}")

    # Select up to 1000 of each
    benign_selected = benign[:1000]
    if len(virus) > 1000:
        virus_selected = sorted(random.sample(virus, 1000))
    else:
        virus_selected = virus

    print(f"\nSelected for manifest:")
    print(f"  Benign: {len(benign_selected)}")
    print(f"  Virus:  {len(virus_selected)}")
    print(f"  Total:  {len(benign_selected) + len(virus_selected)}")

    # Write manifest
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT, 'w') as f:
        for path in benign_selected + virus_selected:
            f.write(path + '\n')

    print(f"\nManifest saved to: {OUTPUT}")
    print(f"Commit this file to git for reproducibility!")


if __name__ == '__main__':
    main()
