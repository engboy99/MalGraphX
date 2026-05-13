# O2: Feature Importance Report — angr_fcg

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
| 1 | avg_degree | 1.0230 |
| 2 | density | 0.9595 |
| 3 | num_nodes | 0.8930 |
| 4 | max_degree | 0.8835 |
| 5 | num_edges | 0.8304 |
| 6 | num_cycles | 0.8251 |
| 7 | laplacian_eig_9 | 0.8086 |
| 8 | laplacian_eig_14 | 0.8060 |
| 9 | betweenness_centrality_mean | 0.8022 |
| 10 | laplacian_eig_10 | 0.7968 |

## Top 10 Features by Pearson Correlation

| Rank | Feature | |r| |
|------|---------|-----|
| 1 | wks_e5.0 | 1.0000 |
| 2 | avg_degree | 0.4090 |
| 3 | num_connected_components | 0.3797 |
| 4 | degree_assortativity | 0.2072 |
| 5 | num_cycles | 0.1812 |
| 6 | num_edges | 0.1225 |
| 7 | max_degree | 0.1194 |
| 8 | wks_e1.0 | 0.0948 |
| 9 | laplacian_eig_17 | 0.0885 |
| 10 | laplacian_eig_12 | 0.0879 |

## Feature Ablation Results (XGBoost, 5-Fold CV)

| Feature Set | # Features | Accuracy | F1 Macro | Precision | Recall |
|-------------|-----------|----------|----------|-----------|--------|
| Topological Only | 10 | 0.9522 | 0.9353 | 0.9483 | 0.9273 |
| Spectral Only | 26 | 0.8572 | 0.7925 | 0.8349 | 0.7658 |
| Combined (All) | 36 | 0.9494 | 0.9291 | 0.9474 | 0.9190 |

## Key Finding

- **Most informative feature (MI):** `avg_degree`
