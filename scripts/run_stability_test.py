"""
Stability Analysis Test Runner — 50 FCG Graphs (Laptop-Friendly)

Loads 50 randomly sampled FCGs from the common subset (all 3 tools),
computes Level 0–2 stability metrics, and generates a mini-report.

This script works directly with the balanced_fcg_dataset/common/ structure.
No decompilation needed — uses pre-extracted .pkl graphs.

Usage:
    python scripts/run_stability_test.py
    python scripts/run_stability_test.py --n 100
    python scripts/run_stability_test.py --data-dir data/balanced_fcg_dataset/common
"""

import os
import sys
import re
import pickle
import random
import argparse
import itertools
import logging
from pathlib import Path
from collections import Counter

import numpy as np
import pandas as pd
import networkx as nx
from scipy import stats

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

TOOLS = ['angr', 'ghidra', 'radare2']
TOOL_PAIRS = list(itertools.combinations(TOOLS, 2))

# ═══════════════════════════════════════════════
# METRIC FUNCTIONS (from stability_analysis.py)
# ═══════════════════════════════════════════════

def extract_address(node_label):
    """Extract hex address from a node label."""
    matches = re.findall(r'[0-9a-fA-F]{6,}', str(node_label))
    return matches[-1].lower() if matches else None


def jaccard_similarity(set_a, set_b):
    if not set_a and not set_b:
        return 1.0
    intersection = set_a & set_b
    union = set_a | set_b
    return len(intersection) / len(union) if union else 0.0


def address_jaccard(g1, g2):
    """Jaccard similarity on normalized hex addresses (label-invariant)."""
    addrs1 = {extract_address(n) for n in g1.nodes()}
    addrs2 = {extract_address(n) for n in g2.nodes()}
    addrs1.discard(None)
    addrs2.discard(None)
    return jaccard_similarity(addrs1, addrs2)


def degree_wasserstein(g1, g2):
    """Wasserstein distance between degree distributions. Lower = more similar."""
    deg1 = sorted([d for _, d in g1.degree()])
    deg2 = sorted([d for _, d in g2.degree()])
    if not deg1 or not deg2:
        return np.nan
    return stats.wasserstein_distance(deg1, deg2)


def degree_ks_pvalue(g1, g2):
    """KS-test p-value for degree distributions. Higher = more similar."""
    deg1 = sorted([d for _, d in g1.degree()])
    deg2 = sorted([d for _, d in g2.degree()])
    if not deg1 or not deg2:
        return 0.0
    _, p = stats.ks_2samp(deg1, deg2)
    return p


def spectral_distance(g1, g2, k=20):
    """Spectral distance using top-k Laplacian eigenvalues."""
    from scipy.sparse.linalg import eigsh

    def get_eigenvalues(g, k):
        if g.number_of_nodes() < 3:
            return np.zeros(k)
        try:
            ug = g.to_undirected() if g.is_directed() else g
            ug = ug.copy()
            ug.remove_edges_from(nx.selfloop_edges(ug))
            if ug.number_of_nodes() < 3:
                return np.zeros(k)
            L = nx.normalized_laplacian_matrix(ug).astype(float)
            num_k = min(k, ug.number_of_nodes() - 2)
            if num_k < 1:
                return np.zeros(k)
            eigs = eigsh(L, k=num_k, which='SM', return_eigenvectors=False)
            eigs = np.sort(np.real(eigs))
            if len(eigs) < k:
                eigs = np.pad(eigs, (0, k - len(eigs)))
            return eigs[:k]
        except Exception:
            return np.zeros(k)

    e1 = get_eigenvalues(g1, k)
    e2 = get_eigenvalues(g2, k)
    return np.linalg.norm(e1 - e2) / k


