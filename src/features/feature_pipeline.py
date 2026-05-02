"""
Feature Extraction Pipeline for MalNet-Tiny Dataset.

End-to-end pipeline that:
  1. Loads MalNet-Tiny graphs from edgelist files
  2. Extracts topological + spectral features
  3. Saves feature matrix as CSV
  4. Runs feature importance analysis (correlation, mutual info)
  5. Generates:
     - Feature correlation heatmap
     - Feature distribution plots per malware family
     - Feature importance bar chart
  6. Writes O2 feature importance report

Usage:
    python src/features/feature_pipeline.py
    python src/features/feature_pipeline.py --data-dir data/raw/malnet_tiny/malnet-graphs-tiny --output results/feature_report
"""

import os
import sys
import argparse
import logging
from pathlib import Path
from collections import Counter

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
import networkx as nx
import yaml
from tqdm import tqdm

# Add project root to path
project_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(project_root))

from src.features.topological_features import extract_topological_features
from src.features.spectral_features import extract_spectral_features

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# Config Loader
# ─────────────────────────────────────────────

def load_config():
    """Load project config from config/config.yaml."""
    config_path = project_root / 'config' / 'config.yaml'
    if config_path.exists():
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)
    return {}


# ─────────────────────────────────────────────
# Data Loading
# ─────────────────────────────────────────────

def load_malnet_graphs(data_dir, limit_per_family=None):
    """
    Load MalNet-Tiny edgelist files into NetworkX graphs.

    MalNet-Tiny directory structure:
        data_dir/
            addisplay/kuguo/        *.edgelist
            adware/airpush/         *.edgelist
            benign/benign/          *.edgelist
            downloader/jiagu/       *.edgelist
            trojan/artemis/         *.edgelist

    Parameters
    ----------
    data_dir : str or Path
        Root directory of MalNet-Tiny dataset.
    limit_per_family : int, optional
        If set, limit the number of graphs loaded per family.

    Returns
    -------
    list of dict
        Each dict has keys: 'graph', 'label', 'family', 'hash'
    """
    data_dir = Path(data_dir)
    samples = []

    if not data_dir.exists():
        logger.error(f"Data directory not found: {data_dir}")
        return samples

    # Walk the two-level hierarchy: type/family/
    for type_dir in sorted(data_dir.iterdir()):
        if not type_dir.is_dir() or type_dir.name.startswith('.'):
            continue
        type_name = type_dir.name  # e.g. 'trojan', 'benign', ...

        for family_dir in sorted(type_dir.iterdir()):
            if not family_dir.is_dir():
                continue
            family_name = family_dir.name  # e.g. 'artemis', 'benign', ...

            edgelists = sorted(family_dir.glob('*.edgelist'))
            if limit_per_family:
                edgelists = edgelists[:limit_per_family]

            logger.info(f"Loading {len(edgelists)} graphs from {type_name}/{family_name}")

            for edgelist_path in edgelists:
                try:
                    graph = nx.read_edgelist(str(edgelist_path), create_using=nx.DiGraph())
                    samples.append({
                        'graph': graph,
                        'label': type_name,
                        'family': family_name,
                        'hash': edgelist_path.stem,
                    })
                except Exception as e:
                    logger.warning(f"Failed to load {edgelist_path.name}: {e}")

    logger.info(f"Total graphs loaded: {len(samples)}")

    # Print class distribution
    label_counts = Counter(s['label'] for s in samples)
    for label, count in sorted(label_counts.items()):
        logger.info(f"  {label}: {count}")

    return samples


# ─────────────────────────────────────────────
# Feature Extraction
# ─────────────────────────────────────────────

