"""
Unit tests for the O4 pattern-discovery pipeline (plan §7 gate: these must
pass on Windows BEFORE anything runs on the Linux box).

Synthetic graphs only — no torch, no dataset, no pickles from data/. Covers:
planted motifs are detected, the degree-preserving null model rejects
degree-only effects, the pre-registered inclusion rule is enforced, and the
statistics primitives are correct on known inputs.

    pytest tests/test_signatures.py -v          (or)
    python tests/test_signatures.py
"""

import sys
import pickle
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import networkx as nx

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.explainability.pattern_utils import (  # noqa: E402
    MOTIF_KEYS, TRIAD_KEYS, cliffs_delta, holm_correction, one_vs_rest_stats,
    fold_sign_consistency, apply_inclusion_rule, motif_vector, motif_array,
    cosine_sim, null_model_z)
from src.explainability import motif_analysis  # noqa: E402


# ───────────────────── synthetic graph builders ─────────────────────

def star_graph(n_leaves, rng):
    """Directed out-star (center -> leaves) with light edge noise."""
    g = nx.DiGraph()
    center = 'c'
    for i in range(n_leaves):
        g.add_edge(center, f'l{i}')
    for _ in range(2):  # noise so graphs are not all isomorphic
        a, b = rng.choice(n_leaves, 2, replace=False)
        g.add_edge(f'l{a}', f'l{b}')
    return g


def chain_graph(n_nodes, rng):
    """Directed path with one noise edge."""
    g = nx.path_graph(n_nodes, create_using=nx.DiGraph)
    a = int(rng.integers(0, n_nodes - 3))
    g.add_edge(a, int(a + 2))
    return g


def triangle_chain(n_triangles):
    """Directed 3-cycles linked into a chain — far more cycles than a
    degree-matched random graph. (Linked, not disjoint: directed_edge_swap
    rewires along 3-edge paths, so it cannot mix disconnected components.)"""
    g = nx.DiGraph()
    for t in range(n_triangles):
        a, b, c = 3 * t, 3 * t + 1, 3 * t + 2
        g.add_edges_from([(a, b), (b, c), (c, a)])
        if t:
            g.add_edge(3 * (t - 1) + 2, a)
    return g


# ───────────────────── statistics primitives ─────────────────────

def test_cliffs_delta_extremes():
    assert cliffs_delta([5, 6, 7], [1, 2, 3]) == 1.0
    assert cliffs_delta([1, 2, 3], [5, 6, 7]) == -1.0
    assert abs(cliffs_delta([1, 2, 3, 4], [1, 2, 3, 4])) < 1e-9


def test_cliffs_delta_nan_safe():
    assert cliffs_delta([1, np.nan, 3], [0, 0]) == 1.0
    assert np.isnan(cliffs_delta([], [1, 2]))


def test_holm_correction_known_example():
    # sorted p = [.01, .03, .04] -> adjusted [3*.01, 2*.03, max(1*.04, prev)]
    adj = holm_correction([0.01, 0.04, 0.03])
    assert np.allclose(adj, [0.03, 0.06, 0.06])


def test_holm_correction_ignores_nan():
    adj = holm_correction([0.01, np.nan])
    assert adj[0] == 0.01  # m=1: no inflation from the NaN slot
    assert np.isnan(adj[1])


def test_inclusion_rule_enforced():
    df = pd.DataFrame([
        {'delta': 0.50, 'p_holm': 0.01, 'sign_consistent': True},   # passes
        {'delta': 0.20, 'p_holm': 0.01, 'sign_consistent': True},   # weak delta
        {'delta': 0.50, 'p_holm': 0.06, 'sign_consistent': True},   # weak p
        {'delta': 0.50, 'p_holm': 0.01, 'sign_consistent': False},  # sign flips
        {'delta': -0.60, 'p_holm': 0.001, 'sign_consistent': True}, # negative ok
    ])
    out = apply_inclusion_rule(df, min_delta=0.33, alpha=0.05)
    assert out['included'].tolist() == [True, False, False, False, True]


def test_fold_sign_consistency_flags_flips():
    df = pd.DataFrame({
        'name': ['a1', 'a2', 'b1', 'b2'],
        'family': ['A', 'A', 'B', 'B'],
        'steady': [10.0, 10.0, 1.0, 1.0],   # A always higher
        'flippy': [0.0, 10.0, 5.0, 5.0],    # sign depends on which A is seen
    })
    folds = [{'a1', 'b1', 'b2'}, {'a2', 'b1', 'b2'}]
    out = fold_sign_consistency(df, ['steady', 'flippy'], folds,
                                families=['A', 'B'])
    steady = out[(out['family'] == 'A') & (out['feature'] == 'steady')]
    flippy = out[(out['family'] == 'A') & (out['feature'] == 'flippy')]
    assert bool(steady['sign_consistent'].iloc[0]) is True
    assert bool(flippy['sign_consistent'].iloc[0]) is False


# ───────────────────── motif vector correctness ─────────────────────

def test_motif_vector_star():
    g = star_graph(10, np.random.default_rng(0))
    v = motif_vector(g)
    assert set(v) == set(MOTIF_KEYS)
    assert v['high_fanout'] > 0          # the hub
    assert v['leaf_nodes'] > 0.5         # most nodes are leaves
    assert v['triad_021D'] > 0           # out-star triads


