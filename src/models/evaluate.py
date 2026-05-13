"""
Phase 4 — Full Evaluation Pipeline.

Covers:
  1. Train baseline classifiers (RF, SVM, XGBoost) via 5-fold CV on PE feature matrices
  2. Re-evaluate saved GNN checkpoints on the test split (GCN + GIN × 3 tools × CFG/FCG)
  3. Generate confusion matrices for every model
  4. Generate ROC curves (one-vs-rest, multi-class)
  5. Create unified model comparison table (baselines vs GNNs)
  6. Verify ≥85 % accuracy target
  7. Run Wilcoxon signed-rank test (GNN vs baselines)

Usage (on GPU server):
    cd /path/to/malware-static-analysis
    conda activate malware-analysis
    python src/models/evaluate.py                       # full run
    python src/models/evaluate.py --skip-gnn            # baselines only
    python src/models/evaluate.py --graph-type ghidra_fcg  # single graph type
"""

import os
import sys
import json
import logging
import argparse
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from sklearn.preprocessing import LabelEncoder, StandardScaler, label_binarize
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.model_selection import (
    StratifiedKFold,
    cross_validate,
    cross_val_predict,
)
from sklearn.metrics import (
    confusion_matrix,
    classification_report,
    roc_curve,
    auc,
    accuracy_score,
    f1_score,
    precision_score,
    recall_score,
)
from scipy.stats import wilcoxon

try:
    from xgboost import XGBClassifier
    HAS_XGB = True
except ImportError:
    HAS_XGB = False

# ── Optional: PyTorch / PyG for GNN evaluation ──
try:
    import torch
    import torch.nn.functional as F
    from torch_geometric.loader import DataLoader

    PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
    sys.path.insert(0, str(PROJECT_ROOT / "src" / "models"))
    from gnn_models import GCN, GIN
    from malware_graph_dataset import get_train_val_test_loaders

    HAS_TORCH = True
except ImportError:
    HAS_TORCH = False

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

FAMILY_NAMES = ["Benign", "Locker", "Mediyes", "Winwebsec", "Zbot", "Zeroaccess"]

GRAPH_TYPES = [
    "angr_cfg", "angr_fcg",
    "ghidra_cfg", "ghidra_fcg",
    "radare2_cfg", "radare2_fcg",
]

sns.set_theme(style="whitegrid", font_scale=1.05)


# ═══════════════════════════════════════════════════
#  Plotting helpers
# ═══════════════════════════════════════════════════

def plot_confusion_matrix(cm, classes, title, save_path):
    """Plot and save a confusion matrix heatmap."""
    fig, ax = plt.subplots(figsize=(8, 6))
    sns.heatmap(
        cm, annot=True, fmt="d", cmap="Blues",
        xticklabels=classes, yticklabels=classes, ax=ax,
        linewidths=0.5, cbar_kws={"shrink": 0.8},
    )
    ax.set_title(title, fontsize=13, fontweight="bold")
    ax.set_ylabel("True Label")
    ax.set_xlabel("Predicted Label")
    fig.tight_layout()
    fig.savefig(save_path, dpi=150)
    plt.close(fig)
    logger.info(f"  Saved confusion matrix → {Path(save_path).name}")


