# O2: Feature Importance Report — angr_cfg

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
| 1 | avg_degree | 1.0185 |
| 2 | num_nodes | 1.0093 |
| 3 | density | 0.9799 |
| 4 | num_edges | 0.9540 |
| 5 | degree_assortativity | 0.9468 |
| 6 | num_connected_components | 0.9453 |
| 7 | clustering_coefficient | 0.9317 |
| 8 | num_cycles | 0.8868 |
| 9 | max_degree | 0.8332 |
| 10 | laplacian_eig_8 | 0.7203 |

## Top 10 Features by Pearson Correlation

| Rank | Feature | |r| |
|------|---------|-----|
| 1 | avg_degree | 0.5952 |
| 2 | degree_assortativity | 0.3984 |
| 3 | clustering_coefficient | 0.3408 |
| 4 | num_connected_components | 0.2655 |
| 5 | num_cycles | 0.1977 |
| 6 | laplacian_eig_0 | 0.1590 |
| 7 | laplacian_eig_16 | 0.1392 |
| 8 | laplacian_eig_15 | 0.1364 |
| 9 | laplacian_eig_17 | 0.1349 |
| 10 | laplacian_eig_19 | 0.1337 |

## Feature Ablation Results (XGBoost, 5-Fold CV)

| Feature Set | # Features | Accuracy | F1 Macro | Precision | Recall |
|-------------|-----------|----------|----------|-----------|--------|
| Topological Only | 10 | 0.9517 | 0.9338 | 0.9481 | 0.9244 |
| Spectral Only | 26 | 0.8133 | 0.7604 | 0.8036 | 0.7340 |
| Combined (All) | 36 | 0.9511 | 0.9323 | 0.9501 | 0.9208 |

## Key Finding

- **Most informative feature (MI):** `avg_degree`
