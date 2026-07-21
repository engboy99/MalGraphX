"""
Build the balanced, cluster-aware manifest v2
(docs/decompiler_comparison_plan.md §3.3 step 2).

Structural duplicates are found by Weisfeiler-Lehman graph hashing (3
iterations) on each binary's angr FCG — angr is the basis because radare2
collapses packed binaries into tiny unpacker-stub graphs, merging genuinely
different programs. A cluster = all binaries of one family sharing a WL hash,
so clusters are family-pure by construction:
    cluster_id = f"{family}__{wl_hash[:16]}"

Sampling per family (cluster-aware, keep near-duplicate variants but stay
honest): target N = min(cap, smallest family's complete count).
  pass 1: one representative per cluster (maximises structural diversity)
  pass 2: round-robin fill the remaining quota from multi-member clusters.

Run on the Linux box:
    python scripts/build_balanced_manifest.py \
        --raw data/raw/Dataset --processed data/processed --cap 300

Outputs:
    data/processed/balanced_family_manifest_v2.txt   (raw paths; loaders parse family)
    data/processed/cluster_map.csv                   (name,family,cluster_id,wl_hash,cluster_size,selected)
    results/rigor/dataset_stats.json                 (per-family complete/unique/selected/dup + seed)

--mode strict-dedup reproduces the old one-representative-per-cluster set.
A WL-hash cache CSV (default data/processed/wl_hash_cache.csv) makes reruns fast.
"""

import sys
import csv
import json
import pickle
import random
import argparse
from pathlib import Path
from collections import defaultdict

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dataset_common import FAMILIES, find_raw_binaries, missing_combos, pkl_path

WL_ITERATIONS = 3
DEDUP_TOOL = 'angr'
DEDUP_GRAPH = 'fcg'


def load_cache(cache_path):
    cache = {}
    if Path(cache_path).exists():
        with open(cache_path, 'r', newline='') as f:
            for row in csv.DictReader(f):
                cache[row['name']] = row['wl_hash']
    return cache


def save_cache(cache_path, cache):
    with open(cache_path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['name', 'wl_hash'])
        for name, h in sorted(cache.items()):
            w.writerow([name, h])