def plot_roc_curves(y_true, y_prob, classes, title, save_path):
    """Plot one-vs-rest ROC curves for multi-class classification."""
    y_bin = label_binarize(y_true, classes=list(range(len(classes))))
    n_classes = y_bin.shape[1]

    fig, ax = plt.subplots(figsize=(9, 7))
    colors = plt.cm.tab10(np.linspace(0, 1, n_classes))

    macro_fpr_grid = np.linspace(0, 1, 200)
    macro_tpr = np.zeros_like(macro_fpr_grid)

    for i in range(n_classes):
        fpr, tpr, _ = roc_curve(y_bin[:, i], y_prob[:, i])
        roc_auc = auc(fpr, tpr)
        ax.plot(fpr, tpr, lw=1.8, color=colors[i],
                label=f"{classes[i]} (AUC = {roc_auc:.3f})")
        macro_tpr += np.interp(macro_fpr_grid, fpr, tpr)

    # Macro-average
    macro_tpr /= n_classes
    macro_auc = auc(macro_fpr_grid, macro_tpr)
    ax.plot(macro_fpr_grid, macro_tpr, lw=2.5, color="black", linestyle="--",
            label=f"Macro-avg (AUC = {macro_auc:.3f})")

    ax.plot([0, 1], [0, 1], "k:", lw=1, alpha=0.4)
    ax.set_xlim([0, 1])
    ax.set_ylim([0, 1.05])
    ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate")
    ax.set_title(title, fontsize=13, fontweight="bold")
    ax.legend(loc="lower right", fontsize=9)
    fig.tight_layout()
    fig.savefig(save_path, dpi=150)
    plt.close(fig)
    logger.info(f"  Saved ROC curve → {Path(save_path).name}")


# ═══════════════════════════════════════════════════
#  Baseline evaluation
# ═══════════════════════════════════════════════════

def load_feature_matrix(graph_type, feature_dir):
    """Load feature matrix CSV for one graph type."""
    csv_path = feature_dir / f"feature_matrix_{graph_type}.csv"
    if not csv_path.exists():
        return None, None, None
    df = pd.read_csv(csv_path)
    meta_cols = ["label", "binary"]
    feature_cols = [c for c in df.columns if c not in meta_cols]
    X = df[feature_cols].replace([np.inf, -np.inf], np.nan)
    le = LabelEncoder()
    le.classes_ = np.array(FAMILY_NAMES)
    y = le.transform(df["label"])
    return X, y, le


def build_baseline_models():
    """Return dict of baseline sklearn pipelines."""
    models = {
        "Random Forest": Pipeline([
            ("imputer", SimpleImputer(strategy="mean")),
            ("scaler", StandardScaler()),
            ("clf", RandomForestClassifier(
                n_estimators=200, random_state=42, n_jobs=-1)),
        ]),
        "SVM": Pipeline([
            ("imputer", SimpleImputer(strategy="mean")),
            ("scaler", StandardScaler()),
            ("clf", SVC(kernel="rbf", probability=True, random_state=42)),
        ]),
    }
    if HAS_XGB:
        models["XGBoost"] = Pipeline([
            ("imputer", SimpleImputer(strategy="mean")),
            ("scaler", StandardScaler()),
            ("clf", XGBClassifier(
                n_estimators=200, use_label_encoder=False,
                eval_metric="mlogloss", random_state=42,
                n_jobs=-1, verbosity=0)),
        ])
    return models


def evaluate_baselines(graph_type, feature_dir, output_dir):
    """Run 5-fold CV for baselines; generate CM + ROC per model."""
    X, y, le = load_feature_matrix(graph_type, feature_dir)
    if X is None:
        logger.warning(f"  Feature matrix not found for {graph_type}")
        return []

    models = build_baseline_models()
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    results = []

    for name, pipe in models.items():
        tag = f"{name.replace(' ', '_')}_{graph_type}"
        logger.info(f"  {name} on {graph_type} ...")

        # 5-fold CV scores
        cv_scores = cross_validate(
            pipe, X, y, cv=cv, n_jobs=-1,
            scoring=["accuracy", "f1_macro", "precision_macro", "recall_macro"],
        )

        # Cross-val predictions for CM + ROC
        y_pred = cross_val_predict(pipe, X, y, cv=cv, n_jobs=-1)
        y_prob = cross_val_predict(
            pipe, X, y, cv=cv, method="predict_proba", n_jobs=-1
        )

        acc = np.mean(cv_scores["test_accuracy"])
        f1 = np.mean(cv_scores["test_f1_macro"])
        prec = np.mean(cv_scores["test_precision_macro"])
        rec = np.mean(cv_scores["test_recall_macro"])

        results.append({
            "model": name,
            "graph_type": graph_type,
            "accuracy": acc,
            "f1_macro": f1,
            "precision": prec,
            "recall": rec,
            "fold_accuracies": cv_scores["test_accuracy"].tolist(),
        })
        logger.info(f"    Acc={acc:.4f}  F1={f1:.4f}")

        # Confusion matrix
        cm = confusion_matrix(y, y_pred)
        plot_confusion_matrix(
            cm, FAMILY_NAMES,
            f"{name} — {graph_type}\nAccuracy: {acc:.4f}",
            output_dir / f"cm_{tag}.png",
        )

        # ROC
        plot_roc_curves(
            y, y_prob, FAMILY_NAMES,
            f"{name} ROC — {graph_type}",
            output_dir / f"roc_{tag}.png",
        )

    return results


