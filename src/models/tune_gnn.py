"""
Pooled hyperparameter search for the E3 GNN models (GCN / GIN).

The GNN analogue of tune_baselines.py, and it matters more: gnn_f1 carries the
largest weight (0.30) in the decompiler decision matrix, so if one decompiler's
GNN were tuned harder than another's the whole "best decompiler" verdict would
be contestable. Every candidate is therefore scored on ALL 6 tool/graph-type
combos and the best *average* is frozen as the single configuration used for
every tool.

Three guards against fooling ourselves:

1. Selection uses the VALIDATION split only. train.py carves a group-aware
   train/val/test split and records best_val_f1 (macro-F1 on the val split at
   the checkpointed min-val-loss epoch) separately from the test metrics, so
   the test split stays sealed for the E3 report. We select on macro-F1 so the
   tuning criterion matches the metric used everywhere else (the E3 report, the
   baselines, and the decision-matrix gnn_f1 criterion).
2. Tuning seeds are DISJOINT from the reporting seeds. The E3 grid reports on
   seeds 0-4; tuning runs on 100-102, so the split assignment a candidate is
   chosen under is never one it is later reported on.
3. Every candidate is averaged over >= 3 seeds. This is non-negotiable for
   GNNs: the noisiest cell in the E3 grid varies by +/-0.077 across seeds,
   which is far larger than any hyperparameter effect being measured here. A
   single run per candidate would let seed noise pick the winner. (The
   baselines did not need this -- they are deterministic given a seed.)

    python src/models/tune_gnn.py                     # full round-1 grid
    python src/models/tune_gnn.py --dry-run           # print the commands
    python src/models/tune_gnn.py --smoke             # 1 candidate, 1 combo

Output:
    results/rigor/gnn_tuning_scores.csv   per-run val accuracy, one row per run
    results/rigor/gnn_best_params.json    {model: winning params}

train.py reads that JSON as its defaults, so re-running the E3 grid
(scripts/run_multiseed_gnn.py) automatically picks the tuned values up. This
script always passes every candidate value as an explicit flag, so the search
is never contaminated by the file it is about to write.

Round 1 holds weight_decay, dropout and batch_size fixed; dropout in particular
is hardcoded at 0.5 inside gnn_models.py and would need a code change to vary.
Add a second pass only if round 1 comes out inconclusive.

Cost: 8 candidates x 6 combos x 3 seeds x 2 models = 288 short runs. Resumable
-- an existing run JSON is skipped, so the search can be interrupted freely.
"""

import sys
import json
import shutil
import argparse
import subprocess
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
TRAIN = PROJECT_ROOT / 'src' / 'models' / 'train.py'
RUNS_DIR = PROJECT_ROOT / 'results' / 'rigor' / 'gnn_tuning_runs'
# Throwaway tuning checkpoints go here, NOT models/checkpoints/. Only
# models/checkpoints/*.pt is force-tracked in git; anything under this path is
# caught by the blanket `*.pt` ignore, so an interrupted run can never leave a
# committable checkpoint behind (checkpoint-cleanup no longer has to be atomic).
CKPT_DIR = RUNS_DIR / 'checkpoints'

MODELS = ['GCN', 'GIN']
TOOLS = ['angr', 'ghidra', 'radare2']
GRAPH_TYPES = ['fcg', 'cfg']

# Disjoint from the E3 reporting seeds (0-4) -- see guard 2 in the docstring.
TUNING_SEEDS = [100, 101, 102]

# Round-1 grid: capacity, depth, and step size. 8 candidates.
#   hidden_channels 128 -- more capacity for ghidra's richer graphs
#   num_layers 2        -- GCN over-smooths with depth, so test shallower
#   lr 5e-4             -- often steadier for GIN with BatchNorm
PARAM_GRID = [
    {'hidden_channels': h, 'num_layers': n, 'lr': lr}
    for h in (64, 128)
    for n in (2, 3)
    for lr in (0.001, 0.0005)
]

# Held fixed in round 1 (dropout is hardcoded at 0.5 in gnn_models.py).
FIXED = {'weight_decay': 1e-4, 'batch_size': 64}


