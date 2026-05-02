"""
Topological Feature Extraction from NetworkX Graphs.

Extracts 10 graph-level topological features that capture the structural
properties of malware call graphs / CFGs:

    1. num_nodes          — Number of nodes (functions / basic blocks)
    2. num_edges          — Number of edges (calls / control-flow transitions)
    3. density            — Graph density (edge fill ratio)
    4. avg_degree         — Mean node degree
    5. max_degree         — Maximum node degree (hub detection)
    6. clustering_coefficient — Average clustering coefficient
    7. num_connected_components — Weakly-connected components (directed)
    8. betweenness_centrality_mean — Mean betweenness centrality
    9. degree_assortativity — Degree assortativity coefficient
   10. num_cycles         — Estimated number of independent cycles

Usage:
    from src.features.topological_features import extract_topological_features
    features = extract_topological_features(nx_graph)
"""

import numpy as np
import networkx as nx
import logging

logger = logging.getLogger(__name__)


def extract_topological_features(graph):
    """
    Extract all topological features from a single NetworkX graph.

    Parameters
    ----------
    graph : nx.Graph or nx.DiGraph
        A NetworkX graph (directed or undirected).

    Returns
    -------
    dict
        A dictionary mapping feature names to float values.
        Returns a dict of NaN values if the graph is None or empty.
    """
    feature_names = [
        'num_nodes', 'num_edges', 'density', 'avg_degree', 'max_degree',
        'clustering_coefficient', 'num_connected_components',
        'betweenness_centrality_mean', 'degree_assortativity', 'num_cycles'
    ]

    # Handle None or empty graphs gracefully
    if graph is None or graph.number_of_nodes() == 0:
        return {name: np.nan for name in feature_names}

    features = {}

    # ── 1. Basic counts ──
    features['num_nodes'] = graph.number_of_nodes()
    features['num_edges'] = graph.number_of_edges()

    # ── 2. Density ──
    features['density'] = nx.density(graph)

    # ── 3-4. Degree statistics ──
    degrees = [d for _, d in graph.degree()]
    features['avg_degree'] = float(np.mean(degrees)) if degrees else 0.0
    features['max_degree'] = float(max(degrees)) if degrees else 0.0

    # ── 5. Clustering coefficient ──
    # For directed graphs, convert to undirected for clustering
    try:
        if graph.is_directed():
            undirected = graph.to_undirected()
            features['clustering_coefficient'] = nx.average_clustering(undirected)
        else:
            features['clustering_coefficient'] = nx.average_clustering(graph)
    except Exception:
        features['clustering_coefficient'] = 0.0

    # ── 6. Connected components ──
    try:
        if graph.is_directed():
            features['num_connected_components'] = float(
                nx.number_weakly_connected_components(graph)
            )
        else:
            features['num_connected_components'] = float(
                nx.number_connected_components(graph)
            )
    except Exception:
        features['num_connected_components'] = 1.0

    # ── 7. Betweenness centrality ──
    try:
        # For large graphs, use approximate betweenness with k samples
        n = graph.number_of_nodes()
        if n > 500:
            # Approximate with k=min(100, n) pivot nodes
            k = min(100, n)
            bc = nx.betweenness_centrality(graph, k=k, normalized=True)
        else:
            bc = nx.betweenness_centrality(graph, normalized=True)
        features['betweenness_centrality_mean'] = float(np.mean(list(bc.values())))
    except Exception:
        features['betweenness_centrality_mean'] = 0.0

    # ── 8. Degree assortativity ──
    try:
        features['degree_assortativity'] = float(
            nx.degree_assortativity_coefficient(graph)
        )
    except Exception:
        # Fails when all nodes have the same degree
        features['degree_assortativity'] = 0.0

    # ── 9. Number of independent cycles ──
    # Using the cyclomatic complexity formula: M = E - N + C
    try:
        n_nodes = graph.number_of_nodes()
        n_edges = graph.number_of_edges()
        if graph.is_directed():
            n_comp = nx.number_weakly_connected_components(graph)
        else:
            n_comp = nx.number_connected_components(graph)
        cyclomatic = n_edges - n_nodes + n_comp
        features['num_cycles'] = float(max(cyclomatic, 0))
    except Exception:
        features['num_cycles'] = 0.0

    return features
