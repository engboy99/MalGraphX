"""
Phase 3 Feature Extraction Pipeline — PE Malware Common Graph Dataset.

Runs on all 6 graph types from data/common_graphs/:
  angr_cfg_graphs, angr_fcg_graphs,
  ghidra_cfg_graphs, ghidra_fcg_graphs,
  radare2_cfg_graphs, radare2_fcg_graphs

For each graph type:
  1. Load graphs from pickle files using the labeled manifest
  2. Extract 36 features (10 topological + 26 spectral)
  3. Save feature matrix CSV
  4. Run feature importance analysis (MI + Pearson correlation)
  5. Generate plots (heatmap, violin, spectral boxplot, importance bar)
  6. Run feature ablation (topo-only / spectral-only / combined XGBoost)
  7. Write per-graph-type O2 report

Usage:
    python src/features/pe_feature_pipeline.py
    python src/features/pe_feature_pipeline.py \\
        --data-dir data/common_graphs \\
        --manifest data/common_graphs/common_manifest_labeled.txt \\
        --output results/feature_report_pe_v2
"""

import os
import sys
import pickle
import argparse
import logging
from pathlib import Path
from collections import Counter
from multiprocessing import Pool

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
import networkx as nx
from tqdm import tqdm

# Add project root to path
project_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(project_root))

from src.features.topological_features import extract_topological_features
from src.features.spectral_features import extract_spectral_features

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

FAMILY_TO_LABEL = {
    'Benign': 0, 'Locker': 1, 'Mediyes': 2,
    'Winwebsec': 3, 'Zbot': 4, 'Zeroaccess': 5,
}
FAMILIES = set(FAMILY_TO_LABEL.keys())

GRAPH_TYPES = [
    ('angr',     'cfg'),
    ('angr',     'fcg'),
    ('ghidra',   'cfg'),
    ('ghidra',   'fcg'),
    ('radare2',  'cfg'),
    ('radare2',  'fcg'),
]


# ─────────────────────────────────────────────
# Data Loading
# ─────────────────────────────────────────────

