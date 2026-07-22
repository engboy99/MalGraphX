"""
Stability Analysis: Compares graph outputs from Angr, Ghidra, and Radare2.

Computes structural similarity metrics between decompiler outputs for the same
binaries and generates visualizations for the O1 stability report.

Usage:
    python src/decompiler/stability_analysis.py \
        --processed data/processed \
        --results-csv data/processed/batch_results.csv \
        --output results/stability_report/ \
        --graph-type fcg \
        --manifest data/processed/balanced_manifest.txt
"""

import os
import sys
import re
import pickle
import argparse
import itertools
import logging
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend for server/WSL
import matplotlib.pyplot as plt
import seaborn as sns
import networkx as nx
from scipy import stats

# Add project root to path
project_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(project_root))

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

TOOLS = ['angr', 'ghidra', 'radare2']
TOOL_PAIRS = list(itertools.combinations(TOOLS, 2))


# ─────────────────────────────────────────────
# Metric Functions
# ─────────────────────────────────────────────

def jaccard_similarity(set_a, set_b):
    """Compute Jaccard similarity between two sets."""
    if not set_a and not set_b:
        return 1.0
    intersection = set_a & set_b
    union = set_a | set_b
    return len(intersection) / len(union) if union else 0.0


def canonical_node(node_label):
    """
    Canonical cross-decompiler identity for a node.

    The extractors key nodes inconsistently: angr/radare2 CFG nodes are
    integer addresses, ghidra CFG nodes are zero-padded hex strings
    (optionally prefixed with an address space, e.g. 'EXTERNAL:0000002e'),
    and FCG nodes are function names embedding a hex address
    ('FUN_00401000', 'fcn.00401000', 'sub_402c34'). All of these normalize
    to the integer address so the same location matches across tools.
    Labels with no parsable address (imports like 'LoadIconA') fall back
    to the lowercased label string.
    """
    if isinstance(node_label, int):
        return node_label
    s = str(node_label)
    matches = re.findall(r'[0-9a-fA-F]{6,}', s.rsplit(':', 1)[-1])
    if matches:
        return int(matches[-1], 16)
    return s.lower()


def node_address(node_label):
    """Integer address for a node, or None if none is derivable."""
    c = canonical_node(node_label)
    return c if isinstance(c, int) else None


def node_jaccard(g1, g2):
    """Jaccard similarity based on canonical node identities."""
    nodes1 = {canonical_node(n) for n in g1.nodes()}
    nodes2 = {canonical_node(n) for n in g2.nodes()}
    return jaccard_similarity(nodes1, nodes2)


def edge_jaccard(g1, g2):
    """Jaccard similarity based on edges between canonical node identities."""
    edges1 = {(canonical_node(u), canonical_node(v)) for u, v in g1.edges()}
    edges2 = {(canonical_node(u), canonical_node(v)) for u, v in g2.edges()}
    return jaccard_similarity(edges1, edges2)


def address_jaccard(g1, g2):
    """Jaccard similarity restricted to nodes with a derivable address."""
    addrs1 = {node_address(n) for n in g1.nodes()}
    addrs2 = {node_address(n) for n in g2.nodes()}
    addrs1.discard(None)
    addrs2.discard(None)
    return jaccard_similarity(addrs1, addrs2)


def approximate_ged(g1, g2, max_nodes=200):
    """
    Approximated Graph Edit Distance.
    For large graphs, we subsample to keep computation tractable.
    Returns a normalized distance in [0, 1].
    """
    # If graphs are too large, subsample
    if g1.number_of_nodes() > max_nodes:
        nodes = list(g1.nodes())[:max_nodes]
        g1 = g1.subgraph(nodes).copy()
    if g2.number_of_nodes() > max_nodes:
        nodes = list(g2.nodes())[:max_nodes]
        g2 = g2.subgraph(nodes).copy()

    try:
        # Use networkx's optimize_graph_edit_distance for an approximation
        for ged in nx.optimize_graph_edit_distance(g1, g2):
            # Return after first (best) approximation
            max_size = max(g1.number_of_nodes() + g1.number_of_edges(),
                          g2.number_of_nodes() + g2.number_of_edges(), 1)
            return ged / max_size  # Normalize
    except Exception:
        pass

    # Fallback: simple structural distance
    node_diff = abs(g1.number_of_nodes() - g2.number_of_nodes())
    edge_diff = abs(g1.number_of_edges() - g2.number_of_edges())
    max_size = max(g1.number_of_nodes() + g1.number_of_edges(),
                   g2.number_of_nodes() + g2.number_of_edges(), 1)
    return (node_diff + edge_diff) / max_size