# ═══════════════════════════════════════════════════
#  GNN evaluation
# ═══════════════════════════════════════════════════

def evaluate_gnns(graph_type, output_dir, processed_dir, manifest_path):
    """Load saved GNN checkpoints and evaluate on the held-out test split."""
    if not HAS_TORCH:
        logger.warning("  PyTorch/PyG not available — skipping GNN evaluation")
        return []

    tool, gtype = graph_type.split("_", 1)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    # Re-create the same train/val/test split used during training
    _, _, test_loader, dataset = get_train_val_test_loaders(
        processed_dir=str(processed_dir),
        tool=tool,
        graph_type=gtype,
        manifest_path=str(manifest_path),
        batch_size=64,
    )

    num_features = dataset.num_node_features
    num_classes = dataset.num_classes
    results = []

    for model_name, ModelClass in [("GCN", GCN), ("GIN", GIN)]:
        ckpt = PROJECT_ROOT / "models" / "checkpoints" / f"best_{model_name.lower()}_{tool}_{gtype}.pt"
        if not ckpt.exists():
            logger.warning(f"  Checkpoint not found: {ckpt.name}")
            continue

        tag = f"{model_name}_{graph_type}"
        logger.info(f"  {model_name} on {graph_type} ...")

        model = ModelClass(num_node_features=num_features, num_classes=num_classes).to(device)
        model.load_state_dict(torch.load(ckpt, map_location=device, weights_only=False))
        model.eval()

        y_true_list, y_prob_list, y_pred_list = [], [], []
        with torch.no_grad():
            for data in test_loader:
                data = data.to(device)
                if data.x is None:
                    data.x = torch.ones((data.num_nodes, 1), device=device)
                out = model(data.x, data.edge_index, data.batch)
                prob = F.softmax(out, dim=1)
                pred = prob.argmax(dim=1)
                y_true_list.extend(data.y.cpu().numpy())
                y_prob_list.extend(prob.cpu().numpy())
                y_pred_list.extend(pred.cpu().numpy())

        y_true = np.array(y_true_list)
        y_prob = np.array(y_prob_list)
        y_pred = np.array(y_pred_list)

        acc = accuracy_score(y_true, y_pred)
        f1 = f1_score(y_true, y_pred, average="macro", zero_division=0)
        prec = precision_score(y_true, y_pred, average="macro", zero_division=0)
        rec = recall_score(y_true, y_pred, average="macro", zero_division=0)

        results.append({
            "model": model_name,
            "graph_type": graph_type,
            "accuracy": acc,
            "f1_macro": f1,
            "precision": prec,
            "recall": rec,
        })
        logger.info(f"    Acc={acc:.4f}  F1={f1:.4f}")

        # Confusion matrix
        cm = confusion_matrix(y_true, y_pred, labels=list(range(len(FAMILY_NAMES))))
        plot_confusion_matrix(
            cm, FAMILY_NAMES,
            f"{model_name} — {graph_type}\nAccuracy: {acc:.4f}",
            output_dir / f"cm_{tag}.png",
        )

        # ROC
        plot_roc_curves(
            y_true, y_prob, FAMILY_NAMES,
            f"{model_name} ROC — {graph_type}",
            output_dir / f"roc_{tag}.png",
        )

    return results


