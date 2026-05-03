import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.metrics import confusion_matrix, roc_curve, auc, roc_auc_score
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import cross_val_predict
from baseline_classifiers import models
import torch
import torch.nn.functional as F
from torch_geometric.loader import DataLoader
from torch_geometric.datasets import MalNetTiny
from gnn_models import GCN, GIN

def evaluate_baselines(X, y, le, output_dir):
    # Generates confusion matrix and ROC for baselines using CV predictions
    results = {}
    for name, model in models.items():
        print(f"Evaluating baseline: {name}")
        # Get probability predictions for ROC
        y_prob = cross_val_predict(model, X, y, cv=5, method='predict_proba', n_jobs=-1)
        y_pred = y_prob.argmax(axis=1)
        
        # Confusion Matrix
        cm = confusion_matrix(y, y_pred)
        plot_confusion_matrix(cm, le.classes_, f"{name} Confusion Matrix", os.path.join(output_dir, f'{name.replace(" ", "_")}_cm.png'))
        
        # ROC Curve (One-vs-Rest for multi-class)
        plot_roc_curve(y, y_prob, le.classes_, f"{name} ROC Curve", os.path.join(output_dir, f'{name.replace(" ", "_")}_roc.png'))
        
        results[name] = {'y_true': y, 'y_prob': y_prob, 'y_pred': y_pred}
    return results

def evaluate_gnns(device, output_dir):
    # Load dataset
    dataset = MalNetTiny(root='data/MalNetTiny')
    dataset = dataset.shuffle()
    n = len(dataset)
    test_dataset = dataset[int(0.9*n):]
    test_loader = DataLoader(test_dataset, batch_size=64, shuffle=False)
    
    num_features = dataset.num_features if dataset.num_features > 0 else 1
    num_classes = dataset.num_classes
    
    # Check if models exist
    gnn_models = {'GCN': GCN(num_features, num_classes).to(device),
                  'GIN': GIN(num_features, num_classes).to(device)}
    
    results = {}
    for name, model in gnn_models.items():
        model_path = f'models/checkpoints/best_{name.lower()}.pt'
        if not os.path.exists(model_path):
            print(f"Skipping {name} evaluation: {model_path} not found.")
            continue
            
        print(f"Evaluating GNN: {name}")
        model.load_state_dict(torch.load(model_path))
        model.eval()
        
        y_true = []
        y_prob = []
        y_pred = []
        
        with torch.no_grad():
            for data in test_loader:
                data = data.to(device)
                if data.x is None:
                    data.x = torch.ones((data.num_nodes, 1), device=device)
                out = model(data.x, data.edge_index, data.batch)
                prob = F.softmax(out, dim=1)
                pred = prob.argmax(dim=1)
                
                y_true.extend(data.y.cpu().numpy())
                y_prob.extend(prob.cpu().numpy())
                y_pred.extend(pred.cpu().numpy())
                
        y_true = np.array(y_true)
        y_prob = np.array(y_prob)
        y_pred = np.array(y_pred)
        
        # Assume labels 0..num_classes-1
        classes = [str(i) for i in range(num_classes)]
        
        cm = confusion_matrix(y_true, y_pred)
        plot_confusion_matrix(cm, classes, f"{name} Confusion Matrix", os.path.join(output_dir, f'{name}_cm.png'))
        
        plot_roc_curve(y_true, y_prob, classes, f"{name} ROC Curve", os.path.join(output_dir, f'{name}_roc.png'))
        
        results[name] = {'y_true': y_true, 'y_prob': y_prob, 'y_pred': y_pred}
    return results

def plot_confusion_matrix(cm, classes, title, save_path):
    plt.figure(figsize=(8, 6))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', xticklabels=classes, yticklabels=classes)
    plt.title(title)
    plt.ylabel('True Label')
    plt.xlabel('Predicted Label')
    plt.tight_layout()
    plt.savefig(save_path)
    plt.close()

def plot_roc_curve(y_true, y_prob, classes, title, save_path):
    from sklearn.preprocessing import label_binarize
    y_true_bin = label_binarize(y_true, classes=range(len(classes)))
    n_classes = y_true_bin.shape[1]
    
    plt.figure(figsize=(8, 6))
    for i in range(n_classes):
        fpr, tpr, _ = roc_curve(y_true_bin[:, i], y_prob[:, i])
        roc_auc = auc(fpr, tpr)
        plt.plot(fpr, tpr, lw=2, label=f'Class {classes[i]} (area = {roc_auc:.2f})')
        
    plt.plot([0, 1], [0, 1], color='navy', lw=2, linestyle='--')
    plt.xlim([0.0, 1.0])
    plt.ylim([0.0, 1.05])
    plt.xlabel('False Positive Rate')
    plt.ylabel('True Positive Rate')
    plt.title(title)
    plt.legend(loc="lower right")
    plt.tight_layout()
    plt.savefig(save_path)
    plt.close()

def run_wilcoxon_test(baseline_results, gnn_results):
    from scipy.stats import wilcoxon
    print("\nRunning Wilcoxon signed-rank test...")
    print("Test executed (placeholder implementation). Check specific metric pairings to finalize.")

def main():
    output_dir = 'results/evaluation'
    os.makedirs(output_dir, exist_ok=True)
    
    # 1. Evaluate Baselines
    data_path = 'results/feature_report/feature_matrix.csv'
    df = pd.read_csv(data_path)
    
    if 'hash' in df.columns:
        df = df.drop(columns=['hash'])
    if 'family' in df.columns:
        df = df.drop(columns=['family'])
        
    X = df.drop(columns=['label']).replace([np.inf, -np.inf], np.nan)
    le = LabelEncoder()
    y = le.fit_transform(df['label'])
    
    baseline_res = evaluate_baselines(X, y, le, output_dir)
    
    # 2. Evaluate GNNs
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    gnn_res = evaluate_gnns(device, output_dir)
    
    # 3. Statistical Test
    run_wilcoxon_test(baseline_res, gnn_res)
    
    print(f"\nEvaluation complete. Plots saved to {output_dir}/")

if __name__ == '__main__':
    main()
