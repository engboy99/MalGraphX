# Phase 2 — Zero-Day / Open-Set Detection System

## Overview

Phase 2 builds a complete open-set detection pipeline on top of the Phase 1
GNN infrastructure.  Four detectors are trained independently, then combined
into a weighted ensemble whose key evaluation is a **leave-one-out AUC** test:
train on 5 families, present the 6th as an unseen zero-day, and measure how
well each detector flags it.

```
src/anomaly/
├── __init__.py
├── isolation_forest.py   ← Phase 2a
├── deep_svdd.py          ← Phase 2b
├── mc_dropout.py         ← Phase 2c
├── mahalanobis.py        ← Phase 2d
├── ensemble_ood.py       ← Phase 2e
├── novel_clustering.py   ← Phase 2f
├── run_phase2.py         ← entry point
└── README_phase2.md
```

---

## Module Summary

### Phase 2a — Isolation Forest (`isolation_forest.py`)
- Input: 36 topological + spectral features per binary
- One global IF trained on all known families
- `contamination` tuned by grid-search over held-out novel samples
- Score: normalised anomaly score ∈ [0,1]; higher = more anomalous
- LOO AUC computed over all 5 malware families

### Phase 2b — Deep SVDD (`deep_svdd.py`)
- Neural encoder: Linear(36→128) → LeakyReLU → BN → Linear(128→64) → Linear(64→32)
- Trains a hypersphere in 32-dim space; distance from centre = anomaly score
- **Two modes**:
  - `global`: one hypersphere for all known families
  - `per_family`: one hypersphere per family; anomaly = far from ALL known centres
- Radius R set at (1 − ν)-quantile of training distances
- Reference: Ruff et al. (2018) "Deep One-Class Classification"

### Phase 2c — MC Dropout (`mc_dropout.py`)
- Loads the best GCN checkpoint (`best_gcn_ghidra_fcg.pt`)
- Enables Dropout at inference; runs T=50 stochastic forward passes
- Uncertainty = **predictive entropy** of mean softmax distribution:
  `H = -Σ_c p̄_c · log(p̄_c)`
- Threshold calibrated at 95th-percentile of validation set entropy
- High entropy → model uncertain → likely OOD / zero-day
- Reference: Gal & Ghahramani (2016) "Dropout as a Bayesian Approximation"

### Phase 2d — Mahalanobis Distance (`mahalanobis.py`)
- Extracts GCN **penultimate layer** embeddings (64-dim, after global_mean_pool)
- Computes per-class Gaussian distributions (means + tied covariance)
- Score: `min_c sqrt((z − μ_c)^T Σ^{-1} (z − μ_c))`
- If min-distance > calibrated threshold → zero-day flag
- State-of-the-art for neural network OOD detection
- Reference: Lee et al. (2018) "A Simple Unified Framework for Detecting OOD Samples"

### Phase 2e — Ensemble OOD (`ensemble_ood.py`)
- Combines all four detectors with configurable weights (default equal):
  `score = 0.25·s_IF + 0.25·s_SVDD + 0.25·s_MC + 0.25·s_Maha`
- All individual scores normalised to [0,1] before combination
- **Key evaluation**: leave-one-out AUC — the primary Phase 2 metric
- Outputs LOO AUC heatmap (png) + summary CSV + JSON
- `generate_alert()` method produces webapp-ready alert dict:
  ```json
  {
    "is_zero_day": true,
    "ood_score": 0.87,
    "message": "UNKNOWN MALWARE PATTERN — possible zero-day.",
    "family_similarities": {"Locker": 0.23, "Zbot": 0.18},
    "recommended_action": "Manual analysis by threat analyst recommended."
  }
  ```

### Phase 2f — Novel Family Clustering (`novel_clustering.py`)
- Extracts GCN penultimate embeddings for all test samples
- Reduces to 2D with **UMAP** (n_neighbors=15, min_dist=0.1)
- Clusters with **HDBSCAN** (min_cluster_size=15)
- Maps each cluster to nearest known-family centroid in UMAP space
- Clusters farther than `novelty_distance_threshold=1.5` → flagged NOVEL
- Saves:
  - `umap_novel_clustering.png` — static dual-panel plot (true labels | HDBSCAN)
  - `umap_interactive.html` — interactive Plotly with hover (hash, OOD score, cluster)
  - `cluster_map.json` — cluster → family mapping

---

## Running Phase 2

```bash
# Full pipeline (all 6 sub-modules)
python src/anomaly/run_phase2.py

# Custom checkpoint + feature matrix
python src/anomaly/run_phase2.py \
    --checkpoint models/checkpoints/best_gcn_ghidra_fcg.pt \
    --feature-csv results/feature_report_pe/feature_matrix_ghidra_fcg.csv

# Skip Deep SVDD (fastest run for initial testing)
python src/anomaly/run_phase2.py --skip-svdd

# Run specific detectors only
python src/anomaly/run_phase2.py --detectors isolation_forest mahalanobis ensemble

# Run tests (no GPU, no checkpoint needed)
pytest tests/test_anomaly.py -v
```

---

## Outputs

```
results/phase2/<timestamp>/
├── isolation_forest.pkl           ← fitted IF detector
├── if_loo_auc.json                ← LOO AUC per family
├── svdd_global.pt                 ← global SVDD checkpoint
├── svdd_global_loo_auc.json
├── svdd_per_family.pt             ← per-family SVDD checkpoint
├── svdd_pf_loo_auc.json
├── mc_dropout_threshold.json      ← calibrated entropy threshold
├── mahalanobis.pt                 ← fitted Mahalanobis detector
├── mahalanobis_loo_auc.json
├── loo/
│   ├── loo_auc_table.csv          ← ALL detectors × ALL families
│   ├── loo_auc_heatmap.png        ← seaborn heatmap
│   └── loo_auc_summary.json       ← ensemble mean AUC
└── clustering/
    ├── umap_novel_clustering.png  ← static UMAP (true labels | HDBSCAN)
    ├── umap_interactive.html      ← interactive Plotly HTML
    └── cluster_map.json           ← cluster → family map + novel alerts
```

---

## Expected Results (target ranges based on literature)

| Detector            | Expected LOO Mean AUC |
|---------------------|-----------------------|
| Isolation Forest    | 0.70 – 0.82           |
| Deep SVDD (global)  | 0.72 – 0.84           |
| Deep SVDD (per-fam) | 0.74 – 0.86           |
| MC Dropout          | 0.65 – 0.78           |
| Mahalanobis         | 0.78 – 0.90           |
| **Ensemble**        | **0.80 – 0.92**       |

Mahalanobis and the ensemble are expected to perform best, consistent with
Lee et al. (2018).  MC Dropout may underperform if the GCN's fixed dropout
rate is not ideal for uncertainty calibration.

---

## Integration with Webapp (Phase 6c)

The ensemble alert dict from `generate_alert()` is already structured for
direct use in the Phase 6 zero-day alert panel:

```python
from src.anomaly.ensemble_ood import EnsembleOODDetector
ensemble = EnsembleOODDetector.load(...)
score = ensemble.score(X_new)[0]
alert = ensemble.generate_alert(score, family_similarities={"Locker": 0.23})
# → pass directly to FastAPI response
```

---
