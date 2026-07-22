"""
Torch-free, cluster-aware split utilities.

Implements the leakage-prevention contract from docs/decompiler_comparison_plan.md:
every WL-hash duplicate cluster must land wholly inside one split (or CV fold),
so no model is ever tested on a graph structurally identical to a training graph.

Keying convention: binaries are keyed on Path(line).stem (matches
batch_runner's '<stem>_run1.pkl' pickle naming). Cluster maps come from
scripts/build_balanced_manifest.py (data/processed/cluster_map.csv).

Used by malware_graph_dataset.get_group_aware_loaders, scripts/make_cv_folds.py,
baseline_group_cv.py, and the rigor evaluation scripts.
"""

import csv
import random
from pathlib import Path

FAMILIES = ['Benign', 'Locker', 'Mediyes', 'Winwebsec', 'Zbot', 'Zeroaccess']


def family_of(line):
    """Family from a manifest line (substring match on path components)."""
    for fam in FAMILIES:
        if fam in line:
            return fam
    return 'Unknown'


def read_manifest(manifest_path):
    """Manifest lines (stripped, non-empty), in file order."""
    with open(manifest_path, 'r') as f:
        return [l.strip() for l in f if l.strip()]


def load_cluster_map(cluster_map_path):
    """
    cluster_map.csv -> {binary_name: cluster_id}.

    Expects columns 'name' and 'cluster_id'. Names absent from the map are
    handled downstream as singleton clusters (cluster_for).
    """
    mapping = {}
    with open(cluster_map_path, 'r', newline='') as f:
        for row in csv.DictReader(f):
            mapping[row['name']] = row['cluster_id']
    return mapping


def cluster_for(name, cluster_map):
    """Cluster id for a binary; unmapped names become singleton clusters."""
    return cluster_map.get(name, f'singleton__{name}')


def group_by_cluster(names, cluster_map):
    """{cluster_id: [names]} preserving input order within each cluster."""
    clusters = {}
    for name in names:
        clusters.setdefault(cluster_for(name, cluster_map), []).append(name)
    return clusters


def make_group_aware_split(names, families, cluster_map,
                           train_ratio=0.7, val_ratio=0.15, seed=42):
    """
    Stratified, cluster-aware train/val/test split.

    Per family, whole clusters are assigned greedily to whichever split has
    the largest relative deficit against its target size, after a seeded
    shuffle (largest clusters placed first so they can be balanced around).
    A fix-up pass guarantees every family has at least one cluster in val
    and in test when it has >= 3 clusters.

    Parameters
    ----------
    names : list[str]           binary names (Path(line).stem)
    families : list[str]        family per name (same order)
    cluster_map : dict          name -> cluster_id
    Returns
    -------
    (train_names, val_names, test_names) : three lists of names
    """
    assert len(names) == len(families)
    ratios = {'train': train_ratio, 'val': val_ratio,
              'test': 1.0 - train_ratio - val_ratio}
    rng = random.Random(seed)
    split_names = {'train': [], 'val': [], 'test': []}

    fam_names = {}
    for name, fam in zip(names, families):
        fam_names.setdefault(fam, []).append(name)

    for fam in sorted(fam_names):
        members = fam_names[fam]
        clusters = group_by_cluster(members, cluster_map)
        cluster_items = sorted(clusters.items())  # deterministic base order
        rng.shuffle(cluster_items)
        # Big clusters first so later small ones can rebalance the ratios
        cluster_items.sort(key=lambda kv: -len(kv[1]))

        total = len(members)
        counts = {'train': 0, 'val': 0, 'test': 0}
        assignment = {}
        for cid, cnames in cluster_items:
            # relative deficit = how far below target each split currently is
            deficits = {s: ratios[s] - (counts[s] / total) for s in counts}
            target = max(deficits, key=lambda s: (deficits[s], s))
            assignment[cid] = target
            counts[target] += len(cnames)

        # Fix-up: val and test must each hold >= 1 cluster of this family
        if len(cluster_items) >= 3:
            for needy in ('val', 'test'):
                if not any(s == needy for s in assignment.values()):
                    donor_pool = [cid for cid, s in assignment.items()
                                  if s == 'train']
                    if donor_pool:
                        donor = min(donor_pool, key=lambda c: len(clusters[c]))
                        assignment[donor] = needy
                        counts[needy] += len(clusters[donor])
                        counts['train'] -= len(clusters[donor])

        for cid, split in assignment.items():
            split_names[split].extend(clusters[cid])

    return split_names['train'], split_names['val'], split_names['test']


def dedup_representatives(names, cluster_map):
    """
    One representative per cluster (lexicographically smallest name),
    returned as a set. Used for the dedup-honesty metric views.
    """
    best = {}
    for name in names:
        cid = cluster_for(name, cluster_map)
        if cid not in best or name < best[cid]:
            best[cid] = name
    return set(best.values())


def assert_no_cluster_spans(split_lists, cluster_map, context=''):
    """
    Hard leakage check: no cluster may appear in more than one of the given
    name lists. Raises AssertionError naming the offending cluster.
    """
    seen = {}
    for split_idx, names in enumerate(split_lists):
        for name in names:
            cid = cluster_for(name, cluster_map)
            if cid in seen and seen[cid] != split_idx:
                raise AssertionError(
                    f'Leakage{f" [{context}]" if context else ""}: cluster '
                    f'{cid} spans splits {seen[cid]} and {split_idx}')
            seen[cid] = split_idx
