# O2: Feature Importance Report — radare2_cfg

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
| 1 | num_cycles | 1.0618 |
| 2 | num_edges | 1.0414 |
| 3 | num_nodes | 1.0242 |
| 4 | laplacian_eig_19 | 1.0237 |
| 5 | laplacian_eig_17 | 1.0157 |
| 6 | laplacian_eig_14 | 1.0115 |
| 7 | laplacian_eig_18 | 1.0111 |
| 8 | laplacian_eig_16 | 1.0033 |
| 9 | laplacian_eig_10 | 1.0028 |
| 10 | density | 0.9989 |

## Top 10 Features by Pearson Correlation

| Rank | Feature | |r| |
|------|---------|-----|
| 1 | wks_e5.0 | 1.0000 |
| 2 | num_cycles | 0.2158 |
| 3 | num_edges | 0.2102 |
| 4 | num_nodes | 0.2093 |
| 5 | num_connected_components | 0.2074 |
| 6 | laplacian_eig_18 | 0.1865 |
| 7 | density | 0.1861 |
| 8 | laplacian_eig_17 | 0.1841 |
| 9 | laplacian_eig_16 | 0.1808 |
| 10 | laplacian_eig_19 | 0.1767 |

## Feature Ablation Results (XGBoost, 5-Fold CV)

| Feature Set | # Features | Accuracy | F1 Macro | Precision | Recall |
|-------------|-----------|----------|----------|-----------|--------|
| Topological Only | 10 | 0.9578 | 0.9398 | 0.9539 | 0.9302 |
| Spectral Only | 26 | 0.8806 | 0.8419 | 0.8578 | 0.8346 |
| Combined (All) | 36 | 0.9578 | 0.9399 | 0.9566 | 0.9300 |

## Key Finding

- **Most informative feature (MI):** `num_cycles`
