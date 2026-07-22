# O2: Feature Importance Report — angr_fcg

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
| 1 | density | 1.1048 |
| 2 | avg_degree | 1.0990 |
| 3 | num_nodes | 1.0735 |
| 4 | max_degree | 0.9761 |
| 5 | betweenness_centrality_mean | 0.9588 |
| 6 | num_edges | 0.9424 |
| 7 | num_cycles | 0.9328 |
| 8 | laplacian_eig_10 | 0.8369 |
| 9 | num_connected_components | 0.8188 |
| 10 | clustering_coefficient | 0.8141 |

## Top 10 Features by Pearson Correlation

| Rank | Feature | |r| |
|------|---------|-----|
| 1 | wks_e5.0 | 1.0000 |
| 2 | avg_degree | 0.5258 |
| 3 | num_connected_components | 0.3607 |
| 4 | hks_t10.0 | 0.2715 |
| 5 | clustering_coefficient | 0.2510 |
| 6 | hks_t5.0 | 0.2453 |
| 7 | max_degree | 0.2426 |
| 8 | num_cycles | 0.2252 |
| 9 | laplacian_eig_6 | 0.2099 |
| 10 | laplacian_eig_5 | 0.2091 |

## Feature Ablation Results (XGBoost, 5-Fold CV)

| Feature Set | # Features | Accuracy | F1 Macro | Precision | Recall |
|-------------|-----------|----------|----------|-----------|--------|
| Topological Only | 10 | 0.9415 | 0.9414 | 0.9429 | 0.9415 |
| Spectral Only | 26 | 0.7790 | 0.7803 | 0.7865 | 0.7790 |
| Combined (All) | 36 | 0.9391 | 0.9388 | 0.9396 | 0.9391 |

## Key Finding

- **Most informative feature (MI):** `density`
