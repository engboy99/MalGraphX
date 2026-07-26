"""
Generate additional stability visualisations for Levels 2a / 2b / 2c.

Reads pairwise_similarity.csv from both CFG and FCG reports and produces:
  1. Grouped bar chart — Mean Degree EMD per tool-pair (CFG vs FCG)
  2. Grouped bar chart — Mean Spectral Distance per tool-pair (CFG vs FCG)
  3. Grouped bar chart — Mean Motif Cosine Similarity per tool-pair (CFG vs FCG)
  4. Box plots of each metric distribution per tool-pair (CFG)
  5. Box plots of each metric distribution per tool-pair (FCG)
  6. Per-family heatmaps for each metric (CFG + FCG)
"""

import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

sns.set_theme(style="whitegrid", font_scale=1.1)

RESULTS_DIR = os.path.join(os.path.dirname(__file__), '..', 'results')
CFG_DIR = os.path.join(RESULTS_DIR, 'stability_report_cfg_v2')
FCG_DIR = os.path.join(RESULTS_DIR, 'stability_report_fcg_v2')

def load_data():
    cfg = pd.read_csv(os.path.join(CFG_DIR, 'pairwise_similarity.csv'))
    fcg = pd.read_csv(os.path.join(FCG_DIR, 'pairwise_similarity.csv'))
    cfg['graph_type'] = 'CFG'
    fcg['graph_type'] = 'FCG'
    return cfg, fcg


def plot_grouped_bars(cfg, fcg):
    """Grouped bar charts comparing CFG vs FCG for each metric."""
    metrics = {
        'degree_wasserstein': ('Mean Degree Wasserstein (EMD) ↓', 'lower is better'),
        'spectral_distance': ('Mean Spectral Distance ↓', 'lower is better'),
        'motif_cosine_sim': ('Mean Motif Cosine Similarity ↑', 'higher is better'),
    }
    pairs = ['angr_vs_ghidra', 'angr_vs_radare2', 'ghidra_vs_radare2']
    pair_labels = ['Angr vs Ghidra', 'Angr vs Radare2', 'Ghidra vs Radare2']

    for col, (title, subtitle) in metrics.items():
        cfg_means = [cfg[cfg['pair'] == p][col].mean() for p in pairs]
        fcg_means = [fcg[fcg['pair'] == p][col].mean() for p in pairs]

        x = np.arange(len(pairs))
        width = 0.35

        fig, ax = plt.subplots(figsize=(10, 6))
        bars1 = ax.bar(x - width/2, cfg_means, width, label='CFG', color='#4C72B0', edgecolor='white')
        bars2 = ax.bar(x + width/2, fcg_means, width, label='FCG', color='#DD8452', edgecolor='white')

        ax.set_ylabel(col.replace('_', ' ').title())
        ax.set_title(f'{title}\n({subtitle})', fontsize=13, fontweight='bold')
        ax.set_xticks(x)
        ax.set_xticklabels(pair_labels)
        ax.legend()

        # Add value labels on bars
        for bar in bars1 + bars2:
            h = bar.get_height()
            ax.annotate(f'{h:.3f}', xy=(bar.get_x() + bar.get_width()/2, h),
                        xytext=(0, 4), textcoords='offset points',
                        ha='center', va='bottom', fontsize=9)

        plt.tight_layout()
        for d in [CFG_DIR, FCG_DIR]:
            fig.savefig(os.path.join(d, f'barplot_{col}_comparison.png'), dpi=150)
        plt.close(fig)
        print(f"  ✓ barplot_{col}_comparison.png")


def plot_boxplots(df, graph_type, out_dir):
    """Box plots showing distribution of each metric per tool-pair."""
    metrics = {
        'degree_wasserstein': 'Degree Wasserstein (EMD)',
        'spectral_distance': 'Spectral Distance',
        'motif_cosine_sim': 'Motif Cosine Similarity',
    }
    pair_labels = {
        'angr_vs_ghidra': 'Angr vs Ghidra',
        'angr_vs_radare2': 'Angr vs Radare2',
        'ghidra_vs_radare2': 'Ghidra vs Radare2',
    }
    df = df.copy()
    df['pair_label'] = df['pair'].map(pair_labels)

    fig, axes = plt.subplots(1, 3, figsize=(18, 6))
    fig.suptitle(f'{graph_type} — Level 2 Metric Distributions', fontsize=14, fontweight='bold')

    for ax, (col, label) in zip(axes, metrics.items()):
        sns.boxplot(data=df, x='pair_label', y=col, ax=ax,
                    palette='Set2', showfliers=False)
        ax.set_title(label)
        ax.set_xlabel('')
        ax.set_ylabel(label)
        ax.tick_params(axis='x', rotation=15)

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    path = os.path.join(out_dir, f'boxplot_level2_metrics.png')
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"  ✓ boxplot_level2_metrics.png ({graph_type})")


