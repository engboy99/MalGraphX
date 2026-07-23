# P3 — GNN explanation signatures (GIN angr fcg)

| Family | n | Coverage | Cosine (mean±std) | Dominant motifs |
|---|---|---|---|---|
| Benign | 0 | – | – | _no correct test graphs explained_ |
| Locker | 0 | – | – | _no correct test graphs explained_ |
| Mediyes | 0 | – | – | _no correct test graphs explained_ |
| Winwebsec | 13 | 0.92 | 0.94±0.09 | triad_003, leaf_nodes, triad_012, branch_nodes |
| Zbot | 8 | 1.00 | 0.99±0.01 | triad_003, leaf_nodes, triad_012, self_loops |
| Zeroaccess | 4 | 1.00 | 1.00±0.00 | leaf_nodes, triad_003 |

Coverage = fraction of correctly-classified test graphs whose explanation-subgraph motif fingerprint matches the family dominant profile at cosine >= 0.8. High coverage = one consistent structure recognizes the family; low coverage = heterogeneous cues (also a finding).