def degree_distribution_similarity(g1, g2):
    """Compare degree distributions using KS-test. Returns p-value (higher = more similar)."""
    deg1 = sorted([d for _, d in g1.degree()])
    deg2 = sorted([d for _, d in g2.degree()])
    if not deg1 or not deg2:
        return 0.0
    _, p_value = stats.ks_2samp(deg1, deg2)
    return p_value


def degree_wasserstein_distance(g1, g2):
    """Wasserstein (Earth Mover's) distance between degree distributions. Lower = more similar."""
    deg1 = sorted([d for _, d in g1.degree()])
    deg2 = sorted([d for _, d in g2.degree()])
    if not deg1 or not deg2:
        return np.nan
    return stats.wasserstein_distance(deg1, deg2)


def spectral_distance(g1, g2, k=20):
    """Spectral distance using top-k Laplacian eigenvalues. Lower = more similar.
    Graphs with >2000 nodes are subsampled to keep computation fast."""
    from scipy.sparse.linalg import eigsh
    from scipy.sparse import csr_matrix

    MAX_NODES = 2000

    def get_eigenvalues(g, k):
        if g.number_of_nodes() < 3:
            return np.zeros(k)
        g_work = g.to_undirected() if g.is_directed() else g
        # Subsample large graphs
        if g_work.number_of_nodes() > MAX_NODES:
            largest_cc = max(nx.connected_components(g_work), key=len)
            nodes = list(largest_cc)[:MAX_NODES]
            g_work = g_work.subgraph(nodes).copy()
        try:
            L = nx.normalized_laplacian_matrix(g_work).astype(float)
            num_k = min(k, g_work.number_of_nodes() - 2)
            if num_k < 1:
                return np.zeros(k)
            eigenvalues = eigsh(L, k=num_k, which='SM', return_eigenvectors=False)
            eigenvalues = np.sort(np.real(eigenvalues))
            if len(eigenvalues) < k:
                eigenvalues = np.pad(eigenvalues, (0, k - len(eigenvalues)))
            return eigenvalues
        except Exception:
            return np.zeros(k)

    eig1 = get_eigenvalues(g1, k)
    eig2 = get_eigenvalues(g2, k)
    return np.linalg.norm(eig1 - eig2) / k


def extract_motif_features(g):
    """Extract structural motif counts from a graph."""
    motifs = {}

    # 1. High-fanout nodes (out-degree >= 5)
    if g.is_directed():
        out_degrees = [d for _, d in g.out_degree()]
        motifs['high_fanout'] = sum(1 for d in out_degrees if d >= 5)
    else:
        degrees = [d for _, d in g.degree()]
        motifs['high_fanout'] = sum(1 for d in degrees if d >= 5)

    # 2. Linear chains (nodes with in-degree=1, out-degree=1)
    if g.is_directed():
        motifs['linear_nodes'] = sum(
            1 for n in g.nodes()
            if g.in_degree(n) == 1 and g.out_degree(n) == 1
        )
    else:
        motifs['linear_nodes'] = sum(
            1 for n in g.nodes() if g.degree(n) == 2
        )

    # 3. Leaf nodes (out-degree = 0 for directed)
    if g.is_directed():
        motifs['leaf_nodes'] = sum(1 for _, d in g.out_degree() if d == 0)
    else:
        motifs['leaf_nodes'] = sum(1 for _, d in g.degree() if d == 1)

    # 4. Self-loops
    motifs['self_loops'] = nx.number_of_selfloops(g)

    # 5. Cyclomatic complexity (E - N + C)
    n, e = g.number_of_nodes(), g.number_of_edges()
    if g.is_directed():
        c = nx.number_weakly_connected_components(g)
    else:
        c = nx.number_connected_components(g)
    motifs['cyclomatic'] = max(e - n + c, 0)

    # 6. Diamond patterns (node with out-degree >= 2)
    if g.is_directed():
        motifs['branch_nodes'] = sum(1 for _, d in g.out_degree() if d >= 2)
    else:
        motifs['branch_nodes'] = sum(1 for _, d in g.degree() if d >= 3)

    return motifs


