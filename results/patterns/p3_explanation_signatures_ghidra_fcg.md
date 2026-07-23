# P3 — GNN explanation signatures (GIN ghidra fcg)

| Family | n | Coverage | Cosine (mean±std) | Dominant motifs |
|---|---|---|---|---|
| Benign | 0 | – | – | _no correct test graphs explained_ |
| Locker | 0 | – | – | _no correct test graphs explained_ |
| Mediyes | 0 | – | – | _no correct test graphs explained_ |
| Winwebsec | 15 | 1.00 | 0.98±0.03 | triad_003, leaf_nodes, triad_012, linear_nodes |
| Zbot | 6 | 1.00 | 0.99±0.01 | leaf_nodes, triad_003, triad_012, branch_nodes |
| Zeroaccess | 4 | 1.00 | 0.99±0.01 | leaf_nodes, triad_003, triad_012, branch_nodes |

Coverage = fraction of correctly-classified test graphs whose explanation-subgraph motif fingerprint matches the family dominant profile at cosine >= 0.8. High coverage = one consistent structure recognizes the family; low coverage = heterogeneous cues (also a finding).
