# Phase 4 — Model Evaluation Report

**Generated:** 2026-05-13 15:35


## angr_cfg

| Model | Accuracy | F1 Macro | Precision | Recall |
|-------|----------|----------|-----------|--------|
| XGBoost 🏆 | 0.9528 | 0.9339 | 0.9494 | 0.9240 |
| Random Forest | 0.9444 | 0.9206 | 0.9456 | 0.9065 |
| GCN | 0.7630 | nan | nan | nan |
| SVM | 0.7556 | 0.7070 | 0.7793 | 0.6853 |
| GIN | 0.4074 | nan | nan | nan |

## angr_fcg

| Model | Accuracy | F1 Macro | Precision | Recall |
|-------|----------|----------|-----------|--------|
| XGBoost 🏆 | 0.9517 | 0.9308 | 0.9498 | 0.9198 |
| Random Forest | 0.9494 | 0.9270 | 0.9549 | 0.9118 |
| SVM | 0.8356 | 0.7491 | 0.8366 | 0.7287 |
| GCN | 0.8185 | nan | nan | nan |
| GIN | 0.3889 | nan | nan | nan |

## ghidra_cfg

| Model | Accuracy | F1 Macro | Precision | Recall |
|-------|----------|----------|-----------|--------|
| XGBoost 🏆 | 0.9578 | 0.9402 | 0.9533 | 0.9337 |
| Random Forest | 0.9539 | 0.9363 | 0.9580 | 0.9229 |
| GCN | 0.8370 | nan | nan | nan |
| SVM | 0.8294 | 0.8044 | 0.8837 | 0.7715 |
| GIN | 0.4333 | nan | nan | nan |

## ghidra_fcg

| Model | Accuracy | F1 Macro | Precision | Recall |
|-------|----------|----------|-----------|--------|
| Random Forest 🏆 | 0.9539 | 0.9379 | 0.9599 | 0.9249 |
| XGBoost | 0.9522 | 0.9363 | 0.9484 | 0.9293 |
| GCN | 0.8741 | nan | nan | nan |
| SVM | 0.8300 | 0.7487 | 0.8917 | 0.7276 |
| GIN | 0.6296 | nan | nan | nan |

## radare2_cfg

| Model | Accuracy | F1 Macro | Precision | Recall |
|-------|----------|----------|-----------|--------|
| XGBoost 🏆 | 0.9594 | 0.9414 | 0.9595 | 0.9306 |
| Random Forest | 0.9550 | 0.9359 | 0.9589 | 0.9222 |
| GCN | 0.8222 | nan | nan | nan |
| SVM | 0.8050 | 0.7032 | 0.8878 | 0.6609 |
| GIN | 0.4074 | nan | nan | nan |

## radare2_fcg

| Model | Accuracy | F1 Macro | Precision | Recall |
|-------|----------|----------|-----------|--------|
| Random Forest 🏆 | 0.9539 | 0.9377 | 0.9588 | 0.9261 |
| XGBoost | 0.9511 | 0.9358 | 0.9467 | 0.9305 |
| GIN | 0.8556 | nan | nan | nan |
| SVM | 0.8344 | 0.7713 | 0.8770 | 0.7356 |
| GCN | 0.8259 | nan | nan | nan |

## Best Model per Graph Type

| Graph Type | Best Model | Accuracy |
|------------|-----------|----------|
| angr_cfg | XGBoost | 0.9528 |
| angr_fcg | XGBoost | 0.9517 |
| ghidra_cfg | XGBoost | 0.9578 |
| ghidra_fcg | Random Forest | 0.9539 |
| radare2_cfg | XGBoost | 0.9594 |
| radare2_fcg | Random Forest | 0.9539 |

## Overall Best

- **Model:** XGBoost
- **Graph Type:** radare2_cfg
- **Accuracy:** 0.9594
- **F1 Macro:** 0.9414


## Accuracy Target Check (≥85%)

✅ **14** model(s) meet the ≥85% target:

- XGBoost on radare2_cfg: **0.9594**
- XGBoost on ghidra_cfg: **0.9578**
- Random Forest on radare2_cfg: **0.9550**
- Random Forest on ghidra_cfg: **0.9539**
- Random Forest on ghidra_fcg: **0.9539**
- Random Forest on radare2_fcg: **0.9539**
- XGBoost on angr_cfg: **0.9528**
- XGBoost on ghidra_fcg: **0.9522**
- XGBoost on angr_fcg: **0.9517**
- XGBoost on radare2_fcg: **0.9511**
- Random Forest on angr_fcg: **0.9494**
- Random Forest on angr_cfg: **0.9444**
- GCN on ghidra_fcg: **0.8741**
- GIN on radare2_fcg: **0.8556**

⚠️ **16** model(s) below 85%:

- GCN on ghidra_cfg: 0.8370
- SVM on angr_fcg: 0.8356
- SVM on radare2_fcg: 0.8344
- SVM on ghidra_fcg: 0.8300
- SVM on ghidra_cfg: 0.8294
- GCN on radare2_fcg: 0.8259
- GCN on radare2_cfg: 0.8222
- GCN on angr_fcg: 0.8185
- SVM on radare2_cfg: 0.8050
- GCN on angr_cfg: 0.7630
- SVM on angr_cfg: 0.7556
- GIN on ghidra_fcg: 0.6296
- GIN on ghidra_cfg: 0.4333
- GIN on angr_cfg: 0.4074
- GIN on radare2_cfg: 0.4074
- GIN on angr_fcg: 0.3889

## Wilcoxon Signed-Rank Test (GNN vs Baselines)

- **Paired samples:** 6 graph types
- **Wilcoxon statistic:** 0.0000
- **p-value:** 0.031250
- **Result:** Difference is **significant** at α=0.05

| Graph Type | Best Baseline | Best GNN | Δ |
|------------|--------------|----------|---|
| angr_cfg | 0.9528 | 0.7630 | -0.1898 |
| angr_fcg | 0.9517 | 0.8185 | -0.1331 |
| ghidra_cfg | 0.9578 | 0.8370 | -0.1207 |
| ghidra_fcg | 0.9539 | 0.8741 | -0.0798 |
| radare2_cfg | 0.9594 | 0.8222 | -0.1372 |
| radare2_fcg | 0.9539 | 0.8556 | -0.0983 |