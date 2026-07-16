"""
Assign the balanced dataset to repeated StratifiedGroupKFold folds
(docs/decompiler_comparison_plan.md §3.3 step 3).

One fold-assignment file is shared by all 3 decompilers and all baseline
models. That is what makes the Friedman test's 'matched blocks' valid:
every tool is scored on the identical fold membership.

  stratified -> every fold keeps the 6-family balance
  group      -> clusters (WL-hash duplicates) never span folds

Run:
    python scripts/make_cv_folds.py \
        --manifest data/processed/balanced_family_manifest_v2.txt \
        --cluster-map data/processed/cluster_map.csv \
        --repeats 5 --folds 5

Output:
    results/rigor/cv_fold_assignments.csv  (name,family,cluster_id,repeat,fold)

Hard asserts: no cluster spans folds within a repeat; every fold has all
6 families. Needs scikit-learn >= 1.0 (StratifiedGroupKFold).
"""

import sys
import csv
import argparse
from pathlib import Path

from sklearn.model_selection import StratifiedGroupKFold

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src' / 'models'))
from split_utils import (read_manifest, family_of, load_cluster_map,
                         cluster_for, FAMILIES)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--manifest',
                        default='data/processed/balanced_family_manifest_v2.txt')
    parser.add_argument('--cluster-map', default='data/processed/cluster_map.csv')
    parser.add_argument('--repeats', type=int, default=5)
    parser.add_argument('--folds', type=int, default=5)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--output', default='results/rigor/cv_fold_assignments.csv')
    args = parser.parse_args()

    lines = read_manifest(args.manifest)
    names = [Path(l).stem for l in lines]  # .stem matches '<stem>_run1.pkl'
    families = [family_of(l) for l in lines]
    cluster_map = load_cluster_map(args.cluster_map)
    clusters = [cluster_for(n, cluster_map) for n in names]

    y = families
    groups = clusters
    rows = []

    for repeat in range(args.repeats):
        sgkf = StratifiedGroupKFold(n_splits=args.folds, shuffle=True,
                                    random_state=args.seed + repeat)
        fold_of_name = {}
        for fold_idx, (_, test_idx) in enumerate(sgkf.split(names, y, groups)):
            for i in test_idx:
                fold_of_name[names[i]] = fold_idx

        # Assert: no cluster spans folds within this repeat
        cluster_fold = {}
        for name, cid in zip(names, clusters):
            f = fold_of_name[name]
            if cid in cluster_fold and cluster_fold[cid] != f:
                raise AssertionError(
                    f'repeat {repeat}: cluster {cid} spans folds '
                    f'{cluster_fold[cid]} and {f}')
            cluster_fold[cid] = f

        # Assert: every fold has all 6 families
        for fold_idx in range(args.folds):
            fams_here = {fam for name, fam in zip(names, families)
                         if fold_of_name[name] == fold_idx}
            missing = set(FAMILIES) - fams_here
            if missing:
                raise AssertionError(
                    f'repeat {repeat} fold {fold_idx} missing families: {missing}')

        for name, fam, cid in zip(names, families, clusters):
            rows.append([name, fam, cid, repeat, fold_of_name[name]])

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['name', 'family', 'cluster_id', 'repeat', 'fold'])
        w.writerows(rows)

    print(f'{len(names)} binaries × {args.repeats} repeats -> {args.output}')
    print(f'Leakage check: PASS (no cluster spans folds; all folds have 6 families)')


if __name__ == '__main__':
    main()
