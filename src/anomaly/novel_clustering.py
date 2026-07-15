"""
Phase 2f — Novel Family Clustering via HDBSCAN + UMAP.

Runs HDBSCAN clustering on the GCN embedding space to auto-discover
structural clusters.  If a new cluster forms that does not map to any
known family centroid, it is flagged as a potential novel malware family.

Outputs:
  - Static matplotlib UMAP plot (coloured by predicted family)
  - Interactive Plotly HTML (hover shows binary hash + family + OOD score)
  - JSON cluster→family mapping
  - Console alert for any cluster not mapping to a known family

Usage
-----
    from src.anomaly.novel_clustering import NovelFamilyClustering

    nc = NovelFamilyClustering(
        checkpoint_path="models/checkpoints/best_gcn_ghidra_fcg.pt",
        num_classes=6, num_node_features=5
    )
    nc.fit(train_loader, test_loader, y_test, label_names)
    nc.save_visualisations("results/phase2/clustering/")
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

logger = logging.getLogger(__name__)

SEED: int = 42

FAMILY_COLOURS = {
    "Benign":     "#2ecc71",
    "Locker":     "#e74c3c",
    "Mediyes":    "#3498db",
    "Winwebsec":  "#f39c12",
    "Zbot":       "#9b59b6",
    "Zeroaccess": "#1abc9c",
    "Novel":      "#e67e22",
    "Unknown":    "#95a5a6",
}


class NovelFamilyClustering:
    """HDBSCAN + UMAP novel family discovery on GCN embeddings.

    Args:
        checkpoint_path: Path to GCN .pt checkpoint.
        num_classes: Number of known families (default 6).
        num_node_features: GCN node feature dim (default 5).
        hidden_channels: GCN hidden dim (default 64).
        umap_n_components: UMAP output dimensions (2 for visualisation).
        umap_n_neighbours: UMAP neighbourhood size (default 15).
        hdbscan_min_cluster_size: Minimum samples for a valid cluster (default 15).
        hdbscan_min_samples: Core point threshold (default 5).
        novelty_distance_threshold: If a HDBSCAN cluster centroid is farther
            than this threshold (in UMAP space) from all known family centroids,
            flag it as novel (default 1.5).
    """

    def __init__(
        self,
        checkpoint_path: str | Path,
        num_classes: int = 6,
        num_node_features: int = 5,
        hidden_channels: int = 64,
        umap_n_components: int = 2,
        umap_n_neighbours: int = 15,
        hdbscan_min_cluster_size: int = 15,
        hdbscan_min_samples: int = 5,
        novelty_distance_threshold: float = 1.5,
    ) -> None:
        self.checkpoint_path = Path(checkpoint_path)
        self.num_classes = num_classes
        self.num_node_features = num_node_features
        self.hidden_channels = hidden_channels
        self.umap_n_components = umap_n_components
        self.umap_n_neighbours = umap_n_neighbours
        self.hdbscan_min_cluster_size = hdbscan_min_cluster_size
        self.hdbscan_min_samples = hdbscan_min_samples
        self.novelty_distance_threshold = novelty_distance_threshold

        self._embeddings: Optional[np.ndarray] = None       # raw GCN embeddings
        self._umap_coords: Optional[np.ndarray] = None      # 2-D UMAP coords
        self._cluster_labels: Optional[np.ndarray] = None   # HDBSCAN labels
        self._true_labels: Optional[np.ndarray] = None      # ground truth
        self._label_names: list[str] = []
        self._cluster_to_family: dict[int, str] = {}        # cluster → family name
        self._novel_clusters: list[int] = []                # clusters flagged novel

    # ------------------------------------------------------------------
    # Embedding extraction (reuses MahalanobisDetector logic)
    # ------------------------------------------------------------------

    def _extract_embeddings(
        self,
        loader,
        device,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Extract penultimate GCN embeddings.

        Args:
            loader: PyG DataLoader.
            device: Torch device.

        Returns:
            Tuple of (embeddings [n, D], labels [n]).
        """
        import torch
        import torch.nn.functional as F
        from torch_geometric.nn import global_mean_pool
        import sys

        project_root = Path(__file__).resolve().parent.parent.parent
        sys.path.insert(0, str(project_root / "src" / "models"))

        from gnn_models import GCN

        model = GCN(
            num_node_features=self.num_node_features,
            num_classes=self.num_classes,
            hidden_channels=self.hidden_channels,
        ).to(device)
        state = torch.load(
            self.checkpoint_path, map_location=device, weights_only=False
        )
        model.load_state_dict(state)
        model.eval()

        emb_list, label_list = [], []
        with torch.no_grad():
            for data in loader:
                data = data.to(device)
                if data.x is None:
                    data.x = torch.ones(
                        (data.num_nodes, self.num_node_features), device=device
                    )
                x = data.x
                for conv in model.convs:
                    x = conv(x, data.edge_index)
                    x = F.relu(x)
                emb = global_mean_pool(x, data.batch)
                emb_list.append(emb.cpu().numpy())
                label_list.append(data.y.cpu().numpy())

        return np.vstack(emb_list), np.concatenate(label_list)

    # ------------------------------------------------------------------
    # Fit
    # ------------------------------------------------------------------

    def fit(
        self,
        train_loader,
        test_loader,
        y_test: np.ndarray,
        label_names: list[str],
        ood_scores: Optional[np.ndarray] = None,
        hashes: Optional[list[str]] = None,
    ) -> "NovelFamilyClustering":
        """Extract embeddings, reduce with UMAP, cluster with HDBSCAN.

        Args:
            train_loader: PyG DataLoader for training samples.
            test_loader: PyG DataLoader for test samples.
            y_test: True labels for test set.
            label_names: Family names aligned with class indices.
            ood_scores: Optional OOD score per test sample (for hover text).
            hashes: Optional binary hash per test sample (for hover text).

        Returns:
            self
        """
        import torch

        try:
            import umap
        except ImportError:
            raise ImportError("Install umap-learn: pip install umap-learn")

        try:
            import hdbscan
        except ImportError:
            raise ImportError("Install hdbscan: pip install hdbscan")

        self._label_names = label_names
        self._ood_scores = ood_scores
        self._hashes = hashes

        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

        # Extract all embeddings (train + test)
        logger.info("Extracting GCN embeddings for UMAP/HDBSCAN…")
        train_emb, train_labels = self._extract_embeddings(train_loader, device)
        test_emb, _ = self._extract_embeddings(test_loader, device)

        # Use ONLY test embeddings for clustering (train provides known centroids)
        self._embeddings = test_emb
        self._true_labels = y_test

        # Known family centroids from training set (for novelty detection)
        known_centroids = {}
        for c in range(len(label_names)):
            mask = train_labels == c
            if mask.sum() > 0:
                known_centroids[c] = train_emb[mask].mean(axis=0)

        # UMAP dimensionality reduction
        logger.info(f"Running UMAP (n_components={self.umap_n_components}, "
                    f"n_neighbours={self.umap_n_neighbours})…")
        reducer = umap.UMAP(
            n_components=self.umap_n_components,
            n_neighbors=self.umap_n_neighbours,
            min_dist=0.1,
            random_state=SEED,
        )
        # Fit on train + test combined for stability, then slice test coords
        all_emb = np.vstack([train_emb, test_emb])
        all_coords = reducer.fit_transform(all_emb)
        self._umap_coords = all_coords[len(train_emb):]         # test coords
        train_coords = all_coords[:len(train_emb)]

        # HDBSCAN clustering on test UMAP coords
        logger.info(f"Running HDBSCAN (min_cluster_size={self.hdbscan_min_cluster_size})…")
        clusterer = hdbscan.HDBSCAN(
            min_cluster_size=self.hdbscan_min_cluster_size,
            min_samples=self.hdbscan_min_samples,
            prediction_data=True,
        )
        self._cluster_labels = clusterer.fit_predict(self._umap_coords)

        n_clusters = len(set(self._cluster_labels)) - (1 if -1 in self._cluster_labels else 0)
        n_noise = int((self._cluster_labels == -1).sum())
        logger.info(f"HDBSCAN: {n_clusters} clusters, {n_noise} noise points")

        # Map known family centroids to UMAP space (using train coords)
        known_umap_centroids = {}
        for c, centroid in known_centroids.items():
            mask = train_labels == c
            if mask.sum() > 0:
                known_umap_centroids[c] = train_coords[mask].mean(axis=0)

        # Assign each HDBSCAN cluster to a known family or flag as novel
        self._cluster_to_family = {}
        self._novel_clusters = []

        for cluster_id in set(self._cluster_labels):
            if cluster_id == -1:
                continue
            cluster_mask = self._cluster_labels == cluster_id
            cluster_umap_centroid = self._umap_coords[cluster_mask].mean(axis=0)

            # Find nearest known-family centroid in UMAP space
            min_dist = float("inf")
            best_family_idx = -1
            for c, fam_centroid in known_umap_centroids.items():
                d = float(np.linalg.norm(cluster_umap_centroid - fam_centroid))
                if d < min_dist:
                    min_dist = d
                    best_family_idx = c

            if min_dist > self.novelty_distance_threshold:
                self._cluster_to_family[cluster_id] = "Novel"
                self._novel_clusters.append(cluster_id)
                logger.warning(
                    f"  ⚠️  HDBSCAN cluster {cluster_id}: NOVEL "
                    f"(min dist to known family = {min_dist:.3f} > "
                    f"threshold {self.novelty_distance_threshold})"
                )
            else:
                fam_name = label_names[best_family_idx] if best_family_idx >= 0 else "Unknown"
                self._cluster_to_family[cluster_id] = fam_name
                logger.info(
                    f"  Cluster {cluster_id} → {fam_name} "
                    f"(dist = {min_dist:.3f})"
                )

        return self

    # ------------------------------------------------------------------
    # Visualisations
    # ------------------------------------------------------------------

    def save_visualisations(self, output_dir: str | Path) -> None:
        """Save static matplotlib and interactive Plotly UMAP plots.

        Args:
            output_dir: Directory to save plots and JSON.
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        self._plot_static(output_dir)
        self._plot_interactive(output_dir)
        self._save_cluster_map(output_dir)

    def _plot_static(self, output_dir: Path) -> None:
        """Save a static matplotlib UMAP scatter plot.

        Args:
            output_dir: Output directory.
        """
        if self._umap_coords is None:
            logger.warning("No UMAP coordinates — call fit() first.")
            return

        fig, axes = plt.subplots(1, 2, figsize=(16, 7))

        for ax, colour_by, title_suffix in [
            (axes[0], "true_family", "True Family Labels"),
            (axes[1], "hdbscan", "HDBSCAN Clusters"),
        ]:
            if colour_by == "true_family":
                labels = self._true_labels
                colour_map = {
                    i: FAMILY_COLOURS.get(name, "#95a5a6")
                    for i, name in enumerate(self._label_names)
                }
                for lbl_idx, name in enumerate(self._label_names):
                    mask = labels == lbl_idx
                    if mask.sum() == 0:
                        continue
                    ax.scatter(
                        self._umap_coords[mask, 0],
                        self._umap_coords[mask, 1],
                        c=FAMILY_COLOURS.get(name, "#95a5a6"),
                        label=name,
                        s=12,
                        alpha=0.7,
                        edgecolors="none",
                    )
            else:
                unique_clusters = sorted(set(self._cluster_labels))
                cmap = plt.cm.tab20
                for i, cid in enumerate(unique_clusters):
                    mask = self._cluster_labels == cid
                    cname = "Noise" if cid == -1 else self._cluster_to_family.get(cid, str(cid))
                    colour = "#cccccc" if cid == -1 else cmap(i / max(len(unique_clusters), 1))
                    if cname == "Novel":
                        colour = FAMILY_COLOURS["Novel"]
                    ax.scatter(
                        self._umap_coords[mask, 0],
                        self._umap_coords[mask, 1],
                        c=[colour],
                        label=f"{cid}: {cname}",
                        s=12,
                        alpha=0.7,
                        edgecolors="none",
                    )

            ax.set_title(f"UMAP — {title_suffix}", fontsize=13)
            ax.set_xlabel("UMAP-1")
            ax.set_ylabel("UMAP-2")
            ax.legend(loc="upper right", fontsize=7, markerscale=2)

        fig.suptitle(
            "Phase 2f: GCN Embedding Space — Novel Family Discovery",
            fontsize=14,
            fontweight="bold",
        )
        fig.tight_layout()
        save_path = output_dir / "umap_novel_clustering.png"
        fig.savefig(save_path, dpi=150, bbox_inches="tight")
        plt.close(fig)
        logger.info(f"Static UMAP plot saved → {save_path}")

    def _plot_interactive(self, output_dir: Path) -> None:
        """Save an interactive Plotly HTML UMAP visualisation.

        Args:
            output_dir: Output directory.
        """
        try:
            import plotly.express as px
            import pandas as pd
        except ImportError:
            logger.warning("plotly not installed — skipping interactive plot. "
                           "Install with: pip install plotly")
            return

        if self._umap_coords is None:
            return

        n = len(self._umap_coords)
        df = pd.DataFrame({
            "UMAP-1": self._umap_coords[:, 0],
            "UMAP-2": self._umap_coords[:, 1],
            "true_family": [
                self._label_names[int(l)] if int(l) < len(self._label_names) else "Unknown"
                for l in self._true_labels
            ],
            "cluster": [
                self._cluster_to_family.get(int(c), "Noise") if c != -1 else "Noise"
                for c in self._cluster_labels
            ],
            "ood_score": self._ood_scores if self._ood_scores is not None else ["—"] * n,
            "hash": self._hashes if self._hashes is not None else [f"sample_{i}" for i in range(n)],
        })

        colour_seq = list(FAMILY_COLOURS.values())

        fig = px.scatter(
            df,
            x="UMAP-1",
            y="UMAP-2",
            color="true_family",
            hover_data=["hash", "cluster", "ood_score"],
            title="Phase 2f: GCN Embedding Space — Novel Family Detection (Interactive)",
            color_discrete_sequence=colour_seq,
            template="plotly_white",
            opacity=0.75,
        )
        fig.update_traces(marker=dict(size=5))
        fig.update_layout(legend_title="Family")

        save_path = output_dir / "umap_interactive.html"
        fig.write_html(str(save_path))
        logger.info(f"Interactive UMAP plot saved → {save_path}")

    def _save_cluster_map(self, output_dir: Path) -> None:
        """Save cluster→family mapping and novel alert JSON.

        Args:
            output_dir: Output directory.
        """
        payload = {
            "cluster_to_family": {
                str(k): v for k, v in self._cluster_to_family.items()
            },
            "novel_clusters": self._novel_clusters,
            "novelty_threshold": self.novelty_distance_threshold,
            "n_novel_alerts": len(self._novel_clusters),
        }
        json_path = output_dir / "cluster_map.json"
        with open(json_path, "w") as f:
            json.dump(payload, f, indent=2)
        logger.info(f"Cluster map saved → {json_path}")

        if self._novel_clusters:
            logger.warning(
                f"\n{'!'*60}\n"
                f"NOVEL CLUSTER ALERT: {len(self._novel_clusters)} cluster(s) "
                f"detected that do NOT match any known family: "
                f"{self._novel_clusters}\n"
                f"Recommend manual analysis of these samples.\n"
                f"{'!'*60}"
            )
        else:
            logger.info("No novel clusters detected — all clusters map to known families.")