def candidate_tag(params):
    """Short filesystem-safe id for a candidate, e.g. h64_l3_lr0.001."""
    return (f"h{params['hidden_channels']}_l{params['num_layers']}"
            f"_lr{params['lr']:g}")


def run_json(model, params, tool, gt, seed):
    return RUNS_DIR / f'{model}_{candidate_tag(params)}_{tool}_{gt}_seed{seed}.json'


def checkpoint_path(model, params, tool, gt, seed, binary=False):
    """Where train.py will write this run's checkpoint (mirrors its naming).
    Lives under CKPT_DIR (gitignored), not models/checkpoints/."""
    suffix = f'_tune_{candidate_tag(params)}_seed{seed}'
    binary_suffix = '_binary' if binary else ''
    return CKPT_DIR / f'best_{model.lower()}_{tool}_{gt}{binary_suffix}{suffix}.pt'


def build_cmd(model, params, tool, gt, seed, args):
    """Every tunable value is passed explicitly so train.py never falls back to
    gnn_best_params.json -- the file this search is about to overwrite."""
    return [
        sys.executable, str(TRAIN),
        '--model', model, '--tool', tool, '--graph-type', gt,
        '--seed', str(seed),
        '--epochs', str(args.epochs), '--patience', str(args.patience),
        '--batch_size', str(FIXED['batch_size']),
        '--hidden-channels', str(params['hidden_channels']),
        '--num-layers', str(params['num_layers']),
        '--lr', str(params['lr']),
        '--weight-decay', str(FIXED['weight_decay']),
        '--processed-dir', args.processed_dir,
        '--manifest', args.manifest,
        '--cluster-map', args.cluster_map,
        '--checkpoint-suffix', f'_tune_{candidate_tag(params)}_seed{seed}',
        '--checkpoint-dir', str(CKPT_DIR),
        '--output-json', str(run_json(model, params, tool, gt, seed)),
    ]


def collect_scores(models, grid, tools, graph_types, seeds):
    """One row per completed run, read back from the per-run JSONs."""
    rows = []
    for model in models:
        for params in grid:
            for tool in tools:
                for gt in graph_types:
                    for seed in seeds:
                        jf = run_json(model, params, tool, gt, seed)
                        if not jf.exists():
                            continue
                        try:
                            r = json.loads(jf.read_text())
                        except json.JSONDecodeError:
                            print(f'  WARNING: unreadable {jf.name}, skipping')
                            continue
                        rows.append({
                            'model': model,
                            'params': json.dumps(params, sort_keys=True),
                            'tool': tool, 'graph_type': gt, 'seed': seed,
                            'val_f1': r.get('best_val_f1'),
                            'val_acc': r.get('best_val_acc'),
                            'val_loss': r.get('best_val_loss'),
                            'epochs_trained': r.get('epochs_trained'),
                        })
    return pd.DataFrame(rows)


def complexity_key(params_json):
    """Ordering for parsimony: fewer layers, then fewer channels, then the
    larger (cheaper-to-train) lr. Smaller tuple = simpler/cheaper model."""
    p = json.loads(params_json)
    return (p['num_layers'], p['hidden_channels'], -p['lr'])


