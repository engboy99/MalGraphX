"""
Level 2d: Feature Stability Analysis — Coefficient of Variation (CV) across Tools.

For each binary processed by all 3 decompilers, this script:
  1. Loads the FCG/CFG graph from each tool
  2. Extracts the same 36 features (10 topo + 26 spectral)
  3. Computes CV = std / |mean| per feature across the 3 tool outputs
  4. Generates a summary table and heatmap showing which features are
     stable (CV < 0.1) vs tool-dependent (CV > 0.5)

Usage:
    python src/decompiler/feature_stability.py \
        --processed data/processed \
        --graph-type fcg \
        --manifest data/processed/balanced_manifest.txt \
        --output results/feature_stability_report/
"""

import os
import sys
import pickle
import argparse
import logging
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns

# Add project root to path
project_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(project_root))

from src.features.topological_features import extract_topological_features
from src.features.spectral_features import extract_spectral_features

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

TOOLS = ['angr', 'ghidra', 'radare2']


def load_manifest_families(manifest_path):
    """Build a binary_name -> family mapping from the manifest file."""
    family_map = {}
    FAMILIES = {'Benign', 'Locker', 'Mediyes', 'Winwebsec', 'Zbot', 'Zeroaccess'}
    with open(manifest_path, 'r') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            bname = Path(line).stem
            for fam in FAMILIES:
                if fam in line:
                    family_map[bname] = fam
                    break
            else:
                family_map[bname] = 'Unknown'
    return family_map


def load_graph(processed_dir, tool, graph_type, binary_name):
    """Load a single graph pickle file."""
    folder = f'{tool}_{graph_type}_graphs'
    pkl_path = Path(processed_dir) / folder / f'{binary_name}_run1.pkl'
    if not pkl_path.exists():
        return None
    with open(pkl_path, 'rb') as f:
        return pickle.load(f)


def extract_features(graph):
    """Extract topological + spectral features from a graph."""
    topo = extract_topological_features(graph)
    spec = extract_spectral_features(graph)
    return {**topo, **spec}


