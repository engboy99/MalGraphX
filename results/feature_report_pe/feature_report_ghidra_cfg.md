# O2: Feature Importance Report — ghidra_cfg

**Samples:** 1800  |  **Features:** 36 (10 topological + 26 spectral)

## Class Distribution

| Family | Count |
|--------|-------|
| Benign | 831 |
| Locker | 146 |
| Mediyes | 331 |
| Winwebsec | 167 |
| Zbot | 159 |
| Zeroaccess | 166 |

## Top 10 Features by Mutual Information

| Rank | Feature | MI Score |
|------|---------|----------|
| 1 | num_edges | 1.1500 |
| 2 | num_cycles | 1.1354 |
| 3 | density | 1.0925 |
| 4 | num_nodes | 1.0876 |
| 5 | laplacian_eig_11 | 1.0041 |
| 6 | laplacian_eig_12 | 1.0019 |
| 7 | laplacian_eig_13 | 1.0013 |
| 8 | hks_t10.0 | 0.9979 |
| 9 | laplacian_eig_15 | 0.9863 |
| 10 | hks_t5.0 | 0.9863 |

## Top 10 Features by Pearson Correlation

| Rank | Feature | |r| |
|------|---------|-----|
| 1 | wks_e5.0 | 1.0000 |
| 2 | hks_t1.0 | 0.3004 |
| 3 | laplacian_eig_14 | 0.2963 |
| 4 | laplacian_eig_13 | 0.2959 |
| 5 | hks_t5.0 | 0.2952 |
| 6 | laplacian_eig_15 | 0.2917 |
| 7 | laplacian_eig_11 | 0.2843 |
| 8 | laplacian_eig_10 | 0.2829 |
| 9 | laplacian_eig_12 | 0.2829 |
| 10 | hks_t10.0 | 0.2793 |

## Feature Ablation Results (XGBoost, 5-Fold CV)

| Feature Set | # Features | Accuracy | F1 Macro | Precision | Recall |
|-------------|-----------|----------|----------|-----------|--------|
| Topological Only | 10 | 0.9594 | 0.9427 | 0.9553 | 0.9360 |
| Spectral Only | 26 | 0.8872 | 0.8697 | 0.8951 | 0.8563 |
| Combined (All) | 36 | 0.9567 | 0.9386 | 0.9506 | 0.9323 |

## Key Finding

- **Most informative feature (MI):** `num_edges`
