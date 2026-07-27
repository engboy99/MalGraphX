"""
Run the E3 multi-seed GNN grid (docs/decompiler_comparison_plan.md §4).

Grid: 2 models (GCN, GIN) × 3 tools × 2 graph types × 5 seeds = 60 runs.
Each run subprocesses `python src/models/train.py ...` from the repo root
(the bare-import pattern train.py requires) and writes a self-contained JSON
to results/rigor/gnn_runs/. Resumable: an existing JSON is skipped.

    python scripts/run_multiseed_gnn.py --seeds 0 1 2 3 4
    python scripts/run_multiseed_gnn.py --dry-run          # print the 60 commands
    python scripts/run_multiseed_gnn.py --smoke            # 1 run, 5 epochs

Aggregates -> results/rigor/multiseed_gnn_results.csv + a mean±std summary md.
"""

import sys
import csv
import json
import argparse
import subprocess
import statistics
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TRAIN = PROJECT_ROOT / 'src' / 'models' / 'train.py'
RUNS_DIR = PROJECT_ROOT / 'results' / 'rigor' / 'gnn_runs'

MODELS = ['GCN', 'GIN']
TOOLS = ['angr', 'ghidra', 'radare2']
GRAPH_TYPES = ['fcg', 'cfg']


def run_json(model, tool, gt, seed):
    return RUNS_DIR / f'{model}_{tool}_{gt}_seed{seed}.json'


def build_cmd(model, tool, gt, seed, args):
    out = run_json(model, tool, gt, seed)
    cmd = [
        sys.executable, str(TRAIN),
        '--model', model, '--tool', tool, '--graph-type', gt,
        '--seed', str(seed),
        '--epochs', str(args.epochs), '--batch_size', str(args.batch_size),
        '--processed-dir', args.processed_dir,
        '--manifest', args.manifest,
        '--cluster-map', args.cluster_map,
        '--checkpoint-suffix', f'_rigor_seed{seed}',
        '--output-json', str(out),
    ]
    # Only forward hyperparameters that were set explicitly here. Left alone,
    # train.py resolves them from results/rigor/gnn_best_params.json (written by
    # tune_gnn.py) and falls back to its own defaults if that file is absent.
    # Previously this always forced --hidden-channels/--num-layers and never
    # passed --lr/--weight-decay at all, so a tuned config could not reach the
    # reported runs.
    for flag, value in (('--hidden-channels', args.hidden_channels),
                        ('--num-layers', args.num_layers),
                        ('--lr', args.lr),
                        ('--weight-decay', args.weight_decay)):
        if value is not None:
            cmd += [flag, str(value)]
    return cmd


