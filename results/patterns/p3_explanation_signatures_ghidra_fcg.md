# P3 — GNN explanation signatures (GIN ghidra fcg)

| Family | n | Coverage | Cosine (mean±std) | Dominant motifs |
|---|---|---|---|---|
| Benign | 150 | 1.00 | 1.00±0.01 | leaf_nodes, triad_003, triad_012, branch_nodes |
| Locker | 54 | 0.96 | 0.97±0.05 | triad_003, leaf_nodes, triad_012, linear_nodes |
| Mediyes | 150 | 1.00 | 0.95±0.04 | triad_003, leaf_nodes, triad_012, branch_nodes |
| Winwebsec | 121 | 1.00 | 0.98±0.02 | triad_003, leaf_nodes, triad_012, linear_nodes |
| Zbot | 126 | 1.00 | 0.98±0.02 | leaf_nodes, triad_003, triad_012, branch_nodes |
| Zeroaccess | 123 | 0.99 | 0.98±0.03 | triad_003, leaf_nodes, triad_012, branch_nodes |

Coverage = fraction of correctly-classified test graphs whose explanation-subgraph motif fingerprint matches the family dominant profile at cosine >= 0.8. High coverage = one consistent structure recognizes the family; low coverage = heterogeneous cues (also a finding).
