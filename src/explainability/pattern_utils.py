"""
Shared utilities for the O4 family pattern-discovery pipeline
(docs/family_pattern_discovery_plan.md).

Provides the statistical engine (Cliff's delta, Mann-Whitney + Holm, the
pre-registered inclusion rule), the 22-dim motif vector (6 base motifs +
16-triad census), the degree-preserving null model, split/fold discipline
helpers, and run-meta stamping. Pure numpy/scipy/networkx — importable on
Windows without torch or any dataset present, so tests/test_signatures.py
can exercise every rule on synthetic graphs.

Split discipline (docs/family_pattern_discovery_plan.md §3):
  - Discovery (P1/P2 statistics) runs on the TRAIN portion of the canonical
    group-aware 70/15/15 split (seed 42) — the same split GNN training used.
    The 15% test portion stays untouched until validate_signatures.py.
  - Fold-wise sign consistency / importance variance uses the shared
    cv_fold_assignments.csv training sets INTERSECTED with the discovery
    pool, so no fold statistic ever sees a test-split binary.
  - All frequency/effect statistics run on WL-cluster representatives
    (one binary per cluster); full-set values are reported as a
    sensitivity check, never as the headline.
"""

import sys
import json
import pickle
import logging
import subprocess
from datetime import datetime
from pathlib import Path
from collections import OrderedDict

import numpy as np
import pandas as pd
import networkx as nx
from scipy import stats as sps

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.models.split_utils import (  # noqa: E402
    FAMILIES, read_manifest, family_of, load_cluster_map, cluster_for,
    make_group_aware_split, dedup_representatives, assert_no_cluster_spans)

logger = logging.getLogger(__name__)

TOOLS = ['angr', 'ghidra', 'radare2']

# 16 directed-triad isomorphism classes (networkx triadic_census keys).
TRIAD_TYPES = ['003', '012', '102', '021D', '021U', '021C', '111D', '111U',
               '030T', '030C', '201', '120D', '120U', '120C', '210', '300']
TRIAD_KEYS = [f'triad_{t}' for t in TRIAD_TYPES]

# 6 base motif counts from the O1 stability pipeline, normalized by node count.
MOTIF_BASE_KEYS = ['high_fanout', 'linear_nodes', 'leaf_nodes',
                   'self_loops', 'cyclomatic', 'branch_nodes']
MOTIF_KEYS = MOTIF_BASE_KEYS + TRIAD_KEYS  # 22 dims total

# Pre-registered thresholds (§4 inclusion rule, §5 validation). config.yaml
# explainability.* values override these when present.
DEFAULTS = {
    'min_delta': 0.33,        # medium Cliff's delta
    'alpha': 0.05,            # Holm-corrected significance level
    'min_nodes': 10,          # radare2 stub-graph exclusion floor (§3.3)
    'null_z': 2.0,            # motif must exceed degree-preserving null
    'null_randomizations': 20,
    'null_sample_per_family': 30,
    'swap_factor': 2.0,       # edge swaps per randomization = factor * |E|
    'coverage_cosine': 0.8,   # P3 dominant-profile match threshold
    'explainer_epochs': 200,
    'top_k_nodes': 10,
    'top_k_edges': 20,
    'split_seed': 42,
}


def load_thresholds(config_path=None):
    """DEFAULTS overlaid with config.yaml explainability.* values if present."""
    out = dict(DEFAULTS)
    path = Path(config_path) if config_path else PROJECT_ROOT / 'config' / 'config.yaml'
    try:
        import yaml
        cfg = yaml.safe_load(path.read_text()) or {}
        expl = cfg.get('explainability', {}) or {}
        gnnx = expl.get('gnn_explainer', {}) or {}
        pat = expl.get('pattern_discovery', {}) or {}
        if 'epochs' in gnnx:
            out['explainer_epochs'] = int(gnnx['epochs'])
        if 'top_k_nodes' in gnnx:
            out['top_k_nodes'] = int(gnnx['top_k_nodes'])
        if 'top_k_edges' in gnnx:
            out['top_k_edges'] = int(gnnx['top_k_edges'])
        if 'min_family_frequency' in pat:
            out['min_family_frequency'] = float(pat['min_family_frequency'])
    except Exception as e:  # config optional — defaults are authoritative
        logger.debug(f'config.yaml not loaded ({e}); using defaults')
    return out