def aggregate():
    rows = []
    for jf in sorted(RUNS_DIR.glob('*.json')):
        with open(jf) as f:
            r = json.load(f)
        full = r.get('test_full', {})
        dedup = r.get('test_dedup', {})
        # Hyperparameters + their provenance are carried through so the reported
        # CSV proves which config produced each run. Without this, a stale grid
        # (e.g. left unregenerated after tuning) is indistinguishable from a
        # tuned one, because the JSONs are skipped-if-present on re-run.
        srcs = r.get('param_sources', {})
        rows.append({
            'model': r['model'], 'tool': r['tool'], 'graph_type': r['graph_type'],
            'seed': r['seed'],
            'acc_full': full.get('accuracy'), 'f1_full': full.get('f1_macro'),
            'mcc_full': full.get('mcc'),
            'acc_dedup': dedup.get('accuracy'), 'f1_dedup': dedup.get('f1_macro'),
            'hidden_channels': r.get('hidden_channels'),
            'num_layers': r.get('num_layers'),
            'lr': r.get('lr'), 'weight_decay': r.get('weight_decay'),
            'param_source': json.dumps(srcs, sort_keys=True) if srcs else '',
        })
    if not rows:
        print('No run JSONs to aggregate yet.')
        return

    csv_path = PROJECT_ROOT / 'results' / 'rigor' / 'multiseed_gnn_results.csv'
    with open(csv_path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # mean±std per (model, tool, graph_type)
    groups = {}
    for r in rows:
        key = (r['model'], r['tool'], r['graph_type'])
        groups.setdefault(key, []).append(r)

    lines = ['# Multi-seed GNN results (mean ± std over seeds)', '',
             '| Model | Tool | Graph | n | F1 full (mean±std) | F1 dedup | Acc full |',
             '|---|---|---|---|---|---|---|']
    for key in sorted(groups):
        g = groups[key]
        def ms(vals):
            vals = [v for v in vals if v is not None]
            if not vals:
                return 'n/a'
            m = statistics.mean(vals)
            s = statistics.stdev(vals) if len(vals) > 1 else 0.0
            return f'{m:.3f}±{s:.3f}'
        lines.append(
            f"| {key[0]} | {key[1]} | {key[2]} | {len(g)} | "
            f"{ms([r['f1_full'] for r in g])} | "
            f"{ms([r['f1_dedup'] for r in g])} | "
            f"{ms([r['acc_full'] for r in g])} |")

    # Provenance: which hyperparameter config produced this grid, and where it
    # came from. Grouped PER MODEL, because tuning is per-model — GCN and GIN can
    # legitimately hold different tuned configs. What must NOT happen is two
    # configs *within one model*, which means a partially-regenerated grid (the
    # skip-if-exists footgun). That is the only case flagged.
    by_model = {}
    for r in rows:
        by_model.setdefault(r['model'], set()).add((
            r.get('hidden_channels'), r.get('num_layers'), r.get('lr'),
            r.get('weight_decay'), r.get('param_source', '')))
    lines += ['', '## Hyperparameter provenance', '']
    for model in sorted(by_model):
        cfgs = sorted(by_model[model])
        if len(cfgs) == 1:
            h, n, lr, wd, src = cfgs[0]
            tuned = '"tuned"' in src
            lines.append(f'- **{model}**: hidden={h}, layers={n}, lr={lr}, '
                         f'weight_decay={wd} — {src or "n/a"} '
                         f'({"tuned config applied" if tuned else "NOT from tuning"})')
        else:
            lines.append(f'- ⚠️ **{model}: {len(cfgs)} distinct configs within one '
                         'model** — the grid was only partially regenerated. Clear '
                         'results/rigor/gnn_runs and re-run so every cell matches:')
            for h, n, lr, wd, src in cfgs:
                lines.append(f'    - hidden={h}, layers={n}, lr={lr}, wd={wd} — {src or "n/a"}')

    md_path = PROJECT_ROOT / 'results' / 'rigor' / 'multiseed_gnn_summary.md'
    md_path.write_text('\n'.join(lines), encoding='utf-8')
    print(f'Aggregated {len(rows)} runs -> {csv_path}')
    print(f'Summary -> {md_path}')


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--seeds', type=int, nargs='+', default=[0, 1, 2, 3, 4])
    parser.add_argument('--models', nargs='+', default=MODELS)
    parser.add_argument('--tools', nargs='+', default=TOOLS)
    parser.add_argument('--graph-types', nargs='+', default=GRAPH_TYPES)
    parser.add_argument('--epochs', type=int, default=100)
    parser.add_argument('--batch_size', type=int, default=64)
    # Default None => let train.py resolve from gnn_best_params.json.
    parser.add_argument('--hidden-channels', type=int, default=None)
    parser.add_argument('--num-layers', type=int, default=None)
    parser.add_argument('--lr', type=float, default=None)
    parser.add_argument('--weight-decay', type=float, default=None)
    parser.add_argument('--processed-dir', default='data/processed')
    parser.add_argument('--manifest',
                        default='data/processed/balanced_family_manifest_v2.txt')
    parser.add_argument('--cluster-map', default='data/processed/cluster_map.csv')
    parser.add_argument('--retries', type=int, default=2,
                        help='re-run a failed job this many times; crashes on '
                             'this box are transient hardware faults (i9-14900K '
                             'Raptor Lake instability), not code bugs')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--smoke', action='store_true',
                        help='one quick run (5 epochs) to validate the pipeline')
    parser.add_argument('--aggregate-only', action='store_true')
    args = parser.parse_args()

    if args.aggregate_only:
        aggregate()
        return

    RUNS_DIR.mkdir(parents=True, exist_ok=True)

    if args.smoke:
        args.models, args.tools, args.graph_types = ['GCN'], ['ghidra'], ['fcg']
        args.seeds, args.epochs = [0], 5

    jobs = [(m, t, g, s) for m in args.models for t in args.tools
            for g in args.graph_types for s in args.seeds]
    print(f'{len(jobs)} runs planned')

    done = failed = skipped = 0
    for i, (m, t, g, s) in enumerate(jobs, 1):
        cmd = build_cmd(m, t, g, s, args)
        if args.dry_run:
            print(' '.join(cmd))
            continue
        if run_json(m, t, g, s).exists():
            skipped += 1
            print(f'[{i}/{len(jobs)}] skip {m}_{t}_{g}_seed{s} (exists)')
            continue
        print(f'[{i}/{len(jobs)}] run {m}_{t}_{g}_seed{s}')
        rc = 1
        for attempt in range(1, args.retries + 2):
            rc = subprocess.run(cmd, cwd=str(PROJECT_ROOT)).returncode
            if rc == 0:
                break
            print(f'  attempt {attempt} FAILED (rc={rc})'
                  + (' — retrying' if attempt <= args.retries else ''))
        if rc == 0:
            done += 1
        else:
            failed += 1

    if not args.dry_run:
        print(f'\ndone={done} skipped={skipped} failed={failed}')
        aggregate()


if __name__ == '__main__':
    main()
