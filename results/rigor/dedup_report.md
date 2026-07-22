# Dedup-honesty & leakage report

## Per-family structure counts

| Family | Complete | Unique | Selected | Dup rate |
|---|---|---|---|---|
| Benign | 831 | 795 | 279 | 4.3% |
| Locker | 279 | 166 | 279 | 40.5% |
| Mediyes | 441 | 191 | 279 | 56.7% |
| Winwebsec | 300 | 244 | 279 | 18.7% |
| Zbot | 290 | 211 | 279 | 27.2% |
| Zeroaccess | 300 | 286 | 279 | 4.7% |

## Cluster-size histogram (selected corpus)

| Cluster size | # clusters |
|---|---|
| 1 | 1733 |
| 2 | 93 |
| 3 | 28 |
| 4 | 8 |
| 5 | 8 |
| 6 | 8 |
| 7 | 6 |
| 8 | 3 |
| 9 | 1 |
| 12 | 1 |
| 14 | 1 |
| 20 | 1 |
| 40 | 1 |
| 157 | 1 |

## Full vs deduplicated test macro-F1

### GNN

| Model | Tool | Graph | F1 full | F1 dedup | Δ |
|---|---|---|---|---|---|
| GCN | angr | cfg | 0.418 | 0.418 | +0.000 |
| GCN | angr | fcg | 0.590 | 0.590 | +0.000 |
| GCN | ghidra | cfg | 0.699 | 0.699 | +0.000 |
| GCN | ghidra | fcg | 0.624 | 0.624 | +0.000 |
| GCN | radare2 | cfg | 0.552 | 0.552 | +0.000 |
| GCN | radare2 | fcg | 0.681 | 0.681 | +0.000 |
| GIN | angr | cfg | 0.751 | 0.751 | +0.000 |
| GIN | angr | fcg | 0.818 | 0.818 | +0.000 |
| GIN | ghidra | cfg | 0.849 | 0.849 | +0.000 |
| GIN | ghidra | fcg | 0.887 | 0.887 | +0.000 |
| GIN | radare2 | cfg | 0.860 | 0.860 | +0.000 |
| GIN | radare2 | fcg | 0.850 | 0.850 | +0.000 |

### Baselines

| Model | Graph | F1 full | F1 dedup | Δ |
|---|---|---|---|---|
| Random Forest | angr_cfg | 0.910 | 0.908 | +0.002 |
| Random Forest | angr_fcg | 0.910 | 0.912 | -0.002 |
| Random Forest | ghidra_cfg | 0.930 | 0.929 | +0.001 |
| Random Forest | ghidra_fcg | 0.924 | 0.917 | +0.006 |
| Random Forest | radare2_cfg | 0.900 | 0.913 | -0.013 |
| Random Forest | radare2_fcg | 0.912 | 0.910 | +0.002 |
| SVM | angr_cfg | 0.736 | 0.730 | +0.006 |
| SVM | angr_fcg | 0.732 | 0.720 | +0.012 |
| SVM | ghidra_cfg | 0.823 | 0.810 | +0.012 |
| SVM | ghidra_fcg | 0.791 | 0.782 | +0.010 |
| SVM | radare2_cfg | 0.780 | 0.777 | +0.003 |
| SVM | radare2_fcg | 0.789 | 0.792 | -0.003 |
| XGBoost | angr_cfg | 0.912 | 0.909 | +0.003 |
| XGBoost | angr_fcg | 0.908 | 0.909 | -0.001 |
| XGBoost | ghidra_cfg | 0.928 | 0.930 | -0.002 |
| XGBoost | ghidra_fcg | 0.920 | 0.918 | +0.002 |
| XGBoost | radare2_cfg | 0.912 | 0.914 | -0.002 |
| XGBoost | radare2_fcg | 0.914 | 0.912 | +0.002 |

## Leakage audit

**Leakage check: PASS** — 1370 clusters, none span folds
