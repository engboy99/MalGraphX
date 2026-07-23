# Family signature cards (O4)

Evidence levels: P1 = feature statistics, P2 = motif enrichment (bold = survives the degree-preserving null), P3 = GNN explanation profile. Discovery on train-split cluster representatives; validation on the untouched test split (see validation_report.md).

## Benign

### ghidra / cfg

Compared with all other families, Benign binaries show higher num_connected_components, lower laplacian_eig_2, lower laplacian_eig_3. Their motif profile differs in linear_nodes, leaf_nodes, triad_120C, though this is explained by the size/degree profile.

| P1 feature | delta | fold mean±std | robustness |
|---|---|---|---|
| num_connected_components | +0.72 | +0.72±0.02 | single-tool (ghidra) |
| laplacian_eig_2 | -0.46 | -0.46±0.02 | decompiler-robust |
| laplacian_eig_3 | -0.45 | -0.45±0.02 | decompiler-robust |
| betweenness_centrality_mean | -0.44 | -0.44±0.03 | single-tool (angr) |
| max_degree | +0.42 | +0.42±0.03 | decompiler-robust |
| laplacian_eig_4 | -0.42 | -0.42±0.02 | decompiler-robust |
| laplacian_eig_1 | -0.40 | -0.40±0.03 | single-tool (ghidra) |
| laplacian_eig_5 | -0.37 | -0.37±0.03 | single-tool (ghidra) |

| P2 motif | delta | null z | structural | robustness |
|---|---|---|---|---|
| linear_nodes | -0.59 | +0.0 | no | decompiler-robust |
| leaf_nodes | +0.38 | +0.0 | no | single-tool (ghidra) |
| triad_120C | +0.33 | +1.6 | no | decompiler-robust |

### ghidra / fcg

Compared with all other families, Benign binaries show higher num_connected_components, lower density, lower laplacian_eig_2. Their motif profile differs in linear_nodes, triad_003, triad_021C, though this is explained by the size/degree profile. The trained GNN recognizes the family through subgraphs dominated by leaf_nodes, triad_003, triad_012 (coverage 100% of correctly classified samples).

| P1 feature | delta | fold mean±std | robustness |
|---|---|---|---|
| num_connected_components | +0.75 | +0.75±0.02 | single-tool (ghidra) |
| density | -0.48 | -0.48±0.03 | single-tool (ghidra) |
| laplacian_eig_2 | -0.41 | -0.41±0.02 | decompiler-robust |
| num_nodes | +0.41 | +0.41±0.03 | decompiler-robust |
| max_degree | +0.39 | +0.39±0.03 | decompiler-robust |
| wks_e2.0 | -0.37 | -0.37±0.02 | decompiler-robust |
| num_edges | +0.36 | +0.36±0.03 | decompiler-robust |
| laplacian_eig_5 | -0.35 | -0.35±0.03 | single-tool (ghidra) |

| P2 motif | delta | null z | structural | robustness |
|---|---|---|---|---|
| linear_nodes | -0.62 | +0.0 | no | decompiler-robust |
| triad_003 | +0.36 | -1.2 | no | single-tool (ghidra) |
| triad_021C | -0.36 | -1.1 | no | single-tool (ghidra) |
| triad_012 | -0.35 | +1.4 | no | single-tool (ghidra) |

GNN explanations: n=150, coverage 1.00, dominant motifs: leaf_nodes, triad_003, triad_012, branch_nodes.

## Locker

### ghidra / cfg

Compared with all other families, Locker binaries show higher avg_degree. Their motif profile differs in triad_120C, high_fanout, though this is explained by the size/degree profile.

| P1 feature | delta | fold mean±std | robustness |
|---|---|---|---|
| avg_degree | +0.35 | +0.34±0.08 | decompiler-robust |

| P2 motif | delta | null z | structural | robustness |
|---|---|---|---|---|
| triad_120C | -0.34 | +2.4 | no | decompiler-robust |
| high_fanout | -0.33 | +0.0 | no | single-tool (ghidra) |

### ghidra / fcg

Compared with all other families, Locker binaries show lower laplacian_eig_13, lower laplacian_eig_14, lower laplacian_eig_15. The trained GNN recognizes the family through subgraphs dominated by triad_003, leaf_nodes, triad_012 (coverage 96% of correctly classified samples).

