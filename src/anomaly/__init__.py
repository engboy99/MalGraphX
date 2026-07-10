"""
src.anomaly — Phase 2: Zero-Day / Open-Set Detection System.

Modules
-------
isolation_forest   : Isolation Forest OOD baseline on 36 topological+spectral features.
deep_svdd          : Deep Support Vector Data Description — neural hypersphere OOD.
mc_dropout         : MC Dropout uncertainty estimation on trained GCN.
mahalanobis        : Mahalanobis distance detector in GCN penultimate layer space.
ensemble_ood       : Weighted ensemble of all four detectors → unified OOD score.
novel_clustering   : HDBSCAN clustering + UMAP visualisation on GCN embedding space.

Imports are lazy so that optional heavy dependencies (torch_geometric, umap-learn,
hdbscan, plotly) are only required when the specific sub-module is actually used.

Entry point
-----------
Run the full Phase 2 pipeline:
    python src/anomaly/run_phase2.py

Run a single detector:
    python src/anomaly/run_phase2.py --detectors isolation_forest mahalanobis
"""


def __getattr__(name: str):
    """Lazy attribute loader — imports sub-modules only on first access."""
    _map = {
        "IsolationForestDetector": ("src.anomaly.isolation_forest", "IsolationForestDetector"),
        "DeepSVDD":               ("src.anomaly.deep_svdd",         "DeepSVDD"),
        "DeepSVDDDetector":       ("src.anomaly.deep_svdd",         "DeepSVDDDetector"),
        "MCDropoutDetector":      ("src.anomaly.mc_dropout",        "MCDropoutDetector"),
        "MahalanobisDetector":    ("src.anomaly.mahalanobis",       "MahalanobisDetector"),
        "EnsembleOODDetector":    ("src.anomaly.ensemble_ood",      "EnsembleOODDetector"),
        "NovelFamilyClustering":  ("src.anomaly.novel_clustering",  "NovelFamilyClustering"),
    }
    if name in _map:
        import importlib
        module_path, class_name = _map[name]
        mod = importlib.import_module(module_path)
        return getattr(mod, class_name)
    raise AttributeError(f"module 'src.anomaly' has no attribute '{name}'")


__all__ = [
    "IsolationForestDetector",
    "DeepSVDD",
    "DeepSVDDDetector",
    "MCDropoutDetector",
    "MahalanobisDetector",
    "EnsembleOODDetector",
    "NovelFamilyClustering",
]