def load_manifest(manifest_path):
    """Parse manifest → {binary_name: family}."""
    binary_to_family = {}
    with open(manifest_path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            bname = Path(line).stem          # e.g. 'AcroRd32'
            family = 'Unknown'
            for fam in FAMILIES:
                if fam in line:
                    family = fam
                    break
            binary_to_family[bname] = family
    return binary_to_family


def load_graphs_for_type(data_dir, tool, graph_type, binary_to_family):
    """Load pkl graphs for one tool+graph_type combination."""
    folder = Path(data_dir) / f'{tool}_{graph_type}_graphs'
    samples = []
    if not folder.exists():
        logger.warning(f"Folder not found: {folder}")
        return samples

    pkl_files = sorted(folder.glob('*_run1.pkl'))
    logger.info(f"  {tool} {graph_type}: loading {len(pkl_files)} graphs from {folder.name}")

    for pkl_path in pkl_files:
        stem = pkl_path.stem                 # e.g. 'AcroRd32_run1'
        bname = stem.rsplit('_run', 1)[0]   # e.g. 'AcroRd32'
        family = binary_to_family.get(bname, 'Unknown')
        if family == 'Unknown' or family not in FAMILY_TO_LABEL:
            continue
        try:
            with open(pkl_path, 'rb') as f:
                graph = pickle.load(f)
            if graph is None or graph.number_of_nodes() == 0:
                continue
            samples.append({
                'graph': graph,
                'label': family,
                'binary': bname,
            })
        except Exception as e:
            logger.warning(f"  Failed to load {pkl_path.name}: {e}")

    logger.info(f"    Loaded {len(samples)} valid graphs")
    return samples


# ─────────────────────────────────────────────
# Feature Extraction
# ─────────────────────────────────────────────

def _extract_one(sample):
    graph = sample['graph']
    try:
        topo = extract_topological_features(graph)
    except Exception:
        topo = {}
    try:
        spec = extract_spectral_features(graph, num_eigenvalues=20,
                                         hks_t=[1.0, 5.0, 10.0],
                                         wks_e=[1.0, 2.0, 5.0])
    except Exception:
        spec = {}
    row = {**topo, **spec}
    row['label'] = sample['label']
    row['binary'] = sample['binary']
    return row


def extract_features(samples, workers=1):
    """Extract topological + spectral features for all samples."""
    if workers <= 1:
        rows = [_extract_one(s) for s in tqdm(samples, desc="    Extracting features", ncols=80)]
    else:
        with Pool(workers) as pool:
            rows = list(tqdm(pool.imap(_extract_one, samples, chunksize=8),
                             total=len(samples), desc="    Extracting features", ncols=80))
    return pd.DataFrame(rows)


# ─────────────────────────────────────────────
# Feature Importance Analysis
# ─────────────────────────────────────────────

def run_feature_importance(df, output_dir, tag):
    """Compute MI + Pearson importance, generate plots."""
    from sklearn.preprocessing import LabelEncoder
    from sklearn.feature_selection import mutual_info_classif

    meta_cols = ['label', 'binary']
    feature_cols = [c for c in df.columns if c not in meta_cols]
    feature_df = df[feature_cols].replace([np.inf, -np.inf], np.nan).fillna(0)

    le = LabelEncoder()
    y = le.fit_transform(df['label'])

    # ── Mutual Information ──
    mi_scores = mutual_info_classif(feature_df, y, random_state=42)
    mi_df = pd.DataFrame({'feature': feature_cols, 'mutual_info': mi_scores})\
              .sort_values('mutual_info', ascending=False)
    mi_df.to_csv(output_dir / f'feature_importance_mi_{tag}.csv', index=False)

    # ── Pearson ──
    # Guard near-constant columns (e.g. wks_e5.0, which underflows to ~0 for
    # every graph): their std is so tiny that the correlation formula becomes
    # numerically unstable and silently clips to +/-1 instead of the
    # mathematically correct "undefined" (NaN). Treat anything below STD_EPS
    # as constant and skip it rather than trust the raw formula.
    STD_EPS = 1e-8
    feature_std = feature_df.std()
    stable_cols = feature_std[feature_std > STD_EPS].index.tolist()
    pearson = pd.Series(np.nan, index=feature_cols)
    pearson[stable_cols] = feature_df[stable_cols]\
        .corrwith(pd.Series(y, index=feature_df.index)).abs()
    pearson = pearson.sort_values(ascending=False, na_position='last')
    pearson_df = pd.DataFrame({'feature': pearson.index, 'abs_pearson': pearson.values})
    pearson_df.to_csv(output_dir / f'feature_importance_pearson_{tag}.csv', index=False)

    sns.set_theme(style='whitegrid', font_scale=1.0)

    # ── Plot: top-20 MI bar ──
    fig, ax = plt.subplots(figsize=(10, 7))
    sns.barplot(data=mi_df.head(20), x='mutual_info', y='feature', palette='viridis', ax=ax)
    ax.set_title(f'Top 20 Features by Mutual Information — {tag}', fontsize=13)
    ax.set_xlabel('Mutual Information Score')
    ax.set_ylabel('')
    fig.tight_layout()
    fig.savefig(output_dir / f'feature_importance_barplot_{tag}.png', dpi=150)
    plt.close(fig)

    # ── Plot: correlation heatmap (subset) ──
    topo_cols = [c for c in feature_cols if not c.startswith(('laplacian_eig_', 'hks_', 'wks_'))]
    eig_cols  = [c for c in feature_cols if c.startswith('laplacian_eig_')][:5]
    spec_cols = [c for c in feature_cols if c.startswith(('hks_', 'wks_'))]
    heat_cols = topo_cols + eig_cols + spec_cols
    corr = feature_df[heat_cols].corr()

    fig, ax = plt.subplots(figsize=(14, 11))
    mask = np.triu(np.ones_like(corr, dtype=bool), k=1)
    sns.heatmap(corr, mask=mask, annot=True, fmt='.2f', cmap='coolwarm',
                center=0, vmin=-1, vmax=1, square=True, linewidths=0.5,
                ax=ax, annot_kws={'size': 7})
    ax.set_title(f'Feature Correlation Matrix — {tag}', fontsize=13)
    fig.tight_layout()
    fig.savefig(output_dir / f'feature_correlation_heatmap_{tag}.png', dpi=150)
    plt.close(fig)

    # ── Plot: violin plots of key topological features ──
    key_feats = ['num_nodes', 'num_edges', 'density', 'avg_degree',
                 'clustering_coefficient', 'betweenness_centrality_mean',
                 'num_cycles', 'degree_assortativity']
    key_feats = [f for f in key_feats if f in feature_cols]
    if key_feats:
        n_rows = (len(key_feats) + 1) // 2
        fig, axes = plt.subplots(n_rows, 2, figsize=(14, 4 * n_rows))
        axes = axes.flatten()
        plot_df = df[key_feats + ['label']].fillna(0)
        for i, feat in enumerate(key_feats):
            sns.violinplot(data=plot_df, x='label', y=feat, palette='Set2',
                           cut=0, inner='quartile', ax=axes[i])
            axes[i].set_title(feat, fontsize=11)
            axes[i].set_xlabel('')
            axes[i].tick_params(axis='x', rotation=30)
        for j in range(len(key_feats), len(axes)):
            axes[j].set_visible(False)
        fig.suptitle(f'Feature Distributions by Family — {tag}', fontsize=13, y=1.01)
        fig.tight_layout()
        fig.savefig(output_dir / f'feature_distributions_violin_{tag}.png',
                    dpi=150, bbox_inches='tight')
        plt.close(fig)

    # ── Plot: spectral boxplots ──
    spec_plot = [c for c in feature_cols if c.startswith(('hks_', 'wks_'))]
    if spec_plot:
        fig, axes = plt.subplots(1, len(spec_plot), figsize=(5 * len(spec_plot), 5))
        if len(spec_plot) == 1:
            axes = [axes]
        plot_df = df[spec_plot + ['label']].fillna(0)
        for i, feat in enumerate(spec_plot):
            sns.boxplot(data=plot_df, x='label', y=feat, palette='Set3', ax=axes[i])
            axes[i].set_title(feat, fontsize=11)
            axes[i].set_xlabel('')
            axes[i].tick_params(axis='x', rotation=30)
        fig.suptitle(f'Spectral Feature Distributions — {tag}', fontsize=13, y=1.02)
        fig.tight_layout()
        fig.savefig(output_dir / f'spectral_distributions_boxplot_{tag}.png',
                    dpi=150, bbox_inches='tight')
        plt.close(fig)

    return mi_df, pearson_df, feature_cols


# ─────────────────────────────────────────────
# Feature Ablation
# ─────────────────────────────────────────────

def run_feature_ablation(df, feature_cols, output_dir, tag):
    """Run XGBoost ablation: topo-only / spectral-only / combined."""
    from sklearn.preprocessing import LabelEncoder
    from sklearn.model_selection import StratifiedKFold, cross_validate
    from sklearn.pipeline import Pipeline
    from sklearn.impute import SimpleImputer
    from sklearn.preprocessing import StandardScaler
    from xgboost import XGBClassifier

    meta_cols = ['label', 'binary']
    topo_cols    = [c for c in feature_cols
                    if not c.startswith(('laplacian_eig_', 'hks_', 'wks_'))]
    spectral_cols = [c for c in feature_cols
                     if c.startswith(('laplacian_eig_', 'hks_', 'wks_'))]

    le = LabelEncoder()
    y = le.fit_transform(df['label'])

    feature_df = df[feature_cols].replace([np.inf, -np.inf], np.nan).fillna(0)

    subsets = {
        'Topological Only': topo_cols,
        'Spectral Only':    spectral_cols,
        'Combined (All)':   feature_cols,
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    ablation_results = []

    for name, cols in subsets.items():
        if not cols:
            logger.warning(f"  Ablation: no columns for '{name}', skipping.")
            continue
        X = feature_df[cols]
        pipe = Pipeline([
            ('imputer', SimpleImputer(strategy='mean')),
            ('scaler',  StandardScaler()),
            ('clf',     XGBClassifier(n_estimators=100, random_state=42,
                                      use_label_encoder=False, eval_metric='mlogloss',
                                      n_jobs=-1, verbosity=0)),
        ])
        scores = cross_validate(pipe, X, y, cv=cv,
                                scoring=['accuracy', 'f1_macro', 'precision_macro', 'recall_macro'],
                                n_jobs=1)
        ablation_results.append({
            'graph_type': tag,
            'feature_set': name,
            'n_features': len(cols),
            'accuracy':  np.mean(scores['test_accuracy']),
            'f1_macro':  np.mean(scores['test_f1_macro']),
            'precision': np.mean(scores['test_precision_macro']),
            'recall':    np.mean(scores['test_recall_macro']),
        })
        logger.info(f"    {name} ({len(cols)} features): "
                    f"Acc={ablation_results[-1]['accuracy']:.4f}  "
                    f"F1={ablation_results[-1]['f1_macro']:.4f}")

    ablation_df = pd.DataFrame(ablation_results)
    ablation_df.to_csv(output_dir / f'ablation_results_{tag}.csv', index=False)
    return ablation_df


# ─────────────────────────────────────────────
# Report Generation
# ─────────────────────────────────────────────

def generate_report(df, mi_df, pearson_df, ablation_df, feature_cols, output_dir, tag):
    """Write O2 markdown report for one graph type."""
    meta_cols = ['label', 'binary']
    topo_cols = [c for c in feature_cols
                 if not c.startswith(('laplacian_eig_', 'hks_', 'wks_'))]
    spec_count = len(feature_cols) - len(topo_cols)

    lines = []
    lines.append(f"# O2: Feature Importance Report — {tag}\n")
    lines.append(f"**Samples:** {len(df)}  |  "
                 f"**Features:** {len(feature_cols)} "
                 f"({len(topo_cols)} topological + {spec_count} spectral)\n")

    lines.append("## Class Distribution\n")
    lines.append("| Family | Count |")
    lines.append("|--------|-------|")
    for fam, cnt in df['label'].value_counts().sort_index().items():
        lines.append(f"| {fam} | {cnt} |")

    lines.append("\n## Top 10 Features by Mutual Information\n")
    lines.append("| Rank | Feature | MI Score |")
    lines.append("|------|---------|----------|")
    for rank, (_, row) in enumerate(mi_df.head(10).iterrows(), 1):
        lines.append(f"| {rank} | {row['feature']} | {row['mutual_info']:.4f} |")

    lines.append("\n## Top 10 Features by Pearson Correlation\n")
    lines.append("| Rank | Feature | |r| |")
    lines.append("|------|---------|-----|")
    for rank, (_, row) in enumerate(pearson_df.head(10).iterrows(), 1):
        lines.append(f"| {rank} | {row['feature']} | {row['abs_pearson']:.4f} |")

    if ablation_df is not None and not ablation_df.empty:
        lines.append("\n## Feature Ablation Results (XGBoost, 5-Fold CV)\n")
        lines.append("| Feature Set | # Features | Accuracy | F1 Macro | Precision | Recall |")
        lines.append("|-------------|-----------|----------|----------|-----------|--------|")
        for _, row in ablation_df.iterrows():
            lines.append(f"| {row['feature_set']} | {int(row['n_features'])} | "
                         f"{row['accuracy']:.4f} | {row['f1_macro']:.4f} | "
                         f"{row['precision']:.4f} | {row['recall']:.4f} |")

    top_feat = mi_df.iloc[0]['feature'] if len(mi_df) > 0 else 'N/A'
    lines.append(f"\n## Key Finding\n")
    lines.append(f"- **Most informative feature (MI):** `{top_feat}`\n")

    report_path = output_dir / f'feature_report_{tag}.md'
    with open(report_path, 'w') as f:
        f.write('\n'.join(lines))
    logger.info(f"    Report saved: {report_path}")


# ─────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description='Phase 3 Feature Pipeline — PE common graphs')
    parser.add_argument('--data-dir',  default='data/common_graphs',
                        help='Directory with {tool}_{graph_type}_graphs/ folders')
    parser.add_argument('--manifest',  default='data/common_graphs/common_manifest_labeled.txt',
                        help='Labeled manifest (full paths with family in path)')
    parser.add_argument('--output',    default='results/feature_report_pe_v2',
                        help='Output directory')
    parser.add_argument('--workers', type=int, default=1,
                        help='Parallel workers for feature extraction (default: 1, no multiprocessing)')
    parser.add_argument('--graph-types', nargs='+', default=None,
                        help='Specific graph types to run, e.g. angr_cfg ghidra_fcg '
                             '(default: all 6)')
    args = parser.parse_args()

    # Resolve paths
    data_dir    = project_root / args.data_dir
    manifest    = project_root / args.manifest
    output_dir  = project_root / args.output
    output_dir.mkdir(parents=True, exist_ok=True)

    logger.info("=" * 60)
    logger.info("PHASE 3 — Feature Extraction Pipeline (PE Common Graphs)")
    logger.info("=" * 60)

    # Parse manifest
    binary_to_family = load_manifest(manifest)
    logger.info(f"Manifest: {len(binary_to_family)} binaries")

    # Filter graph types if requested
    graph_types = GRAPH_TYPES
    if args.graph_types:
        requested = {t.replace('-', '_') for t in args.graph_types}
        graph_types = [(t, g) for t, g in GRAPH_TYPES
                       if f'{t}_{g}' in requested]

    all_ablation = []

    for tool, gtype in graph_types:
        tag = f'{tool}_{gtype}'
        logger.info(f"\n{'='*60}")
        logger.info(f"  Processing: {tag}")
        logger.info(f"{'='*60}")

        # Step 1: Load graphs
        samples = load_graphs_for_type(data_dir, tool, gtype, binary_to_family)
        if not samples:
            logger.warning(f"  No samples for {tag}, skipping.")
            continue

        fam_dist = Counter(s['label'] for s in samples)
        logger.info(f"  Family distribution: {dict(sorted(fam_dist.items()))}")

        # Step 2: Extract features
        df = extract_features(samples, workers=args.workers)
        csv_path = output_dir / f'feature_matrix_{tag}.csv'
        df.to_csv(csv_path, index=False)
        logger.info(f"  Feature matrix: {df.shape} → {csv_path.name}")

        # Step 3: Feature importance + plots
        logger.info(f"  Running feature importance analysis...")
        mi_df, pearson_df, feature_cols = run_feature_importance(df, output_dir, tag)

        # Step 4: Feature ablation
        logger.info(f"  Running feature ablation (XGBoost 5-fold CV)...")
        ablation_df = run_feature_ablation(df, feature_cols, output_dir, tag)
        all_ablation.append(ablation_df)

        # Step 5: Report
        generate_report(df, mi_df, pearson_df, ablation_df, feature_cols, output_dir, tag)

    # ── Combined ablation summary across all 6 graph types ──
    if all_ablation:
        combined = pd.concat(all_ablation, ignore_index=True)
        combined.to_csv(output_dir / 'ablation_results_all.csv', index=False)

        logger.info("\n" + "=" * 60)
        logger.info("ABLATION SUMMARY — All Graph Types")
        logger.info("=" * 60)
        summary = combined.pivot_table(
            index='graph_type', columns='feature_set', values='accuracy'
        ).round(4)
        logger.info(f"\n{summary.to_string()}")

        # Write combined summary report
        lines = ["# O2: Feature Ablation Summary — All 6 Graph Types\n"]
        lines.append("## Accuracy by Feature Set\n")
        lines.append(summary.reset_index().to_markdown(index=False))
        lines.append("\n\n## Full Results\n")
        lines.append(combined.to_markdown(index=False))
        with open(output_dir / 'ablation_summary.md', 'w') as f:
            f.write('\n'.join(lines))

    logger.info("\n" + "=" * 60)
    logger.info("PHASE 3 COMPLETE")
    logger.info(f"Results saved to: {output_dir}")
    logger.info("=" * 60)


if __name__ == '__main__':
    main()
