"""
Shared statistical helpers for the decompiler-comparison rigor scripts
(docs/decompiler_comparison_plan.md §5). Pure scipy/numpy so they run on any
box; scikit_posthocs is used for Nemenyi only if importable, else an inline
Holm-corrected pairwise Wilcoxon fallback is used.
"""

import itertools
import numpy as np
from scipy import stats


def friedman(blocks_by_group):
    """
    Friedman test across >=3 groups over matched blocks.

    blocks_by_group : dict {group_name: [score per block]} — all equal length,
                      aligned by block index.
    Returns (statistic, p_value) or (None, None) if not enough data.
    """
    groups = list(blocks_by_group)
    if len(groups) < 3:
        return None, None
    arrays = [np.asarray(blocks_by_group[g], dtype=float) for g in groups]
    n = min(len(a) for a in arrays)
    if n < 3:
        return None, None
    arrays = [a[:n] for a in arrays]
    try:
        stat, p = stats.friedmanchisquare(*arrays)
        return float(stat), float(p)
    except Exception:
        return None, None


def average_ranks(blocks_by_group):
    """Mean rank per group (1 = best/highest) over matched blocks."""
    groups = list(blocks_by_group)
    arrays = [np.asarray(blocks_by_group[g], dtype=float) for g in groups]
    n = min(len(a) for a in arrays)
    arrays = [a[:n] for a in arrays]
    mat = np.vstack(arrays).T                      # blocks × groups
    # rank descending (higher score = better = rank 1)
    ranks = np.zeros_like(mat, dtype=float)
    for i, row in enumerate(mat):
        ranks[i] = stats.rankdata(-row)
    return {g: float(ranks[:, j].mean()) for j, g in enumerate(groups)}


def holm_wilcoxon(blocks_by_group):
    """
    Pairwise Wilcoxon signed-rank with Holm correction.
    Returns list of dicts: {pair, statistic, p_raw, p_holm}.
    """
    groups = list(blocks_by_group)
    pairs = list(itertools.combinations(groups, 2))
    raw = []
    for a, b in pairs:
        xa = np.asarray(blocks_by_group[a], dtype=float)
        xb = np.asarray(blocks_by_group[b], dtype=float)
        n = min(len(xa), len(xb))
        xa, xb = xa[:n], xb[:n]
        try:
            if np.allclose(xa, xb):
                stat, p = 0.0, 1.0
            else:
                stat, p = stats.wilcoxon(xa, xb)
        except Exception:
            stat, p = None, 1.0
        raw.append([f'{a}_vs_{b}', stat, float(p)])

    # Holm correction
    order = sorted(range(len(raw)), key=lambda i: raw[i][2])
    m = len(raw)
    holm = [None] * len(raw)
    prev = 0.0
    for rank, idx in enumerate(order):
        adj = min(1.0, (m - rank) * raw[idx][2])
        adj = max(adj, prev)
        holm[idx] = adj
        prev = adj
    return [{'pair': raw[i][0], 'statistic': raw[i][1],
             'p_raw': raw[i][2], 'p_holm': holm[i]} for i in range(len(raw))]


def nemenyi(blocks_by_group):
    """
    Nemenyi post-hoc if scikit_posthocs is available; else None.
    Returns a dict {pair: p_value} or None.
    """
    try:
        import scikit_posthocs as sp
    except Exception:
        return None
    groups = list(blocks_by_group)
    arrays = [np.asarray(blocks_by_group[g], dtype=float) for g in groups]
    n = min(len(a) for a in arrays)
    mat = np.vstack([a[:n] for a in arrays]).T
    pv = sp.posthoc_nemenyi_friedman(mat)
    out = {}
    for i, a in enumerate(groups):
        for j, b in enumerate(groups):
            if i < j:
                out[f'{a}_vs_{b}'] = float(pv.iloc[i, j])
    return out


def cliffs_delta(x, y):
    """Cliff's delta effect size in [-1, 1] (how often x > y minus y > x)."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if len(x) == 0 or len(y) == 0:
        return 0.0
    gt = sum((xi > y).sum() for xi in x)
    lt = sum((xi < y).sum() for xi in x)
    return float((gt - lt) / (len(x) * len(y)))


def bootstrap_ci(values, n_boot=2000, alpha=0.05, seed=42):
    """Bootstrap (1-alpha) CI of the mean."""
    values = np.asarray(values, dtype=float)
    if len(values) == 0:
        return (None, None)
    rng = np.random.default_rng(seed)
    means = [rng.choice(values, len(values), replace=True).mean()
             for _ in range(n_boot)]
    lo = float(np.percentile(means, 100 * alpha / 2))
    hi = float(np.percentile(means, 100 * (1 - alpha / 2)))
    return (lo, hi)
