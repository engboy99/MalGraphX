"""
Unit tests for the cluster-aware split utilities (Windows-runnable, no torch,
no data). Verifies the leakage-prevention contract from
docs/decompiler_comparison_plan.md.

    pytest tests/test_group_splits.py -v
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src' / 'models'))
from split_utils import (make_group_aware_split, dedup_representatives,
                         assert_no_cluster_spans, cluster_for, FAMILIES)


def synthetic_corpus(per_family=30, cluster_span=3):
    """Build names/families/cluster_map: every `cluster_span` binaries share a cluster."""
    names, families, cmap = [], [], {}
    for fam in FAMILIES:
        for i in range(per_family):
            name = f'{fam}_bin_{i:03d}'
            cid = f'{fam}__c{i // cluster_span}'
            names.append(name)
            families.append(fam)
            cmap[name] = cid
    return names, families, cmap


def test_no_cluster_spans_splits():
    names, families, cmap = synthetic_corpus()
    tr, va, te = make_group_aware_split(names, families, cmap, seed=42)
    # every name assigned exactly once
    assert sorted(tr + va + te) == sorted(names)
    assert_no_cluster_spans([tr, va, te], cmap)  # raises on leakage


def test_rough_ratio_per_family():
    names, families, cmap = synthetic_corpus(per_family=60, cluster_span=2)
    tr, va, te = make_group_aware_split(names, families, cmap,
                                        train_ratio=0.7, val_ratio=0.15, seed=1)
    for fam in FAMILIES:
        n_fam = sum(1 for f in families if f == fam)
        n_tr = sum(1 for n in tr if n.startswith(fam))
        # allow slack because whole clusters move together
        assert 0.5 * n_fam <= n_tr <= 0.85 * n_fam, f'{fam}: {n_tr}/{n_fam} in train'


def test_every_family_in_val_and_test():
    names, families, cmap = synthetic_corpus(per_family=30, cluster_span=3)
    tr, va, te = make_group_aware_split(names, families, cmap, seed=7)
    for split in (va, te):
        fams = {n.split('_')[0] for n in split}
        assert set(FAMILIES).issubset(fams)


def test_seed_determinism_and_difference():
    names, families, cmap = synthetic_corpus()
    a = make_group_aware_split(names, families, cmap, seed=42)
    b = make_group_aware_split(names, families, cmap, seed=42)
    c = make_group_aware_split(names, families, cmap, seed=99)
    assert a == b                     # same seed -> identical
    assert a != c                     # different seed -> different (very likely)


def test_identical_split_across_fake_tools():
    """The split depends only on names+families+clusters, not on any tool."""
    names, families, cmap = synthetic_corpus()
    # "tool A" and "tool B" would call the same function with the same inputs
    split_a = make_group_aware_split(names, families, cmap, seed=5)
    split_b = make_group_aware_split(list(names), list(families), dict(cmap), seed=5)
    assert split_a == split_b


def test_dedup_picks_one_per_cluster():
    names, families, cmap = synthetic_corpus(per_family=12, cluster_span=4)
    reps = dedup_representatives(names, cmap)
    # exactly one representative per distinct cluster
    n_clusters = len({cluster_for(n, cmap) for n in names})
    assert len(reps) == n_clusters
    # each kept name is the lexicographically smallest of its cluster
    by_cluster = {}
    for n in names:
        by_cluster.setdefault(cluster_for(n, cmap), []).append(n)
    for cid, members in by_cluster.items():
        assert min(members) in reps


def test_unmapped_name_is_singleton():
    cmap = {'a': 'fam__c0'}
    assert cluster_for('a', cmap) == 'fam__c0'
    assert cluster_for('ghost', cmap) == 'singleton__ghost'


def test_leakage_assert_raises():
    cmap = {'x': 'c1', 'y': 'c1'}     # same cluster
    with pytest.raises(AssertionError):
        assert_no_cluster_spans([['x'], ['y']], cmap)   # forced into 2 splits


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-v']))
