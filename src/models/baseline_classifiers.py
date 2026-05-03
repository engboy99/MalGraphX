import os
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from xgboost import XGBClassifier
from sklearn.model_selection import cross_validate
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer

def main():
    # Paths
    data_path = 'results/feature_report/feature_matrix.csv'
    output_dir = 'results/classification_report'
    os.makedirs(output_dir, exist_ok=True)
    
    print(f"Loading data from {data_path}...")
    df = pd.read_csv(data_path)
    
    # Drop non-feature columns
    # We will predict 'label' (malware type)
    if 'hash' in df.columns:
        df = df.drop(columns=['hash'])
    if 'family' in df.columns:
        df = df.drop(columns=['family'])
        
    # Separate features and target
    X = df.drop(columns=['label'])
    y_raw = df['label']
    
    # Encode target
    le = LabelEncoder()
    y = le.fit_transform(y_raw)
    
    # Replace inf with nan so SimpleImputer can handle it
    X = X.replace([np.inf, -np.inf], np.nan)
    
    # Define models
    # Use Pipelines to ensure scaling and imputation happens within each CV fold
    models = {
        'Random Forest': Pipeline([
            ('imputer', SimpleImputer(strategy='mean')),
            ('scaler', StandardScaler()),
            ('classifier', RandomForestClassifier(n_estimators=100, random_state=42))
        ]),
        'SVM': Pipeline([
            ('imputer', SimpleImputer(strategy='mean')),
            ('scaler', StandardScaler()),
            ('classifier', SVC(kernel='rbf', probability=True, random_state=42))
        ]),
        'XGBoost': Pipeline([
            ('imputer', SimpleImputer(strategy='mean')),
            ('scaler', StandardScaler()),
            ('classifier', XGBClassifier(use_label_encoder=False, eval_metric='mlogloss', random_state=42))
        ])
    }
    
    metrics = ['accuracy', 'precision_macro', 'recall_macro', 'f1_macro']
    results = []
    
    print("Starting 5-fold cross-validation...")
    for name, model in models.items():
        print(f"Training {name}...")
        cv_results = cross_validate(model, X, y, cv=5, scoring=metrics, n_jobs=-1)
        
        # Calculate mean scores
        mean_scores = {
            'Model': name,
            'Accuracy': np.mean(cv_results['test_accuracy']),
            'Precision': np.mean(cv_results['test_precision_macro']),
            'Recall': np.mean(cv_results['test_recall_macro']),
            'F1 Score': np.mean(cv_results['test_f1_macro'])
        }
        results.append(mean_scores)
        print(f"{name} - Accuracy: {mean_scores['Accuracy']:.4f}, F1: {mean_scores['F1 Score']:.4f}")
        
    # Save results
    results_df = pd.DataFrame(results)
    output_path = os.path.join(output_dir, 'baseline_results.csv')
    results_df.to_csv(output_path, index=False)
    print(f"\nResults saved to {output_path}")
    
    # Print markdown table for easy viewing
    print("\n### Baseline Classification Results")
    print(results_df.to_markdown(index=False))

if __name__ == '__main__':
    main()
