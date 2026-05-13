# O2: Feature Importance Report — radare2_fcg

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
| 1 | num_edges | 1.1219 |
| 2 | density | 1.0927 |
| 3 | hks_t1.0 | 1.0832 |
| 4 | num_nodes | 1.0574 |
| 5 | laplacian_eig_4 | 1.0501 |
| 6 | laplacian_eig_5 | 1.0239 |
| 7 | hks_t5.0 | 1.0212 |
| 8 | laplacian_eig_6 | 1.0177 |
| 9 | laplacian_eig_3 | 1.0129 |
| 10 | avg_degree | 1.0060 |

## Top 10 Features by Pearson Correlation

| Rank | Feature | |r| |
|------|---------|-----|
| 1 | wks_e5.0 | 1.0000 |
| 2 | laplacian_eig_11 | 0.5600 |
| 3 | laplacian_eig_9 | 0.5459 |
| 4 | laplacian_eig_8 | 0.5455 |
| 5 | laplacian_eig_7 | 0.5384 |
| 6 | laplacian_eig_10 | 0.5355 |
| 7 | laplacian_eig_6 | 0.5338 |
| 8 | laplacian_eig_5 | 0.5123 |
| 9 | hks_t1.0 | 0.5111 |
| 10 | wks_e1.0 | 0.5107 |

## Feature Ablation Results (XGBoost, 5-Fold CV)

| Feature Set | # Features | Accuracy | F1 Macro | Precision | Recall |
|-------------|-----------|----------|----------|-----------|--------|
| Topological Only | 10 | 0.9539 | 0.9405 | 0.9507 | 0.9353 |
| Spectral Only | 26 | 0.9317 | 0.9103 | 0.9296 | 0.8973 |
| Combined (All) | 36 | 0.9517 | 0.9355 | 0.9496 | 0.9280 |

## Key Finding

- **Most informative feature (MI):** `num_edges`