def motif_cosine_similarity(g1, g2):
    """Cosine similarity between motif feature vectors. Higher = more similar."""
    from sklearn.metrics.pairwise import cosine_similarity as cos_sim

    m1 = extract_motif_features(g1)
    m2 = extract_motif_features(g2)

    keys = sorted(set(m1.keys()) | set(m2.keys()))
    v1 = np.array([m1.get(k, 0) for k in keys], dtype=float).reshape(1, -1)
    v2 = np.array([m2.get(k, 0) for k in keys], dtype=float).reshape(1, -1)

    # Handle zero vectors
    if np.linalg.norm(v1) == 0 and np.linalg.norm(v2) == 0:
        return 1.0
    if np.linalg.norm(v1) == 0 or np.linalg.norm(v2) == 0:
        return 0.0

    return float(cos_sim(v1, v2)[0, 0])


def detect_family(binary_name, manifest_path=None):
    """Detect the malware family from the manifest path entries."""
    FAMILIES = {'Benign': 'Benign', 'Locker': 'Locker', 'Mediyes': 'Mediyes',
                'Winwebsec': 'Winwebsec', 'Zbot': 'Zbot', 'Zeroaccess': 'Zeroaccess'}
    # This will be populated by the caller from manifest paths
    return 'Unknown'


def compute_graph_metrics(graph):
    """Compute basic structural metrics for a single graph."""
    if graph is None or graph.number_of_nodes() == 0:
        return {}

    metrics = {
        'num_nodes': graph.number_of_nodes(),
        'num_edges': graph.number_of_edges(),
        'density': nx.density(graph),
    }

    # Average degree
    degrees = [d for _, d in graph.degree()]
    metrics['avg_degree'] = np.mean(degrees) if degrees else 0
    metrics['max_degree'] = max(degrees) if degrees else 0

    # Connected components (for directed graphs use weakly connected)
    if graph.is_directed():
        metrics['num_components'] = nx.number_weakly_connected_components(graph)
    else:
        metrics['num_components'] = nx.number_connected_components(graph)

    return metrics


# ─────────────────────────────────────────────
# Data Loading
# ─────────────────────────────────────────────

def load_graphs(processed_dir, graph_type='fcg', manifest_path=None):
    """
    Load all extracted graphs from pickle files.
    Returns:
        graphs: {binary_name: {tool_name: {run_idx: networkx_graph}}}
        family_map: {binary_name: family_name}
    """
    graphs = {}
    family_map = {}

    # Build allowed set and family map from manifest
    allowed_binaries = None
    if manifest_path and Path(manifest_path).exists():
        with open(manifest_path, 'r') as f:
            manifest_lines = [line.strip() for line in f if line.strip()]
        allowed_binaries = set()
        FAMILIES = {'Benign', 'Locker', 'Mediyes', 'Winwebsec', 'Zbot', 'Zeroaccess'}
        for line in manifest_lines:
            bname = Path(line).stem  # .stem matches batch_runner's '<stem>_run1.pkl'
            allowed_binaries.add(bname)
            for fam in FAMILIES:
                if fam in line:
                    family_map[bname] = fam
                    break
            else:
                family_map[bname] = 'Unknown'

    for tool in TOOLS:
        folder_name = f'{tool}_{graph_type}_graphs'
        tool_dir = Path(processed_dir) / folder_name
        if not tool_dir.exists():
            logger.warning(f"Directory not found: {tool_dir}")
            continue

        count = 0
        for pkl_file in tool_dir.glob('*.pkl'):
            stem = pkl_file.stem
            parts = stem.rsplit('_run', 1)
            binary_name = parts[0]
            run_idx = int(parts[1]) if len(parts) > 1 else 1

            if allowed_binaries and binary_name not in allowed_binaries:
                continue

            with open(pkl_file, 'rb') as f:
                graph = pickle.load(f)

            if binary_name not in graphs:
                graphs[binary_name] = {}
            if tool not in graphs[binary_name]:
                graphs[binary_name][tool] = {}
            graphs[binary_name][tool][run_idx] = graph
            count += 1

        logger.info(f"  Loaded {count} {graph_type.upper()} graphs from {tool}")

    return graphs, family_map