def run_feature_stability(processed_dir, manifest_path, output_dir, graph_type='fcg'):
    """Main feature stability analysis."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    family_map = load_manifest_families(manifest_path)
    binary_names = list(family_map.keys())
    logger.info(f"Manifest has {len(binary_names)} binaries")

    # Step 1: Find binaries that have graphs from ALL 3 tools
    common_binaries = []
    for bname in binary_names:
        has_all = all(
            (Path(processed_dir) / f'{tool}_{graph_type}_graphs' / f'{bname}_run1.pkl').exists()
            for tool in TOOLS
        )
        if has_all:
            common_binaries.append(bname)

    logger.info(f"Found {len(common_binaries)} binaries with {graph_type.upper()} graphs from all 3 tools")

    if not common_binaries:
        logger.error("No common binaries found. Cannot compute feature stability.")
        return

    # Step 2: Extract features for each binary from each tool
    logger.info("Extracting features from all tools...")
    all_features = []  # List of dicts: {binary, tool, family, feat1, feat2, ...}

    for i, bname in enumerate(common_binaries):
        if (i + 1) % 100 == 0:
            logger.info(f"  Processing {i+1}/{len(common_binaries)}...")

        for tool in TOOLS:
            graph = load_graph(processed_dir, tool, graph_type, bname)
            if graph is None:
                continue
            feats = extract_features(graph)
            feats['binary'] = bname
            feats['tool'] = tool
            feats['family'] = family_map.get(bname, 'Unknown')
            all_features.append(feats)

    features_df = pd.DataFrame(all_features)
    meta_cols = ['binary', 'tool', 'family']
    feature_cols = [c for c in features_df.columns if c not in meta_cols]

    logger.info(f"Feature matrix: {features_df.shape[0]} rows x {len(feature_cols)} features")
    features_df.to_csv(output_dir / 'per_tool_features.csv', index=False)

    # Step 3: Compute CV per feature per binary
    logger.info("Computing Coefficient of Variation per feature...")

    cv_rows = []
    for bname in common_binaries:
        binary_data = features_df[features_df['binary'] == bname]
        if len(binary_data) < 3:
            continue

        row = {'binary': bname, 'family': family_map.get(bname, 'Unknown')}
        for feat in feature_cols:
            values = binary_data[feat].replace([np.inf, -np.inf], np.nan).dropna().values
            if len(values) < 2:
                row[feat] = np.nan
            else:
                mean = np.mean(values)
                std = np.std(values)
                if abs(mean) > 1e-10:
                    row[feat] = std / abs(mean)
                elif std < 1e-10:
                    row[feat] = 0.0  # All values are ~0
                else:
                    row[feat] = np.nan  # Mean is 0 but values differ
        cv_rows.append(row)

    cv_df = pd.DataFrame(cv_rows)
    cv_df.to_csv(output_dir / 'feature_cv_per_binary.csv', index=False)

    # Step 4: Aggregate CV stats
    logger.info("Generating summary statistics...")
    cv_summary = []
    for feat in feature_cols:
        vals = cv_df[feat].dropna()
        if len(vals) == 0:
            continue
        cv_summary.append({
            'feature': feat,
            'mean_cv': vals.mean(),
            'median_cv': vals.median(),
            'std_cv': vals.std(),
            'pct_stable': (vals < 0.1).sum() / len(vals) * 100,    # CV < 0.1
            'pct_moderate': ((vals >= 0.1) & (vals < 0.5)).sum() / len(vals) * 100,
            'pct_unstable': (vals >= 0.5).sum() / len(vals) * 100,  # CV >= 0.5
        })

    summary_df = pd.DataFrame(cv_summary).sort_values('mean_cv')
    summary_df.to_csv(output_dir / 'feature_cv_summary.csv', index=False)

    # Step 5: Visualizations
    logger.info("Generating visualizations...")
    sns.set_theme(style='whitegrid', font_scale=1.0)

    # Plot 1: CV bar chart (all features)
    fig, ax = plt.subplots(figsize=(12, max(6, len(summary_df) * 0.3)))
    colors = ['#2ecc71' if v < 0.1 else '#f39c12' if v < 0.5 else '#e74c3c'
              for v in summary_df['mean_cv']]
    ax.barh(summary_df['feature'], summary_df['mean_cv'], color=colors)
    ax.axvline(x=0.1, color='green', linestyle='--', alpha=0.7, label='Stable (CV<0.1)')
    ax.axvline(x=0.5, color='red', linestyle='--', alpha=0.7, label='Unstable (CV≥0.5)')
    ax.set_xlabel('Mean Coefficient of Variation')
    ax.set_title(f'Feature Stability Across Decompilers ({graph_type.upper()})')
    ax.legend(loc='lower right')
    fig.tight_layout()
    fig.savefig(output_dir / 'feature_cv_barplot.png', dpi=150)
    plt.close(fig)

    # Plot 2: Per-family CV heatmap for top features
    topo_features = [f for f in feature_cols if not f.startswith(('laplacian_eig_', 'hks_', 'wks_'))]
    if topo_features and len(cv_df) > 0:
        family_cv = cv_df.groupby('family')[topo_features].mean()
        fig, ax = plt.subplots(figsize=(12, max(4, len(family_cv) * 0.8)))
        sns.heatmap(family_cv, annot=True, fmt='.2f', cmap='RdYlGn_r',
                    vmin=0, vmax=1, ax=ax, linewidths=0.5)
        ax.set_title(f'Mean Feature CV by Family ({graph_type.upper()})')
        fig.tight_layout()
        fig.savefig(output_dir / 'feature_cv_family_heatmap.png', dpi=150)
        plt.close(fig)

    # Plot 3: Per-tool feature comparison for key features
    key_features = ['num_nodes', 'num_edges', 'density', 'avg_degree',
                    'clustering_coefficient', 'num_cycles']
    key_features = [f for f in key_features if f in feature_cols]
    if key_features:
        fig, axes = plt.subplots(2, 3, figsize=(15, 8))
        axes = axes.flatten()
        for i, feat in enumerate(key_features[:6]):
            ax = axes[i]
            feat_data = features_df[['tool', feat]].copy()
            feat_data[feat] = feat_data[feat].replace([np.inf, -np.inf], np.nan)
            sns.boxplot(data=feat_data, x='tool', y=feat, ax=ax, palette='Set2')
            ax.set_title(feat, fontsize=10)
            ax.set_xlabel('')
        for j in range(len(key_features), 6):
            axes[j].set_visible(False)
        fig.suptitle(f'Feature Values by Tool ({graph_type.upper()})', fontsize=13)
        fig.tight_layout()
        fig.savefig(output_dir / 'feature_comparison_boxplot.png', dpi=150)
        plt.close(fig)

    # Step 6: Generate report
    logger.info("Generating report...")
    report = []
    report.append(f"# Level 2d: Feature Stability Report ({graph_type.upper()})\n")
    report.append(f"**Binaries analyzed:** {len(common_binaries)}\n")
    report.append(f"**Features extracted:** {len(feature_cols)}\n")
    report.append(f"**Graph type:** {graph_type.upper()}\n")

    stable = summary_df[summary_df['mean_cv'] < 0.1]
    moderate = summary_df[(summary_df['mean_cv'] >= 0.1) & (summary_df['mean_cv'] < 0.5)]
    unstable = summary_df[summary_df['mean_cv'] >= 0.5]

    report.append(f"\n## Summary\n")
    report.append(f"- **Stable features** (CV < 0.1): **{len(stable)}** / {len(summary_df)}")
    report.append(f"- **Moderate features** (0.1 ≤ CV < 0.5): **{len(moderate)}** / {len(summary_df)}")
    report.append(f"- **Unstable features** (CV ≥ 0.5): **{len(unstable)}** / {len(summary_df)}\n")

    report.append(f"\n## Stable Features (CV < 0.1) — Tool-Independent\n")
    report.append("| Feature | Mean CV | Median CV | % Binaries Stable |")
    report.append("|---------|---------|-----------|-------------------|")
    for _, row in stable.iterrows():
        report.append(f"| {row['feature']} | {row['mean_cv']:.4f} | {row['median_cv']:.4f} | {row['pct_stable']:.1f}% |")

    report.append(f"\n## Moderate Features (0.1 ≤ CV < 0.5)\n")
    report.append("| Feature | Mean CV | Median CV | % Binaries Stable |")
    report.append("|---------|---------|-----------|-------------------|")
    for _, row in moderate.iterrows():
        report.append(f"| {row['feature']} | {row['mean_cv']:.4f} | {row['median_cv']:.4f} | {row['pct_stable']:.1f}% |")

    report.append(f"\n## Unstable Features (CV ≥ 0.5) — Tool-Dependent\n")
    report.append("| Feature | Mean CV | Median CV | % Binaries Unstable |")
    report.append("|---------|---------|-----------|---------------------|")
    for _, row in unstable.iterrows():
        report.append(f"| {row['feature']} | {row['mean_cv']:.4f} | {row['median_cv']:.4f} | {row['pct_unstable']:.1f}% |")

    report.append("\n## Interpretation\n")
    report.append("> - **Stable features** can be safely used for ML regardless of decompiler choice.")
    report.append("> - **Unstable features** are highly sensitive to decompiler — their values change drastically.")
    report.append("> - This directly answers RQ1: decompiler choice affects feature extraction, but the impact varies by feature type.\n")

    report_path = output_dir / 'feature_stability_report.md'
    with open(report_path, 'w') as f:
        f.write('\n'.join(report))

    logger.info(f"Report saved to: {report_path}")
    logger.info("Feature stability analysis complete!")


def main():
    parser = argparse.ArgumentParser(description='Level 2d: Feature stability across decompilers')
    parser.add_argument('--processed', '-p', default='data/processed')
    parser.add_argument('--manifest', '-m', required=True)
    parser.add_argument('--graph-type', '-g', default='fcg', choices=['fcg', 'cfg'])
    parser.add_argument('--output', '-o', default='results/feature_stability_report')
    args = parser.parse_args()
    run_feature_stability(args.processed, args.manifest, args.output, args.graph_type)


if __name__ == '__main__':
    main()