# ═══════════════════════════════════════════════════
#  Comparison table + statistical tests
# ═══════════════════════════════════════════════════

def generate_comparison_report(all_results, output_dir):
    """Create markdown comparison table + accuracy check + Wilcoxon test."""
    df = pd.DataFrame(all_results)
    if df.empty:
        logger.warning("No results to compare.")
        return

    # ── Save raw CSV ──
    df.to_csv(output_dir / "all_evaluation_results.csv", index=False)

    lines = []
    lines.append("# Phase 4 — Model Evaluation Report\n")
    lines.append(f"**Generated:** {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')}\n")

    # ── Per-graph-type comparison ──
    for gt in df["graph_type"].unique():
        gt_df = df[df["graph_type"] == gt].sort_values("accuracy", ascending=False)
        lines.append(f"\n## {gt}\n")
        lines.append("| Model | Accuracy | F1 Macro | Precision | Recall |")
        lines.append("|-------|----------|----------|-----------|--------|")
        for _, row in gt_df.iterrows():
            marker = " 🏆" if row["accuracy"] == gt_df["accuracy"].max() else ""
            lines.append(
                f"| {row['model']}{marker} | {row['accuracy']:.4f} | "
                f"{row['f1_macro']:.4f} | {row['precision']:.4f} | "
                f"{row['recall']:.4f} |"
            )

    # ── Best model per graph type ──
    lines.append("\n## Best Model per Graph Type\n")
    lines.append("| Graph Type | Best Model | Accuracy |")
    lines.append("|------------|-----------|----------|")
    for gt in df["graph_type"].unique():
        gt_df = df[df["graph_type"] == gt]
        best = gt_df.loc[gt_df["accuracy"].idxmax()]
        lines.append(f"| {gt} | {best['model']} | {best['accuracy']:.4f} |")

    # ── Overall best ──
    overall_best = df.loc[df["accuracy"].idxmax()]
    lines.append(f"\n## Overall Best\n")
    lines.append(f"- **Model:** {overall_best['model']}")
    lines.append(f"- **Graph Type:** {overall_best['graph_type']}")
    lines.append(f"- **Accuracy:** {overall_best['accuracy']:.4f}")
    lines.append(f"- **F1 Macro:** {overall_best['f1_macro']:.4f}\n")

    # ── ≥85% accuracy check ──
    lines.append("\n## Accuracy Target Check (≥85%)\n")
    above = df[df["accuracy"] >= 0.85]
    below = df[df["accuracy"] < 0.85]
    if len(above) > 0:
        lines.append(f"✅ **{len(above)}** model(s) meet the ≥85% target:\n")
        for _, row in above.sort_values("accuracy", ascending=False).iterrows():
            lines.append(f"- {row['model']} on {row['graph_type']}: **{row['accuracy']:.4f}**")
    if len(below) > 0:
        lines.append(f"\n⚠️ **{len(below)}** model(s) below 85%:\n")
        for _, row in below.sort_values("accuracy", ascending=False).iterrows():
            lines.append(f"- {row['model']} on {row['graph_type']}: {row['accuracy']:.4f}")

    # ── Wilcoxon signed-rank test ──
    lines.append("\n## Wilcoxon Signed-Rank Test (GNN vs Baselines)\n")
    baseline_names = {"Random Forest", "SVM", "XGBoost"}
    gnn_names = {"GCN", "GIN"}

    # Get per-graph-type accuracy vectors
    baseline_df = df[df["model"].isin(baseline_names)]
    gnn_df = df[df["model"].isin(gnn_names)]

    if len(baseline_df) > 0 and len(gnn_df) > 0:
        # For each graph type, compare best baseline vs best GNN
        paired_baseline = []
        paired_gnn = []
        for gt in df["graph_type"].unique():
            b = baseline_df[baseline_df["graph_type"] == gt]
            g = gnn_df[gnn_df["graph_type"] == gt]
            if len(b) > 0 and len(g) > 0:
                paired_baseline.append(b["accuracy"].max())
                paired_gnn.append(g["accuracy"].max())

        if len(paired_baseline) >= 5:
            stat, p_value = wilcoxon(paired_baseline, paired_gnn)
            sig = "significant" if p_value < 0.05 else "not significant"
            lines.append(f"- **Paired samples:** {len(paired_baseline)} graph types")
            lines.append(f"- **Wilcoxon statistic:** {stat:.4f}")
            lines.append(f"- **p-value:** {p_value:.6f}")
            lines.append(f"- **Result:** Difference is **{sig}** at α=0.05\n")

            lines.append("| Graph Type | Best Baseline | Best GNN | Δ |")
            lines.append("|------------|--------------|----------|---|")
            for gt, b_acc, g_acc in zip(
                [gt for gt in df["graph_type"].unique()
                 if gt in baseline_df["graph_type"].values and gt in gnn_df["graph_type"].values],
                paired_baseline, paired_gnn
            ):
                delta = g_acc - b_acc
                sign = "+" if delta > 0 else ""
                lines.append(f"| {gt} | {b_acc:.4f} | {g_acc:.4f} | {sign}{delta:.4f} |")
        else:
            lines.append(f"- ⚠️ Only {len(paired_baseline)} paired samples — ")
            lines.append(f"  Wilcoxon requires ≥5. Showing descriptive comparison:\n")
            lines.append("| Graph Type | Best Baseline | Best GNN |")
            lines.append("|------------|--------------|----------|")
            for gt, b_acc, g_acc in zip(
                df["graph_type"].unique(), paired_baseline, paired_gnn
            ):
                lines.append(f"| {gt} | {b_acc:.4f} | {g_acc:.4f} |")

            bl_mean = np.mean(paired_baseline)
            gnn_mean = np.mean(paired_gnn)
            lines.append(f"\n- **Mean baseline accuracy:** {bl_mean:.4f}")
            lines.append(f"- **Mean GNN accuracy:** {gnn_mean:.4f}")
            winner = "Baselines" if bl_mean > gnn_mean else "GNNs"
            lines.append(f"- **Descriptive winner:** {winner}")
    else:
        lines.append("- ⚠️ Need both baseline and GNN results for comparison.")

    # ── Write report ──
    report_path = output_dir / "evaluation_report.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    logger.info(f"Report saved → {report_path}")

    # ── Summary bar chart ──
    plot_summary_chart(df, output_dir)


