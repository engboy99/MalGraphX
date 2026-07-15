# O2: Feature Importance Report

**Total samples:** 25

**Total features:** 36

## Dataset Distribution

| Label | Count |
|-------|-------|
| addisplay | 5 |
| adware | 5 |
| benign | 5 |
| downloader | 5 |
| trojan | 5 |

## Topological Feature Summary

| Feature | Mean | Std | Min | Max |
|---------|------|-----|-----|-----|
| num_nodes | 1713.760 | 1704.782 | 40.000 | 4870.000 |
| num_edges | 3428.360 | 3439.987 | 44.000 | 11703.000 |
| density | 0.008 | 0.010 | 0.000 | 0.028 |
| avg_degree | 3.425 | 1.251 | 1.833 | 7.034 |
| max_degree | 123.480 | 110.844 | 11.000 | 335.000 |
| clustering_coefficient | 0.049 | 0.039 | 0.000 | 0.130 |
| num_connected_components | 79.080 | 147.834 | 2.000 | 534.000 |
| betweenness_centrality_mean | 0.000 | 0.000 | 0.000 | 0.001 |
| degree_assortativity | -0.125 | 0.095 | -0.448 | 0.095 |
| num_cycles | 1793.680 | 1921.873 | 1.000 | 6939.000 |

## Top 10 Features by Mutual Information

| Rank | Feature | MI Score |
|------|---------|----------|
| 1 | laplacian_eig_9 | 1.0122 |
| 2 | laplacian_eig_17 | 0.8863 |
| 3 | wks_e1.0 | 0.6825 |
| 4 | hks_t10.0 | 0.6506 |
| 5 | laplacian_eig_7 | 0.6238 |
| 6 | laplacian_eig_8 | 0.6041 |
| 7 | laplacian_eig_10 | 0.5952 |
| 8 | laplacian_eig_19 | 0.5894 |
| 9 | laplacian_eig_11 | 0.5728 |
| 10 | laplacian_eig_12 | 0.5641 |

## Top 10 Features by Absolute Pearson Correlation

| Rank | Feature | |r| |
|------|---------|-----|
| 1 | hks_t10.0 | 0.6348 |
| 2 | hks_t5.0 | 0.6281 |
| 3 | density | 0.6120 |
| 4 | hks_t1.0 | 0.6055 |
| 5 | laplacian_eig_13 | 0.6014 |
| 6 | laplacian_eig_12 | 0.5985 |
| 7 | laplacian_eig_19 | 0.5966 |
| 8 | laplacian_eig_11 | 0.5945 |
| 9 | laplacian_eig_18 | 0.5934 |
| 10 | laplacian_eig_10 | 0.5888 |

## Key Findings

- **Most informative feature (MI):** `laplacian_eig_9`
- **Number of topological features:** 10
- **Number of spectral features:** 26

> **Recommendation:** Use the top features identified above as input to the ML classifiers in Phase 4. Consider dropping highly correlated feature pairs (|r| > 0.95) to reduce multicollinearity.
