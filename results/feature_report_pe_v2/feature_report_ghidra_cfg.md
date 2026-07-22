# O2: Feature Importance Report — ghidra_cfg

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
| 1 | num_edges | 1.3376 |
| 2 | num_cycles | 1.2999 |
| 3 | density | 1.2623 |
| 4 | num_nodes | 1.2482 |
| 5 | laplacian_eig_13 | 1.1596 |
| 6 | laplacian_eig_10 | 1.1490 |
| 7 | laplacian_eig_12 | 1.1469 |
| 8 | avg_degree | 1.1457 |
| 9 | laplacian_eig_14 | 1.1360 |
| 10 | hks_t10.0 | 1.1340 |

## Top 10 Features by Pearson Correlation

| Rank | Feature | |r| |
|------|---------|-----|
| 1 | wks_e5.0 | 1.0000 |
| 2 | avg_degree | 0.3467 |
| 3 | num_edges | 0.2935 |
| 4 | num_nodes | 0.2933 |
| 5 | max_degree | 0.2917 |
| 6 | num_cycles | 0.2916 |
| 7 | laplacian_eig_0 | 0.2446 |
| 8 | laplacian_eig_15 | 0.2208 |
| 9 | laplacian_eig_13 | 0.2207 |
| 10 | laplacian_eig_14 | 0.2194 |

## Feature Ablation Results (XGBoost, 5-Fold CV)

| Feature Set | # Features | Accuracy | F1 Macro | Precision | Recall |
|-------------|-----------|----------|----------|-----------|--------|
| Topological Only | 10 | 0.9510 | 0.9508 | 0.9517 | 0.9510 |
| Spectral Only | 26 | 0.8507 | 0.8493 | 0.8520 | 0.8506 |
| Combined (All) | 36 | 0.9528 | 0.9528 | 0.9540 | 0.9528 |

## Key Finding

- **Most informative feature (MI):** `num_edges`