# ────────────────────────── statistics engine ──────────────────────────

def cliffs_delta(a, b):
    """
    Cliff's delta effect size of a vs b, in [-1, 1].

    +1 = every value in a exceeds every value in b. Computed from the
    Mann-Whitney U statistic: delta = 2*U1/(n1*n2) - 1. NaNs dropped.
    """
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    a = a[~np.isnan(a)]
    b = b[~np.isnan(b)]
    if len(a) == 0 or len(b) == 0:
        return np.nan
    u1 = sps.mannwhitneyu(a, b, alternative='two-sided').statistic
    return float(2.0 * u1 / (len(a) * len(b)) - 1.0)


def mannwhitney_p(a, b):
    """Two-sided Mann-Whitney U p-value; NaN-safe; 1.0 on degenerate input."""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    a = a[~np.isnan(a)]
    b = b[~np.isnan(b)]
    if len(a) == 0 or len(b) == 0:
        return 1.0
    if np.all(a == a[0]) and np.all(b == a[0]):
        return 1.0  # identical constant samples: no evidence either way
    try:
        return float(sps.mannwhitneyu(a, b, alternative='two-sided').pvalue)
    except ValueError:
        return 1.0


def holm_correction(pvals):
    """
    Holm step-down adjusted p-values (family-wise error control).

    Returns an array the same length/order as the input; NaNs stay NaN and
    do not consume a test slot.
    """
    p = np.asarray(pvals, dtype=float)
    adjusted = np.full_like(p, np.nan)
    valid = np.where(~np.isnan(p))[0]
    m = len(valid)
    if m == 0:
        return adjusted
    order = valid[np.argsort(p[valid])]
    running_max = 0.0
    for rank, idx in enumerate(order):
        adj = (m - rank) * p[idx]
        running_max = max(running_max, adj)
        adjusted[idx] = min(running_max, 1.0)
    return adjusted


def one_vs_rest_stats(df, feature_cols, family_col='family', families=None):
    """
    Per family (one-vs-rest), per feature: Cliff's delta + Mann-Whitney p.

    df must contain family_col plus feature_cols. Returns a long-form
    DataFrame [family, feature, delta, p_raw, n_family, n_rest] with Holm
    correction applied across ALL rows (len(families) * len(feature_cols)
    tests) in column p_holm.
    """
    families = families or FAMILIES
    rows = []
    for fam in families:
        in_fam = df[family_col] == fam
        fam_df, rest_df = df[in_fam], df[~in_fam]
        for feat in feature_cols:
            a = fam_df[feat].to_numpy(dtype=float)
            b = rest_df[feat].to_numpy(dtype=float)
            rows.append({
                'family': fam, 'feature': feat,
                'delta': cliffs_delta(a, b),
                'p_raw': mannwhitney_p(a, b),
                'n_family': int(np.sum(~np.isnan(a))),
                'n_rest': int(np.sum(~np.isnan(b))),
            })
    out = pd.DataFrame(rows)
    out['p_holm'] = holm_correction(out['p_raw'].to_numpy())
    return out


def fold_sign_consistency(df, feature_cols, fold_sets, family_col='family',
                          name_col='name', families=None):
    """
    For each (family, feature): Cliff's delta recomputed on every fold
    training subset. Returns DataFrame [family, feature, delta_fold_mean,
    delta_fold_std, n_folds, sign_consistent] where sign_consistent is True
    iff every fold delta shares one nonzero sign.

    fold_sets : list of sets of names (each a fold's training membership,
                already intersected with the discovery pool upstream).
    """
    families = families or FAMILIES
    acc = {}  # (family, feature) -> list of fold deltas
    for names in fold_sets:
        sub = df[df[name_col].isin(names)]
        for fam in families:
            in_fam = sub[family_col] == fam
            fam_df, rest_df = sub[in_fam], sub[~in_fam]
            for feat in feature_cols:
                d = cliffs_delta(fam_df[feat].to_numpy(dtype=float),
                                 rest_df[feat].to_numpy(dtype=float))
                acc.setdefault((fam, feat), []).append(d)
    rows = []
    for (fam, feat), deltas in acc.items():
        arr = np.array([d for d in deltas if not np.isnan(d)])
        consistent = bool(len(arr) and (np.all(arr > 0) or np.all(arr < 0)))
        rows.append({
            'family': fam, 'feature': feat,
            'delta_fold_mean': float(arr.mean()) if len(arr) else np.nan,
            'delta_fold_std': float(arr.std()) if len(arr) else np.nan,
            'n_folds': int(len(arr)),
            'sign_consistent': consistent,
        })
    return pd.DataFrame(rows)


