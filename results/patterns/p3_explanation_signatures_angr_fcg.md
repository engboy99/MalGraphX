# P3 — GNN explanation signatures (GIN angr fcg)

| Family | n | Coverage | Cosine (mean±std) | Dominant motifs |
|---|---|---|---|---|
| Benign | 150 | 0.90 | 0.92±0.09 | triad_003, leaf_nodes, cyclomatic, self_loops |
| Locker | 79 | 0.97 | 0.95±0.07 | triad_003, leaf_nodes, cyclomatic, branch_nodes |
| Mediyes | 150 | 1.00 | 0.99±0.03 | triad_003, leaf_nodes, triad_012, branch_nodes |
| Winwebsec | 107 | 0.95 | 0.95±0.07 | triad_003, leaf_nodes, triad_012, branch_nodes |
| Zbot | 115 | 0.96 | 0.96±0.09 | triad_003, leaf_nodes, triad_012, cyclomatic |
| Zeroaccess | 122 | 1.00 | 1.00±0.00 | triad_003, leaf_nodes, triad_012, branch_nodes |

Coverage = fraction of correctly-classified test graphs whose explanation-subgraph motif fingerprint matches the family dominant profile at cosine >= 0.8. High coverage = one consistent structure recognizes the family; low coverage = heterogeneous cues (also a finding).