def extract_motifs(g):
    """Extract structural motif counts."""
    motifs = {}
    if g.is_directed():
        out_degrees = [d for _, d in g.out_degree()]
        motifs['high_fanout'] = sum(1 for d in out_degrees if d >= 5)
        motifs['linear_nodes'] = sum(1 for n in g.nodes()
                                     if g.in_degree(n) == 1 and g.out_degree(n) == 1)
        motifs['leaf_nodes'] = sum(1 for _, d in g.out_degree() if d == 0)
        motifs['branch_nodes'] = sum(1 for _, d in g.out_degree() if d >= 2)
    else:
        degrees = [d for _, d in g.degree()]
        motifs['high_fanout'] = sum(1 for d in degrees if d >= 5)
        motifs['linear_nodes'] = sum(1 for n in g.nodes() if g.degree(n) == 2)
        motifs['leaf_nodes'] = sum(1 for _, d in g.degree() if d == 1)
        motifs['branch_nodes'] = sum(1 for _, d in g.degree() if d >= 3)

    motifs['self_loops'] = nx.number_of_selfloops(g)

    n, e = g.number_of_nodes(), g.number_of_edges()
    if g.is_directed():
        c = nx.number_weakly_connected_components(g)
    else:
        c = nx.number_connected_components(g)
    motifs['cyclomatic'] = max(e - n + c, 0)

    return motifs


def motif_cosine(g1, g2):
    """Cosine similarity between motif vectors."""
    m1 = extract_motifs(g1)
    m2 = extract_motifs(g2)
    keys = sorted(set(m1.keys()) | set(m2.keys()))
    v1 = np.array([m1.get(k, 0) for k in keys], dtype=float)
    v2 = np.array([m2.get(k, 0) for k in keys], dtype=float)
    norm1, norm2 = np.linalg.norm(v1), np.linalg.norm(v2)
    if norm1 == 0 and norm2 == 0:
        return 1.0
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return float(np.dot(v1, v2) / (norm1 * norm2))


# ═══════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════

def detect_family(manifest_line):
    FAMILIES = ['Benign', 'Locker', 'Mediyes', 'Winwebsec', 'Zbot', 'Zeroaccess']
    for fam in FAMILIES:
        if fam in manifest_line:
            return fam
    return 'Unknown'