# ─────────────────────────────────────────────
# Analysis
# ─────────────────────────────────────────────

# Worker state for the multiprocessing pool. Populated in the parent before
# the pool is forked; children inherit it copy-on-write (Linux fork start
# method), so the loaded graphs are never re-pickled to workers.
_PAR = {'graphs': None, 'family_map': None}


def _per_binary_rows(binary):
    """Per-tool metric rows + pairwise similarity rows for one binary."""
    graphs = _PAR['graphs']
    family_map = _PAR['family_map']
    metric_rows = []
    similarity_rows = []

    for tool in TOOLS:
        if 1 not in graphs[binary][tool]:
            continue
        g = graphs[binary][tool][1]
        metrics = compute_graph_metrics(g)
        metrics['binary'] = binary
        metrics['tool'] = tool
        metric_rows.append(metrics)

    for tool_a, tool_b in TOOL_PAIRS:
        if 1 not in graphs[binary][tool_a] or 1 not in graphs[binary][tool_b]:
            continue
        g_a = graphs[binary][tool_a][1]
        g_b = graphs[binary][tool_b][1]
        similarity_rows.append({
            'binary': binary,
            'family': family_map.get(binary, 'Unknown'),
            'pair': f'{tool_a}_vs_{tool_b}',
            'node_jaccard': node_jaccard(g_a, g_b),
            'address_jaccard': address_jaccard(g_a, g_b),
            'edge_jaccard': edge_jaccard(g_a, g_b),
            'node_count_diff': abs(g_a.number_of_nodes() - g_b.number_of_nodes()),
            'edge_count_diff': abs(g_a.number_of_edges() - g_b.number_of_edges()),
            'degree_dist_ks_pvalue': degree_distribution_similarity(g_a, g_b),
            'degree_wasserstein': degree_wasserstein_distance(g_a, g_b),
            'spectral_distance': spectral_distance(g_a, g_b),
            'motif_cosine_sim': motif_cosine_similarity(g_a, g_b),
        })

    return metric_rows, similarity_rows


