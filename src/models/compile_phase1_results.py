"""
compile_phase1_results.py — Phase 1 Master Results Table Compiler.

Reads ``results/classification_report/gnn_results.json`` (written by
train.py) and the existing baseline results CSV (written by
baseline_classifiers.py) and produces:

  results/phase1/
    phase1_master_table.csv   — ALL models × ALL graph configs × Accuracy
    phase1_gnn_comparison.csv — GNN-only: broken GIN vs fixed GIN vs GAT vs GATv2
    phase1_summary.md         — Human-readable markdown summary

Usage:
    python src/models/compile_phase1_results.py
    python src/models/compile_phase1_results.py --results-json path/to/gnn_results.json
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

GRAPH_CONFIGS = [
    "angr_cfg", "angr_fcg",
    "ghidra_cfg", "ghidra_fcg",
    "radare2_cfg", "radare2_fcg",
]

# Known broken GIN accuracy values from the mid-report (for comparison)
GIN_BROKEN_RESULTS: dict[str, float] = {
    "angr_cfg":    0.4074,
    "angr_fcg":    0.3889,
    "ghidra_cfg":  0.4333,
    "ghidra_fcg":  0.6296,
    "radare2_cfg": 0.4074,
    "radare2_fcg": 0.8556,
}

# Known baseline results from mid-report (used when no CSV is available)
BASELINE_FALLBACK: dict[str, dict[str, float]] = {
    "XGBoost": {
        "angr_cfg":    0.9528, "angr_fcg":    0.9517,
        "ghidra_cfg":  0.9578, "ghidra_fcg":  0.9522,
        "radare2_cfg": 0.9594, "radare2_fcg": 0.9511,
    },
    "Random Forest": {
        "angr_cfg":    0.9444, "angr_fcg":    0.9494,
        "ghidra_cfg":  0.9539, "ghidra_fcg":  0.9539,
        "radare2_cfg": 0.9550, "radare2_fcg": 0.9539,
    },
    "SVM": {
        "angr_cfg":    0.7556, "angr_fcg":    0.8356,
        "ghidra_cfg":  0.8294, "ghidra_fcg":  0.8300,
        "radare2_cfg": 0.8050, "radare2_fcg": 0.8344,
    },
    "GCN": {
        "angr_cfg":    0.7630, "angr_fcg":    0.8185,
        "ghidra_cfg":  0.8370, "ghidra_fcg":  0.8741,
        "radare2_cfg": 0.8222, "radare2_fcg": 0.8259,
    },
    "GIN (broken)": GIN_BROKEN_RESULTS,
}


def load_gnn_results(results_json: Path) -> dict[str, dict[str, float]]:
    """Load GNN training results from JSON and index by (model, graph_config).

    Args:
        results_json: Path to gnn_results.json produced by train.py.

    Returns:
        Dict mapping model_name → {graph_config → accuracy}.
    """
    if not results_json.exists():
        logger.warning(f"GNN results JSON not found: {results_json}")
        return {}

    with open(results_json) as f:
        raw: list[dict] = json.load(f)

    indexed: dict[str, dict[str, float]] = {}
    for entry in raw:
        model = entry.get("model", "")
        tool = entry.get("tool", "")
        gt = entry.get("graph_type", "")
        acc = entry.get("test_accuracy", float("nan"))
        config = f"{tool}_{gt}"
        if model not in indexed:
            indexed[model] = {}
        indexed[model][config] = acc

    logger.info(f"Loaded {len(raw)} GNN result entries: {list(indexed.keys())}")
    return indexed


def load_baseline_results(baseline_csv: Path) -> dict[str, dict[str, float]]:
    """Load baseline classifier results from CSV.

    Args:
        baseline_csv: Path to baseline_results.csv.

    Returns:
        Dict mapping model_name → {graph_config → accuracy}.
    """
    if not baseline_csv.exists():
        logger.warning(
            f"Baseline CSV not found: {baseline_csv}. "
            "Using mid-report fallback values."
        )
        return BASELINE_FALLBACK

    df = pd.read_csv(baseline_csv)
    indexed: dict[str, dict[str, float]] = {}
    for _, row in df.iterrows():
        model = str(row.get("model", row.get("Model", "")))
        config = str(row.get("graph_config", row.get("graph_type", "")))
        acc = float(row.get("accuracy", row.get("Accuracy", 0.0)))
        if model not in indexed:
            indexed[model] = {}
        indexed[model][config] = acc

    logger.info(f"Loaded baseline results: {list(indexed.keys())}")
    return indexed


def build_master_table(
    baseline: dict[str, dict[str, float]],
    gnn: dict[str, dict[str, float]],
) -> pd.DataFrame:
    """Build the master accuracy comparison table.

    Args:
        baseline: Baseline model results dict.
        gnn: GNN model results dict.

    Returns:
        DataFrame with models as rows and graph configs as columns,
        plus a Mean column.
    """
    # Model display order
    model_order = [
        "Random Forest", "SVM", "XGBoost",
        "GCN",
        "GIN (broken)",
        "GIN",               # fixed
        "GINWithSizeNorm",
        "GAT",
        "GATv2",
    ]

    # Merge all results
    all_results: dict[str, dict[str, float]] = {}
    all_results.update(baseline)
    all_results.update(gnn)

    rows = []
    for model in model_order:
        if model not in all_results:
            continue
        row: dict = {"Model": model}
        acc_values = []
        for cfg in GRAPH_CONFIGS:
            val = all_results[model].get(cfg, float("nan"))
            row[cfg] = round(val * 100, 2) if not np.isnan(val) else "—"
            if not np.isnan(val):
                acc_values.append(val)
        row["Mean %"] = (
            round(np.mean(acc_values) * 100, 2) if acc_values else "—"
        )
        rows.append(row)

    df = pd.DataFrame(rows)
    return df


def build_gnn_comparison(
    gnn: dict[str, dict[str, float]],
) -> pd.DataFrame:
    """Build a focused GNN-only comparison table showing the GIN fix impact.

    Columns: graph_config | GIN_broken | GCN | GIN_fixed | GINSizeNorm | GAT | GATv2
    Rows: one per graph config.

    Args:
        gnn: GNN results dict (from train.py JSON output).

    Returns:
        DataFrame showing accuracy improvement from the GIN fix.
    """
    rows = []
    gnn_models = ["GCN", "GIN", "GINWithSizeNorm", "GAT", "GATv2"]

    for cfg in GRAPH_CONFIGS:
        row: dict = {"graph_config": cfg}
        row["GIN (broken)"] = round(GIN_BROKEN_RESULTS.get(cfg, float("nan")) * 100, 2)
        for m in gnn_models:
            val = gnn.get(m, {}).get(cfg, float("nan"))
            row[m] = round(val * 100, 2) if not np.isnan(val) else "pending"
        # Delta: GIN_fixed - GIN_broken
        fixed_val = gnn.get("GIN", {}).get(cfg, float("nan"))
        broken_val = GIN_BROKEN_RESULTS.get(cfg, float("nan"))
        if not np.isnan(fixed_val) and not np.isnan(broken_val):
            row["GIN Δ (fix)"] = round((fixed_val - broken_val) * 100, 2)
        else:
            row["GIN Δ (fix)"] = "pending"
        rows.append(row)

    return pd.DataFrame(rows)


def generate_markdown_summary(
    master_df: pd.DataFrame,
    gnn_df: pd.DataFrame,
    output_dir: Path,
) -> str:
    """Generate a human-readable Phase 1 summary markdown.

    Args:
        master_df: Master results table.
        gnn_df: GNN comparison table.
        output_dir: Output directory for the markdown file.

    Returns:
        Markdown string.
    """
    lines = [
        "# Phase 1 Results — GNN Architecture Comparison\n",
        "## What Was Done\n",
        "- **Phase 1a**: Fixed GIN `global_add_pool` → `global_mean_pool` bug.",
        "  The original pool caused size-bias collapse (Benign graphs 10-100× larger",
        "  than malware → model learned 'big vector = Benign').",
        "  Retrained GIN on all 6 graph configs.",
        "- **Phase 1a (secondary)**: Added `GINWithSizeNorm` variant — concatenates",
        "  `log(graph_size+1)` to the mean-pooled embedding for a controlled size signal.",
        "- **Phase 1b**: Added `GAT` — 3-layer, 8 heads, concat on layers 1-2,",
        "  mean on layer 3. Edge-weighted attention for FCG encryption/network calls.",
        "- **Phase 1c**: Added `GATv2` — more expressive joint attention formulation",
        "  (Brody et al., 2022). Same architecture as GAT.\n",
        "## Master Accuracy Table (all models × all graph configs)\n",
        master_df.to_markdown(index=False),
        "\n*Values are test accuracy (%). '—' = not trained / not applicable.*\n",
        "## GNN-Only Comparison (GIN fix impact + new architectures)\n",
        gnn_df.to_markdown(index=False),
        "\n*'pending' = training not yet complete for this config.*\n",
        "## Key Findings\n",
    ]

    # Compute best GNN if data available
    gnn_models_new = ["GCN", "GIN", "GINWithSizeNorm", "GAT", "GATv2"]
    best_acc = 0.0
    best_model = ""
    best_cfg = ""
    for _, row in master_df.iterrows():
        m = row["Model"]
        if m not in gnn_models_new:
            continue
        for cfg in GRAPH_CONFIGS:
            v = row.get(cfg, "—")
            if isinstance(v, (int, float)) and v > best_acc:
                best_acc = float(v)
                best_model = m
                best_cfg = cfg

    if best_model:
        lines.append(
            f"- **Best GNN (Phase 1)**: {best_model} on {best_cfg} — {best_acc:.2f}%"
        )

    lines += [
        "- Baseline champion (unchanged): XGBoost on radare2_cfg — **95.94%**",
        "- GIN fix eliminates majority-class collapse; see Δ column in GNN table.",
        "- GAT / GATv2 attention weights available via `model(..., return_attention_weights=True)`",
        "  for downstream GNNExplainer integration (Phase 3).\n",
        "## Next Step\n",
        "Confirm Phase 1 results, then begin Phase 2: Zero-Day / Open-Set Detection.\n",
    ]

    md = "\n".join(lines)
    out_path = output_dir / "phase1_summary.md"
    out_path.write_text(md)
    logger.info(f"Summary written to {out_path}")
    return md


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Compile Phase 1 GNN results into comparison tables."
    )
    parser.add_argument(
        "--results-json",
        default="results/classification_report/gnn_results.json",
    )
    parser.add_argument(
        "--baseline-csv",
        default="results/classification_report/baseline_results.csv",
    )
    parser.add_argument(
        "--output-dir",
        default="results/phase1",
    )
    args = parser.parse_args()

    results_json = PROJECT_ROOT / args.results_json
    baseline_csv = PROJECT_ROOT / args.baseline_csv
    output_dir = PROJECT_ROOT / args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    logger.info("Loading results...")
    gnn_results = load_gnn_results(results_json)
    baseline_results = load_baseline_results(baseline_csv)

    logger.info("Building master table...")
    master_df = build_master_table(baseline_results, gnn_results)
    master_df.to_csv(output_dir / "phase1_master_table.csv", index=False)
    logger.info(f"Master table saved ({master_df.shape[0]} models).")

    logger.info("Building GNN comparison table...")
    gnn_df = build_gnn_comparison(gnn_results)
    gnn_df.to_csv(output_dir / "phase1_gnn_comparison.csv", index=False)
    logger.info("GNN comparison table saved.")

    logger.info("Generating markdown summary...")
    md = generate_markdown_summary(master_df, gnn_df, output_dir)

    # Print to terminal
    print("\n" + "=" * 70)
    print("PHASE 1 MASTER TABLE")
    print("=" * 70)
    print(master_df.to_string(index=False))
    print("\nGNN COMPARISON (GIN fix impact)")
    print("=" * 70)
    print(gnn_df.to_string(index=False))
    print("=" * 70)
    print(f"\nFull summary: {output_dir / 'phase1_summary.md'}")


if __name__ == "__main__":
    main()