def extract_all_features(samples, config=None):
    """
    Extract topological + spectral features for all samples.

    Parameters
    ----------
    samples : list of dict
        Each dict must have 'graph', 'label', 'family', 'hash'.
    config : dict, optional
        Project configuration dict.

    Returns
    -------
    pd.DataFrame
        DataFrame with feature columns + 'label', 'family', 'hash'.
    """
    # Read spectral config
    spectral_cfg = {}
    if config:
        feat_cfg = config.get('features', {})
        spectral_cfg = feat_cfg.get('spectral', {})

    num_eigenvalues = spectral_cfg.get('num_eigenvalues', 20)
    hks_t = spectral_cfg.get('heat_kernel_t', [1.0, 5.0, 10.0])
    wks_e = spectral_cfg.get('wave_kernel_e', [1.0, 2.0, 5.0])

    rows = []
    for sample in tqdm(samples, desc="Extracting features"):
        graph = sample['graph']

        # Topological features
        topo = extract_topological_features(graph)

        # Spectral features
        spec = extract_spectral_features(
            graph,
            num_eigenvalues=num_eigenvalues,
            hks_t=hks_t,
            wks_e=wks_e,
        )

        # Combine
        row = {**topo, **spec}
        row['label'] = sample['label']
        row['family'] = sample['family']
        row['hash'] = sample['hash']
        rows.append(row)

    df = pd.DataFrame(rows)
    logger.info(f"Feature matrix shape: {df.shape}")
    return df


# ─────────────────────────────────────────────
# Feature Importance Analysis
# ─────────────────────────────────────────────

