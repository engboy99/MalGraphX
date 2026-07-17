# O2: Feature Importance Report — angr_cfg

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
| 1 | num_nodes | 1.1448 |
| 2 | num_edges | 1.1171 |
| 3 | density | 1.1104 |
| 4 | avg_degree | 1.1038 |
| 5 | num_connected_components | 1.0856 |
| 6 | num_cycles | 1.0582 |
| 7 | degree_assortativity | 0.9971 |
| 8 | clustering_coefficient | 0.9838 |
| 9 | max_degree | 0.9298 |
| 10 | betweenness_centrality_mean | 0.8459 |

## Top 10 Features by Pearson Correlation

| Rank | Feature | |r| |
|------|---------|-----|
| 1 | wks_e5.0 | 1.0000 |
| 2 | avg_degree | 0.6344 |
| 3 | degree_assortativity | 0.4483 |
| 4 | clustering_coefficient | 0.4129 |
| 5 | num_cycles | 0.2529 |
| 6 | num_connected_components | 0.2506 |
| 7 | laplacian_eig_2 | 0.1598 |
| 8 | laplacian_eig_3 | 0.1518 |
| 9 | betweenness_centrality_mean | 0.1498 |
| 10 | laplacian_eig_4 | 0.1448 |

## Feature Ablation Results (XGBoost, 5-Fold CV)

| Feature Set | # Features | Accuracy | F1 Macro | Precision | Recall |
|-------------|-----------|----------|----------|-----------|--------|
| Topological Only | 10 | 0.9349 | 0.9348 | 0.9372 | 0.9349 |
| Spectral Only | 26 | 0.7473 | 0.7477 | 0.7511 | 0.7474 |
| Combined (All) | 36 | 0.9331 | 0.9330 | 0.9357 | 0.9331 |

## Key Finding

- **Most informative feature (MI):** `num_nodes`
