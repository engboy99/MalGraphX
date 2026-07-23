# Signature validation report (§5)

## 1. Fidelity (explanation drop vs random drop)

| tool | graph_type | family | n | p_raw | median_drop_expl | median_drop_rand | p_holm | passes |
|---|---|---|---|---|---|---|---|---|
| angr | fcg | Benign | 150 | 5.82e-11 | 0.01846 | 0.0002408 | 2.328e-10 | True |
| angr | fcg | Locker | 79 | 0.0001184 | 0.2631 | 0.01072 | 0.0002368 | True |
| angr | fcg | Mediyes | 150 | 6.863e-06 | 0.0007474 | 4.587e-05 | 2.059e-05 | True |
| angr | fcg | Winwebsec | 107 | 2.091e-12 | 0.03884 | 0.00103 | 1.046e-11 | True |
| angr | fcg | Zbot | 115 | 0.9266 | -2.998e-05 | 8.619e-05 | 0.9266 | False |
| angr | fcg | Zeroaccess | 122 | 1.35e-13 | 0.001953 | -0.002032 | 8.1e-13 | True |
| ghidra | fcg | Benign | 150 | 0.002735 | 0.001614 | 0.000774 | 0.008205 | True |
| ghidra | fcg | Locker | 53 | 0.003387 | 0.0308 | 0.008404 | 0.008205 | True |
| ghidra | fcg | Mediyes | 150 | 4.388e-26 | 0.1587 | 0.0002113 | 2.633e-25 | True |
| ghidra | fcg | Winwebsec | 121 | 6.532e-11 | 0.187 | 0.009185 | 3.266e-10 | True |
| ghidra | fcg | Zbot | 126 | 0.002797 | 0.0498 | 0.0195 | 0.008205 | True |
| ghidra | fcg | Zeroaccess | 123 | 0.0005404 | 0.8902 | 0.0689 | 0.002162 | True |
| radare2 | fcg | Benign | 150 | 0.006014 | 0.01619 | 0.00572 | 0.01804 | True |
| radare2 | fcg | Locker | 44 | 0.02044 | 0.03388 | 0.02629 | 0.04088 | True |
| radare2 | fcg | Mediyes | 150 | 5.92e-23 | 0.01516 | 0.0001754 | 3.552e-22 | True |
| radare2 | fcg | Winwebsec | 122 | 5.582e-06 | 0.1065 | 0.02111 | 2.233e-05 | True |
| radare2 | fcg | Zbot | 124 | 1.55e-07 | 0.1574 | 1.49e-05 | 7.75e-07 | True |
| radare2 | fcg | Zeroaccess | 122 | 0.06407 | 0.745 | 0.2487 | 0.06407 | False |

## 2. Explanation stability across seeds

| tool | graph_type | family | n_multi_seed_graphs | jaccard_mean | jaccard_std |
|---|---|---|---|---|---|
| angr | fcg | Benign | 23 | 0.1388 | 0.1624 |
| angr | fcg | Locker | 23 | 0.4326 | 0.3184 |
| angr | fcg | Mediyes | 33 | 0.1054 | 0.1008 |
| angr | fcg | Winwebsec | 25 | 0.07576 | 0.07592 |
| angr | fcg | Zbot | 28 | 0.1898 | 0.2182 |
| angr | fcg | Zeroaccess | 28 | 0.03331 | 0.0666 |
| ghidra | fcg | Benign | 18 | 0.1032 | 0.1646 |
| ghidra | fcg | Locker | 10 | 0.08287 | 0.08199 |
| ghidra | fcg | Mediyes | 34 | 0.164 | 0.1687 |
| ghidra | fcg | Winwebsec | 28 | 0.1677 | 0.09445 |
| ghidra | fcg | Zbot | 30 | 0.3298 | 0.1829 |
| ghidra | fcg | Zeroaccess | 27 | 0.2144 | 0.158 |
| radare2 | fcg | Benign | 22 | 0.1199 | 0.1682 |
| radare2 | fcg | Locker | 9 | 0.03758 | 0.0536 |
| radare2 | fcg | Mediyes | 34 | 0.04565 | 0.03978 |
| radare2 | fcg | Winwebsec | 27 | 0.1277 | 0.1542 |
| radare2 | fcg | Zbot | 29 | 0.4397 | 0.1929 |
| radare2 | fcg | Zeroaccess | 27 | 0.251 | 0.1547 |

## 3. Cross-decompiler consistency — P1 features

175/370 signature entries are decompiler-robust (included in >= 2 of 3 tools):

