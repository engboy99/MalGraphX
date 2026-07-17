# O2: Feature Importance Report — radare2_fcg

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
| 1 | num_edges | 1.3081 |
| 2 | density | 1.2482 |
| 3 | num_nodes | 1.2369 |
| 4 | hks_t1.0 | 1.2216 |
| 5 | hks_t5.0 | 1.1973 |
| 6 | laplacian_eig_5 | 1.1877 |
| 7 | laplacian_eig_4 | 1.1835 |
| 8 | avg_degree | 1.1750 |
| 9 | laplacian_eig_7 | 1.1602 |
| 10 | hks_t10.0 | 1.1581 |

## Top 10 Features by Pearson Correlation

| Rank | Feature | |r| |
|------|---------|-----|
| 1 | wks_e5.0 | 1.0000 |
| 2 | laplacian_eig_11 | 0.6300 |
| 3 | hks_t1.0 | 0.6225 |
| 4 | laplacian_eig_12 | 0.6056 |
| 5 | laplacian_eig_10 | 0.6032 |
| 6 | laplacian_eig_13 | 0.5859 |
| 7 | laplacian_eig_9 | 0.5857 |
| 8 | wks_e1.0 | 0.5827 |
| 9 | hks_t5.0 | 0.5710 |
| 10 | laplacian_eig_14 | 0.5528 |

## Feature Ablation Results (XGBoost, 5-Fold CV)

| Feature Set | # Features | Accuracy | F1 Macro | Precision | Recall |
|-------------|-----------|----------|----------|-----------|--------|
| Topological Only | 10 | 0.9403 | 0.9400 | 0.9407 | 0.9403 |
| Spectral Only | 26 | 0.9092 | 0.9088 | 0.9101 | 0.9092 |
| Combined (All) | 36 | 0.9385 | 0.9382 | 0.9391 | 0.9385 |

## Key Finding

- **Most informative feature (MI):** `num_edges`
