"""
Re-run missing binary GNN jobs after the previous run was interrupted.

Completed: GCN_angr_fcg, GCN_ghidra_fcg, GCN_radare2_fcg
Skipped:   GCN_angr_cfg, GIN_angr_cfg  (angr CFG graphs too slow on CPU)

Phase 1 (parallel, 3 workers): GIN FCG runs
Phase 2 (serial): GCN/GIN CFG runs for ghidra and radare2

Usage (from project root):
    python scripts/run_missing_gnn.py
"""

import sys
import json
import subprocess
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TRAIN_SCRIPT = PROJECT_ROOT / 'src' / 'models' / 'train.py'
RESULTS_DIR  = PROJECT_ROOT / 'results' / 'binary_gnn_results'
DATA_DIR     = PROJECT_ROOT / 'data' / 'common_graphs'
MANIFEST     = DATA_DIR / 'common_manifest_labeled.txt'

HIDDEN  = 128
LAYERS  = 3
LR      = 0.001
WD      = 1e-4
BATCH   = 64
EPOCHS  = 50
PATIENCE = 10


def build_cmd(model, tool, gtype):
    tag      = f'{model}_{tool}_{gtype}'
    out_json = RESULTS_DIR / f'quick_{tag}.json'
    return [
        sys.executable, str(TRAIN_SCRIPT),
        '--model',           model,
        '--tool',            tool,
        '--graph-type',      gtype,
        '--processed-dir',   str(DATA_DIR),
        '--manifest',        str(MANIFEST),
        '--epochs',          str(EPOCHS),
        '--batch_size',      str(BATCH),
        '--patience',        str(PATIENCE),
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
    entry = data[0] if isinstance(data, list) else data
    print(f'  Done: {tag}  val={entry.get("best_val_acc", 0):.4f}'
          f'  test={entry.get("test_accuracy", 0):.4f}', flush=True)
    return tag, entry


def already_done(model, tool, gtype):
    out_json = RESULTS_DIR / f'quick_{model}_{tool}_{gtype}.json'
    return out_json.exists()


def main():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    # Phase 1: GIN FCG (fast — run in parallel)
    fcg_gin_jobs = []
    for tool in ['angr', 'ghidra', 'radare2']:
        if not already_done('GIN', tool, 'fcg'):
            fcg_gin_jobs.append(build_cmd('GIN', tool, 'fcg'))
        else:
            print(f'  Skip (done): GIN_{tool}_fcg')

    if fcg_gin_jobs:
        print(f'\n=== Phase 1: {len(fcg_gin_jobs)} GIN FCG runs (3 parallel workers) ===')
        with ProcessPoolExecutor(max_workers=3) as pool:
            futures = {pool.submit(run_one, j): j[2] for j in fcg_gin_jobs}
            done = 0
            for fut in as_completed(futures):
                done += 1
                tag, entry = fut.result()
                print(f'  [{done}/{len(fcg_gin_jobs)}] completed', flush=True)

    # Phase 2: CFG runs for ghidra and radare2 (serial — slow graphs)
    cfg_jobs = []
    for model in ['GCN', 'GIN']:
        for tool in ['ghidra', 'radare2']:
            if not already_done(model, tool, 'cfg'):
                cfg_jobs.append(build_cmd(model, tool, 'cfg'))
            else:
                print(f'  Skip (done): {model}_{tool}_cfg')

    if cfg_jobs:
        print(f'\n=== Phase 2: {len(cfg_jobs)} CFG runs (serial) ===')
        for i, job in enumerate(cfg_jobs, 1):
            print(f'\n[{i}/{len(cfg_jobs)}]', flush=True)
            run_one(job)

    # Build best_configs.json from all available results
    print('\n=== Building best_configs.json ===')
    all_results = {}
    for f in sorted(RESULTS_DIR.glob('quick_*.json')):
        data = json.load(open(f))
        entry = data[0] if isinstance(data, list) else data
        key = f'{entry["model"]}_{entry["tool"]}_{entry["graph_type"]}'
        ckpt = f'models/checkpoints/best_{entry["model"].lower()}_{entry["tool"]}_{entry["graph_type"]}_binary.pt'
        all_results[key] = {
            'model':           entry['model'],
            'tool':            entry['tool'],
            'graph_type':      entry['graph_type'],
            'hidden_channels': HIDDEN,
            'num_layers':      LAYERS,
            'best_val_acc':    entry.get('best_val_acc', 0.0),
            'test_accuracy':   entry.get('test_accuracy', 0.0),
            'checkpoint':      ckpt,
        }

    out_path = RESULTS_DIR / 'best_configs.json'
    with open(out_path, 'w') as f:
        json.dump(all_results, f, indent=2)

    print(f'\n{"="*60}')
    print(f'Total completed runs: {len(all_results)}/12')
    print(f'(angr_cfg skipped — too slow for CPU training)')
    print(f'{"="*60}')
    print(f'{"Config":<30} {"Val Acc":>8} {"Test Acc":>9}')
    print('-' * 50)
    for key in sorted(all_results):
        cfg = all_results[key]
        print(f'{key:<30} {cfg["best_val_acc"]:>8.4f} {cfg["test_accuracy"]:>9.4f}')
    print(f'\nNext: python scripts/evaluate_binary_gnn.py')


if __name__ == '__main__':
    main()
