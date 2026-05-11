"""
Experiment Runner for RQ1 + RQ2: Decompiler Impact on Classification

This script trains GNN models across all 3 decompilers and both graph types (FCG and CFG),
compiling the results into a 3x2 matrix to answer:
1. Which decompiler's graphs produce the best downstream classification accuracy?
2. Which graph representation (FCG vs CFG) is better for malware classification?
"""

import os
import json
import subprocess
import argparse
import pandas as pd
from pathlib import Path

TOOLS = ['angr', 'ghidra', 'radare2']
GRAPH_TYPES = ['fcg', 'cfg']
MODELS = ['GCN', 'GIN']

def run_experiment(tool, graph_type, model, epochs, batch_size):
    print(f"[{model}] Training on {tool.upper()} {graph_type.upper()}...")
    
    cmd = [
        'conda', 'run', '-n', 'malware-analysis', 
        'python', '-u', 'src/models/train.py',
        '--tool', tool,
        '--graph-type', graph_type,
        '--model', model,
        '--epochs', str(epochs),
        '--batch_size', str(batch_size)
    ]
    
    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as e:
        print(f"Error training {model} on {tool} {graph_type}: {e}")

def generate_report(results_json_path, output_md_path):
    if not os.path.exists(results_json_path):
        print(f"Results file not found: {results_json_path}")
        return
        
    with open(results_json_path, 'r') as f:
        results = json.load(f)
        
    df = pd.DataFrame(results)
    
    with open(output_md_path, 'w') as f:
        f.write("# Decompiler Impact on Classification (RQ1 + RQ2)\n\n")
        f.write("This report details the downstream ML accuracy for each decompiler and graph representation.\n\n")
        
        for model in df['model'].unique():
            f.write(f"## {model} Accuracy Matrix\n\n")
            model_df = df[df['model'] == model]
            
            # Create a pivot table: Index=Graph Type, Columns=Tool, Values=Accuracy
            pivot_df = model_df.pivot(index='graph_type', columns='tool', values='test_accuracy')
            
            # Fill missing with NaN for clean formatting
            for t in TOOLS:
                if t not in pivot_df.columns:
                    pivot_df[t] = float('nan')
            
            # Format table
            f.write("| Graph Type | Angr | Ghidra | Radare2 |\n")
            f.write("|---|---|---|---|\n")
            
            for gtype in GRAPH_TYPES:
                if gtype in pivot_df.index:
                    row = pivot_df.loc[gtype]
                    angr_acc = f"{row.get('angr', float('nan')):.4f}" if pd.notna(row.get('angr')) else "N/A"
                    ghidra_acc = f"{row.get('ghidra', float('nan')):.4f}" if pd.notna(row.get('ghidra')) else "N/A"
                    r2_acc = f"{row.get('radare2', float('nan')):.4f}" if pd.notna(row.get('radare2')) else "N/A"
                    
                    f.write(f"| **{gtype.upper()}** | {angr_acc} | {ghidra_acc} | {r2_acc} |\n")
                else:
                    f.write(f"| **{gtype.upper()}** | N/A | N/A | N/A |\n")
            f.write("\n")

    print(f"\nReport generated at: {output_md_path}")
    print("Matrix preview:")
    with open(output_md_path, 'r') as f:
        print(f.read())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--epochs', type=int, default=100)
    parser.add_argument('--batch-size', type=int, default=64)
    parser.add_argument('--skip-training', action='store_true', help="Only generate report from existing JSON")
    args = parser.parse_args()

    results_json = 'results/classification_report/gnn_results.json'
    report_md = 'results/classification_report/decompiler_impact_matrix.md'

    if not args.skip_training:
        print("Starting full experiment matrix (3 decompilers x 2 graph types)...\n")
        
        # We can test with just the best performing GNN model to save time
        # Or loop through both. Let's do just GCN for the primary matrix, 
        # or whichever model the user prefers. Let's do both to be thorough.
        
        for model in MODELS:
            for graph_type in GRAPH_TYPES:
                for tool in TOOLS:
                    run_experiment(tool, graph_type, model, args.epochs, args.batch_size)
    
    generate_report(results_json, report_md)

if __name__ == '__main__':
    main()
