"""
Quick Binary GNN Training — 12 runs, fixed best hyperparameters.

Trains GCN and GIN for all 6 graph types (3 tools × CFG/FCG) with
fixed hyperparameters (hidden=128, layers=3) instead of a full grid search.

Usage (from project root):
    python scripts/run_binary_gnn_quick.py
    python scripts/run_binary_gnn_quick.py --workers 4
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

MODELS      = ['GCN', 'GIN']
TOOLS       = ['angr', 'ghidra', 'radare2']
GRAPH_TYPES = ['cfg', 'fcg']

HIDDEN   = 128
LAYERS   = 3
LR       = 0.001
WD       = 1e-4
BATCH    = 64


def build_cmd(model, tool, gtype, epochs, patience):
    tag      = f'{model}_{tool}_{gtype}'
    out_json = RESULTS_DIR / f'quick_{tag}.json'
    return [
        sys.executable, str(TRAIN_SCRIPT),
        '--model',           model,
        '--tool',            tool,
        '--graph-type',      gtype,
        '--processed-dir',   str(DATA_DIR),
        '--manifest',        str(MANIFEST),
        '--epochs',          str(epochs),
        '--batch_size',      str(BATCH),
        '--patience',        str(patience),
        '--lr',              str(LR),
        '--weight-decay',    str(WD),
        '--hidden-channels', str(HIDDEN),
        '--num-layers',      str(LAYERS),
        '--binary',
        '--output-json',     str(out_json),
    ], out_json, tag


def run_one(args_tuple):
    cmd, out_json, tag = args_tuple
    print(f'\n  Starting: {tag}', flush=True)
    proc = subprocess.run(cmd, cwd=str(PROJECT_ROOT))
    if proc.returncode != 0 or not out_json.exists():
        print(f'  WARNING: {tag} failed (rc={proc.returncode})', flush=True)
        return tag, None
    with open(out_json) as f:
        data = json.load(f)
    entry = data[0] if isinstance(data, list) and data else data
    print(f'  Done: {tag}  val={entry.get("best_val_acc", 0):.4f}'
          f'  test={entry.get("test_accuracy", 0):.4f}', flush=True)
    return tag, entry


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--epochs',   type=int, default=50)
    parser.add_argument('--patience', type=int, default=10)
    parser.add_argument('--workers',  type=int, default=1)
    args = parser.parse_args()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    if not MANIFEST.exists():
        print(f'ERROR: manifest not found at {MANIFEST}')
        sys.exit(1)

    jobs = []
    for model, tool, gtype in product(MODELS, TOOLS, GRAPH_TYPES):
        cmd, out_json, tag = build_cmd(model, tool, gtype, args.epochs, args.patience)
        jobs.append((cmd, out_json, tag))

    total = len(jobs)
    print(f'Binary GNN Quick Training: {total} runs')
    print(f'  Config: hidden={HIDDEN}, layers={LAYERS}, lr={LR}, epochs={args.epochs}, patience={args.patience}')
    print(f'  Workers: {args.workers}')
    print(f'  Results: {RESULTS_DIR}\n')

    run_results = {}

    if args.workers > 1:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(run_one, job): job[2] for job in jobs}
            done = 0
            for future in as_completed(futures):
                done += 1
                tag, entry = future.result()
                if entry:
                    run_results[tag] = entry
                print(f'  [{done}/{total}] completed', flush=True)
    else:
        for i, job in enumerate(jobs, 1):
            print(f'[{i}/{total}]', flush=True)
            tag, entry = run_one(job)
            if entry:
                run_results[tag] = entry

    # Build best_configs.json (same format as grid search)
    best_configs = {}
    for (model, tool, gtype) in product(MODELS, TOOLS, GRAPH_TYPES):
        tag = f'{model}_{tool}_{gtype}'
        entry = run_results.get(tag)
        if not entry:
            continue
        ckpt = (f'models/checkpoints/best_{model.lower()}_{tool}_{gtype}_binary.pt')
        best_configs[tag] = {
            'model':           model,
            'tool':            tool,
            'graph_type':      gtype,
            'hidden_channels': HIDDEN,
            'num_layers':      LAYERS,
            'best_val_acc':    entry.get('best_val_acc', 0.0),
            'test_accuracy':   entry.get('test_accuracy', 0.0),
            'checkpoint':      ckpt,
        }

    out_path = RESULTS_DIR / 'best_configs.json'
    with open(out_path, 'w') as f:
        json.dump(best_configs, f, indent=2)

    print(f'\n{"="*60}')
    print(f'Training complete — {len(best_configs)}/12 runs succeeded')
    print(f'{"="*60}')
    print(f'{"Config":<30} {"Val Acc":>8} {"Test Acc":>9}')
    print('-' * 50)
    for key in sorted(best_configs):
        cfg = best_configs[key]
        print(f'{key:<30} {cfg["best_val_acc"]:>8.4f} {cfg["test_accuracy"]:>9.4f}')
    print(f'\nNext: python scripts/evaluate_binary_gnn.py')


if __name__ == '__main__':
    main()