def apply_inclusion_rule(df, min_delta, alpha):
    """
    Pre-registered signature inclusion rule (§4): |delta| >= min_delta AND
    Holm-corrected p < alpha AND same delta sign in every fold. Adds an
    'included' bool column; expects delta, p_holm, sign_consistent columns.
    """
    df = df.copy()
    df['included'] = (
        (df['delta'].abs() >= min_delta)
        & (df['p_holm'] < alpha)
        & df['sign_consistent'].fillna(False)
    )
    return df


# ─────────────────────────── motif vectors ───────────────────────────

def _base_motifs(g):
    """6 base motif counts, normalized by node count (size-comparable)."""
    from src.decompiler.stability_analysis import extract_motif_features
    counts = extract_motif_features(g)
    n = max(g.number_of_nodes(), 1)
    return OrderedDict((k, counts.get(k, 0) / n) for k in MOTIF_BASE_KEYS)


def triad_census_vector(g):
    """
    16-dim directed triad census as fractions of all counted triads.

    Self-loops are removed on a copy first (they are a separate motif
    dimension); undirected input is viewed as a symmetric digraph.
    """
    if not g.is_directed():
        g = g.to_directed()
    if nx.number_of_selfloops(g):
        g = g.copy()
        g.remove_edges_from(list(nx.selfloop_edges(g)))
    if g.number_of_nodes() < 3:
        return OrderedDict((k, 0.0) for k in TRIAD_KEYS)
    census = nx.triadic_census(g)
    total = sum(census.values())
    if total == 0:
        return OrderedDict((k, 0.0) for k in TRIAD_KEYS)
    return OrderedDict(
        (f'triad_{t}', census.get(t, 0) / total) for t in TRIAD_TYPES)


def motif_vector(g):
    """Full 22-dim motif fingerprint (OrderedDict, keys = MOTIF_KEYS)."""
    out = _base_motifs(g)
    out.update(triad_census_vector(g))
    return out


def motif_array(vec):
    """OrderedDict/dict motif vector -> np.array in MOTIF_KEYS order."""
    return np.array([vec.get(k, 0.0) for k in MOTIF_KEYS], dtype=float)


def cosine_sim(u, v):
    nu, nv = np.linalg.norm(u), np.linalg.norm(v)
    if nu == 0 or nv == 0:
        return 0.0
    return float(np.dot(u, v) / (nu * nv))


# ───────────────────── degree-preserving null model ─────────────────────

def randomized_motif_vectors(g, n_randomizations, swap_factor=2.0, seed=0):
    """
    Motif vectors of degree-preserving randomizations of g (directed edge
    swaps keep every node's in/out degree; what survives randomization is
    explained by the degree profile, not by structure). Returns a list of
    OrderedDicts — possibly shorter than n_randomizations when swaps are
    infeasible (tiny/degenerate graphs).
    """
    m = g.number_of_edges()
    if m < 3 or g.number_of_nodes() < 4:
        return []
    nswap = max(int(swap_factor * m), 1)
    out = []
    for i in range(n_randomizations):
        r = g.copy()
        try:
            nx.directed_edge_swap(r, nswap=nswap, max_tries=nswap * 20,
                                  seed=seed + i)
        except nx.NetworkXError:
            continue  # not enough successful swaps — skip this replicate
        except nx.NetworkXAlgorithmError:
            continue
        out.append(motif_vector(r))
    return out