def wl_hash(processed_dir, name, cache):
    """WL hash of the angr FCG; cached. Returns None if the pickle is unusable."""
    if name in cache:
        return cache[name] or None
    p = pkl_path(processed_dir, DEDUP_TOOL, DEDUP_GRAPH, name)
    try:
        with open(p, 'rb') as f:
            g = pickle.load(f)
        h = nx.weisfeiler_lehman_graph_hash(g, iterations=WL_ITERATIONS)
    except Exception:
        h = ''
    cache[name] = h
    return h or None


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--raw', default='data/raw/Dataset')
    parser.add_argument('--processed', default='data/processed')
    parser.add_argument('--cap', type=int, default=300)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--mode', choices=['cluster-aware', 'strict-dedup'],
                        default='cluster-aware')
    parser.add_argument('--cache', default='data/processed/wl_hash_cache.csv')
    parser.add_argument('--output-manifest',
                        default='data/processed/balanced_family_manifest_v2.txt')
    parser.add_argument('--cluster-map', default='data/processed/cluster_map.csv')
    parser.add_argument('--stats', default='results/rigor/dataset_stats.json')
    args = parser.parse_args()

    rng = random.Random(args.seed)
    cache = load_cache(args.cache)

    print(f'Walking raw corpus {args.raw} ...')
    binaries = find_raw_binaries(args.raw)

    # All-6-complete binaries, grouped per family
    complete = defaultdict(list)   # family -> [(name, path)]
    for name, (path, fam) in binaries.items():
        if not missing_combos(args.processed, name):
            complete[fam].append((name, path))

    # Cluster every complete binary by WL hash of its angr FCG
    # clusters: family -> cluster_id -> [(name, path)]
    clusters = defaultdict(lambda: defaultdict(list))
    wl_by_name = {}
    for fam in FAMILIES:
        for name, path in sorted(complete[fam]):
            h = wl_hash(args.processed, name, cache)
            if h is None:
                h = f'nohash_{name}'  # unusable graph -> its own singleton
            cid = f'{fam}__{h[:16]}'
            wl_by_name[name] = h
            clusters[fam][cid].append((name, path))
    save_cache(args.cache, cache)

    # Target N = min(cap, smallest family's complete count)
    complete_counts = {fam: len(complete[fam]) for fam in FAMILIES}
    smallest = min(complete_counts.values()) if complete_counts else 0
    target = min(args.cap, smallest)
    print(f'\nComplete per family: {complete_counts}')
    print(f'Target N/family = min(cap={args.cap}, smallest={smallest}) = {target}\n')

    selected_names = set()
    stats = {'seed': args.seed, 'mode': args.mode, 'target': target,
             'cap': args.cap, 'dedup_basis': f'{DEDUP_TOOL}_{DEDUP_GRAPH}',
             'wl_iterations': WL_ITERATIONS, 'families': {}}

    for fam in FAMILIES:
        fam_clusters = clusters[fam]
        cluster_ids = sorted(fam_clusters)
        rng.shuffle(cluster_ids)

        # pass 1: one representative (smallest name) per cluster
        reps = []
        for cid in cluster_ids:
            members = sorted(n for n, _ in fam_clusters[cid])
            reps.append((cid, members[0]))

        chosen = []
        if args.mode == 'strict-dedup':
            chosen = [name for _, name in reps][:target]
        else:
            chosen = [name for _, name in reps][:target]
            # pass 2: round-robin fill from remaining cluster members
            if len(chosen) < target:
                remaining = defaultdict(list)
                for cid in cluster_ids:
                    members = sorted(n for n, _ in fam_clusters[cid])
                    for extra in members[1:]:
                        remaining[cid].append(extra)
                pools = [remaining[cid] for cid in cluster_ids if remaining[cid]]
                idx = 0
                while len(chosen) < target and any(pools):
                    pool = pools[idx % len(pools)]
                    if pool:
                        chosen.append(pool.pop(0))
                    pools = [p for p in pools if p]
                    idx += 1

        selected_names.update(chosen)
        n_unique = len(fam_clusters)
        n_complete = complete_counts[fam]
        stats['families'][fam] = {
            'complete': n_complete,
            'unique_structures': n_unique,
            'selected': len(chosen),
            'duplicate_rate': round(1 - n_unique / n_complete, 4) if n_complete else 0.0,
        }
        print(f'  {fam:<11} complete={n_complete:<4} unique={n_unique:<4} '
              f'selected={len(chosen)}')

    # Write manifest (raw paths, family dir embedded so loaders can parse it)
    name_to_path = {name: path for name, (path, _) in binaries.items()}
    Path(args.output_manifest).parent.mkdir(parents=True, exist_ok=True)
    with open(args.output_manifest, 'w') as f:
        for name in sorted(selected_names):
            f.write(name_to_path[name] + '\n')

    # Write cluster_map.csv for ALL complete binaries (the leakage contract)
    Path(args.cluster_map).parent.mkdir(parents=True, exist_ok=True)
    with open(args.cluster_map, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['name', 'family', 'cluster_id', 'wl_hash',
                    'cluster_size', 'selected'])
        for fam in FAMILIES:
            for cid in sorted(clusters[fam]):
                members = clusters[fam][cid]
                size = len(members)
                for name, _ in sorted(members):
                    w.writerow([name, fam, cid, wl_by_name.get(name, ''),
                                size, int(name in selected_names)])

    Path(args.stats).parent.mkdir(parents=True, exist_ok=True)
    stats['total_selected'] = len(selected_names)
    with open(args.stats, 'w') as f:
        json.dump(stats, f, indent=2)

    print(f'\n{len(selected_names)} binaries -> {args.output_manifest}')
    print(f'cluster map -> {args.cluster_map}')
    print(f'stats -> {args.stats}')


if __name__ == '__main__':
    main()