def plot_summary_chart(df, output_dir):
    """Bar chart comparing all models across graph types."""
    fig, ax = plt.subplots(figsize=(14, 7))

    pivot = df.pivot_table(index="graph_type", columns="model", values="accuracy")
    pivot = pivot.reindex(columns=sorted(pivot.columns))

    pivot.plot(kind="bar", ax=ax, width=0.8, edgecolor="white", linewidth=0.5)
    ax.set_ylabel("Accuracy")
    ax.set_title("Model Comparison Across Graph Types", fontsize=14, fontweight="bold")
    ax.set_xlabel("")
    ax.legend(title="Model", bbox_to_anchor=(1.02, 1), loc="upper left")
    ax.axhline(y=0.85, color="red", linestyle="--", alpha=0.6, label="85% target")
    ax.set_ylim(0, 1.05)
    ax.tick_params(axis="x", rotation=30)
    fig.tight_layout()
    fig.savefig(output_dir / "model_comparison_barchart.png", dpi=150)
    plt.close(fig)
    logger.info("  Saved model comparison bar chart")


# ═══════════════════════════════════════════════════
#  Import GNN results from training JSON
# ═══════════════════════════════════════════════════

def import_gnn_results_from_json(json_path, graph_types_filter=None):
    """
    Import GNN results from the training-time JSON file.

    Use this when checkpoint re-evaluation is not possible
    (e.g., PyG version mismatch between training and eval machines).
    The JSON contains the authoritative test accuracy from the original run.
    """
    if not json_path.exists():
        logger.warning(f"GNN results JSON not found: {json_path}")
        return []

    with open(json_path, "r") as f:
        raw = json.load(f)

    results = []
    for entry in raw:
        gt = f"{entry['tool']}_{entry['graph_type']}"
        if graph_types_filter and gt not in graph_types_filter:
            continue
        results.append({
            "model": entry["model"],
            "graph_type": gt,
            "accuracy": entry["test_accuracy"],
            "f1_macro": float("nan"),   # not stored in training JSON
            "precision": float("nan"),
            "recall": float("nan"),
        })
        logger.info(
            f"  {entry['model']} on {gt}: "
            f"Acc={entry['test_accuracy']:.4f} "
            f"(epochs={entry['epochs_trained']})"
        )

    return results