def run_stability_analysis(processed_dir, batch_csv_path, output_dir, graph_type='fcg', manifest_path=None,
                           workers=1):
    """Main analysis pipeline."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Load graphs
    logger.info(f"Loading {graph_type.upper()} graphs...")
    graphs, family_map = load_graphs(processed_dir, graph_type, manifest_path)

    if not graphs:
        logger.error("No graphs found. Run batch_runner.py first.")
        return

    # Filter to binaries that have graphs from all 3 tools
    common_binaries = [
        name for name, tool_graphs in graphs.items()
        if all(t in tool_graphs for t in TOOLS)
    ]
    logger.info(f"Found {len(common_binaries)} binaries with graphs from all 3 tools.")

    if not common_binaries:
        logger.error("No binaries have graphs from all 3 tools. Cannot compare.")
        return

    # ── 1+2. Per-tool structural metrics + pairwise similarity (per binary) ──
    logger.info(f"Computing per-tool and pairwise metrics ({workers} worker(s))...")
    _PAR['graphs'] = graphs
    _PAR['family_map'] = family_map
    if workers > 1:
        import multiprocessing as mp
        with mp.get_context('fork').Pool(workers) as pool:
            results = pool.map(_per_binary_rows, common_binaries, chunksize=8)
    else:
        results = [_per_binary_rows(b) for b in common_binaries]

    metric_rows = [r for mr, _ in results for r in mr]
    similarity_rows = [r for _, sr in results for r in sr]

    metrics_df = pd.DataFrame(metric_rows)
    metrics_df.to_csv(output_dir / 'per_tool_metrics.csv', index=False)

    similarity_df = pd.DataFrame(similarity_rows)
    similarity_df.to_csv(output_dir / 'pairwise_similarity.csv', index=False)

    # ── 2.5 Intra-tool consistency (New) ──
    logger.info("Computing intra-tool consistency metrics...")
    consistency_rows = []
    for binary in common_binaries:
        for tool in TOOLS:
            runs = sorted(graphs[binary][tool].keys())
            if len(runs) > 1:
                # Compare pairs of runs (e.g., 1 vs 2, 2 vs 3...)
                for i in range(len(runs) - 1):
                    run_a = runs[i]
                    run_b = runs[i+1]
                    g_a = graphs[binary][tool][run_a]
                    g_b = graphs[binary][tool][run_b]
                    
                    row = {
                        'binary': binary,
                        'tool': tool,
                        'pair': f'run{run_a}_vs_run{run_b}',
                        'node_jaccard': node_jaccard(g_a, g_b),
                        'edge_jaccard': edge_jaccard(g_a, g_b),
                        'node_count_diff': abs(g_a.number_of_nodes() - g_b.number_of_nodes()),
                        'edge_count_diff': abs(g_a.number_of_edges() - g_b.number_of_edges()),
                    }
                    consistency_rows.append(row)
    
    if consistency_rows:
        consistency_df = pd.DataFrame(consistency_rows)
        consistency_df.to_csv(output_dir / 'intra_tool_consistency.csv', index=False)
    else:
        consistency_df = None

    # ── 3. Load timing data from batch results ──
    timing_df = None
    if batch_csv_path and Path(batch_csv_path).exists():
        logger.info("Loading batch timing data...")
        timing_df = pd.read_csv(batch_csv_path)

    # ── 4. Generate Visualizations ──
    logger.info("Generating visualizations...")

    # Set style
    sns.set_theme(style='whitegrid', font_scale=1.2)

    # ── Plot 1: Node count box plot per tool ──
    fig, ax = plt.subplots(figsize=(8, 5))
    sns.boxplot(data=metrics_df, x='tool', y='num_nodes', palette='Set2', ax=ax)
    ax.set_title('Node Count Distribution by Decompiler')
    ax.set_xlabel('Decompiler')
    ax.set_ylabel('Number of Nodes')
    fig.tight_layout()
    fig.savefig(output_dir / 'boxplot_node_counts.png', dpi=150)
    plt.close(fig)

    # ── Plot 2: Edge count box plot per tool ──
    fig, ax = plt.subplots(figsize=(8, 5))
    sns.boxplot(data=metrics_df, x='tool', y='num_edges', palette='Set2', ax=ax)
    ax.set_title('Edge Count Distribution by Decompiler')
    ax.set_xlabel('Decompiler')
    ax.set_ylabel('Number of Edges')
    fig.tight_layout()
    fig.savefig(output_dir / 'boxplot_edge_counts.png', dpi=150)
    plt.close(fig)

    # ── Plot 3: Jaccard similarity heatmap ──
    jaccard_matrix = pd.DataFrame(
        np.ones((len(TOOLS), len(TOOLS))),
        index=TOOLS, columns=TOOLS
    )
    for tool_a, tool_b in TOOL_PAIRS:
        pair_data = similarity_df[similarity_df['pair'] == f'{tool_a}_vs_{tool_b}']
        mean_jaccard = pair_data['node_jaccard'].mean()
        jaccard_matrix.loc[tool_a, tool_b] = mean_jaccard
        jaccard_matrix.loc[tool_b, tool_a] = mean_jaccard

    fig, ax = plt.subplots(figsize=(7, 5))
    sns.heatmap(jaccard_matrix, annot=True, fmt='.3f', cmap='YlOrRd',
                vmin=0, vmax=1, square=True, ax=ax)
    ax.set_title('Mean Node Jaccard Similarity Between Decompilers')
    fig.tight_layout()
    fig.savefig(output_dir / 'heatmap_jaccard.png', dpi=150)
    plt.close(fig)

    # ── Plot 4: Execution time comparison ──
    if timing_df is not None and 'time_seconds' in timing_df.columns:
        fig, ax = plt.subplots(figsize=(8, 5))
        sns.boxplot(data=timing_df, x='tool', y='time_seconds', palette='Set3', ax=ax)
        ax.set_title('Extraction Time Distribution by Decompiler')
        ax.set_xlabel('Decompiler')
        ax.set_ylabel('Time (seconds)')
        fig.tight_layout()
        fig.savefig(output_dir / 'boxplot_extraction_time.png', dpi=150)
        plt.close(fig)

    # ── Plot 5: Failure rate bar chart ──
    if timing_df is not None:
        failure_rates = timing_df.groupby('tool').apply(
            lambda x: (x['status'] != 'SUCCESS').sum() / len(x) * 100
        ).reset_index()
        failure_rates.columns = ['tool', 'failure_rate']

        fig, ax = plt.subplots(figsize=(7, 5))
        sns.barplot(data=failure_rates, x='tool', y='failure_rate', palette='Reds_d', ax=ax)
        ax.set_title('Failure Rate by Decompiler')
        ax.set_xlabel('Decompiler')
        ax.set_ylabel('Failure Rate (%)')
        ax.set_ylim(0, max(failure_rates['failure_rate'].max() * 1.5, 10))
        fig.tight_layout()
        fig.savefig(output_dir / 'barplot_failure_rate.png', dpi=150)
        plt.close(fig)

    # ── Plot 6: Per-family Jaccard heatmap ──
    if 'family' in similarity_df.columns:
        families = sorted(similarity_df['family'].unique())
        for pair_name in [f'{a}_vs_{b}' for a, b in TOOL_PAIRS]:
            pair_data = similarity_df[similarity_df['pair'] == pair_name]
            family_means = pair_data.groupby('family')['node_jaccard'].mean()
            if len(family_means) > 1:
                fig, ax = plt.subplots(figsize=(8, 4))
                family_means.plot(kind='bar', ax=ax, color=sns.color_palette('Set2', len(family_means)))
                ax.set_title(f'Node Jaccard by Family: {pair_name}')
                ax.set_ylabel('Mean Node Jaccard')
                ax.set_ylim(0, 1)
                ax.set_xticklabels(ax.get_xticklabels(), rotation=45, ha='right')
                fig.tight_layout()
                fig.savefig(output_dir / f'barplot_jaccard_family_{pair_name}.png', dpi=150)
                plt.close(fig)

    # ── 5. Generate Summary Report ──
    logger.info("Generating summary report...")
    report_lines = []
    report_lines.append(f"# O1: Decompiler Stability Report ({graph_type.upper()})\n")
    report_lines.append(f"**Binaries analyzed:** {len(common_binaries)}\n")
    report_lines.append(f"**Graph type:** {graph_type.upper()}\n")

    # Family distribution
    if family_map:
        report_lines.append("\n## Dataset Composition\n")
        report_lines.append("| Family | Count |")
        report_lines.append("|--------|-------| ")
        from collections import Counter
        fam_counts = Counter(family_map.get(b, 'Unknown') for b in common_binaries)
        for fam, cnt in sorted(fam_counts.items()):
            report_lines.append(f"| {fam} | {cnt} |")

    report_lines.append("\n## Per-Tool Summary\n")
    report_lines.append("| Tool | Avg Nodes | Avg Edges | Avg Density | Avg Degree |")
    report_lines.append("|------|-----------|-----------|-------------|------------|")

    for tool in TOOLS:
        tool_data = metrics_df[metrics_df['tool'] == tool]
        report_lines.append(
            f"| {tool} | {tool_data['num_nodes'].mean():.0f} | "
            f"{tool_data['num_edges'].mean():.0f} | "
            f"{tool_data['density'].mean():.4f} | "
            f"{tool_data['avg_degree'].mean():.2f} |"
        )

    report_lines.append("\n## Pairwise Similarity (Inter-tool)\n")
    report_lines.append("| Pair | Addr Jaccard | Degree EMD ↓ | Spectral Dist ↓ | Motif Cosine ↑ | Node Diff |")
    report_lines.append("|------|-------------|-------------|----------------|---------------|-----------|")

    for tool_a, tool_b in TOOL_PAIRS:
        pair_data = similarity_df[similarity_df['pair'] == f'{tool_a}_vs_{tool_b}']
        report_lines.append(
            f"| {tool_a} vs {tool_b} | "
            f"{pair_data['address_jaccard'].mean():.3f} | "
            f"{pair_data['degree_wasserstein'].mean():.2f} | "
            f"{pair_data['spectral_distance'].mean():.4f} | "
            f"{pair_data['motif_cosine_sim'].mean():.3f} | "
            f"{pair_data['node_count_diff'].mean():.0f} |"
        )

    # Per-family breakdown
    if 'family' in similarity_df.columns:
        report_lines.append("\n## Per-Family Pairwise Similarity\n")
        for tool_a, tool_b in TOOL_PAIRS:
            pair_data = similarity_df[similarity_df['pair'] == f'{tool_a}_vs_{tool_b}']
            report_lines.append(f"\n### {tool_a} vs {tool_b}\n")
            report_lines.append("| Family | Address Jaccard | Node Jaccard | Edge Jaccard | Count |")
            report_lines.append("|--------|----------------|--------------|--------------|-------|")
            for fam in sorted(pair_data['family'].unique()):
                fam_data = pair_data[pair_data['family'] == fam]
                report_lines.append(
                    f"| {fam} | {fam_data['address_jaccard'].mean():.3f} | "
                    f"{fam_data['node_jaccard'].mean():.3f} | "
                    f"{fam_data['edge_jaccard'].mean():.3f} | {len(fam_data)} |"
                )

    if consistency_df is not None and not consistency_df.empty:
        report_lines.append("\n## Intra-tool Consistency (Repeated Runs)\n")
        report_lines.append("| Tool | Mean Node Jaccard | Mean Edge Jaccard | Mean Node Diff | Mean Edge Diff |")
        report_lines.append("|------|-------------------|-------------------|----------------|----------------|")
        for tool in TOOLS:
            tool_data = consistency_df[consistency_df['tool'] == tool]
            if not tool_data.empty:
                report_lines.append(
                    f"| {tool} | "
                    f"{tool_data['node_jaccard'].mean():.3f} | "
                    f"{tool_data['edge_jaccard'].mean():.3f} | "
                    f"{tool_data['node_count_diff'].mean():.0f} | "
                    f"{tool_data['edge_count_diff'].mean():.0f} |"
                )

    if timing_df is not None:
        report_lines.append("\n## Execution Time\n")
        report_lines.append("| Tool | Mean Time (s) | Median Time (s) | Failure Rate |")
        report_lines.append("|------|---------------|-----------------|--------------|")

        for tool in TOOLS:
            tool_data = timing_df[timing_df['tool'] == tool]
            successes = tool_data[tool_data['status'] == 'SUCCESS']
            failures = len(tool_data) - len(successes)
            failure_pct = failures / len(tool_data) * 100 if len(tool_data) > 0 else 0
            report_lines.append(
                f"| {tool} | {successes['time_seconds'].mean():.1f} | "
                f"{successes['time_seconds'].median():.1f} | "
                f"{failure_pct:.1f}% |"
            )

    report_lines.append("\n## Recommendation\n")
    report_lines.append("> Based on the analysis above, the recommended decompiler for this pipeline is: **[TO BE FILLED BASED ON RESULTS]**\n")

    report_path = output_dir / 'stability_report.md'
    with open(report_path, 'w') as f:
        f.write('\n'.join(report_lines))

    logger.info(f"Report saved to: {report_path}")
    logger.info(f"All plots saved to: {output_dir}")
    logger.info("Stability analysis complete!")


def main():
    parser = argparse.ArgumentParser(description='Decompiler stability analysis')
    parser.add_argument('--processed', '-p', default='data/processed',
                        help='Directory containing extracted graph pickles')
    parser.add_argument('--results-csv', '-r', default='data/processed/batch_results.csv',
                        help='Path to batch_results.csv from batch_runner.py')
    parser.add_argument('--output', '-o', default='results/stability_report',
                        help='Output directory for report and plots')
    parser.add_argument('--graph-type', '-g', default='fcg', choices=['fcg', 'cfg'],
                        help='Graph type to analyze: fcg or cfg')
    parser.add_argument('--manifest', '-m', default=None,
                        help='Path to manifest file to filter binaries')
    parser.add_argument('--workers', '-w', type=int, default=1,
                        help='Parallel workers for the per-binary metric loops')

    args = parser.parse_args()
    run_stability_analysis(args.processed, args.results_csv, args.output,
                           args.graph_type, args.manifest, workers=args.workers)


if __name__ == '__main__':
    main()