def main():
    parser = argparse.ArgumentParser(description='Stability test on N FCG graphs')
    parser.add_argument('--data-dir', default='data/balanced_fcg_dataset/common',
                        help='Path to common/ folder with angr/, ghidra/, radare2/ subfolders')
    parser.add_argument('--manifest', default='data/balanced_fcg_dataset/common_manifest.txt',
                        help='Path to common manifest file')
    parser.add_argument('--n', type=int, default=50,
                        help='Number of graphs to sample (default: 50)')
    parser.add_argument('--output', default='results/stability_test',
                        help='Output directory for report')
    parser.add_argument('--seed', type=int, default=42, help='Random seed')
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    random.seed(args.seed)

    print("=" * 60)
    print("  STABILITY ANALYSIS TEST (Levels 0-2)")
    print("=" * 60)
    print(f"  Data:   {data_dir.resolve()}")
    print(f"  Sample: {args.n} graphs")
    print(f"  Output: {output_dir.resolve()}")
    print()

    # ── Step 1: Find common binaries ──
    logger.info("Step 1: Finding common binaries across all 3 tools...")
    tool_files = {}
    for tool in TOOLS:
        tool_dir = data_dir / tool
        if not tool_dir.exists():
            logger.error(f"  Directory not found: {tool_dir}")
            sys.exit(1)
        files = {f.stem.rsplit('_run', 1)[0]: f for f in tool_dir.glob('*.pkl')}
        tool_files[tool] = files
        logger.info(f"  {tool:10s}: {len(files)} graphs")

    common = set(tool_files['angr'].keys()) & set(tool_files['ghidra'].keys()) & set(tool_files['radare2'].keys())
    logger.info(f"  Common:    {len(common)} binaries")

    # ── Step 2: Sample N binaries ──
    common_list = sorted(common)
    n = min(args.n, len(common_list))
    sampled = random.sample(common_list, n)
    logger.info(f"\nStep 2: Sampled {n} binaries for analysis")

    # Load manifest for family info
    family_map = {}
    if Path(args.manifest).exists():
        with open(args.manifest, 'r') as f:
            for line in f:
                line = line.strip()
                if line:
                    bhash = Path(line).stem
                    family_map[bhash] = detect_family(line)

    sample_families = Counter(family_map.get(b, 'Unknown') for b in sampled)
    logger.info(f"  Family distribution: {dict(sample_families)}")

    # ── Step 3: Load graphs ──
    logger.info(f"\nStep 3: Loading {n * 3} graphs (N x 3 tools)...")
    graphs = {}  # {binary_hash: {tool: nx_graph}}
    for bhash in sampled:
        graphs[bhash] = {}
        for tool in TOOLS:
            pkl_path = tool_files[tool][bhash]
            with open(pkl_path, 'rb') as f:
                graphs[bhash][tool] = pickle.load(f)
    logger.info("  All graphs loaded successfully!")

    # ── Level 1: Per-tool structural metrics ──
    logger.info("\nLevel 1: Computing per-tool structural metrics...")
    metric_rows = []
    for bhash in sampled:
        for tool in TOOLS:
            g = graphs[bhash][tool]
            degrees = [d for _, d in g.degree()]
            metric_rows.append({
                'binary': bhash,
                'tool': tool,
                'family': family_map.get(bhash, 'Unknown'),
                'num_nodes': g.number_of_nodes(),
                'num_edges': g.number_of_edges(),
                'density': nx.density(g),
                'avg_degree': float(np.mean(degrees)) if degrees else 0,
                'max_degree': float(max(degrees)) if degrees else 0,
            })

    metrics_df = pd.DataFrame(metric_rows)
    metrics_df.to_csv(output_dir / 'per_tool_metrics.csv', index=False)

    # Print Level 1 summary
    print("\n" + "=" * 60)
    print("  LEVEL 1: PER-TOOL STRUCTURAL SUMMARY")
    print("=" * 60)
    print(f"\n{'Tool':10s} | {'Avg Nodes':>10s} | {'Avg Edges':>10s} | {'Avg Density':>12s} | {'Avg Degree':>11s}")
    print("-" * 60)
    for tool in TOOLS:
        td = metrics_df[metrics_df['tool'] == tool]
        print(f"{tool:10s} | {td['num_nodes'].mean():10.0f} | {td['num_edges'].mean():10.0f} | "
              f"{td['density'].mean():12.6f} | {td['avg_degree'].mean():11.2f}")

    # ── Level 2: Pairwise similarity ──
    logger.info("\nLevel 2: Computing pairwise similarity metrics...")
    print("\n" + "=" * 60)
    print("  LEVEL 2: PAIRWISE SIMILARITY METRICS")
    print("=" * 60)

    similarity_rows = []
    total_pairs = len(sampled) * len(TOOL_PAIRS)
    done = 0

    for bhash in sampled:
        for tool_a, tool_b in TOOL_PAIRS:
            g_a = graphs[bhash][tool_a]
            g_b = graphs[bhash][tool_b]

            row = {
                'binary': bhash,
                'family': family_map.get(bhash, 'Unknown'),
                'pair': f'{tool_a}_vs_{tool_b}',
                'address_jaccard': address_jaccard(g_a, g_b),
                'degree_wasserstein': degree_wasserstein(g_a, g_b),
                'degree_ks_pvalue': degree_ks_pvalue(g_a, g_b),
                'spectral_distance': spectral_distance(g_a, g_b),
                'motif_cosine': motif_cosine(g_a, g_b),
                'node_count_diff': abs(g_a.number_of_nodes() - g_b.number_of_nodes()),
                'edge_count_diff': abs(g_a.number_of_edges() - g_b.number_of_edges()),
            }
            similarity_rows.append(row)

            done += 1
            if done % 30 == 0:
                logger.info(f"  Progress: {done}/{total_pairs} pairs computed...")

    similarity_df = pd.DataFrame(similarity_rows)
    similarity_df.to_csv(output_dir / 'pairwise_similarity.csv', index=False)

    # Print Level 2 summary
    print(f"\n{'Pair':22s} | {'Addr Jaccard':>12s} | {'Deg EMD':>8s} | {'Spectral':>9s} | {'Motif Cos':>10s} | {'Node Diff':>10s}")
    print("-" * 80)
    for tool_a, tool_b in TOOL_PAIRS:
        pair_name = f'{tool_a}_vs_{tool_b}'
        pd_data = similarity_df[similarity_df['pair'] == pair_name]
        print(f"{pair_name:22s} | "
              f"{pd_data['address_jaccard'].mean():12.4f} | "
              f"{pd_data['degree_wasserstein'].mean():8.2f} | "
              f"{pd_data['spectral_distance'].mean():9.4f} | "
              f"{pd_data['motif_cosine'].mean():10.4f} | "
              f"{pd_data['node_count_diff'].mean():10.0f}")

    # ── Generate markdown report ──
    logger.info("\nGenerating report...")
    report = []
    report.append(f"# Stability Analysis Test Report (N={n})\n")
    report.append(f"**Date:** {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')}\n")
    report.append(f"**Sample size:** {n} binaries from common subset (1,801 total)\n")
    report.append(f"**Family distribution:** {dict(sample_families)}\n")

    report.append("\n## Level 1: Per-Tool Structural Summary\n")
    report.append("| Tool | Avg Nodes | Avg Edges | Avg Density | Avg Degree |")
    report.append("|------|-----------|-----------|-------------|------------|")
    for tool in TOOLS:
        td = metrics_df[metrics_df['tool'] == tool]
        report.append(f"| {tool} | {td['num_nodes'].mean():.0f} | {td['num_edges'].mean():.0f} | "
                      f"{td['density'].mean():.6f} | {td['avg_degree'].mean():.2f} |")

    report.append("\n## Level 2: Pairwise Similarity (Mean across all binaries)\n")
    report.append("| Pair | Addr Jaccard | Degree EMD | Spectral Dist | Motif Cosine | Avg Node Diff |")
    report.append("|------|-------------|-----------|--------------|-------------|--------------|")
    for tool_a, tool_b in TOOL_PAIRS:
        pair_name = f'{tool_a}_vs_{tool_b}'
        pd_data = similarity_df[similarity_df['pair'] == pair_name]
        report.append(f"| {tool_a} vs {tool_b} | "
                      f"{pd_data['address_jaccard'].mean():.4f} | "
                      f"{pd_data['degree_wasserstein'].mean():.2f} | "
                      f"{pd_data['spectral_distance'].mean():.4f} | "
                      f"{pd_data['motif_cosine'].mean():.4f} | "
                      f"{pd_data['node_count_diff'].mean():.0f} |")

    report.append("\n## Metric Interpretation\n")
    report.append("| Metric | Range | What it Means |")
    report.append("|--------|-------|---------------|")
    report.append("| **Address Jaccard** | 0-1 (higher=more similar) | How many functions both tools discovered |")
    report.append("| **Degree EMD** | 0+ (lower=more similar) | Difference in connectivity patterns |")
    report.append("| **Spectral Distance** | 0+ (lower=more similar) | Deep structural shape difference |")
    report.append("| **Motif Cosine** | 0-1 (higher=more similar) | Agreement on control-flow patterns |")
    report.append("| **Node Diff** | 0+ (lower=more similar) | Raw difference in function count |")

    # Per-family breakdown
    if len(sample_families) > 1:
        report.append("\n## Per-Family Breakdown (Address Jaccard)\n")
        report.append("| Family | angr vs ghidra | angr vs radare2 | ghidra vs radare2 |")
        report.append("|--------|---------------|----------------|-------------------|")
        for fam in sorted(sample_families.keys()):
            fam_data = similarity_df[similarity_df['family'] == fam]
            vals = []
            for tool_a, tool_b in TOOL_PAIRS:
                pair_data = fam_data[fam_data['pair'] == f'{tool_a}_vs_{tool_b}']
                if len(pair_data) > 0:
                    vals.append(f"{pair_data['address_jaccard'].mean():.4f}")
                else:
                    vals.append("N/A")
            report.append(f"| {fam} | {vals[0]} | {vals[1]} | {vals[2]} |")

    report_path = output_dir / 'stability_test_report.md'
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(report))

    print("\n" + "=" * 60)
    print("  DONE!")
    print("=" * 60)
    print(f"\n  Report:    {report_path}")
    print(f"  Metrics:   {output_dir / 'per_tool_metrics.csv'}")
    print(f"  Similarity: {output_dir / 'pairwise_similarity.csv'}")
    print()


if __name__ == '__main__':
    main()
