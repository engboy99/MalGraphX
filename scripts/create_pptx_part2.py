#!/usr/bin/env python3
"""Generate the evaluation presentation."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from create_pptx_part1 import *
from pptx import Presentation
from pptx.util import Inches

def main():
    prs = Presentation()
    prs.slide_width = Inches(13.33)
    prs.slide_height = Inches(7.5)

    # ====== SLIDE 1: Title ======
    s = add_title_slide(prs,
        "Malware Static Analysis Using\nGraph Neural Networks",
        "Evaluating Decompiler Stability & GNN-Based Classification\nMay 2026")
    add_text_box(s, Inches(1), Inches(5), Inches(11), Inches(0.5),
        "Dataset: 1,800 PE Binaries  •  3 Decompilers  •  6 Malware Families  •  2 Graph Types",
        14, LIGHT_GRAY, False, PP_ALIGN.CENTER)

    # ====== SLIDE 2: Agenda ======
    add_content_slide(prs, "Presentation Outline", [
        "1. Research Questions & Objectives",
        "2. Dataset & Methodology Overview",
        "3. Decompiler Pipeline (Angr, Ghidra, Radare2)",
        "4. 4-Level Stability Assessment Framework",
        "   • Level 0: Intra-Tool Determinism",
        "   • Level 1: Operational Metrics",
        "   • Level 2a-d: Structural Similarity Metrics",
        "5. Phase 3: Feature Engineering (36 Features)",
        "6. Phase 4: GNN Classification (GCN vs GIN)",
        "7. XGBoost Feature Ablation Results",
        "8. Final Tool Recommendation & Conclusion",
    ])

    # ====== SLIDE 3: Research Questions ======
    add_content_slide(prs, "Research Questions", [
        "RQ1: How consistent is each decompiler in CFG/FCG generation?",
        "    → Addressed by 4-Level Stability Framework (Levels 0–2d)",
        "",
        "RQ2: Can GNN-based classification on decompiler graphs",
        "    achieve ≥85% accuracy for malware family detection?",
        "    → Addressed by Phase 4 GCN/GIN experiments",
        "",
        "RQ3: Which structural features are most discriminative",
        "    and stable across decompilers?",
        "    → Addressed by Phase 3 Feature Ablation + Level 2d CV",
    ])

    # ====== SLIDE 4: Dataset ======
    add_table_slide(prs, "Dataset Composition — 1,800 PE Binaries", 
        ["Family", "Count", "Percentage", "Type"],
        [["Benign", "831", "46.2%", "Clean Windows executables"],
         ["Mediyes", "331", "18.4%", "Adware / PUP"],
         ["Winwebsec", "167", "9.3%", "Rogue antivirus"],
         ["Zeroaccess", "166", "9.2%", "Rootkit / Botnet"],
         ["Zbot", "159", "8.8%", "Banking trojan"],
         ["Locker", "146", "8.1%", "Ransomware"]])

    # ====== SLIDE 5: Pipeline Architecture ======
    add_content_slide(prs, "End-to-End Pipeline Architecture", [
        "Phase 1: Binary Collection → 1,800 labeled PE samples",
        "Phase 2: Graph Extraction → 3 tools × 2 graph types = 10,800 graphs",
        "    • CFG: Basic-block-level Control Flow Graphs",
        "    • FCG: Function-level Call Graphs",
        "Phase 3: Feature Engineering → 36 features per graph",
        "    • 10 topological (degree, clustering, cycles, ...)",
        "    • 26 spectral (Laplacian eigenvalues, HKS, WKS)",
        "Phase 4: Classification →",
        "    • GCN & GIN on structural node embeddings",
        "    • XGBoost on 36 hand-crafted features",
        "Phase 5: Stability Analysis → 4-Level Assessment Framework",
    ])

    # ====== SLIDE 6: Stability Framework Overview ======
    add_content_slide(prs, "4-Level Stability Assessment Framework", [
        "Level 0 — Intra-Tool Determinism",
        "    Run each tool 3× on 289 binaries; verify identical output",
        "",
        "Level 1 — Operational Metrics",
        "    Failure rate, extraction time, graph size statistics",
        "",
        "Level 2 — Structural Similarity (Inter-Tool)",
        "    2a: Degree Wasserstein + Address Jaccard",
        "    2b: Spectral Distance (Laplacian eigenvalues)",
        "    2c: Motif Cosine Similarity",
        "    2d: Feature CV across tools (36 features)",
        "",
        "Level 3 — Downstream Classification Impact",
        "    GCN/GIN accuracy + XGBoost ablation per tool",
    ])

    # ====== SLIDE 7: Level 0 Results ======
    add_table_slide(prs, "Level 0 — Intra-Tool Determinism (289 Binaries × 3 Runs)",
        ["Tool", "Node Jaccard", "Edge Jaccard", "Node Diff", "Edge Diff", "Determinism"],
        [["Angr", "1.000", "1.000", "0", "0", "100%"],
         ["Ghidra", "1.000", "1.000", "0", "0", "100%"],
         ["Radare2", "1.000", "1.000", "0", "0", "100%"]])

    # ====== SLIDE 8: Level 1 - Failure Rate ======
    add_content_slide(prs, "Level 1 — Failure Rate & Extraction Time",
        ["CFG Extraction (1,800 binaries):",
         "  • Radare2: 0.1% failure, 0.4s median — fastest",
         "  • Ghidra: 1.2% failure, 13.1s median",
         "  • Angr: 3.4% failure, 3.7s median — highest failures",
         "",
         "FCG Extraction (1,800 binaries):",
         "  • Ghidra: 0.9% failure — most reliable for FCG",
         "  • Radare2: 2.2% failure, 0.3s median",
         "  • Angr: 2.7% failure, 8.0s median",
         "",
         "Key insight: Angr discovers 2-3× more nodes via symbolic",
         "execution but at the cost of higher failure rates."],
        os.path.join(CFG_DIR, 'barplot_failure_rate.png'))

    # ====== SLIDE 9: Level 1 - Graph Sizes ======
    add_table_slide(prs, "Level 1 — Per-Tool Graph Size Summary",
        ["Tool", "Graph", "Avg Nodes", "Avg Edges", "Avg Density", "Avg Degree"],
        [["Angr", "CFG", "7,853", "11,008", "0.0009", "2.81"],
         ["Ghidra", "CFG", "4,089", "6,875", "0.0050", "3.17"],
         ["Radare2", "CFG", "3,283", "4,510", "0.0030", "2.59"],
         ["Angr", "FCG", "983", "1,710", "0.0077", "3.26"],
         ["Ghidra", "FCG", "486", "1,016", "0.0209", "3.24"],
         ["Radare2", "FCG", "339", "845", "0.0229", "3.56"]])

    # ====== SLIDE 10: Node count boxplots ======
    add_image_slide(prs, "Level 1 — Node Count Distributions (CFG)",
        os.path.join(CFG_DIR, 'boxplot_node_counts.png'),
        "Angr recovers significantly more basic blocks than Ghidra or Radare2")

    # ====== SLIDE 11: Extraction time ======
    add_image_slide(prs, "Level 1 — Extraction Time Distributions (CFG)",
        os.path.join(CFG_DIR, 'boxplot_extraction_time.png'),
        "Radare2 is consistently the fastest tool across all binaries")

    # ====== SLIDE 12: Level 2 CFG Pairwise ======
    add_table_slide(prs, "Level 2 — CFG Inter-Tool Pairwise Similarity",
        ["Pair", "Addr Jaccard ↑", "Degree EMD ↓", "Spectral Dist ↓", "Motif Cosine ↑", "Node Diff"],
        [["Ghidra ↔ Radare2", "0.000", "0.64", "0.015", "0.964", "857"],
         ["Angr ↔ Ghidra", "0.000", "0.58", "0.014", "0.923", "3,764"],
         ["Angr ↔ Radare2", "0.437", "0.62", "0.016", "0.906", "4,570"]])

    # ====== SLIDE 13: Level 2 FCG Pairwise ======
    add_table_slide(prs, "Level 2 — FCG Inter-Tool Pairwise Similarity",
        ["Pair", "Addr Jaccard ↑", "Degree EMD ↓", "Spectral Dist ↓", "Motif Cosine ↑", "Node Diff"],
        [["Ghidra ↔ Radare2", "0.632", "0.56", "0.025", "0.976", "151"],
         ["Angr ↔ Ghidra", "0.139", "0.80", "0.057", "0.863", "499"],
         ["Angr ↔ Radare2", "0.117", "0.91", "0.063", "0.864", "644"]])

    # ====== SLIDE 14: Radar chart ======
    add_image_slide(prs, "Level 2 — Multi-Metric Radar Comparison (FCG)",
        os.path.join(FCG_DIR, 'radar_tool_similarity.png'),
        "Ghidra ↔ Radare2 dominates across all structural similarity metrics")

    # ====== SLIDE 15: Heatmap Jaccard ======
    add_image_slide(prs, "Level 2a — Address Jaccard Heatmap (FCG)",
        os.path.join(FCG_DIR, 'heatmap_jaccard.png'),
        "Ghidra and Radare2 agree on 63.2% of function entry points")

    # ====== SLIDE 16: Per-family Jaccard ======
    add_content_slide(prs, "Level 2a — Per-Family Address Jaccard (FCG: Ghidra ↔ R2)",
        ["Zeroaccess:  0.837 — highest agreement (simple call structure)",
         "Zbot:        0.703 — strong overlap",
         "Winwebsec:   0.668 — good agreement",
         "Benign:      0.616 — consistent for clean binaries",
         "Locker:      0.563 — moderate (some packing effects)",
         "Mediyes:     0.545 — lowest (heavy obfuscation)",
         "",
         "Variation reflects real binary complexity differences.",
         "Mediyes employs anti-analysis techniques that cause divergence."],
        os.path.join(FCG_DIR, 'barplot_jaccard_family_ghidra_vs_radare2.png'))

    # ====== SLIDE 17: Degree EMD comparison ======
    add_image_slide(prs, "Level 2a — Degree Wasserstein/EMD Comparison",
        os.path.join(CFG_DIR, 'barplot_degree_wasserstein_comparison.png'),
        "Lower EMD = more similar wiring patterns. Ghidra ↔ R2 closest in FCG.")

    # ====== SLIDE 18: Spectral + Motif ======
    add_content_slide(prs, "Level 2b/2c — Spectral Distance & Motif Similarity",
        ["Spectral Distance (L2 of top-20 Laplacian eigenvalues):",
         "  • Captures global graph topology — community structure",
         "  • Ghidra ↔ R2: 0.015 (CFG), 0.025 (FCG) — closest pair",
         "",
         "Motif Cosine Similarity (structural pattern vectors):",
         "  • Fan-out, linear chains, leaves, branches, cyclomatic",
         "  • Ghidra ↔ R2: 0.964 (CFG), 0.976 (FCG) — near identical",
         "",
         "Both metrics independently confirm Ghidra ↔ R2",
         "as the most structurally aligned tool pair."],
        os.path.join(CFG_DIR, 'barplot_motif_cosine_sim_comparison.png'))

    # ====== SLIDE 19: Level 2 family heatmap ======
    add_image_slide(prs, "Level 2 — Per-Family Metric Heatmap (FCG)",
        os.path.join(FCG_DIR, 'heatmap_level2_family.png'),
        "Degree EMD, Spectral Distance, and Motif Cosine broken down by malware family")

    # ====== SLIDE 20: Level 2d Feature CV ======
    add_content_slide(prs, "Level 2d — Feature Stability (Coefficient of Variation)",
        ["CV = std / mean across 3 tools for each of 36 features",
         "",
         "Most Stable Features (CV < 0.2):",
         "  • wks_e5.0, avg_degree (CV=0.14), hks_t1.0",
         "  • These are also the most predictive features!",
         "",
         "Least Stable Features (CV > 1.0):",
         "  • degree_assortativity (CV=4.67 CFG, 1.94 FCG)",
         "  • num_connected_components",
         "  • Higher Laplacian eigenvalues",
         "",
         "Insight: Angr's symbolic execution drastically alters",
         "assortativity and component counts vs linear sweep tools."],
        os.path.join(CFG_DIR, 'barplot_feature_cv.png'))

    # ====== SLIDE 21: GNN Architecture ======
    add_content_slide(prs, "Phase 4 — GNN Architecture Details", [
        "GCN (Graph Convolutional Network):",
        "  • 3-layer message passing with ReLU + Dropout(0.5)",
        "  • global_mean_pool → robust to variable graph sizes",
        "  • Hidden dim: 64, Output: 6-class softmax",
        "",
        "GIN (Graph Isomorphism Network):",
        "  • 3-layer with learnable MLP + BatchNorm",
        "  • global_add_pool → WL-test equivalent expressiveness",
        "  • Underperformed due to scale sensitivity on heterogeneous graphs",
        "",
        "Training: Adam (lr=0.01), CrossEntropy, patience=20",
        "Split: 70/15/15 → 1260 train / 270 val / 270 test",
        "Node features: in_degree, out_degree, total_degree, clustering, is_leaf",
    ])

    # ====== SLIDE 22: GNN Results ======
    add_table_slide(prs, "Level 3 — GCN Classification Accuracy (270 test samples)",
        ["Tool", "CFG Accuracy", "FCG Accuracy", "Mean"],
        [["Ghidra", "83.70%", "87.41% 🏆", "85.56%"],
         ["Radare2", "82.22%", "82.59%", "82.41%"],
         ["Angr", "76.30%", "81.85%", "79.08%"]])

    # ====== SLIDE 23: Feature engineering ======
    add_content_slide(prs, "Phase 3 — Feature Engineering (36 Features)", [
        "Topological Features (10):",
        "  num_nodes, num_edges, density, avg_degree, max_degree,",
        "  clustering_coefficient, num_connected_components,",
        "  num_cycles, degree_assortativity, betweenness_centrality",
        "",
        "Spectral Features (26):",
        "  Top-20 Laplacian eigenvalues, Heat Kernel Signatures",
        "  (t=1,5,10), Wave Kernel Signatures (e=1,2,5)",
        "",
        "Extracted from all 10,800 graphs (6 configs × 1,800 binaries)",
        "Used XGBoost 5-fold CV for feature ablation study",
    ])

    # ====== SLIDE 24: XGBoost Ablation ======
    add_table_slide(prs, "XGBoost 5-Fold CV — Feature Ablation Results",
        ["Graph Config", "Topo Only (10)", "Spectral Only (26)", "Combined (36)"],
        [["Ghidra CFG", "95.94%", "88.72%", "95.67%"],
         ["Radare2 CFG", "95.78%", "88.06%", "95.78%"],
         ["Radare2 FCG", "95.39%", "93.17%", "95.17%"],
         ["Angr FCG", "95.22%", "85.72%", "94.94%"],
         ["Angr CFG", "95.17%", "81.33%", "95.11%"],
         ["Ghidra FCG", "94.83%", "93.72%", "95.28%"]])

    # ====== SLIDE 25: Feature importance ======
    add_image_slide(prs, "Feature Importance — Ghidra CFG (Pearson Correlation)",
        os.path.join(FEAT_DIR, 'feature_importance_barplot_ghidra_cfg.png'),
        "avg_degree is the most discriminative topological feature across all configurations")

    # ====== SLIDE 26: Feature distributions ======
    add_image_slide(prs, "Feature Distributions by Family — Ghidra FCG",
        os.path.join(FEAT_DIR, 'feature_distributions_violin_ghidra_fcg.png'),
        "Violin plots showing clear family-level separation on key features")

    # ====== SLIDE 27: Composite Evidence ======
    add_table_slide(prs, "Composite Evidence Summary — Tool Comparison",
        ["Criterion", "Angr", "Ghidra", "Radare2", "Winner"],
        [["Level 0: Determinism", "100%", "100%", "100%", "Tie"],
         ["Level 1: CFG Failure", "3.4%", "1.2%", "0.1%", "Radare2"],
         ["Level 1: FCG Failure", "2.7%", "0.9%", "2.2%", "Ghidra"],
         ["Level 1: Speed (median)", "3.7s", "13.1s", "0.4s", "Radare2"],
         ["Level 2: Closest Partner", "—", "Radare2", "Ghidra", "Ghidra↔R2"],
         ["Level 2c: Motif Cosine", "0.906", "0.964", "0.964", "Ghidra↔R2"],
         ["Level 3: GCN FCG Acc", "81.85%", "87.41%", "82.59%", "Ghidra"],
         ["Level 3: XGBoost Best", "95.22%", "95.94%", "95.78%", "Ghidra"]])

    # ====== SLIDE 28: Final Recommendation ======
    s = add_section_slide(prs, "Recommended Decompiler: Ghidra")
    add_text_box(s, Inches(1), Inches(5), Inches(11), Inches(2),
        "✓ Highest GCN accuracy (87.41% FCG) — only tool exceeding 85% target\n"
        "✓ Highest XGBoost accuracy (95.94% CFG) — best feature discriminability\n"
        "✓ Lowest FCG failure rate (0.9%) — most reliable for function analysis\n"
        "✓ Highest structural agreement with Radare2 (motif cosine 0.976)\n"
        "✓ Moderate graph complexity — signal without noise",
        16, ACCENT_GREEN, False, PP_ALIGN.LEFT)

    # ====== SLIDE 29: Key Findings ======
    add_content_slide(prs, "Key Findings for Thesis", [
        "1. All 3 decompilers are perfectly deterministic (100%)",
        "   → Inter-tool differences reflect analysis strategy, not randomness",
        "",
        "2. Ghidra ↔ Radare2 agree on 63% of function addresses (FCG)",
        "   and share near-identical structural motifs (cosine = 0.976)",
        "",
        "3. Angr discovers 2-3× more code entities via symbolic execution",
        "   but its graphs are LESS useful for classification (76.3% CFG)",
        "",
        "4. Topological features are tool-stable (CV < 0.2 for avg_degree)",
        "   and achieve 95%+ accuracy regardless of which tool generated the graph",
        "",
        "5. GCN outperforms GIN due to mean-pooling robustness",
        "   on heterogeneously-sized decompiler graphs (10 to 20K+ nodes)",
    ])

    # ====== SLIDE 30: Thank You ======
    s = add_title_slide(prs,
        "Thank You",
        "Questions?")
    add_text_box(s, Inches(1), Inches(5.5), Inches(11), Inches(1),
        "All data, code, and results: github.com/oshadakavinda/malware-static-analysis",
        14, LIGHT_GRAY, False, PP_ALIGN.CENTER)

    # Save
    out = os.path.join(BASE, 'evaluation_presentation.pptx')
    prs.save(out)
    print(f"✅ Presentation saved: {out}")
    print(f"   Slides: {len(prs.slides)}")

if __name__ == '__main__':
    main()