def run_feature_importance(df, output_dir):
    """
    Run feature importance analysis and generate plots.

    1. Correlation matrix heatmap
    2. Mutual information scores
    3. Feature distribution violin plots per family

    Parameters
    ----------
    df : pd.DataFrame
        Feature DataFrame with 'label' and 'family' columns.
    output_dir : Path
        Directory to save plots and reports.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Identify feature columns (exclude metadata)
    meta_cols = ['label', 'family', 'hash']
    feature_cols = [c for c in df.columns if c not in meta_cols]

    # Drop columns that are all NaN
    valid_features = df[feature_cols].dropna(axis=1, how='all')
    feature_cols = list(valid_features.columns)

    # Replace inf with NaN, then fill remaining NaN with 0 for analysis
    feature_df = df[feature_cols].replace([np.inf, -np.inf], np.nan).fillna(0)

    sns.set_theme(style='whitegrid', font_scale=1.0)

    # ── 1. Correlation Heatmap ──
    logger.info("Generating feature correlation heatmap...")

    # Select a subset of important features for readability
    topo_features = [c for c in feature_cols if not c.startswith(('laplacian_eig_', 'hks_', 'wks_'))]
    summary_spectral = [c for c in feature_cols if c.startswith(('hks_', 'wks_'))]
    # Add a few representative eigenvalues
    eig_features = [c for c in feature_cols if c.startswith('laplacian_eig_')]
    representative_eigs = eig_features[:5] if len(eig_features) >= 5 else eig_features

    heatmap_features = topo_features + representative_eigs + summary_spectral
    corr = feature_df[heatmap_features].corr()

    fig, ax = plt.subplots(figsize=(14, 11))
    mask = np.triu(np.ones_like(corr, dtype=bool), k=1)
    sns.heatmap(
        corr, mask=mask, annot=True, fmt='.2f', cmap='coolwarm',
        center=0, vmin=-1, vmax=1, square=True,
        linewidths=0.5, ax=ax,
        annot_kws={'size': 7}
    )
    ax.set_title('Feature Correlation Matrix', fontsize=14, pad=15)
    fig.tight_layout()
    fig.savefig(output_dir / 'feature_correlation_heatmap.png', dpi=150)
    plt.close(fig)

    # ── 2. Mutual Information ──
    logger.info("Computing mutual information scores...")
    from sklearn.preprocessing import LabelEncoder
    from sklearn.feature_selection import mutual_info_classif

    le = LabelEncoder()
    y = le.fit_transform(df['label'])

    mi_scores = mutual_info_classif(feature_df, y, random_state=42, n_neighbors=5)
    mi_df = pd.DataFrame({
        'feature': feature_cols,
        'mutual_info': mi_scores
    }).sort_values('mutual_info', ascending=False)

    mi_df.to_csv(output_dir / 'feature_importance_mi.csv', index=False)

    # Plot top-20 features by MI
    top_mi = mi_df.head(20)
    fig, ax = plt.subplots(figsize=(10, 7))
    sns.barplot(data=top_mi, x='mutual_info', y='feature', palette='viridis', ax=ax)
    ax.set_title('Top 20 Features by Mutual Information', fontsize=13)
    ax.set_xlabel('Mutual Information Score')
    ax.set_ylabel('')
    fig.tight_layout()
    fig.savefig(output_dir / 'feature_importance_barplot.png', dpi=150)
    plt.close(fig)

    # ── 3. Pearson correlation with label ──
    logger.info("Computing Pearson correlation with target...")
    pearson_scores = feature_df.corrwith(pd.Series(y)).abs().sort_values(ascending=False)
    pearson_df = pd.DataFrame({
        'feature': pearson_scores.index,
        'abs_pearson': pearson_scores.values
    })
    pearson_df.to_csv(output_dir / 'feature_importance_pearson.csv', index=False)

    # ── 4. Feature Distribution per Family ──
    logger.info("Generating feature distribution plots...")

    # Select top topological features for violin plots
    key_features = ['num_nodes', 'num_edges', 'density', 'avg_degree',
                    'clustering_coefficient', 'betweenness_centrality_mean',
                    'num_cycles', 'degree_assortativity']
    key_features = [f for f in key_features if f in feature_cols]

    if key_features:
        n_feat = len(key_features)
        n_cols = 2
        n_rows = (n_feat + n_cols - 1) // n_cols

        fig, axes = plt.subplots(n_rows, n_cols, figsize=(14, 4 * n_rows))
        axes = axes.flatten() if n_rows * n_cols > 1 else [axes]

        plot_df = df[key_features + ['label']].copy()
        plot_df[key_features] = plot_df[key_features].fillna(0)

        for i, feat in enumerate(key_features):
            ax = axes[i]
            sns.violinplot(
                data=plot_df, x='label', y=feat, palette='Set2',
                cut=0, inner='quartile', ax=ax
            )
            ax.set_title(feat, fontsize=11)
            ax.set_xlabel('')
            ax.tick_params(axis='x', rotation=30)

        # Hide unused subplots
        for j in range(len(key_features), len(axes)):
            axes[j].set_visible(False)

        fig.suptitle('Feature Distributions by Malware Type', fontsize=14, y=1.01)
        fig.tight_layout()
        fig.savefig(output_dir / 'feature_distributions_violin.png', dpi=150, bbox_inches='tight')
        plt.close(fig)

    # ── 5. Spectral feature boxplots ──
    spectral_plot_features = [c for c in feature_cols if c.startswith(('hks_', 'wks_'))]
    if spectral_plot_features:
        fig, axes = plt.subplots(1, len(spectral_plot_features),
                                 figsize=(5 * len(spectral_plot_features), 5))
        if len(spectral_plot_features) == 1:
            axes = [axes]

        plot_df = df[spectral_plot_features + ['label']].copy()
        plot_df[spectral_plot_features] = plot_df[spectral_plot_features].fillna(0)

        for i, feat in enumerate(spectral_plot_features):
            sns.boxplot(data=plot_df, x='label', y=feat, palette='Set3', ax=axes[i])
            axes[i].set_title(feat, fontsize=11)
            axes[i].set_xlabel('')
            axes[i].tick_params(axis='x', rotation=30)

        fig.suptitle('Spectral Feature Distributions by Malware Type', fontsize=14, y=1.02)
        fig.tight_layout()
        fig.savefig(output_dir / 'spectral_distributions_boxplot.png', dpi=150, bbox_inches='tight')
        plt.close(fig)

    return mi_df, pearson_df


# ─────────────────────────────────────────────
# Report Generation
# ─────────────────────────────────────────────

def generate_report(df, mi_df, pearson_df, output_dir):
    """Generate the O2 feature importance markdown report."""
    output_dir = Path(output_dir)

    meta_cols = ['label', 'family', 'hash']
    feature_cols = [c for c in df.columns if c not in meta_cols]

    report = []
    report.append("# O2: Feature Importance Report\n")
    report.append(f"**Total samples:** {len(df)}\n")
    report.append(f"**Total features:** {len(feature_cols)}\n")

    # Class distribution
    report.append("## Dataset Distribution\n")
    report.append("| Label | Count |")
    report.append("|-------|-------|")
    for label, count in df['label'].value_counts().sort_index().items():
        report.append(f"| {label} | {count} |")

    # Feature summary statistics
    report.append("\n## Topological Feature Summary\n")
    topo_cols = [c for c in feature_cols if not c.startswith(('laplacian_eig_', 'hks_', 'wks_'))]
    if topo_cols:
        stats = df[topo_cols].describe().round(3).T
        report.append("| Feature | Mean | Std | Min | Max |")
        report.append("|---------|------|-----|-----|-----|")
        for feat in topo_cols:
            row = stats.loc[feat]
            report.append(
                f"| {feat} | {row['mean']:.3f} | {row['std']:.3f} | "
                f"{row['min']:.3f} | {row['max']:.3f} |"
            )

    # Top features by MI
    report.append("\n## Top 10 Features by Mutual Information\n")
    report.append("| Rank | Feature | MI Score |")
    report.append("|------|---------|----------|")
    for rank, (_, row) in enumerate(mi_df.head(10).iterrows(), 1):
        report.append(f"| {rank} | {row['feature']} | {row['mutual_info']:.4f} |")

    # Top features by Pearson
    report.append("\n## Top 10 Features by Absolute Pearson Correlation\n")
    report.append("| Rank | Feature | |r| |")
    report.append("|------|---------|-----|")
    for rank, (_, row) in enumerate(pearson_df.head(10).iterrows(), 1):
        report.append(f"| {rank} | {row['feature']} | {row['abs_pearson']:.4f} |")

    # Key findings
    report.append("\n## Key Findings\n")
    top_mi_feat = mi_df.iloc[0]['feature'] if len(mi_df) > 0 else 'N/A'
    report.append(f"- **Most informative feature (MI):** `{top_mi_feat}`")
    report.append(f"- **Number of topological features:** {len(topo_cols)}")
    spectral_count = len([c for c in feature_cols if c.startswith(('laplacian_eig_', 'hks_', 'wks_'))])
    report.append(f"- **Number of spectral features:** {spectral_count}")
    report.append("")
    report.append("> **Recommendation:** Use the top features identified above as input to the "
                  "ML classifiers in Phase 4. Consider dropping highly correlated feature pairs "
                  "(|r| > 0.95) to reduce multicollinearity.\n")

    report_path = output_dir / 'feature_importance_report.md'
    with open(report_path, 'w') as f:
        f.write('\n'.join(report))

    logger.info(f"Report saved to: {report_path}")


# ─────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description='Feature extraction pipeline for MalNet-Tiny')
    parser.add_argument('--data-dir', '-d',
                        default='data/raw/malnet_tiny/malnet-graphs-tiny',
                        help='Path to MalNet-Tiny root directory')
    parser.add_argument('--output', '-o',
                        default='results/feature_report',
                        help='Output directory for features, plots, and report')
    parser.add_argument('--limit', '-l', type=int, default=None,
                        help='Limit graphs per family (for testing)')

    args = parser.parse_args()

    # Resolve paths relative to project root
    data_dir = Path(args.data_dir)
    if not data_dir.is_absolute():
        data_dir = project_root / data_dir

    output_dir = Path(args.output)
    if not output_dir.is_absolute():
        output_dir = project_root / output_dir

    output_dir.mkdir(parents=True, exist_ok=True)

    # Load config
    config = load_config()

    # Step 1: Load graphs
    logger.info("=" * 60)
    logger.info("PHASE 3: FEATURE EXTRACTION PIPELINE")
    logger.info("=" * 60)

    samples = load_malnet_graphs(data_dir, limit_per_family=args.limit)
    if not samples:
        logger.error("No samples loaded. Check data directory path.")
        return

    # Step 2: Extract features
    logger.info("Extracting features...")
    df = extract_all_features(samples, config)

    # Save feature matrix
    csv_path = output_dir / 'feature_matrix.csv'
    df.to_csv(csv_path, index=False)
    logger.info(f"Feature matrix saved to: {csv_path}")

    # Step 3: Feature importance analysis
    logger.info("Running feature importance analysis...")
    mi_df, pearson_df = run_feature_importance(df, output_dir)

    # Step 4: Generate report
    logger.info("Generating O2 report...")
    generate_report(df, mi_df, pearson_df, output_dir)

    logger.info("=" * 60)
    logger.info("FEATURE EXTRACTION PIPELINE COMPLETE")
    logger.info("=" * 60)
    logger.info(f"Results saved to: {output_dir}")


if __name__ == '__main__':
    main()
