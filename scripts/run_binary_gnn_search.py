"""
Binary GNN Hyperparameter Grid Search.

Runs 48 training jobs (4 configs × 2 models × 3 tools × 2 graph types) via
subprocess, then selects the best config per (model, tool, graph_type) by
validation accuracy and writes best_configs.json.

Grid:
  hidden_channels: [64, 128]
  num_layers:      [2,  3  ]

Usage (from project root):
    python scripts/run_binary_gnn_search.py
    python scripts/run_binary_gnn_search.py --workers 4   # parallel
    python scripts/run_binary_gnn_search.py --epochs 50   # faster search
"""

import sys
import json
import argparse
import subprocess
from pathlib import Path
from itertools import product
from concurrent.futures import ProcessPoolExecutor, as_completed

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TRAIN_SCRIPT = PROJECT_ROOT / 'src' / 'models' / 'train.py'
RESULTS_DIR  = PROJECT_ROOT / 'results' / 'binary_gnn_results'
DATA_DIR     = PROJECT_ROOT / 'data' / 'common_graphs'
MANIFEST     = DATA_DIR / 'common_manifest_labeled.txt'

HIDDEN_CHANNELS = [64, 128]
NUM_LAYERS      = [2, 3]
MODELS          = ['GCN', 'GIN']
TOOLS           = ['angr', 'ghidra', 'radare2']
GRAPH_TYPES     = ['cfg', 'fcg']


def build_cmd(model, tool, gtype, h, l, epochs, patience, batch_size):
    run_tag = f'{model}_{tool}_{gtype}_h{h}_l{l}'
    out_json = RESULTS_DIR / f'search_{run_tag}.json'
    ckpt_suffix = f'_h{h}_l{l}'
    return [
        sys.executable, str(TRAIN_SCRIPT),
        '--model',             model,
        '--tool',              tool,
        '--graph-type',        gtype,
        '--processed-dir',     str(DATA_DIR),
        '--manifest',          str(MANIFEST),
        '--epochs',            str(epochs),
        '--batch_size',        str(batch_size),
        '--patience',          str(patience),
        '--lr',                '0.001',
        '--weight-decay',      '1e-4',
        '--hidden-channels',   str(h),
        '--num-layers',        str(l),
        '--binary',
        '--checkpoint-suffix', ckpt_suffix,
        '--output-json',       str(out_json),
    ], out_json, run_tag


def run_one(args_tuple):
    cmd, out_json, run_tag = args_tuple
    print(f'\n  Starting: {run_tag}', flush=True)
    proc = subprocess.run(cmd, cwd=str(PROJECT_ROOT),
                          capture_output=False)
    if proc.returncode != 0 or not out_json.exists():
        print(f'  WARNING: {run_tag} failed (rc={proc.returncode})', flush=True)
        return run_tag, None
    with open(out_json) as f:
        data = json.load(f)
    entry = data[0] if isinstance(data, list) and data else data
    print(f'  Done: {run_tag}  val_acc={entry.get("best_val_acc", 0):.4f}', flush=True)
    return run_tag, entry


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--epochs',     type=int, default=100)
    parser.add_argument('--patience',   type=int, default=15)
    parser.add_argument('--batch-size', type=int, default=64)
    parser.add_argument('--workers',    type=int, default=1,
                        help='Parallel workers (default 1 = serial)')
    args = parser.parse_args()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    all_jobs = []
    for model, tool, gtype, h, l in product(
            MODELS, TOOLS, GRAPH_TYPES, HIDDEN_CHANNELS, NUM_LAYERS):
        cmd, out_json, run_tag = build_cmd(
            model, tool, gtype, h, l, args.epochs, args.patience, args.batch_size)
        all_jobs.append((cmd, out_json, run_tag))

    total = len(all_jobs)
    print(f'Binary GNN Grid Search: {total} runs  '
          f'(workers={args.workers}, epochs={args.epochs}, patience={args.patience})')
    print(f'Results dir: {RESULTS_DIR}')
    print(f'Manifest:    {MANIFEST}')

    if not MANIFEST.exists():
        print('ERROR: manifest not found. Generate it first:')
        print('  python -c "import csv; ...' )
        sys.exit(1)

    run_results = {}  # run_tag -> entry

    if args.workers > 1:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(run_one, job): job[2] for job in all_jobs}
            done = 0
            for future in as_completed(futures):
                done += 1
                run_tag, entry = future.result()
                if entry:
                    run_results[run_tag] = entry
                print(f'  [{done}/{total}] completed', flush=True)
    else:
        for i, job in enumerate(all_jobs, 1):
            print(f'\n[{i}/{total}]', flush=True)
            run_tag, entry = run_one(job)
            if entry:
                run_results[run_tag] = entry

    # ── Select best config per (model, tool, graph_type) ──
    best_by_key = {}
    for (model, tool, gtype, h, l) in product(
            MODELS, TOOLS, GRAPH_TYPES, HIDDEN_CHANNELS, NUM_LAYERS):
        run_tag = f'{model}_{tool}_{gtype}_h{h}_l{l}'
        entry = run_results.get(run_tag)
        if not entry:
            continue
        config_key = f'{model}_{tool}_{gtype}'
        val_acc = entry.get('best_val_acc', 0.0)
        ckpt = (f'models/checkpoints/best_{model.lower()}_{tool}'
                f'_{gtype}_binary_h{h}_l{l}.pt')
        if config_key not in best_by_key or val_acc > best_by_key[config_key]['best_val_acc']:
            best_by_key[config_key] = {
                'model':           model,
                'tool':            tool,
                'graph_type':      gtype,
                'hidden_channels': h,
                'num_layers':      l,
                'best_val_acc':    val_acc,
                'test_accuracy':   entry.get('test_accuracy', 0.0),
                'checkpoint':      ckpt,
            }

    out_path = RESULTS_DIR / 'best_configs.json'
    with open(out_path, 'w') as f:
        json.dump(best_by_key, f, indent=2)

    print(f'\n{"="*60}')
    print(f'Grid search complete — {len(best_by_key)} best configs saved.')
    print(f'Output: {out_path}')
    print(f'{"="*60}')
    for key, cfg in sorted(best_by_key.items()):
        print(f'  {key:30s}  h={cfg["hidden_channels"]} l={cfg["num_layers"]}'
              f'  val={cfg["best_val_acc"]:.4f}  test={cfg["test_accuracy"]:.4f}')


if __name__ == '__main__':
    main()
