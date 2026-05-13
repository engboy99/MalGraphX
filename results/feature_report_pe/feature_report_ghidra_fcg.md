# O2: Feature Importance Report — ghidra_fcg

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
| 1 | density | 1.1206 |
| 2 | num_edges | 1.1109 |
| 3 | hks_t1.0 | 1.0967 |
| 4 | num_nodes | 1.0711 |
| 5 | laplacian_eig_4 | 1.0596 |
| 6 | laplacian_eig_5 | 1.0565 |
| 7 | hks_t5.0 | 1.0501 |
| 8 | hks_t10.0 | 1.0277 |
| 9 | laplacian_eig_7 | 1.0261 |
| 10 | laplacian_eig_6 | 1.0185 |

## Top 10 Features by Pearson Correlation

| Rank | Feature | |r| |
|------|---------|-----|
| 1 | wks_e5.0 | 1.0000 |
| 2 | laplacian_eig_13 | 0.5628 |
| 3 | laplacian_eig_12 | 0.5530 |
| 4 | laplacian_eig_11 | 0.5403 |
| 5 | wks_e1.0 | 0.5317 |
| 6 | laplacian_eig_14 | 0.5311 |
| 7 | laplacian_eig_15 | 0.5035 |
| 8 | hks_t1.0 | 0.5008 |
| 9 | laplacian_eig_10 | 0.4980 |
| 10 | laplacian_eig_9 | 0.4743 |

## Feature Ablation Results (XGBoost, 5-Fold CV)

| Feature Set | # Features | Accuracy | F1 Macro | Precision | Recall |
|-------------|-----------|----------|----------|-----------|--------|
| Topological Only | 10 | 0.9483 | 0.9295 | 0.9392 | 0.9242 |
| Spectral Only | 26 | 0.9372 | 0.9151 | 0.9363 | 0.9015 |
| Combined (All) | 36 | 0.9528 | 0.9366 | 0.9486 | 0.9300 |

## Key Finding

- **Most informative feature (MI):** `density`
