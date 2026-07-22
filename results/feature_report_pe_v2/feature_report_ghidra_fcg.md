# O2: Feature Importance Report — ghidra_fcg

**Samples:** 1674  |  **Features:** 36 (10 topological + 26 spectral)

## Class Distribution

| Family | Count |
|--------|-------|
| Benign | 279 |
| Locker | 279 |
| Mediyes | 279 |
| Winwebsec | 279 |
| Zbot | 279 |
| Zeroaccess | 279 |

## Top 10 Features by Mutual Information

| Rank | Feature | MI Score |
|------|---------|----------|
| 1 | num_edges | 1.2877 |
| 2 | density | 1.2810 |
| 3 | num_nodes | 1.2486 |
| 4 | betweenness_centrality_mean | 1.2010 |
| 5 | hks_t5.0 | 1.1966 |
| 6 | hks_t1.0 | 1.1958 |
| 7 | hks_t10.0 | 1.1738 |
| 8 | avg_degree | 1.1728 |
| 9 | laplacian_eig_5 | 1.1565 |
| 10 | laplacian_eig_4 | 1.1445 |

## Top 10 Features by Pearson Correlation

| Rank | Feature | |r| |
|------|---------|-----|
| 1 | wks_e5.0 | 1.0000 |
| 2 | laplacian_eig_13 | 0.6448 |
| 3 | laplacian_eig_12 | 0.6408 |
| 4 | laplacian_eig_11 | 0.6304 |
| 5 | hks_t1.0 | 0.6263 |
| 6 | laplacian_eig_14 | 0.6240 |
| 7 | laplacian_eig_15 | 0.5971 |
| 8 | hks_t5.0 | 0.5887 |
| 9 | wks_e1.0 | 0.5884 |
| 10 | laplacian_eig_16 | 0.5634 |

## Feature Ablation Results (XGBoost, 5-Fold CV)

| Feature Set | # Features | Accuracy | F1 Macro | Precision | Recall |
|-------------|-----------|----------|----------|-----------|--------|
| Topological Only | 10 | 0.9421 | 0.9420 | 0.9436 | 0.9421 |
| Spectral Only | 26 | 0.9104 | 0.9107 | 0.9117 | 0.9104 |
| Combined (All) | 36 | 0.9516 | 0.9515 | 0.9522 | 0.9516 |

## Key Finding

- **Most informative feature (MI):** `num_edges`