| P1 feature | delta | fold mean±std | robustness |
|---|---|---|---|
| laplacian_eig_13 | -0.62 | -0.62±0.05 | decompiler-robust |
| laplacian_eig_14 | -0.62 | -0.61±0.05 | decompiler-robust |
| laplacian_eig_15 | -0.61 | -0.61±0.05 | decompiler-robust |
| laplacian_eig_12 | -0.61 | -0.61±0.05 | decompiler-robust |
| laplacian_eig_11 | -0.61 | -0.61±0.05 | decompiler-robust |
| laplacian_eig_16 | -0.61 | -0.61±0.05 | decompiler-robust |
| hks_t10.0 | +0.58 | +0.58±0.05 | decompiler-robust |
| laplacian_eig_17 | -0.58 | -0.57±0.05 | decompiler-robust |

GNN explanations: n=54, coverage 0.96, dominant motifs: triad_003, leaf_nodes, triad_012, linear_nodes.

## Mediyes

### ghidra / cfg

Compared with all other families, Mediyes binaries show lower betweenness_centrality_mean, higher num_cycles, higher num_edges. Their graphs are structurally enriched (beyond what size and degree alone explain) in triad_111U, triad_021D, triad_111D.

| P1 feature | delta | fold mean±std | robustness |
|---|---|---|---|
| betweenness_centrality_mean | -0.70 | -0.70±0.04 | decompiler-robust |
| num_cycles | +0.69 | +0.68±0.03 | decompiler-robust |
| num_edges | +0.68 | +0.68±0.04 | decompiler-robust |
| num_nodes | +0.68 | +0.68±0.04 | decompiler-robust |
| density | -0.68 | -0.68±0.04 | decompiler-robust |
| max_degree | +0.63 | +0.63±0.04 | decompiler-robust |
| avg_degree | +0.60 | +0.60±0.04 | decompiler-robust |
| laplacian_eig_3 | -0.57 | -0.57±0.04 | single-tool (angr) |

| P2 motif | delta | null z | structural | robustness |
|---|---|---|---|---|
| triad_111U | -0.66 | -5.9 | yes | single-tool (angr) |
| triad_021D | -0.65 | -47.4 | yes | decompiler-robust |
| leaf_nodes | -0.65 | +0.0 | no | decompiler-robust |
| triad_111D | -0.64 | -2.2 | yes | single-tool (angr) |
| triad_021U | -0.64 | -11.8 | yes | decompiler-robust |
| triad_021C | -0.63 | -7.0 | yes | decompiler-robust |
| triad_003 | +0.63 | -4.1 | no | decompiler-robust |
| triad_012 | -0.63 | +4.1 | no | decompiler-robust |

### ghidra / fcg

Compared with all other families, Mediyes binaries show higher max_degree, higher num_cycles, higher num_nodes. Their graphs are structurally enriched (beyond what size and degree alone explain) in triad_021D. The trained GNN recognizes the family through subgraphs dominated by triad_003, leaf_nodes, triad_012 (coverage 100% of correctly classified samples).

| P1 feature | delta | fold mean±std | robustness |
|---|---|---|---|
| max_degree | +0.78 | +0.78±0.02 | decompiler-robust |
| num_cycles | +0.74 | +0.74±0.03 | decompiler-robust |
| num_nodes | +0.74 | +0.74±0.03 | decompiler-robust |
| hks_t1.0 | +0.73 | +0.73±0.04 | decompiler-robust |
| num_edges | +0.73 | +0.73±0.03 | decompiler-robust |
| density | -0.68 | -0.68±0.04 | decompiler-robust |
| laplacian_eig_5 | -0.67 | -0.67±0.03 | single-tool (angr) |
| laplacian_eig_15 | -0.67 | -0.67±0.04 | decompiler-robust |

| P2 motif | delta | null z | structural | robustness |
|---|---|---|---|---|
| leaf_nodes | -0.93 | +0.0 | no | decompiler-robust |
| linear_nodes | +0.71 | +0.0 | no | decompiler-robust |
| cyclomatic | +0.65 | +0.0 | no | decompiler-robust |
| branch_nodes | +0.61 | +0.0 | no | decompiler-robust |
| triad_021D | -0.56 | -6.2 | yes | decompiler-robust |
| triad_021C | -0.56 | -0.1 | no | decompiler-robust |
| triad_012 | -0.54 | +1.8 | no | decompiler-robust |
| triad_003 | +0.54 | -1.7 | no | decompiler-robust |

GNN explanations: n=150, coverage 1.00, dominant motifs: triad_003, leaf_nodes, triad_012, branch_nodes.

## Winwebsec

### ghidra / cfg

Compared with all other families, Winwebsec binaries show lower laplacian_eig_18, lower num_connected_components, lower laplacian_eig_17.