def pick_winners(df, expected_runs, tie_tol=0.005):
    """Best-average candidate per model family, with a completeness check and
    noise-aware tie-breaking.

    A candidate scored on only a subset of combos/seeds is not comparable to
    one scored on all of them, so incomplete candidates are reported and
    excluded rather than silently averaged over fewer runs.

    Among fully-scored candidates, any whose mean val-F1 is within `tie_tol` of
    the best is treated as statistically tied (GNN seed noise on this dataset
    reaches ±0.077, so a sub-`tie_tol` gap is noise, not signal). The simplest
    tied config wins (complexity_key), avoiding paying capacity/compute for a
    difference the data cannot support."""
    winners, summary = {}, []
    for model, sub in df.groupby('model'):
        per_candidate = sub.groupby('params').agg(
            mean_val_f1=('val_f1', 'mean'),
            std_val_f1=('val_f1', 'std'),
            mean_val_acc=('val_acc', 'mean'),
            n_runs=('val_f1', 'size'),
        ).sort_values('mean_val_f1', ascending=False)

        complete = per_candidate[per_candidate['n_runs'] == expected_runs]
        incomplete = per_candidate[per_candidate['n_runs'] != expected_runs]

        print(f'\n=== {model} ===')
        for params_json, row in per_candidate.iterrows():
            flag = '' if row['n_runs'] == expected_runs else \
                   f"  <-- INCOMPLETE ({int(row['n_runs'])}/{expected_runs} runs)"
            print(f"  {params_json:<58} val_f1={row['mean_val_f1']:.4f} "
                  f"+/-{row['std_val_f1']:.4f} (acc={row['mean_val_acc']:.4f}){flag}")
            summary.append({
                'model': model, 'params': params_json,
                'mean_val_f1': row['mean_val_f1'],
                'std_val_f1': row['std_val_f1'],
                'mean_val_acc': row['mean_val_acc'],
                'n_runs': int(row['n_runs']),
            })

        if len(incomplete):
            print(f'  ({len(incomplete)} candidate(s) excluded as incomplete)')
        if not len(complete):
            print(f'  no fully-scored candidate for {model} -- not picking a winner')
            continue

        # Noise-aware tie-break: among candidates within tie_tol of the best
        # mean val-F1, prefer the simplest (see complexity_key).
        best_f1 = complete.iloc[0]['mean_val_f1']
        tied = complete[complete['mean_val_f1'] >= best_f1 - tie_tol]
        best_json = min(tied.index, key=complexity_key)
        winners[model] = json.loads(best_json)

        note = ''
        if best_json != complete.index[0]:
            note = (f"  [tie-break: {len(tied)} candidates within {tie_tol:g} of "
                    f"top ({best_f1:.4f}); picked simplest]")
        print(f"  -> WINNER: {best_json}  "
              f"(mean val_f1 = {complete.loc[best_json, 'mean_val_f1']:.4f}){note}")
    return winners, pd.DataFrame(summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    parser.add_argument('--models', nargs='+', default=MODELS)
    parser.add_argument('--tools', nargs='+', default=TOOLS)
    parser.add_argument('--graph-types', nargs='+', default=GRAPH_TYPES)
    parser.add_argument('--seeds', type=int, nargs='+', default=TUNING_SEEDS)
    # Shorter than the E3 budget (100/20): the search only needs a relative
    # ranking, and the winner is retrained at full budget afterwards.
    parser.add_argument('--epochs', type=int, default=60)
    parser.add_argument('--patience', type=int, default=15)
    parser.add_argument('--processed-dir', default='data/processed')
    parser.add_argument('--manifest',
                        default='data/processed/balanced_family_manifest_v2.txt')
    parser.add_argument('--cluster-map', default='data/processed/cluster_map.csv')
    parser.add_argument('--retries', type=int, default=2,
                        help='re-run a failed job this many times; crashes on '
                             'this box are transient hardware faults, not code bugs')
    parser.add_argument('--keep-checkpoints', action='store_true',
                        help='keep the per-run .pt files (under CKPT_DIR, which '
                             'is gitignored). Off by default purely to save disk '
                             '— hundreds of throwaway checkpoints add up; they '
                             'are never needed once the run JSON is written.')
    parser.add_argument('--tie-tol', type=float, default=0.005,
                        help='candidates within this macro-F1 of the top are '
                             'treated as tied and the simplest one wins (GNN '
                             'seed noise reaches ±0.077, far above sub-0.005 '
                             'gaps). Set 0 to always take the raw argmax.')
    parser.add_argument('--scores-output',
                        default='results/rigor/gnn_tuning_scores.csv')
    parser.add_argument('--params-output',
                        default='results/rigor/gnn_best_params.json')
    # Grid override (e.g. a round-2 search). Any axis left None keeps the
    # round-1 default for that axis. Candidates are the cross product; run JSONs
    # are keyed on the params, so candidates shared with an earlier round are
    # reused (skipped), not recomputed.
    parser.add_argument('--grid-hidden', type=int, nargs='+', default=None)
    parser.add_argument('--grid-layers', type=int, nargs='+', default=None)
    parser.add_argument('--grid-lr', type=float, nargs='+', default=None)
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--smoke', action='store_true',
                        help='one candidate, one combo, one seed, 5 epochs')
    parser.add_argument('--aggregate-only', action='store_true',
                        help='skip training, just re-read existing run JSONs')
    args = parser.parse_args()

    if args.grid_hidden or args.grid_layers or args.grid_lr:
        hs = args.grid_hidden or [64, 128]
        ns = args.grid_layers or [2, 3]
        lrs = args.grid_lr or [0.001, 0.0005]
        grid = [{'hidden_channels': h, 'num_layers': n, 'lr': lr}
                for h in hs for n in ns for lr in lrs]
        print(f'Grid override: {len(grid)} candidates '
              f'(hidden={hs}, layers={ns}, lr={lrs})')
    else:
        grid = PARAM_GRID
    if args.smoke:
        args.models, args.tools, args.graph_types = ['GIN'], ['ghidra'], ['fcg']
        args.seeds, args.epochs, args.patience = [args.seeds[0]], 5, 5
        grid = grid[:1]

    if len(args.seeds) < 3 and not (args.smoke or args.aggregate_only):
        print(f'WARNING: {len(args.seeds)} tuning seed(s). GNN seed noise on '
              f'this dataset reaches +/-0.077, so fewer than 3 seeds risks '
              f'selecting on noise rather than on the hyperparameter.\n')

    expected_runs = len(args.tools) * len(args.graph_types) * len(args.seeds)

    if not args.aggregate_only:
        RUNS_DIR.mkdir(parents=True, exist_ok=True)
        jobs = [(m, p, t, g, s)
                for m in args.models for p in grid
                for t in args.tools for g in args.graph_types
                for s in args.seeds]
        print(f'{len(jobs)} runs planned '
              f'({len(grid)} candidates x {expected_runs} runs each '
              f'x {len(args.models)} models)')

        done = failed = skipped = 0
        for i, (m, p, t, g, s) in enumerate(jobs, 1):
            cmd = build_cmd(m, p, t, g, s, args)
            if args.dry_run:
                print(' '.join(cmd))
                continue
            if run_json(m, p, t, g, s).exists():
                skipped += 1
                print(f'[{i}/{len(jobs)}] skip {m} {candidate_tag(p)} '
                      f'{t}_{g} seed{s} (exists)')
                continue

            print(f'[{i}/{len(jobs)}] run {m} {candidate_tag(p)} {t}_{g} seed{s}')
            rc = 1
            for attempt in range(1, args.retries + 2):
                rc = subprocess.run(cmd, cwd=str(PROJECT_ROOT)).returncode
                if rc == 0:
                    break
                print(f'  attempt {attempt} FAILED (rc={rc})'
                      + (' - retrying' if attempt <= args.retries else ''))
            if rc == 0:
                done += 1
            else:
                failed += 1

            if not args.keep_checkpoints:
                ckpt = checkpoint_path(m, p, t, g, s)
                if ckpt.exists():
                    ckpt.unlink()

        if args.dry_run:
            return
        print(f'\ndone={done} skipped={skipped} failed={failed}')

    df = collect_scores(args.models, grid, args.tools, args.graph_types,
                        args.seeds)
    if df.empty:
        raise SystemExit('No run JSONs found -- nothing to aggregate.')

    winners, summary = pick_winners(df, expected_runs, args.tie_tol)

    scores_path = PROJECT_ROOT / args.scores_output
    scores_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(scores_path, index=False)
    summary.to_csv(str(scores_path).replace('.csv', '_summary.csv'), index=False)

    if winners:
        params_path = PROJECT_ROOT / args.params_output
        params_path.write_text(json.dumps(winners, indent=2))
        print(f'\nPer-run scores    -> {scores_path}')
        print(f'Winning config    -> {params_path}')
        print(json.dumps(winners, indent=2))
        print('\nNext: re-run the E3 grid so the reported numbers use these '
              'values, then refresh the downstream artifacts:\n'
              '  rm -rf results/rigor/gnn_runs           # force a full re-run\n'
              '  python scripts/run_multiseed_gnn.py     # picks up the JSON\n'
              '  python scripts/decompiler_significance.py\n'
              '  python scripts/build_decision_matrix.py')
    else:
        print(f'\nPer-run scores -> {scores_path}  (no winner written)')


if __name__ == '__main__':
    main()
