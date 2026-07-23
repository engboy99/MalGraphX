# P3 — GNN explanation signatures (GIN radare2 fcg)

| Family | n | Coverage | Cosine (mean±std) | Dominant motifs |
|---|---|---|---|---|
| Benign | 150 | 0.97 | 0.97±0.09 | triad_003, leaf_nodes, triad_012, branch_nodes |
| Locker | 44 | 1.00 | 0.98±0.03 | triad_003, leaf_nodes, triad_012, cyclomatic |
| Mediyes | 150 | 0.99 | 0.98±0.03 | triad_003, leaf_nodes, triad_012, branch_nodes |
| Winwebsec | 122 | 0.99 | 0.97±0.04 | triad_003, leaf_nodes, triad_012, branch_nodes |
| Zbot | 124 | 1.00 | 0.97±0.02 | leaf_nodes, triad_003, triad_012, branch_nodes |
| Zeroaccess | 122 | 0.98 | 0.96±0.07 | leaf_nodes, triad_003, triad_012, branch_nodes |

Coverage = fraction of correctly-classified test graphs whose explanation-subgraph motif fingerprint matches the family dominant profile at cosine >= 0.8. High coverage = one consistent structure recognizes the family; low coverage = heterogeneous cues (also a finding).
