"""
Select raw binaries that still need decompiler runs so every family can reach
the balanced-dataset target (docs/decompiler_comparison_plan.md §3.3 step 1).

A binary is 'all-6-complete' when all 3 tools × 2 graph types produced a
pickle. For each family we count completes, then pick the cheapest candidates
(fewest missing combos) until the target is reachable. Locker is the corpus
bottleneck, so all its candidates are always taken.

Run on the Linux box (raw data lives there):
    python scripts/select_delta_extraction.py \
        --raw data/raw/Dataset --processed data/processed --target 300

Outputs:
    data/processed/delta_manifest.txt      (raw paths to feed batch_runner.py)
    data/processed/delta_status.csv        (per-candidate missing combos)
    data/processed/delta_selection_summary.json
"""

import sys
import csv
import json
import random
import argparse
from pathlib import Path
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dataset_common import FAMILIES, find_raw_binaries, missing_combos

TAKE_ALL_FAMILIES = {'Locker'}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--raw', default='data/raw/Dataset')
    parser.add_argument('--processed', default='data/processed')
    parser.add_argument('--target', type=int, default=300,
                        help='desired all-6-complete count per family')
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--output-dir', default='data/processed')
    args = parser.parse_args()

    rng = random.Random(args.seed)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f'Walking raw corpus {args.raw} ...')
    binaries = find_raw_binaries(args.raw)
    print(f'  {len(binaries)} raw binaries found')

    complete = defaultdict(list)     # family -> names
    candidates = defaultdict(list)   # family -> (name, path, missing)
    for name, (path, fam) in binaries.items():
        miss = missing_combos(args.processed, name)
        if not miss:
            complete[fam].append(name)
        else:
            candidates[fam].append((name, path, miss))

    selected = []       # (name, path, family, n_missing)
    summary = {'seed': args.seed, 'target': args.target, 'families': {}}
    for fam in FAMILIES:
        have = len(complete[fam])
        need = max(0, args.target - have)
        pool = candidates[fam]
        rng.shuffle(pool)
        pool.sort(key=lambda c: len(c[2]))  # cheapest (fewest missing) first

        if fam in TAKE_ALL_FAMILIES:
            take = pool
        else:
            take = pool[:need]

        selected.extend((n, p, fam, len(m)) for n, p, m in take)
        summary['families'][fam] = {
            'complete': have, 'need': need,
            'candidates': len(pool), 'selected': len(take),
            'projected_total': have + len(take),
        }
        print(f'  {fam:<11} complete={have:<4} need={need:<4} '
              f'candidates={len(pool):<4} selected={len(take)}')

    manifest_path = out_dir / 'delta_manifest.txt'
    with open(manifest_path, 'w') as f:
        for _, path, _, _ in selected:
            f.write(path + '\n')

    status_path = out_dir / 'delta_status.csv'
    with open(status_path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['name', 'path', 'family', 'n_missing_combos'])
        for row in selected:
            w.writerow(row)

    total_jobs = sum(n for _, _, _, n in selected)
    summary['selected_binaries'] = len(selected)
    summary['total_extraction_jobs'] = total_jobs
    with open(out_dir / 'delta_selection_summary.json', 'w') as f:
        json.dump(summary, f, indent=2)

    print(f'\n{len(selected)} binaries -> {manifest_path} '
          f'({total_jobs} tool×graph extraction jobs)')
    print('Feed to batch_runner.py per missing combo, e.g.:')
    print('  python src/decompiler/batch_runner.py --manifest '
          f'{manifest_path} --output {args.processed} '
          '--tools ghidra --graph-type fcg --skip-existing')


if __name__ == '__main__':
    main()