| P1 feature | delta | fold mean±std | robustness |
|---|---|---|---|
| laplacian_eig_18 | -0.33 | -0.33±0.03 | single-tool (angr) |
| num_connected_components | -0.33 | -0.33±0.03 | single-tool (angr) |
| laplacian_eig_17 | -0.33 | -0.33±0.03 | single-tool (angr) |

### ghidra / fcg

Compared with all other families, Winwebsec binaries show higher betweenness_centrality_mean. Their motif profile differs in self_loops, triad_021C, triad_030T, though this is explained by the size/degree profile. The trained GNN recognizes the family through subgraphs dominated by triad_003, leaf_nodes, triad_012 (coverage 100% of correctly classified samples).

| P1 feature | delta | fold mean±std | robustness |
|---|---|---|---|
| betweenness_centrality_mean | +0.73 | +0.73±0.01 | decompiler-robust |

| P2 motif | delta | null z | structural | robustness |
|---|---|---|---|---|
| self_loops | -0.54 | +0.0 | no | decompiler-robust |
| triad_021C | +0.50 | +0.4 | no | decompiler-robust |
| triad_030T | +0.47 | +0.9 | no | decompiler-robust |
| triad_012 | +0.45 | +0.4 | no | decompiler-robust |
| triad_120C | +0.44 | +0.8 | no | decompiler-robust |
| triad_003 | -0.43 | -0.4 | no | decompiler-robust |
| triad_111D | +0.35 | -0.2 | no | decompiler-robust |
| triad_102 | +0.34 | -0.3 | no | decompiler-robust |

GNN explanations: n=121, coverage 1.00, dominant motifs: triad_003, leaf_nodes, triad_012, linear_nodes.

## Zbot

### ghidra / cfg

Compared with all other families, Zbot binaries show higher laplacian_eig_15, higher laplacian_eig_16, higher laplacian_eig_17. Their motif profile differs in triad_102, triad_111U, triad_111D, though this is explained by the size/degree profile.

| P1 feature | delta | fold mean±std | robustness |
|---|---|---|---|
| laplacian_eig_15 | +0.90 | +0.90±0.01 | decompiler-robust |
| laplacian_eig_16 | +0.90 | +0.90±0.01 | decompiler-robust |
| laplacian_eig_17 | +0.90 | +0.90±0.01 | decompiler-robust |
| laplacian_eig_13 | +0.89 | +0.89±0.01 | decompiler-robust |
| laplacian_eig_14 | +0.89 | +0.89±0.01 | decompiler-robust |
| laplacian_eig_12 | +0.89 | +0.89±0.01 | decompiler-robust |
| num_edges | -0.88 | -0.88±0.01 | decompiler-robust |
| num_cycles | -0.88 | -0.88±0.01 | decompiler-robust |

| P2 motif | delta | null z | structural | robustness |
|---|---|---|---|---|
| triad_102 | +0.95 | +0.4 | no | single-tool (angr) |
| triad_111U | +0.95 | +0.6 | no | single-tool (angr) |
| triad_111D | +0.94 | +0.4 | no | decompiler-robust |
| triad_021D | +0.92 | -0.7 | no | decompiler-robust |
| triad_021C | +0.91 | -0.5 | no | decompiler-robust |
| triad_030T | +0.91 | +0.5 | no | decompiler-robust |
| triad_003 | -0.91 | +0.4 | no | single-tool (angr) |
| triad_012 | +0.90 | -0.4 | no | decompiler-robust |

### ghidra / fcg

Compared with all other families, Zbot binaries show higher laplacian_eig_15, higher laplacian_eig_14, higher laplacian_eig_9. Their motif profile differs in triad_021D, triad_003, triad_021C, though this is explained by the size/degree profile. The trained GNN recognizes the family through subgraphs dominated by leaf_nodes, triad_003, triad_012 (coverage 100% of correctly classified samples).

| P1 feature | delta | fold mean±std | robustness |
|---|---|---|---|
| laplacian_eig_15 | +0.89 | +0.89±0.01 | decompiler-robust |
| laplacian_eig_14 | +0.87 | +0.87±0.01 | decompiler-robust |
| laplacian_eig_9 | +0.87 | +0.87±0.02 | decompiler-robust |
| laplacian_eig_10 | +0.86 | +0.86±0.02 | decompiler-robust |
| laplacian_eig_12 | +0.86 | +0.86±0.02 | decompiler-robust |
| laplacian_eig_6 | +0.85 | +0.85±0.02 | decompiler-robust |
| wks_e2.0 | +0.85 | +0.85±0.02 | decompiler-robust |
| laplacian_eig_11 | +0.85 | +0.85±0.02 | decompiler-robust |