# ═══════════════════════════════════════════════════
#  Main
# ═══════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Phase 4 Evaluation Pipeline")
    parser.add_argument("--feature-dir", default="results/feature_report_pe",
                        help="Directory containing feature_matrix_*.csv files")
    parser.add_argument("--processed-dir", default="data/common_graphs",
                        help="Directory with graph pickle files for GNN eval")
    parser.add_argument("--manifest", default="data/common_graphs/common_manifest_labeled.txt")
    parser.add_argument("--output", default="results/evaluation",
                        help="Output directory for plots and reports")
    parser.add_argument("--graph-types", nargs="+", default=None,
                        help="Specific graph types (e.g. ghidra_fcg). Default: all 6")
    parser.add_argument("--skip-gnn", action="store_true",
                        help="Skip GNN evaluation entirely")
    parser.add_argument("--skip-baselines", action="store_true",
                        help="Skip baseline training")
    parser.add_argument("--use-gnn-json", default=None,
                        help="Import GNN results from training JSON instead of "
                             "re-evaluating checkpoints. Use when PyG versions differ. "
                             "Default: results/classification_report/gnn_common_results.json")
    args = parser.parse_args()

    feature_dir = PROJECT_ROOT / args.feature_dir
    processed_dir = PROJECT_ROOT / args.processed_dir
    manifest = PROJECT_ROOT / args.manifest
    output_dir = PROJECT_ROOT / args.output
    output_dir.mkdir(parents=True, exist_ok=True)

    graph_types = args.graph_types or GRAPH_TYPES

    logger.info("=" * 60)
    logger.info("PHASE 4 — FULL EVALUATION PIPELINE")
    logger.info("=" * 60)

    all_results = []

    # ── Step 1: Baselines ──
    if not args.skip_baselines:
        logger.info("\n── Step 1: Baseline Classifiers (5-fold CV) ──")
        for gt in graph_types:
            logger.info(f"\n[{gt}]")
            bl_results = evaluate_baselines(gt, feature_dir, output_dir)
            all_results.extend(bl_results)

    # ── Step 2: GNNs ──
    if not args.skip_gnn:
        if args.use_gnn_json is not None:
            # Import from existing JSON (handles PyG version mismatch)
            json_path = PROJECT_ROOT / (
                args.use_gnn_json
                if args.use_gnn_json
                else "results/classification_report/gnn_common_results.json"
            )
            logger.info(f"\n── Step 2: Importing GNN results from {json_path.name} ──")
            gnn_results = import_gnn_results_from_json(json_path, set(graph_types))
            all_results.extend(gnn_results)
        else:
            logger.info("\n── Step 2: GNN Evaluation (saved checkpoints) ──")
            if not HAS_TORCH:
                logger.error("PyTorch/PyG not installed. Use --skip-gnn or --use-gnn-json.")
            else:
                for gt in graph_types:
                    logger.info(f"\n[{gt}]")
                    gnn_results = evaluate_gnns(gt, output_dir, processed_dir, manifest)
                    all_results.extend(gnn_results)

    # ── Step 3: Comparison + Stats ──
    logger.info("\n── Step 3: Comparison Report + Statistical Tests ──")
    generate_comparison_report(all_results, output_dir)

    logger.info("\n" + "=" * 60)
    logger.info("EVALUATION COMPLETE")
    logger.info(f"Results: {output_dir}")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()

