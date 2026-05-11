"""
Batch Runner: Processes multiple binaries through all 3 decompilers in parallel.

Usage:
    # Laptop (testing with few workers)
    python src/decompiler/batch_runner.py --input data/raw/bodmas/ --output data/processed/ --workers 4

    # GPU Server (full batch with many workers)
    python src/decompiler/batch_runner.py --input data/raw/bodmas/ --output data/processed/ --workers 24
"""

import os
import sys
import time
import pickle
import signal
import logging
import argparse
import csv
from pathlib import Path
from multiprocessing import Pool, TimeoutError as MPTimeoutError
from datetime import datetime

# Add project root to path
project_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(project_root))

# Ensure radare2 (installed in ~/.local/bin) is in PATH for worker processes
_local_bin = str(Path.home() / ".local" / "bin")
if _local_bin not in os.environ.get("PATH", ""):
    os.environ["PATH"] = _local_bin + os.pathsep + os.environ.get("PATH", "")

from src.decompiler.angr_extractor import AngrExtractor
from src.decompiler.ghidra_extractor import GhidraExtractor
from src.decompiler.radare2_extractor import Radare2Extractor

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.StreamHandler(),
    ]
)
logger = logging.getLogger(__name__)

# Maximum time (seconds) allowed for a single binary extraction
TIMEOUT_SECONDS = 300  # 5 minutes


def extract_single(args):
    """
    Worker function that runs a single decompiler on a single binary.
    Returns a dict with the result metadata.
    """
    binary_path, tool_name, output_dir, run_idx, graph_type = args
    binary_name = Path(binary_path).stem
    result = {
        'binary': binary_name,
        'tool': tool_name,
        'run': run_idx,
        'graph_type': graph_type,
        'status': 'FAILED',
        'nodes': 0,
        'edges': 0,
        'time_seconds': 0.0,
        'error': ''
    }

    start_time = time.time()

    try:
        if tool_name == 'angr':
            extractor = AngrExtractor(binary_path)
        elif tool_name == 'ghidra':
            extractor = GhidraExtractor(binary_path)
        elif tool_name == 'radare2':
            extractor = Radare2Extractor(binary_path)
        else:
            result['error'] = f'Unknown tool: {tool_name}'
            return result

        # Call the appropriate extraction method based on graph_type
        if graph_type == 'cfg':
            graph = extractor.extract_cfg()
        else:
            graph = extractor.extract_cg()

        elapsed = time.time() - start_time
        result['time_seconds'] = round(elapsed, 2)

        if graph is not None and graph.number_of_nodes() > 0:
            # Save graph as pickle — folder name reflects graph type
            folder_name = f'{tool_name}_cfg_graphs' if graph_type == 'cfg' else f'{tool_name}_fcg_graphs'
            output_path = Path(output_dir) / folder_name / f'{binary_name}_run{run_idx}.pkl'
            output_path.parent.mkdir(parents=True, exist_ok=True)

            with open(output_path, 'wb') as f:
                pickle.dump(graph, f)

            result['status'] = 'SUCCESS'
            result['nodes'] = graph.number_of_nodes()
            result['edges'] = graph.number_of_edges()
        else:
            result['error'] = 'Extractor returned None or empty graph'

    except Exception as e:
        elapsed = time.time() - start_time
        result['time_seconds'] = round(elapsed, 2)
        result['error'] = str(e)[:200]  # Truncate long errors

    return result


# Known class names in dataset directory structure
KNOWN_CLASSES = {'Benign', 'Locker', 'Mediyes', 'Winwebsec', 'Zbot', 'Zeroaccess'}


def detect_class(binary_path):
    """Detect the malware class from the file path directory components."""
    for part in Path(binary_path).parts:
        if part in KNOWN_CLASSES:
            return part
    return 'Unknown'