| graph_type | family | feature | direction | tools | n_tools | robust |
|---|---|---|---|---|---|---|
| cfg | Benign | num_connected_components | + | ghidra,radare2 | 2 | True |
| cfg | Locker | avg_degree | + | ghidra,radare2 | 2 | True |
| cfg | Mediyes | avg_degree | + | angr,ghidra | 2 | True |
| cfg | Mediyes | betweenness_centrality_mean | - | ghidra,radare2 | 2 | True |
| cfg | Mediyes | clustering_coefficient | + | angr,ghidra,radare2 | 3 | True |
| cfg | Mediyes | density | - | ghidra,radare2 | 2 | True |
| cfg | Mediyes | laplacian_eig_1 | - | angr,ghidra | 2 | True |
| cfg | Mediyes | laplacian_eig_2 | - | angr,ghidra | 2 | True |
| cfg | Mediyes | laplacian_eig_3 | - | angr,ghidra | 2 | True |
| cfg | Mediyes | laplacian_eig_4 | - | angr,ghidra | 2 | True |
| cfg | Mediyes | laplacian_eig_5 | - | angr,ghidra | 2 | True |
| cfg | Mediyes | laplacian_eig_6 | - | angr,ghidra | 2 | True |
| cfg | Mediyes | laplacian_eig_7 | - | angr,ghidra | 2 | True |
| cfg | Mediyes | max_degree | + | ghidra,radare2 | 2 | True |
| cfg | Mediyes | num_cycles | + | angr,ghidra,radare2 | 3 | True |
| cfg | Mediyes | num_edges | + | angr,ghidra,radare2 | 3 | True |
| cfg | Mediyes | num_nodes | + | ghidra,radare2 | 2 | True |
| cfg | Zbot | avg_degree | - | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | betweenness_centrality_mean | + | ghidra,radare2 | 2 | True |
| cfg | Zbot | clustering_coefficient | - | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | degree_assortativity | - | angr,radare2 | 2 | True |
| cfg | Zbot | density | + | ghidra,radare2 | 2 | True |
| cfg | Zbot | hks_t1.0 | - | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | hks_t10.0 | - | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | hks_t5.0 | - | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | laplacian_eig_1 | + | angr,ghidra | 2 | True |
| cfg | Zbot | laplacian_eig_10 | + | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | laplacian_eig_11 | + | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | laplacian_eig_12 | + | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | laplacian_eig_13 | + | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | laplacian_eig_14 | + | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | laplacian_eig_15 | + | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | laplacian_eig_16 | + | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | laplacian_eig_17 | + | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | laplacian_eig_18 | + | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | laplacian_eig_19 | + | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | laplacian_eig_2 | + | angr,ghidra | 2 | True |
| cfg | Zbot | laplacian_eig_3 | + | angr,ghidra | 2 | True |
| cfg | Zbot | laplacian_eig_4 | + | angr,ghidra | 2 | True |
| cfg | Zbot | laplacian_eig_5 | + | angr,ghidra | 2 | True |
| cfg | Zbot | laplacian_eig_6 | + | angr,ghidra | 2 | True |
| cfg | Zbot | laplacian_eig_7 | + | angr,ghidra | 2 | True |
| cfg | Zbot | laplacian_eig_8 | + | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | laplacian_eig_9 | + | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | max_degree | - | ghidra,radare2 | 2 | True |
| cfg | Zbot | num_connected_components | - | ghidra,radare2 | 2 | True |
| cfg | Zbot | num_cycles | - | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | num_edges | - | ghidra,radare2 | 2 | True |
| cfg | Zbot | num_nodes | - | ghidra,radare2 | 2 | True |
| cfg | Zbot | wks_e1.0 | + | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | avg_degree | - | angr,ghidra | 2 | True |
| cfg | Zeroaccess | betweenness_centrality_mean | + | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | hks_t1.0 | + | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | hks_t5.0 | + | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | laplacian_eig_14 | - | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | laplacian_eig_15 | - | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | laplacian_eig_16 | - | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | laplacian_eig_17 | - | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | laplacian_eig_18 | - | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | laplacian_eig_19 | - | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | num_connected_components | - | ghidra,radare2 | 2 | True |
| fcg | Benign | laplacian_eig_2 | - | ghidra,radare2 | 2 | True |
| fcg | Benign | laplacian_eig_3 | - | ghidra,radare2 | 2 | True |
| fcg | Benign | laplacian_eig_4 | - | ghidra,radare2 | 2 | True |
| fcg | Benign | max_degree | + | ghidra,radare2 | 2 | True |
| fcg | Benign | num_edges | + | ghidra,radare2 | 2 | True |
| fcg | Benign | num_nodes | + | ghidra,radare2 | 2 | True |
| fcg | Benign | wks_e2.0 | - | ghidra,radare2 | 2 | True |
| fcg | Locker | hks_t1.0 | + | ghidra,radare2 | 2 | True |
| fcg | Locker | hks_t10.0 | + | ghidra,radare2 | 2 | True |
| fcg | Locker | hks_t5.0 | + | ghidra,radare2 | 2 | True |
| fcg | Locker | laplacian_eig_10 | - | ghidra,radare2 | 2 | True |
| fcg | Locker | laplacian_eig_11 | - | ghidra,radare2 | 2 | True |
| fcg | Locker | laplacian_eig_12 | - | ghidra,radare2 | 2 | True |
| fcg | Locker | laplacian_eig_13 | - | ghidra,radare2 | 2 | True |
| fcg | Locker | laplacian_eig_14 | - | ghidra,radare2 | 2 | True |
| fcg | Locker | laplacian_eig_15 | - | ghidra,radare2 | 2 | True |
| fcg | Locker | laplacian_eig_16 | - | ghidra,radare2 | 2 | True |
| fcg | Locker | laplacian_eig_17 | - | ghidra,radare2 | 2 | True |
| fcg | Locker | laplacian_eig_18 | - | ghidra,radare2 | 2 | True |
| fcg | Locker | laplacian_eig_19 | - | ghidra,radare2 | 2 | True |
| fcg | Locker | laplacian_eig_6 | - | ghidra,radare2 | 2 | True |
| fcg | Locker | laplacian_eig_7 | - | ghidra,radare2 | 2 | True |
| fcg | Locker | laplacian_eig_8 | - | ghidra,radare2 | 2 | True |
| fcg | Locker | laplacian_eig_9 | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | avg_degree | + | angr,ghidra,radare2 | 3 | True |
| fcg | Mediyes | betweenness_centrality_mean | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | clustering_coefficient | + | angr,ghidra,radare2 | 3 | True |
| fcg | Mediyes | degree_assortativity | - | angr,ghidra | 2 | True |
| fcg | Mediyes | density | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | hks_t1.0 | + | ghidra,radare2 | 2 | True |
| fcg | Mediyes | hks_t10.0 | + | ghidra,radare2 | 2 | True |
| fcg | Mediyes | hks_t5.0 | + | ghidra,radare2 | 2 | True |
| fcg | Mediyes | laplacian_eig_10 | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | laplacian_eig_11 | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | laplacian_eig_12 | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | laplacian_eig_13 | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | laplacian_eig_14 | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | laplacian_eig_15 | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | laplacian_eig_16 | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | laplacian_eig_17 | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | laplacian_eig_18 | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | laplacian_eig_19 | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | laplacian_eig_4 | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | laplacian_eig_5 | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | laplacian_eig_6 | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | laplacian_eig_7 | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | laplacian_eig_8 | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | laplacian_eig_9 | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | max_degree | + | ghidra,radare2 | 2 | True |
| fcg | Mediyes | num_cycles | + | angr,ghidra,radare2 | 3 | True |
| fcg | Mediyes | num_edges | + | angr,ghidra,radare2 | 3 | True |
| fcg | Mediyes | num_nodes | + | ghidra,radare2 | 2 | True |
| fcg | Mediyes | wks_e1.0 | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | wks_e2.0 | - | ghidra,radare2 | 2 | True |
| fcg | Winwebsec | betweenness_centrality_mean | + | angr,ghidra,radare2 | 3 | True |
| fcg | Zbot | avg_degree | - | angr,ghidra,radare2 | 3 | True |
| fcg | Zbot | betweenness_centrality_mean | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | clustering_coefficient | - | angr,ghidra,radare2 | 3 | True |
| fcg | Zbot | degree_assortativity | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | density | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | hks_t1.0 | - | ghidra,radare2 | 2 | True |
| fcg | Zbot | hks_t10.0 | - | ghidra,radare2 | 2 | True |
| fcg | Zbot | hks_t5.0 | - | ghidra,radare2 | 2 | True |
| fcg | Zbot | laplacian_eig_10 | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | laplacian_eig_11 | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | laplacian_eig_12 | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | laplacian_eig_13 | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | laplacian_eig_14 | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | laplacian_eig_15 | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | laplacian_eig_16 | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | laplacian_eig_17 | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | laplacian_eig_3 | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | laplacian_eig_4 | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | laplacian_eig_5 | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | laplacian_eig_6 | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | laplacian_eig_7 | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | laplacian_eig_8 | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | laplacian_eig_9 | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | max_degree | - | ghidra,radare2 | 2 | True |
| fcg | Zbot | num_connected_components | - | ghidra,radare2 | 2 | True |
| fcg | Zbot | num_cycles | - | ghidra,radare2 | 2 | True |
| fcg | Zbot | num_edges | - | ghidra,radare2 | 2 | True |
| fcg | Zbot | num_nodes | - | ghidra,radare2 | 2 | True |
| fcg | Zbot | wks_e1.0 | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | wks_e2.0 | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | wks_e5.0 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | density | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | hks_t1.0 | - | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | hks_t10.0 | - | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | hks_t5.0 | - | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | laplacian_eig_10 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | laplacian_eig_11 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | laplacian_eig_12 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | laplacian_eig_13 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | laplacian_eig_14 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | laplacian_eig_15 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | laplacian_eig_16 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | laplacian_eig_17 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | laplacian_eig_18 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | laplacian_eig_19 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | laplacian_eig_2 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | laplacian_eig_3 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | laplacian_eig_4 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | laplacian_eig_5 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | laplacian_eig_6 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | laplacian_eig_7 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | laplacian_eig_8 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | laplacian_eig_9 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | max_degree | - | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | num_cycles | - | angr,ghidra,radare2 | 3 | True |
| fcg | Zeroaccess | num_edges | - | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | num_nodes | - | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | wks_e1.0 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | wks_e2.0 | + | ghidra,radare2 | 2 | True |

