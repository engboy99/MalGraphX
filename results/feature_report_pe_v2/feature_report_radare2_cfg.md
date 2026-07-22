# O2: Feature Importance Report — radare2_cfg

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
| 1 | num_cycles | 1.2046 |
| 2 | num_edges | 1.1898 |
| 3 | num_nodes | 1.1832 |
| 4 | laplacian_eig_18 | 1.1776 |
| 5 | laplacian_eig_13 | 1.1665 |
| 6 | laplacian_eig_12 | 1.1571 |
| 7 | density | 1.1510 |
| 8 | laplacian_eig_16 | 1.1392 |
| 9 | laplacian_eig_14 | 1.1355 |
| 10 | laplacian_eig_11 | 1.1354 |

## Top 10 Features by Pearson Correlation

| Rank | Feature | |r| |
|------|---------|-----|
| 1 | wks_e5.0 | 1.0000 |
| 2 | num_connected_components | 0.3008 |
| 3 | num_cycles | 0.2841 |
| 4 | num_nodes | 0.2816 |
| 5 | num_edges | 0.2794 |
| 6 | laplacian_eig_0 | 0.2746 |
| 7 | max_degree | 0.2385 |
| 8 | laplacian_eig_1 | 0.2329 |
| 9 | hks_t10.0 | 0.2170 |
| 10 | laplacian_eig_2 | 0.1807 |

## Feature Ablation Results (XGBoost, 5-Fold CV)

| Feature Set | # Features | Accuracy | F1 Macro | Precision | Recall |
|-------------|-----------|----------|----------|-----------|--------|
| Topological Only | 10 | 0.9469 | 0.9465 | 0.9473 | 0.9469 |
| Spectral Only | 26 | 0.8316 | 0.8298 | 0.8332 | 0.8316 |
| Combined (All) | 36 | 0.9427 | 0.9425 | 0.9432 | 0.9427 |

## Key Finding

- **Most informative feature (MI):** `num_cycles`
