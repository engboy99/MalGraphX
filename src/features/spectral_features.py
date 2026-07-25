"""
Spectral Feature Extraction from NetworkX Graphs.

Extracts spectral features based on the graph Laplacian:

    1. Top-k Laplacian eigenvalues
    2. Heat Kernel Signature (HKS) at multiple time scales
    3. Wave Kernel Signature (WKS) at multiple energy levels

These features capture global frequency/structural information that
topological features miss — e.g. symmetry, bottlenecks, spectral gaps.

Usage:
    from src.features.spectral_features import extract_spectral_features
    features = extract_spectral_features(nx_graph, num_eigenvalues=20)
"""

import signal
import numpy as np
import networkx as nx
import logging
from scipy.sparse.linalg import eigsh
from scipy.linalg import eigh

logger = logging.getLogger(__name__)

# Graphs larger than this are subsampled before eigendecomposition
# to keep per-graph time under ~5s (CFGs can have 20k+ nodes)
MAX_NODES_SPECTRAL = 2000
SPECTRAL_TIMEOUT_S = 30   # seconds per graph

# Default config values (overridden by config.yaml via pe_feature_pipeline)
DEFAULT_NUM_EIGENVALUES = 20
DEFAULT_HKS_T = [1.0, 5.0, 10.0]
DEFAULT_WKS_E = [1.0, 2.0, 5.0]


def _get_laplacian_eigenvalues(graph, k):
    """
    Compute the smallest k eigenvalues of the normalized graph Laplacian.

    For small graphs (< 2*k nodes), falls back to dense eigendecomposition.
    For large graphs (> MAX_NODES_SPECTRAL), subsamples to keep computation fast.
    Returns a sorted array of k eigenvalues (zero-padded if graph is too small).
    """
    n = graph.number_of_nodes()
    if n == 0:
        return np.zeros(k)

    # Convert directed → undirected for Laplacian computation
    if graph.is_directed():
        graph = graph.to_undirected()

    # Remove self-loops
    graph = graph.copy()
    graph.remove_edges_from(nx.selfloop_edges(graph))

    if graph.number_of_nodes() == 0:
        return np.zeros(k)

    # Subsample large graphs to keep eigendecomposition fast
    if graph.number_of_nodes() > MAX_NODES_SPECTRAL:
        # Keep the largest weakly-connected component, then subsample
        largest_cc = max(nx.connected_components(graph), key=len)
        nodes = list(largest_cc)[:MAX_NODES_SPECTRAL]
        graph = graph.subgraph(nodes).copy()

    n = graph.number_of_nodes()

    try:
        L = nx.normalized_laplacian_matrix(graph).astype(float)

        if n <= 2 * k + 1:
            # Dense computation for small graphs
            eigenvalues = np.sort(np.real(eigh(L.toarray(), eigvals_only=True)))
        else:
            # Sparse computation — smallest k eigenvalues
            eigenvalues = np.sort(np.real(
                eigsh(L, k=min(k, n - 1), which='SM', return_eigenvectors=False)
            ))
    except Exception as e:
        logger.debug(f"Eigenvalue computation failed: {e}")
        return np.zeros(k)

    # Zero-pad if we got fewer than k eigenvalues
    if len(eigenvalues) < k:
        eigenvalues = np.pad(eigenvalues, (0, k - len(eigenvalues)))

    return eigenvalues[:k]


def _heat_kernel_signature(eigenvalues, t_values):
    """
    Compute a Heat Kernel Signature (HKS) summary.

    HKS at time t is defined as: sum_i exp(-t * lambda_i)
    We return the mean HKS across all eigenvalues for each t.

    Parameters
    ----------
    eigenvalues : np.ndarray
        Laplacian eigenvalues.
    t_values : list of float
        Time parameters.

    Returns
    -------
    dict
        Feature dict: {'hks_t1.0': val, 'hks_t5.0': val, ...}
    """
    features = {}
    for t in t_values:
        hks = np.sum(np.exp(-t * eigenvalues))
        features[f'hks_t{t}'] = float(hks)
    return features


def _wave_kernel_signature(eigenvalues, e_values):
    """
    Compute a Wave Kernel Signature (WKS) summary.

    WKS at energy e is defined as: sum_i exp(-(lambda_i - e)^2 / (2 * sigma^2))
    where sigma is estimated from the eigenvalue spread.

    Parameters
    ----------
    eigenvalues : np.ndarray
        Laplacian eigenvalues.
    e_values : list of float
        Energy parameters.

    Returns
    -------
    dict
        Feature dict: {'wks_e1.0': val, 'wks_e2.0': val, ...}
    """
    features = {}

    # Estimate sigma from eigenvalue spread
    eig_range = eigenvalues.max() - eigenvalues.min() if len(eigenvalues) > 1 else 1.0
    sigma = max(eig_range / len(eigenvalues), 1e-6)

    for e in e_values:
        wks = np.sum(np.exp(-((eigenvalues - e) ** 2) / (2 * sigma ** 2)))
        features[f'wks_e{e}'] = float(wks)

    return features


def _timeout_handler(signum, frame):
    raise TimeoutError("Spectral feature extraction timed out")


def extract_spectral_features(graph, num_eigenvalues=None, hks_t=None, wks_e=None):
    """
    Extract all spectral features from a single NetworkX graph.

    Large graphs (>MAX_NODES_SPECTRAL nodes) are subsampled before
    eigendecomposition. A per-call SIGALRM timeout of SPECTRAL_TIMEOUT_S
    guards against edge-case hangs.

    Parameters
    ----------
    graph : nx.Graph or nx.DiGraph
    num_eigenvalues : int, optional  (default 20)
    hks_t : list of float, optional
    wks_e : list of float, optional

    Returns
    -------
    dict  — feature_name → float
    """
    k = num_eigenvalues or DEFAULT_NUM_EIGENVALUES
    t_values = hks_t or DEFAULT_HKS_T
    e_values = wks_e or DEFAULT_WKS_E

    nan_features = {}
    for i in range(k):
        nan_features[f'laplacian_eig_{i}'] = np.nan
    for t in t_values:
        nan_features[f'hks_t{t}'] = np.nan
    for e in e_values:
        nan_features[f'wks_e{e}'] = np.nan

    # Handle None or empty graphs
    if graph is None or graph.number_of_nodes() == 0:
        return nan_features

    try:
        # Set a per-graph SIGALRM timeout (Unix only)
        signal.signal(signal.SIGALRM, _timeout_handler)
        signal.alarm(SPECTRAL_TIMEOUT_S)

        features = {}

        # ── 1. Laplacian eigenvalues ──
        eigenvalues = _get_laplacian_eigenvalues(graph, k)
        for i, ev in enumerate(eigenvalues):
            features[f'laplacian_eig_{i}'] = float(ev)

        # ── 2. Heat Kernel Signature ──
        features.update(_heat_kernel_signature(eigenvalues, t_values))

        # ── 3. Wave Kernel Signature ──
        features.update(_wave_kernel_signature(eigenvalues, e_values))

        signal.alarm(0)   # cancel alarm
        return features

    except (TimeoutError, Exception) as e:
        signal.alarm(0)   # always cancel
        logger.debug(f"Spectral features failed/timed-out (n={graph.number_of_nodes()}): {e}")
        return nan_features