def test_motif_vector_chain():
    g = chain_graph(20, np.random.default_rng(0))
    v = motif_vector(g)
    assert v['linear_nodes'] > 0.5
    assert v['high_fanout'] == 0.0


def test_triad_fractions_sum_to_one():
    g = star_graph(8, np.random.default_rng(1))
    v = motif_vector(g)
    assert abs(sum(v[k] for k in TRIAD_KEYS) - 1.0) < 1e-9


def test_self_loops_do_not_break_census():
    g = chain_graph(10, np.random.default_rng(0))
    g.add_edge(3, 3)
    v = motif_vector(g)
    assert v['self_loops'] > 0
    assert abs(sum(v[k] for k in TRIAD_KEYS) - 1.0) < 1e-9


def test_cosine_sim():
    a = np.array([1.0, 0.0])
    assert cosine_sim(a, a) == 1.0
    assert cosine_sim(a, np.array([0.0, 1.0])) == 0.0
    assert cosine_sim(a, np.zeros(2)) == 0.0


# ───────────────── planted-motif discovery (end-to-end P2 logic) ─────────────────

def _synthetic_motif_df(rng, n_per_family=15):
    rows = []
    for i in range(n_per_family):
        v = motif_vector(star_graph(int(rng.integers(8, 25)), rng))
        rows.append({'name': f's{i}', 'family': 'Star', **v})
        v = motif_vector(chain_graph(int(rng.integers(10, 30)), rng))
        rows.append({'name': f'c{i}', 'family': 'Chain', **v})
    return pd.DataFrame(rows)


def test_planted_motifs_are_discovered():
    rng = np.random.default_rng(42)
    df = _synthetic_motif_df(rng)
    fams = ['Star', 'Chain']
    stats = one_vs_rest_stats(df, MOTIF_KEYS, families=fams)

    names = df['name'].tolist()
    folds = [set(rng.choice(names, int(len(names) * 0.8), replace=False))
             for _ in range(5)]
    signs = fold_sign_consistency(df, MOTIF_KEYS, folds, families=fams)
    stats = stats.merge(signs, on=['family', 'feature'])
    stats = apply_inclusion_rule(stats, min_delta=0.33, alpha=0.05)

    star_inc = set(stats[(stats['family'] == 'Star') & stats['included']
                         & (stats['delta'] > 0)]['feature'])
    chain_inc = set(stats[(stats['family'] == 'Chain') & stats['included']
                          & (stats['delta'] > 0)]['feature'])
    assert star_inc & {'high_fanout', 'leaf_nodes', 'triad_021D'}, star_inc
    assert 'linear_nodes' in chain_inc, chain_inc


# ───────────────────── null model behavior ─────────────────────

def test_null_model_rejects_degree_determined_motifs():
    """Edge swaps preserve every in/out degree, so purely degree-determined
    motifs must NOT look structural (z ~ 0) — the size-only rejection."""
    g = nx.gnp_random_graph(30, 0.15, directed=True, seed=7)
    z = null_model_z(g, n_randomizations=10, seed=0)
    assert z is not None
    for motif in ['high_fanout', 'linear_nodes', 'leaf_nodes', 'branch_nodes']:
        assert abs(z[motif]) < 1e-9, (motif, z[motif])


def test_null_model_detects_planted_cycles():
    """Chained 3-cycles are structure beyond the degree profile: the cycle
    triad must sit far above its degree-preserving null (z >= 2)."""
    g = triangle_chain(15)
    z = null_model_z(g, n_randomizations=15, seed=0)
    assert z is not None
    assert z['triad_030C'] >= 2.0, z['triad_030C']


def test_null_model_infeasible_graph_returns_none():
    g = nx.DiGraph()
    g.add_edge('a', 'b')
    assert null_model_z(g) is None


# ───────────────── motif_analysis worker plumbing ─────────────────

def test_vector_job_min_size_exclusion_and_missing():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / 'angr_fcg_graphs'
        folder.mkdir()
        big = star_graph(15, np.random.default_rng(0))     # 16 nodes: kept
        tiny = chain_graph(4, np.random.default_rng(0))    # 4 nodes: excluded
        with open(folder / 'big_run1.pkl', 'wb') as f:
            pickle.dump(big, f)
        with open(folder / 'tiny_run1.pkl', 'wb') as f:
            pickle.dump(tiny, f)

        motif_analysis._init_worker(tmp, 'angr', 'fcg', min_nodes=10,
                                    null_randomizations=5, swap_factor=2.0,
                                    seed=0)
        ok = motif_analysis._vector_job(('big', 'Zbot'))
        excl = motif_analysis._vector_job(('tiny', 'Zbot'))
        miss = motif_analysis._vector_job(('ghost', 'Zbot'))
        assert ok['status'] == 'ok' and ok['high_fanout'] > 0
        assert excl['status'] == 'excluded' and excl['num_nodes'] == 4
        assert miss['status'] == 'missing'


if __name__ == '__main__':
    try:
        import pytest
        sys.exit(pytest.main([__file__, '-v']))
    except ImportError:
        fns = [v for k, v in sorted(globals().items())
               if k.startswith('test_') and callable(v)]
        for fn in fns:
            fn()
            print(f'PASS {fn.__name__}')
        print(f'\n{len(fns)} tests passed')