## 3. Cross-decompiler consistency — P2 motifs

90/159 signature entries are decompiler-robust (included in >= 2 of 3 tools):

| graph_type | family | feature | direction | tools | n_tools | robust |
|---|---|---|---|---|---|---|
| cfg | Benign | linear_nodes | - | ghidra,radare2 | 2 | True |
| cfg | Benign | triad_120C | + | angr,ghidra,radare2 | 3 | True |
| cfg | Benign | triad_120U | + | angr,radare2 | 2 | True |
| cfg | Locker | triad_120C | - | angr,ghidra,radare2 | 3 | True |
| cfg | Mediyes | branch_nodes | + | angr,ghidra | 2 | True |
| cfg | Mediyes | cyclomatic | + | angr,ghidra | 2 | True |
| cfg | Mediyes | leaf_nodes | - | angr,ghidra | 2 | True |
| cfg | Mediyes | self_loops | + | angr,ghidra,radare2 | 3 | True |
| cfg | Mediyes | triad_003 | + | ghidra,radare2 | 2 | True |
| cfg | Mediyes | triad_012 | - | ghidra,radare2 | 2 | True |
| cfg | Mediyes | triad_021C | - | ghidra,radare2 | 2 | True |
| cfg | Mediyes | triad_021D | - | ghidra,radare2 | 2 | True |
| cfg | Mediyes | triad_021U | - | angr,ghidra,radare2 | 3 | True |
| cfg | Mediyes | triad_030C | - | angr,ghidra,radare2 | 3 | True |
| cfg | Mediyes | triad_030T | - | angr,ghidra,radare2 | 3 | True |
| cfg | Mediyes | triad_102 | - | ghidra,radare2 | 2 | True |
| cfg | Mediyes | triad_111D | - | angr,ghidra,radare2 | 3 | True |
| cfg | Mediyes | triad_111U | - | angr,ghidra,radare2 | 3 | True |
| cfg | Mediyes | triad_120C | - | ghidra,radare2 | 2 | True |
| cfg | Zbot | branch_nodes | - | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | cyclomatic | - | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | leaf_nodes | + | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | self_loops | - | ghidra,radare2 | 2 | True |
| cfg | Zbot | triad_003 | - | ghidra,radare2 | 2 | True |
| cfg | Zbot | triad_012 | + | ghidra,radare2 | 2 | True |
| cfg | Zbot | triad_021C | + | ghidra,radare2 | 2 | True |
| cfg | Zbot | triad_021D | + | ghidra,radare2 | 2 | True |
| cfg | Zbot | triad_021U | + | ghidra,radare2 | 2 | True |
| cfg | Zbot | triad_030C | + | ghidra,radare2 | 2 | True |
| cfg | Zbot | triad_030T | + | ghidra,radare2 | 2 | True |
| cfg | Zbot | triad_102 | + | ghidra,radare2 | 2 | True |
| cfg | Zbot | triad_111D | + | ghidra,radare2 | 2 | True |
| cfg | Zbot | triad_111U | + | ghidra,radare2 | 2 | True |
| cfg | Zbot | triad_120C | - | angr,ghidra,radare2 | 3 | True |
| cfg | Zbot | triad_120U | - | angr,ghidra,radare2 | 3 | True |
| cfg | Zeroaccess | branch_nodes | - | angr,ghidra,radare2 | 3 | True |
| cfg | Zeroaccess | cyclomatic | - | angr,ghidra | 2 | True |
| cfg | Zeroaccess | high_fanout | - | angr,ghidra | 2 | True |
| cfg | Zeroaccess | leaf_nodes | - | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | linear_nodes | + | angr,ghidra,radare2 | 3 | True |
| cfg | Zeroaccess | self_loops | - | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | triad_003 | - | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | triad_012 | + | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | triad_021C | + | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | triad_030C | + | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | triad_030T | + | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | triad_102 | + | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | triad_111D | + | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | triad_111U | + | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | triad_120C | + | ghidra,radare2 | 2 | True |
| cfg | Zeroaccess | triad_120U | - | angr,ghidra,radare2 | 3 | True |
| fcg | Benign | linear_nodes | - | angr,ghidra,radare2 | 3 | True |
| fcg | Mediyes | branch_nodes | + | angr,ghidra,radare2 | 3 | True |
| fcg | Mediyes | cyclomatic | + | angr,ghidra,radare2 | 3 | True |
| fcg | Mediyes | high_fanout | + | angr,ghidra,radare2 | 3 | True |
| fcg | Mediyes | leaf_nodes | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | linear_nodes | + | angr,ghidra,radare2 | 3 | True |
| fcg | Mediyes | self_loops | + | ghidra,radare2 | 2 | True |
| fcg | Mediyes | triad_003 | + | ghidra,radare2 | 2 | True |
| fcg | Mediyes | triad_012 | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | triad_021C | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | triad_021D | - | ghidra,radare2 | 2 | True |
| fcg | Mediyes | triad_030T | - | ghidra,radare2 | 2 | True |
| fcg | Winwebsec | self_loops | - | angr,ghidra,radare2 | 3 | True |
| fcg | Winwebsec | triad_003 | - | angr,ghidra | 2 | True |
| fcg | Winwebsec | triad_012 | + | angr,ghidra | 2 | True |
| fcg | Winwebsec | triad_021C | + | angr,ghidra | 2 | True |
| fcg | Winwebsec | triad_030T | + | angr,ghidra | 2 | True |
| fcg | Winwebsec | triad_102 | + | ghidra,radare2 | 2 | True |
| fcg | Winwebsec | triad_111D | + | ghidra,radare2 | 2 | True |
| fcg | Winwebsec | triad_111U | + | ghidra,radare2 | 2 | True |
| fcg | Winwebsec | triad_120C | + | angr,ghidra,radare2 | 3 | True |
| fcg | Zbot | branch_nodes | - | angr,ghidra,radare2 | 3 | True |
| fcg | Zbot | cyclomatic | - | angr,ghidra,radare2 | 3 | True |
| fcg | Zbot | high_fanout | - | angr,ghidra,radare2 | 3 | True |
| fcg | Zbot | leaf_nodes | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | self_loops | + | angr,ghidra,radare2 | 3 | True |
| fcg | Zbot | triad_003 | - | ghidra,radare2 | 2 | True |
| fcg | Zbot | triad_012 | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | triad_021C | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | triad_021D | + | ghidra,radare2 | 2 | True |
| fcg | Zbot | triad_030T | - | angr,radare2 | 2 | True |
| fcg | Zbot | triad_111D | - | angr,ghidra,radare2 | 3 | True |
| fcg | Zeroaccess | branch_nodes | - | angr,radare2 | 2 | True |
| fcg | Zeroaccess | cyclomatic | - | angr,ghidra,radare2 | 3 | True |
| fcg | Zeroaccess | leaf_nodes | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | triad_003 | - | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | triad_012 | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | triad_021C | + | ghidra,radare2 | 2 | True |
| fcg | Zeroaccess | triad_021D | + | ghidra,radare2 | 2 | True |

## 4. Held-out sanity floor (nearest-centroid on signature features only)

| tool | graph_type | n_features | n_test | accuracy | chance | beats_chance |
|---|---|---|---|---|---|---|
| angr | cfg | 33 | 160 | 0.5 | 0.1667 | True |
| ghidra | cfg | 33 | 160 | 0.575 | 0.1667 | True |
| radare2 | cfg | 34 | 160 | 0.5312 | 0.1667 | True |
| angr | fcg | 32 | 160 | 0.5 | 0.1667 | True |
| ghidra | fcg | 34 | 160 | 0.5625 | 0.1667 | True |
| radare2 | fcg | 35 | 160 | 0.6125 | 0.1667 | True |

Chance = 16.7%. Signatures must beat it by a wide margin to count as generalizing rather than memorized.
