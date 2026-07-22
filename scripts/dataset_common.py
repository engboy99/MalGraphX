"""
Shared helpers for the balanced-dataset construction scripts
(select_delta_extraction.py, build_balanced_manifest.py).

Keying convention: binaries are keyed on Path(path).stem — batch_runner.py
names pickles '<stem>_run1.pkl' (extension stripped), e.g. raw '8a6d...09.exe'
-> '8a6d...09_run1.pkl'. Multi-dot names keep their inner dots (.stem only
strips the last suffix), matching batch_runner exactly.
"""

import os
from pathlib import Path

FAMILIES = ['Benign', 'Locker', 'Mediyes', 'Winwebsec', 'Zbot', 'Zeroaccess']
TOOLS = ['angr', 'ghidra', 'radare2']
GRAPH_TYPES = ['cfg', 'fcg']
ALL_COMBOS = [(t, g) for t in TOOLS for g in GRAPH_TYPES]

SKIP_EXT = {'.txt', '.md', '.csv', '.json', '.yaml', '.yml', '.log',
            '.py', '.sh', '.bat', '.ps1', '.gitignore', '.pkl', '.png',
            '.jpg', '.pdf', '.html', '.css', '.js'}


def family_from_path(path, raw_root):
    """Family = the directory component under the raw root that names it."""
    parts = Path(path).resolve().parts
    for fam in FAMILIES:
        if fam in parts:
            return fam
    return 'Unknown'


def find_raw_binaries(raw_root):
    """
    Walk the raw dataset, returning {stem: (full_path, family)}.

    Keys are Path(fname).stem to match batch_runner's '<stem>_run1.pkl'
    pickle naming. On duplicate stems, paths containing 'Dataset' win (the
    curated corpus directory) so stray copies elsewhere don't shadow it.
    """
    raw_root = Path(raw_root)
    binaries = {}
    for root, dirs, files in os.walk(raw_root):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for fname in files:
            if Path(fname).suffix.lower() in SKIP_EXT:
                continue
            full = os.path.join(root, fname)
            fam = family_from_path(full, raw_root)
            if fam == 'Unknown':
                continue
            stem = Path(fname).stem
            if stem in binaries and 'Dataset' not in full:
                continue
            binaries[stem] = (full, fam)
    return binaries


def pkl_path(processed_dir, tool, graph_type, name):
    return Path(processed_dir) / f'{tool}_{graph_type}_graphs' / f'{name}_run1.pkl'


def missing_combos(processed_dir, name):
    """List of (tool, graph_type) whose pickle is absent for this binary."""
    return [(t, g) for t, g in ALL_COMBOS
            if not pkl_path(processed_dir, t, g, name).exists()]