def null_model_z(g, n_randomizations=20, swap_factor=2.0, seed=0):
    """
    Per-motif z-scores of g against its own degree-preserving null:
    z_k = (real_k - mean_null_k) / std_null_k. Returns {motif: z} or None
    when randomization is infeasible. std == 0 with an equal value -> z 0;
    std == 0 with a different value -> signed 'inf' capped at ±10.
    """
    nulls = randomized_motif_vectors(g, n_randomizations, swap_factor, seed)
    if len(nulls) < max(3, n_randomizations // 2):
        return None
    real = motif_array(motif_vector(g))
    null_mat = np.stack([motif_array(v) for v in nulls])
    mean, std = null_mat.mean(axis=0), null_mat.std(axis=0)
    z = np.zeros_like(real)
    for k in range(len(real)):
        if std[k] > 1e-12:
            z[k] = (real[k] - mean[k]) / std[k]
        elif abs(real[k] - mean[k]) > 1e-12:
            z[k] = 10.0 * np.sign(real[k] - mean[k])
    return dict(zip(MOTIF_KEYS, z.tolist()))


# ─────────────────── split / fold / data-loading helpers ───────────────────

def discovery_split(manifest_path, cluster_map_path, seed=42):
    """
    Canonical group-aware 70/15/15 split on manifest names (stems).
    Returns (train, val, test, name_to_family, cluster_map). Discovery uses
    train only; test is reserved for validate_signatures.py.
    """
    lines = read_manifest(manifest_path)
    names = [Path(l).stem for l in lines]
    families = [family_of(l) for l in lines]
    cmap = (load_cluster_map(cluster_map_path)
            if cluster_map_path and Path(cluster_map_path).exists() else {})
    train, val, test = make_group_aware_split(names, families, cmap, seed=seed)
    assert_no_cluster_spans([train, val, test], cmap, context='pattern-discovery')
    return train, val, test, dict(zip(names, families)), cmap


def fold_training_sets(folds_csv, restrict_to=None):
    """
    cv_fold_assignments.csv -> list of training-membership name sets, one per
    (repeat, fold): every name NOT in that fold for that repeat. When
    restrict_to (the discovery pool) is given, sets are intersected with it
    so fold statistics never touch held-out binaries.
    """
    df = pd.read_csv(folds_csv)
    sets = []
    for rep in sorted(df['repeat'].unique()):
        rep_df = df[df['repeat'] == rep]
        for fold in sorted(rep_df['fold'].unique()):
            names = set(rep_df.loc[rep_df['fold'] != fold, 'name'])
            if restrict_to is not None:
                names &= set(restrict_to)
            sets.append(names)
    return sets


def representative_subset(names, cluster_map):
    """Cluster-representative subset (set) of the given names."""
    return dedup_representatives(list(names), cluster_map)


def load_graph(processed_dir, tool, graph_type, name):
    """NetworkX graph for one binary, or None if the pickle is missing."""
    pkl = Path(processed_dir) / f'{tool}_{graph_type}_graphs' / f'{name}_run1.pkl'
    if not pkl.exists():
        return None
    with open(pkl, 'rb') as f:
        return pickle.load(f)


# ─────────────────────────── run metadata ───────────────────────────

def git_hash():
    try:
        return subprocess.run(
            ['git', 'rev-parse', 'HEAD'], cwd=PROJECT_ROOT,
            capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        return 'unknown'


def run_meta(**kwargs):
    """Reproducibility stamp (§10): thresholds, inputs, git hash, timestamp."""
    meta = {
        'timestamp': datetime.now().isoformat(timespec='seconds'),
        'git_hash': git_hash(),
    }
    meta.update(kwargs)
    return meta


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w') as f:
        json.dump(obj, f, indent=2, default=str)


def df_to_markdown(df):
    """DataFrame -> markdown table; plain fallback when tabulate is absent."""
    try:
        return df.to_markdown(index=False)
    except ImportError:
        cols = list(df.columns)
        lines = ['| ' + ' | '.join(str(c) for c in cols) + ' |',
                 '|' + '---|' * len(cols)]
        for row in df.itertuples(index=False):
            cells = ['' if pd.isna(v) else
                     (f'{v:.4g}' if isinstance(v, float) else str(v))
                     for v in row]
            lines.append('| ' + ' | '.join(cells) + ' |')
        return '\n'.join(lines)