def find_binaries(input_dir):
    """
    Recursively finds all files in the input directory.
    Filters out common non-binary files.
    """
    skip_extensions = {'.txt', '.md', '.csv', '.json', '.yaml', '.yml', '.log',
                       '.py', '.sh', '.bat', '.ps1', '.gitignore', '.pkl', '.png',
                       '.jpg', '.pdf', '.html', '.css', '.js'}
    binaries = []

    for root, dirs, files in os.walk(input_dir):
        # Skip hidden directories
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for fname in files:
            if Path(fname).suffix.lower() not in skip_extensions:
                binaries.append(os.path.join(root, fname))

    return sorted(binaries)


def stratified_sample(binaries, limit):
    """
    Pick `limit` binaries evenly across detected classes.
    Each class gets floor(limit / num_classes) samples.
    Remaining slots filled from largest classes.
    """
    from collections import defaultdict
    import math

    # Group by class
    class_bins = defaultdict(list)
    for b in binaries:
        cls = detect_class(b)
        class_bins[cls].append(b)

    num_classes = len(class_bins)
    per_class = limit // num_classes
    remainder = limit % num_classes

    sampled = []
    classes_sorted = sorted(class_bins.keys(), key=lambda c: -len(class_bins[c]))
    for i, cls in enumerate(classes_sorted):
        # Give one extra to the largest classes to fill remainder
        n = per_class + (1 if i < remainder else 0)
        sampled.extend(class_bins[cls][:n])

    logger.info(f"Stratified sample: {len(sampled)} binaries across {num_classes} classes")
    for cls in classes_sorted:
        count = sum(1 for b in sampled if detect_class(b) == cls)
        logger.info(f"  {cls}: {count}")

    return sampled


def run_batch(input_dir, output_dir, tools, workers, limit=None, runs=1, skip_existing=False, stratified=False, manifest=None, graph_type='fcg'):
    """
    Main batch processing function.
    
    Args:
        input_dir: Directory containing raw binaries
        output_dir: Directory to save extracted graphs
        tools: List of decompiler names to use
        workers: Number of parallel workers
        limit: Optional limit on number of binaries to process
        runs: Number of times to run each tool on each binary (for consistency)
        skip_existing: If True, skip binaries that already have a .pkl output file
        stratified: If True, sample evenly across classes (requires --limit)
        manifest: Path to a manifest file listing exact binaries to process (one per line)
        graph_type: 'fcg' for Function Call Graphs, 'cfg' for Control Flow Graphs
    """
    if manifest:
        # Load exact binary list from manifest file
        with open(manifest, 'r') as f:
            binaries = [line.strip() for line in f if line.strip()]
        logger.info(f"Loaded {len(binaries)} binaries from manifest: {manifest}")
    else:
        binaries = find_binaries(input_dir)

    if not binaries:
        logger.error(f"No binaries found")
        return

    if stratified and limit:
        binaries = stratified_sample(binaries, limit)

    logger.info(f"Found {len(binaries)} binaries")
    logger.info(f"Tools: {tools}")
    logger.info(f"Graph type: {graph_type.upper()}")
    logger.info(f"Workers: {workers}")
    logger.info(f"Output: {output_dir}")

    # Create output directories
    for tool in tools:
        folder_name = f'{tool}_cfg_graphs' if graph_type == 'cfg' else f'{tool}_fcg_graphs'
        (Path(output_dir) / folder_name).mkdir(parents=True, exist_ok=True)

    # Build task list: (binary_path, tool_name, output_dir, run_idx) for each combination
    tasks = []
    skipped = 0
    for binary_path in binaries:
        for tool in tools:
            for r in range(1, runs + 1):
                if skip_existing:
                    binary_name = Path(binary_path).stem
                    folder_name = f'{tool}_cfg_graphs' if graph_type == 'cfg' else f'{tool}_fcg_graphs'
                    output_path = Path(output_dir) / folder_name / f'{binary_name}_run{r}.pkl'
                    if output_path.exists():
                        skipped += 1
                        continue
                tasks.append((binary_path, tool, output_dir, r, graph_type))
        if limit and not stratified and len(tasks) >= limit:
            break

    if skip_existing:
        logger.info(f"Skipped {skipped} already-completed tasks (--skip-existing)")
    logger.info(f"Total tasks: {len(tasks)} ({len(binaries)} binaries × {len(tools)} tools × {runs} runs)")
    logger.info("=" * 60)

    # Run in parallel
    all_results = []
    completed = 0
    total = len(tasks)

    with Pool(processes=workers) as pool:
        for result in pool.imap_unordered(extract_single, tasks):
            completed += 1
            status_icon = "✓" if result['status'] == 'SUCCESS' else "✗"
            logger.info(
                f"[{completed}/{total}] {status_icon} {result['tool']:8s} | "
                f"{result['binary'][:40]:40s} | "
                f"{result['nodes']:5d} nodes | "
                f"{result['time_seconds']:6.1f}s"
            )
            all_results.append(result)

    # Save results log as CSV
    log_path = Path(output_dir) / 'batch_results.csv'
    with open(log_path, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['binary', 'tool', 'run', 'graph_type', 'status', 'nodes', 'edges', 'time_seconds', 'error'])
        writer.writeheader()
        writer.writerows(all_results)

    # Print summary
    logger.info("=" * 60)
    logger.info("BATCH PROCESSING COMPLETE")
    logger.info("=" * 60)

    for tool in tools:
        tool_results = [r for r in all_results if r['tool'] == tool]
        successes = sum(1 for r in tool_results if r['status'] == 'SUCCESS')
        failures = len(tool_results) - successes
        avg_time = sum(r['time_seconds'] for r in tool_results) / max(len(tool_results), 1)
        avg_nodes = sum(r['nodes'] for r in tool_results if r['status'] == 'SUCCESS') / max(successes, 1)

        failure_rate = (failures / len(tool_results) * 100) if tool_results else 0

        logger.info(
            f"  {tool:8s} | "
            f"Success: {successes}/{len(tool_results)} | "
            f"Failure Rate: {failure_rate:.1f}% | "
            f"Avg Time: {avg_time:.1f}s | "
            f"Avg Nodes: {avg_nodes:.0f}"
        )

    logger.info(f"\nResults saved to: {log_path}")