def plot_family_heatmaps(df, graph_type, out_dir):
    """Heatmaps of each metric broken down by family × tool-pair."""
    metrics = {
        'degree_wasserstein': 'Degree EMD',
        'spectral_distance': 'Spectral Distance',
        'motif_cosine_sim': 'Motif Cosine Similarity',
    }
    pair_labels = {
        'angr_vs_ghidra': 'Angr↔Ghidra',
        'angr_vs_radare2': 'Angr↔R2',
        'ghidra_vs_radare2': 'Ghidra↔R2',
    }

    families = sorted(df['family'].dropna().unique())
    if len(families) <= 1:
        print(f"  ⚠ Skipping family heatmaps for {graph_type} — only 1 family found")
        return

    fig, axes = plt.subplots(1, 3, figsize=(20, 6))
    fig.suptitle(f'{graph_type} — Per-Family Level 2 Metrics', fontsize=14, fontweight='bold')

    for ax, (col, label) in zip(axes, metrics.items()):
        pivot = df.pivot_table(index='family', columns='pair', values=col, aggfunc='mean')
        pivot = pivot.rename(columns=pair_labels)
        pivot = pivot.reindex(index=families)

        sns.heatmap(pivot, annot=True, fmt='.3f', cmap='YlOrRd_r' if 'cosine' not in col else 'YlGn',
                    ax=ax, linewidths=0.5, cbar_kws={'shrink': 0.8})
        ax.set_title(label)
        ax.set_ylabel('')
        ax.set_xlabel('')

    plt.tight_layout(rect=[0, 0, 1, 0.93])
    path = os.path.join(out_dir, f'heatmap_level2_family.png')
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"  ✓ heatmap_level2_family.png ({graph_type})")


def plot_radar(cfg, fcg):
    """Radar / spider chart comparing all 3 tool-pairs across normalized metrics."""
    pairs = ['angr_vs_ghidra', 'angr_vs_radare2', 'ghidra_vs_radare2']
    pair_labels = ['Angr↔Ghidra', 'Angr↔Radare2', 'Ghidra↔Radare2']
    metrics = ['address_jaccard', 'degree_wasserstein', 'spectral_distance', 'motif_cosine_sim']
    metric_labels = ['Address\nJaccard ↑', 'Degree\nEMD ↓', 'Spectral\nDist ↓', 'Motif\nCosine ↑']

    combined = pd.concat([fcg])  # Use FCG as it has richer Jaccard data

    fig, ax = plt.subplots(figsize=(8, 8), subplot_kw=dict(polar=True))
    angles = np.linspace(0, 2 * np.pi, len(metrics), endpoint=False).tolist()
    angles += angles[:1]

    colors = ['#4C72B0', '#DD8452', '#55A868']

    for i, (pair, label) in enumerate(zip(pairs, pair_labels)):
        subset = combined[combined['pair'] == pair]
        values = []
        for m in metrics:
            v = subset[m].mean()
            # Invert EMD and spectral so higher = better for radar
            if m in ['degree_wasserstein', 'spectral_distance']:
                v = 1.0 - min(v, 1.0)
            values.append(v)
        values += values[:1]
        ax.plot(angles, values, 'o-', linewidth=2, label=label, color=colors[i])
        ax.fill(angles, values, alpha=0.1, color=colors[i])

    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(metric_labels, fontsize=10)
    ax.set_ylim(0, 1.05)
    ax.set_title('FCG — Tool-Pair Similarity Radar\n(higher = more similar)', fontsize=13, fontweight='bold', pad=20)
    ax.legend(loc='lower right', bbox_to_anchor=(1.15, -0.05))

    plt.tight_layout()
    for d in [CFG_DIR, FCG_DIR]:
        fig.savefig(os.path.join(d, 'radar_tool_similarity.png'), dpi=150)
    plt.close(fig)
    print("  ✓ radar_tool_similarity.png")


def main():
    print("Loading pairwise similarity data...")
    cfg, fcg = load_data()

    print(f"  CFG: {len(cfg)} rows, FCG: {len(fcg)} rows")
    print()

    print("1. Generating grouped bar charts (CFG vs FCG comparison)...")
    plot_grouped_bars(cfg, fcg)

    print("2. Generating box plots (metric distributions)...")
    plot_boxplots(cfg, 'CFG', CFG_DIR)
    plot_boxplots(fcg, 'FCG', FCG_DIR)

    print("3. Generating per-family heatmaps...")
    plot_family_heatmaps(cfg, 'CFG', CFG_DIR)
    plot_family_heatmaps(fcg, 'FCG', FCG_DIR)

    print("4. Generating radar chart...")
    plot_radar(cfg, fcg)

    print()
    print("All plots saved to:")
    print(f"  {CFG_DIR}/")
    print(f"  {FCG_DIR}/")


if __name__ == '__main__':
    main()
