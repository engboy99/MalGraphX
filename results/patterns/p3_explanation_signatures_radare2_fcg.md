# P3 — GNN explanation signatures (GIN radare2 fcg)

| Family | n | Coverage | Cosine (mean±std) | Dominant motifs |
|---|---|---|---|---|
| Benign | 0 | – | – | _no correct test graphs explained_ |
| Locker | 0 | – | – | _no correct test graphs explained_ |
| Mediyes | 0 | – | – | _no correct test graphs explained_ |
| Winwebsec | 15 | 0.93 | 0.96±0.08 | triad_003, leaf_nodes, triad_012, branch_nodes |
| Zbot | 6 | 1.00 | 0.97±0.03 | leaf_nodes, triad_003, triad_012, branch_nodes |
| Zeroaccess | 4 | 1.00 | 1.00±0.00 | triad_003, leaf_nodes, triad_012, branch_nodes |

Coverage = fraction of correctly-classified test graphs whose explanation-subgraph motif fingerprint matches the family dominant profile at cosine >= 0.8. High coverage = one consistent structure recognizes the family; low coverage = heterogeneous cues (also a finding).