def main():
    parser = argparse.ArgumentParser(description='Batch decompiler runner for malware binaries')
    parser.add_argument('--input', '-i', default='data/raw/Dataset', help='Directory containing raw binaries')
    parser.add_argument('--output', '-o', default='data/processed', help='Output directory for extracted graphs')
    parser.add_argument('--workers', '-w', type=int, default=4, help='Number of parallel workers')
    parser.add_argument('--tools', '-t', nargs='+', default=['angr', 'ghidra', 'radare2'],
                        choices=['angr', 'ghidra', 'radare2'],
                        help='Which decompilers to use')
    parser.add_argument('--limit', '-l', type=int, default=None, help='Limit number of binaries to process')
    parser.add_argument('--runs', '-r', type=int, default=1, help='Number of runs per binary for consistency checking')
    parser.add_argument('--skip-existing', action='store_true', help='Skip binaries that already have output .pkl files (for resuming interrupted runs)')
    parser.add_argument('--stratified', action='store_true', help='Sample evenly across classes when using --limit (prevents class imbalance in subset runs)')
    parser.add_argument('--manifest', '-m', type=str, default=None,
                        help='Path to a manifest file listing exact binaries to process (one path per line). '
                             'Ensures all experiments use the same dataset. Overrides --input.')
    parser.add_argument('--graph-type', '-g', choices=['fcg', 'cfg'], default='fcg',
                        help='Graph type to extract: fcg (Function Call Graph) or cfg (Control Flow Graph)')

    args = parser.parse_args()

    # Add file logging
    log_dir = Path(args.output) / 'logs'
    log_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    file_handler = logging.FileHandler(log_dir / f'batch_{timestamp}.log')
    file_handler.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(message)s'))
    logger.addHandler(file_handler)

    run_batch(
        input_dir=args.input,
        output_dir=args.output,
        tools=args.tools,
        workers=args.workers,
        limit=args.limit,
        runs=args.runs,
        skip_existing=args.skip_existing,
        stratified=args.stratified,
        manifest=args.manifest,
        graph_type=args.graph_type,
    )


if __name__ == '__main__':
    main()