| P2 motif | delta | null z | structural | robustness |
|---|---|---|---|---|
| triad_021D | +0.90 | +0.4 | no | decompiler-robust |
| triad_003 | -0.88 | -0.6 | no | single-tool (angr) |
| triad_021C | +0.84 | +0.6 | no | decompiler-robust |
| triad_012 | +0.82 | +0.5 | no | decompiler-robust |
| cyclomatic | -0.67 | +0.0 | no | decompiler-robust |
| high_fanout | -0.51 | +0.0 | no | decompiler-robust |
| branch_nodes | -0.46 | +0.0 | no | decompiler-robust |
| leaf_nodes | +0.43 | +0.0 | no | decompiler-robust |

GNN explanations: n=126, coverage 1.00, dominant motifs: leaf_nodes, triad_003, triad_012, branch_nodes.

## Zeroaccess

### ghidra / cfg

Compared with all other families, Zeroaccess binaries show higher betweenness_centrality_mean, lower avg_degree, lower max_degree. Their graphs are structurally enriched (beyond what size and degree alone explain) in triad_120C, triad_030T, triad_003.

| P1 feature | delta | fold mean±std | robustness |
|---|---|---|---|
| betweenness_centrality_mean | +0.55 | +0.55±0.03 | single-tool (ghidra) |
| avg_degree | -0.54 | -0.54±0.02 | single-tool (angr) |
| max_degree | -0.45 | -0.45±0.03 | single-tool (angr) |
| laplacian_eig_0 | +0.43 | +0.43±0.02 | single-tool (ghidra) |
| clustering_coefficient | +0.43 | +0.43±0.03 | single-tool (angr) |
| num_connected_components | -0.40 | -0.40±0.03 | single-tool (angr) |
| laplacian_eig_19 | -0.37 | -0.37±0.02 | decompiler-robust |
| laplacian_eig_18 | -0.37 | -0.37±0.02 | decompiler-robust |

| P2 motif | delta | null z | structural | robustness |
|---|---|---|---|---|
| linear_nodes | +0.96 | +0.0 | no | decompiler-robust |
| high_fanout | -0.85 | +0.0 | no | single-tool (angr) |
| triad_030C | +0.69 | -2.0 | no | decompiler-robust |
| triad_120C | +0.66 | +4.9 | yes | decompiler-robust |
| leaf_nodes | -0.64 | +0.0 | no | decompiler-robust |
| branch_nodes | -0.63 | +0.0 | no | decompiler-robust |
| cyclomatic | -0.61 | +0.0 | no | decompiler-robust |
| triad_102 | +0.58 | -2.7 | no | decompiler-robust |

### ghidra / fcg

Compared with all other families, Zeroaccess binaries show higher laplacian_eig_19, higher laplacian_eig_18, lower hks_t10.0. Their motif profile differs in triad_012, triad_021C, triad_021D, though this is explained by the size/degree profile. The trained GNN recognizes the family through subgraphs dominated by triad_003, leaf_nodes, triad_012 (coverage 99% of correctly classified samples).

| P1 feature | delta | fold mean±std | robustness |
|---|---|---|---|
| laplacian_eig_19 | +0.76 | +0.76±0.02 | decompiler-robust |
| laplacian_eig_18 | +0.76 | +0.76±0.02 | decompiler-robust |
| hks_t10.0 | -0.72 | -0.72±0.02 | single-tool (angr) |
| wks_e1.0 | +0.70 | +0.70±0.01 | decompiler-robust |
| hks_t5.0 | -0.70 | -0.70±0.02 | single-tool (angr) |
| laplacian_eig_13 | +0.70 | +0.70±0.01 | decompiler-robust |
| laplacian_eig_17 | +0.68 | +0.68±0.02 | decompiler-robust |
| laplacian_eig_14 | +0.67 | +0.67±0.01 | decompiler-robust |

| P2 motif | delta | null z | structural | robustness |
|---|---|---|---|---|
| triad_012 | +0.78 | n/a | no | decompiler-robust |
| triad_021C | +0.78 | n/a | no | decompiler-robust |
| triad_021D | +0.77 | n/a | no | decompiler-robust |
| triad_003 | -0.76 | n/a | no | single-tool (angr) |
| leaf_nodes | +0.41 | n/a | no | decompiler-robust |
| triad_030T | +0.36 | n/a | no | single-tool (ghidra) |
| cyclomatic | -0.34 | n/a | no | decompiler-robust |

GNN explanations: n=123, coverage 0.99, dominant motifs: triad_003, leaf_nodes, triad_012, branch_nodes.
