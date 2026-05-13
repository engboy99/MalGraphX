"""
Level 2d: Feature Stability Analysis

Calculates the Coefficient of Variation (CV) of the 36 extracted features 
across Angr, Ghidra, and Radare2 for each binary, and computes the mean CV.
"""
import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

sns.set_theme(style="whitegrid")

RESULTS_DIR = os.path.join(os.path.dirname(__file__), '..', '..', 'results')
FEATURE_DIR = os.path.join(RESULTS_DIR, 'feature_report_pe')

def calculate_cv(df1, df2, df3, features):
    # Align on 'binary'
    df1 = df1.set_index('binary').sort_index()
    df2 = df2.set_index('binary').sort_index()
    df3 = df3.set_index('binary').sort_index()
    
    # Get common binaries
    common_bins = df1.index.intersection(df2.index).intersection(df3.index)
    
    cv_results = []
    
    for feat in features:
        if feat not in df1.columns or feat not in df2.columns or feat not in df3.columns:
            continue
            
        # Combine the feature values across tools into a single dataframe
        vals = pd.DataFrame({
            'angr': df1.loc[common_bins, feat],
            'ghidra': df2.loc[common_bins, feat],
            'radare2': df3.loc[common_bins, feat]
        })
        
        # Calculate row-wise mean and std
        mean_val = vals.mean(axis=1)
        std_val = vals.std(axis=1)
        
        # Calculate CV, handling zeros
        # Using a small epsilon to avoid division by zero
        epsilon = 1e-9
        cv = std_val / (np.abs(mean_val) + epsilon)
        
        # Mean CV across all binaries
        mean_cv = cv.mean()
        
        cv_results.append({
            'feature': feat,
            'mean_cv': mean_cv,
            'mean_val_across_dataset': mean_val.mean()
        })
        
    return pd.DataFrame(cv_results).sort_values('mean_cv')

def process_graph_type(graph_type):
    print(f"Processing {graph_type}...")
    
    angr_path = os.path.join(FEATURE_DIR, f'feature_matrix_angr_{graph_type}.csv')
    ghidra_path = os.path.join(FEATURE_DIR, f'feature_matrix_ghidra_{graph_type}.csv')
    r2_path = os.path.join(FEATURE_DIR, f'feature_matrix_radare2_{graph_type}.csv')
    
    if not (os.path.exists(angr_path) and os.path.exists(ghidra_path) and os.path.exists(r2_path)):
        print(f"  Missing feature matrices for {graph_type}, skipping.")
        return
        
    angr_df = pd.read_csv(angr_path)
    ghidra_df = pd.read_csv(ghidra_path)
    r2_df = pd.read_csv(r2_path)
    
    # Exclude metadata columns
    exclude = ['binary', 'label', 'family']
    features = [c for c in angr_df.columns if c not in exclude]
    
    cv_df = calculate_cv(angr_df, ghidra_df, r2_df, features)
    
    # Save CSV
    out_dir = os.path.join(RESULTS_DIR, f'stability_report_{graph_type}')
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, 'feature_cv.csv')
    cv_df.to_csv(out_path, index=False)
    print(f"  ✓ Saved to {out_path}")
    
    # Plot top 10 most stable and top 10 least stable features
    fig, axes = plt.subplots(1, 2, figsize=(15, 6))
    fig.suptitle(f'Feature Stability across Tools ({graph_type.upper()})', fontsize=14, fontweight='bold')
    
    most_stable = cv_df.head(10)
    least_stable = cv_df.tail(10).sort_values('mean_cv', ascending=False)
    
    # Replace deprecated palette usage
    sns.barplot(data=most_stable, x='mean_cv', y='feature', hue='feature', palette='Greens_r', ax=axes[0], legend=False)
    axes[0].set_title('Most Stable Features (Lowest CV)')
    axes[0].set_xlabel('Mean Coefficient of Variation (CV) ↓')
    
    sns.barplot(data=least_stable, x='mean_cv', y='feature', hue='feature', palette='Reds_r', ax=axes[1], legend=False)
    axes[1].set_title('Least Stable Features (Highest CV)')
    axes[1].set_xlabel('Mean Coefficient of Variation (CV) ↓')
    
    plt.tight_layout()
    plot_path = os.path.join(out_dir, 'barplot_feature_cv.png')
    fig.savefig(plot_path, dpi=150)
    plt.close(fig)
    print(f"  ✓ Saved plot to {plot_path}")
    
def main():
    process_graph_type('cfg')
    process_graph_type('fcg')
    print("Done!")

if __name__ == '__main__':
    main()
