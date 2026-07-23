# P2 — Motif-level family signatures

Inclusion: |delta| >= 0.33, Holm p < 0.05, fold-sign consistent. **bold** = also exceeds the degree-preserving null (|median z| >= 2.0) — a structural signature; plain = explained by size/degree profile.

## angr / cfg

| Family | Enriched motifs (delta, null z) |
|---|---|
| Benign | **triad_120C (+0.53, z=+2.5)**; triad_120U (+0.39, z=+1.6); **triad_030T (+0.33, z=+26.8)** |
| Locker | triad_120C (-0.36, z=+1.0) |
| Mediyes | branch_nodes (+0.73, z=+0.0); cyclomatic (+0.70, z=+0.0); self_loops (+0.51, z=+0.0); **triad_030C (-0.48, z=-4.9)**; **triad_021U (-0.46, z=-5.6)**; high_fanout (+0.42, z=+0.0); leaf_nodes (-0.42, z=+0.0); **triad_111U (-0.41, z=-5.3)**; triad_111D (-0.37, z=-1.8); linear_nodes (-0.36, z=+0.0); triad_030T (-0.33, z=+47.4) |
| Winwebsec | triad_102 (+0.56, z=-0.5); triad_111D (+0.52, z=-0.7); triad_111U (+0.49, z=-1.9); high_fanout (+0.49, z=+0.0); **triad_030T (+0.44, z=+13.2)**; triad_021D (+0.40, z=-5.6); triad_021C (+0.38, z=-0.5); triad_003 (-0.38, z=-0.5); triad_012 (+0.37, z=+0.5); self_loops (+0.37, z=+0.0) |
| Zbot | cyclomatic (-0.79, z=+0.0); leaf_nodes (+0.79, z=+0.0); branch_nodes (-0.78, z=+0.0); triad_120U (-0.72, z=-0.3); triad_120C (-0.70, z=-0.2); high_fanout (-0.65, z=+0.0); linear_nodes (+0.52, z=+0.0); triad_201 (-0.45, z=-0.3); triad_030T (-0.42, z=+0.8); triad_102 (-0.33, z=-1.9) |
| Zeroaccess | leaf_nodes (+0.82, z=+0.0); cyclomatic (-0.81, z=+0.0); branch_nodes (-0.80, z=+0.0); linear_nodes (+0.70, z=+0.0); high_fanout (-0.68, z=+0.0); triad_003 (+0.60, z=-2.4); triad_012 (-0.60, z=+2.4); triad_021C (-0.60, z=-0.9); triad_120U (-0.59, z=-0.7); **triad_021D (-0.58, z=-5.2)**; triad_030T (-0.58, z=+8.2); **triad_102 (-0.55, z=-2.4)**; triad_111D (-0.52, z=-1.4); **triad_021U (-0.50, z=-3.1)**; **triad_111U (-0.45, z=-2.2)** |

Excluded graphs (below min-node floor or missing):

- Benign: 118 excluded
- Benign: 27 missing
- Locker: 5 excluded
- Locker: 12 missing
- Zbot: 10 missing

## angr / fcg

| Family | Enriched motifs (delta, null z) |
|---|---|
| Benign | self_loops (+0.64, z=+0.0); linear_nodes (-0.43, z=+0.0); triad_021U (-0.33, z=-0.7) |
| Locker | self_loops (-0.42, z=+0.0); leaf_nodes (+0.35, z=+0.0); triad_003 (-0.33, z=-0.4) |
| Mediyes | linear_nodes (+0.83, z=+0.0); cyclomatic (+0.77, z=+0.0); branch_nodes (+0.76, z=+0.0); high_fanout (+0.64, z=+0.0); triad_120U (+0.59, z=+0.0); self_loops (-0.53, z=+0.0); triad_111U (+0.52, z=-0.4); triad_102 (+0.50, z=-0.4); triad_111D (+0.47, z=-1.4) |
| Winwebsec | triad_021C (+0.61, z=+0.0); triad_012 (+0.58, z=+0.5); triad_003 (-0.58, z=-0.4); self_loops (-0.58, z=+0.0); leaf_nodes (+0.56, z=+0.0); triad_021U (+0.56, z=-0.4); triad_030T (+0.54, z=+0.9); triad_021D (+0.45, z=-0.1); triad_120C (+0.40, z=+0.0) |
| Zbot | branch_nodes (-0.83, z=+0.0); high_fanout (-0.74, z=+0.0); cyclomatic (-0.60, z=+0.0); triad_030T (-0.58, z=+0.9); triad_021C (-0.51, z=-0.1); triad_111U (-0.48, z=-0.1); triad_021D (-0.44, z=-0.3); triad_012 (-0.44, z=+0.3); triad_003 (+0.43, z=-0.2); triad_120U (-0.43, z=-0.3); triad_111D (-0.42, z=+0.0); triad_102 (-0.41, z=-0.2); self_loops (+0.37, z=+0.0); linear_nodes (+0.37, z=+0.0) |
| Zeroaccess | cyclomatic (-0.93, z=n/a); high_fanout (-0.81, z=n/a); triad_021D (-0.74, z=n/a); triad_021C (-0.69, z=n/a); triad_012 (-0.67, z=n/a); triad_003 (+0.67, z=n/a); triad_030T (-0.67, z=n/a); branch_nodes (-0.63, z=n/a); self_loops (-0.37, z=n/a) |

Excluded graphs (below min-node floor or missing):

- Benign: 118 excluded
- Benign: 27 missing
- Locker: 6 excluded
- Locker: 12 missing
- Zbot: 10 missing

## ghidra / cfg

| Family | Enriched motifs (delta, null z) |
|---|---|
| Benign | linear_nodes (-0.59, z=+0.0); leaf_nodes (+0.38, z=+0.0); triad_120C (+0.33, z=+1.6) |
| Locker | triad_120C (-0.34, z=+2.4); high_fanout (-0.33, z=+0.0) |
| Mediyes | **triad_111U (-0.66, z=-5.9)**; **triad_021D (-0.65, z=-47.4)**; leaf_nodes (-0.65, z=+0.0); **triad_111D (-0.64, z=-2.2)**; **triad_021U (-0.64, z=-11.8)**; **triad_021C (-0.63, z=-7.0)**; triad_003 (+0.63, z=-4.1); triad_012 (-0.63, z=+4.1); self_loops (+0.61, z=+0.0); triad_030T (-0.61, z=+85.4); **triad_102 (-0.60, z=-4.1)**; cyclomatic (+0.60, z=+0.0); **triad_030C (-0.50, z=-4.1)**; branch_nodes (+0.48, z=+0.0); triad_201 (+0.46, z=-1.2); triad_120C (-0.38, z=+4.8) |
| Winwebsec | _none_ |
| Zbot | triad_102 (+0.95, z=+0.4); triad_111U (+0.95, z=+0.6); triad_111D (+0.94, z=+0.4); triad_021D (+0.92, z=-0.7); triad_021C (+0.91, z=-0.5); triad_030T (+0.91, z=+0.5); triad_003 (-0.91, z=+0.4); triad_012 (+0.90, z=-0.4); triad_021U (+0.87, z=-0.8); self_loops (-0.86, z=+0.0); branch_nodes (-0.83, z=+0.0); triad_120C (-0.83, z=-0.3); leaf_nodes (+0.73, z=+0.0); cyclomatic (-0.62, z=+0.0); high_fanout (+0.60, z=+0.0); triad_030C (+0.46, z=-0.7); triad_120U (-0.35, z=-0.2) |
| Zeroaccess | linear_nodes (+0.96, z=+0.0); high_fanout (-0.85, z=+0.0); triad_030C (+0.69, z=-2.0); **triad_120C (+0.66, z=+4.9)**; leaf_nodes (-0.64, z=+0.0); branch_nodes (-0.63, z=+0.0); cyclomatic (-0.61, z=+0.0); triad_102 (+0.58, z=-2.7); triad_111D (+0.57, z=-2.0); triad_111U (+0.53, z=-2.9); **triad_030T (+0.53, z=+21.1)**; **triad_003 (-0.47, z=-2.8)**; **triad_012 (+0.46, z=+2.8)**; triad_021C (+0.45, z=-1.0); self_loops (-0.41, z=+0.0); triad_120U (-0.40, z=-0.4) |

Excluded graphs (below min-node floor or missing):

- Benign: 110 excluded
- Benign: 23 missing
- Locker: 16 excluded

## ghidra / fcg

| Family | Enriched motifs (delta, null z) |
|---|---|
| Benign | linear_nodes (-0.62, z=+0.0); triad_003 (+0.36, z=-1.2); triad_021C (-0.36, z=-1.1); triad_012 (-0.35, z=+1.4) |
| Locker | _none_ |
| Mediyes | leaf_nodes (-0.93, z=+0.0); linear_nodes (+0.71, z=+0.0); cyclomatic (+0.65, z=+0.0); branch_nodes (+0.61, z=+0.0); **triad_021D (-0.56, z=-6.2)**; triad_021C (-0.56, z=-0.1); triad_012 (-0.54, z=+1.8); triad_003 (+0.54, z=-1.7); self_loops (+0.49, z=+0.0); high_fanout (+0.39, z=+0.0); triad_030T (-0.34, z=+9.5) |
| Winwebsec | self_loops (-0.54, z=+0.0); triad_021C (+0.50, z=+0.4); triad_030T (+0.47, z=+0.9); triad_012 (+0.45, z=+0.4); triad_120C (+0.44, z=+0.8); triad_003 (-0.43, z=-0.4); triad_111D (+0.35, z=-0.2); triad_102 (+0.34, z=-0.3); triad_111U (+0.34, z=-0.5) |
| Zbot | triad_021D (+0.90, z=+0.4); triad_003 (-0.88, z=-0.6); triad_021C (+0.84, z=+0.6); triad_012 (+0.82, z=+0.5); cyclomatic (-0.67, z=+0.0); high_fanout (-0.51, z=+0.0); branch_nodes (-0.46, z=+0.0); leaf_nodes (+0.43, z=+0.0); self_loops (+0.34, z=+0.0); triad_111D (-0.33, z=-0.3) |
| Zeroaccess | triad_012 (+0.78, z=n/a); triad_021C (+0.78, z=n/a); triad_021D (+0.77, z=n/a); triad_003 (-0.76, z=n/a); leaf_nodes (+0.41, z=n/a); triad_030T (+0.36, z=n/a); cyclomatic (-0.34, z=n/a) |

Excluded graphs (below min-node floor or missing):

- Benign: 12 excluded
- Locker: 64 excluded
- Mediyes: 4 excluded

## radare2 / cfg

| Family | Enriched motifs (delta, null z) |
|---|---|
| Benign | linear_nodes (-0.41, z=+0.0); triad_120U (+0.40, z=+1.4); triad_120C (+0.39, z=+0.8) |
| Locker | triad_120C (-0.34, z=+0.9); branch_nodes (+0.34, z=+0.0); **triad_030C (-0.33, z=-3.0)** |
| Mediyes | **triad_021D (-0.68, z=-33.2)**; triad_021C (-0.67, z=+1.7); triad_012 (-0.67, z=+9.7); triad_003 (+0.67, z=-9.6); **triad_111U (-0.66, z=-10.6)**; **triad_111D (-0.66, z=-7.7)**; **triad_021U (-0.66, z=-19.4)**; **triad_102 (-0.65, z=-9.6)**; triad_030T (-0.60, z=+61.7); **triad_030C (-0.57, z=-9.5)**; self_loops (+0.53, z=+0.0); triad_120C (-0.38, z=+0.7); linear_nodes (+0.33, z=+0.0) |
| Winwebsec | _none_ |
| Zbot | triad_111U (+0.89, z=-0.8); triad_102 (+0.88, z=-0.8); triad_111D (+0.88, z=-0.6); triad_021D (+0.86, z=-0.3); triad_003 (-0.85, z=-0.8); triad_021C (+0.84, z=+0.8); triad_012 (+0.84, z=+0.8); triad_120C (-0.80, z=-0.4); cyclomatic (-0.80, z=+0.0); branch_nodes (-0.79, z=+0.0); triad_021U (+0.77, z=-0.6); triad_030T (+0.76, z=+1.6); triad_120U (-0.70, z=-0.2); triad_030C (+0.70, z=-0.5); leaf_nodes (+0.65, z=+0.0); self_loops (-0.34, z=+0.0) |
| Zeroaccess | linear_nodes (+0.92, z=+0.0); leaf_nodes (-0.91, z=+0.0); self_loops (-0.58, z=+0.0); triad_030C (+0.58, z=-2.4); **triad_120C (+0.52, z=+4.1)**; branch_nodes (-0.48, z=+0.0); **triad_030T (+0.46, z=+21.8)**; triad_102 (+0.41, z=-2.9); triad_111U (+0.40, z=-3.1); triad_111D (+0.40, z=-2.5); **triad_012 (+0.37, z=+2.9)**; **triad_003 (-0.37, z=-2.9)**; triad_120U (-0.36, z=-0.4); triad_021C (+0.35, z=-0.2) |

Excluded graphs (below min-node floor or missing):

- Benign: 102 excluded
- Locker: 8 excluded
- Locker: 2 missing

## radare2 / fcg

| Family | Enriched motifs (delta, null z) |
|---|---|
| Benign | linear_nodes (-0.49, z=+0.0) |
| Locker | _none_ |
| Mediyes | leaf_nodes (-0.89, z=+0.0); linear_nodes (+0.89, z=+0.0); triad_012 (-0.74, z=+1.4); triad_003 (+0.74, z=-1.4); **triad_021C (-0.73, z=-2.1)**; cyclomatic (+0.71, z=+0.0); branch_nodes (+0.70, z=+0.0); **triad_021D (-0.70, z=-7.8)**; high_fanout (+0.46, z=+0.0); triad_030T (-0.45, z=+15.6); triad_030C (+0.45, z=-0.9); self_loops (+0.37, z=+0.0) |
| Winwebsec | self_loops (-0.62, z=+0.0); triad_120C (+0.41, z=+0.9); triad_111D (+0.36, z=-0.2); triad_111U (+0.34, z=-0.7); triad_102 (+0.34, z=-0.3) |
| Zbot | triad_003 (-0.89, z=-0.6); triad_021D (+0.89, z=-0.2); triad_021C (+0.85, z=+0.3); cyclomatic (-0.81, z=+0.0); high_fanout (-0.80, z=+0.0); triad_012 (+0.73, z=+0.6); branch_nodes (-0.65, z=+0.0); leaf_nodes (+0.58, z=+0.0); triad_111D (-0.36, z=-0.2); triad_030T (-0.36, z=+2.0); self_loops (+0.35, z=+0.0); triad_021U (-0.34, z=-0.6) |
| Zeroaccess | triad_012 (+0.75, z=n/a); triad_021C (+0.75, z=n/a); triad_021D (+0.74, z=n/a); triad_003 (-0.73, z=n/a); leaf_nodes (+0.57, z=n/a); cyclomatic (-0.44, z=n/a); branch_nodes (-0.41, z=n/a) |

Excluded graphs (below min-node floor or missing):

- Benign: 135 missing
- Locker: 48 excluded
- Locker: 15 missing
- Mediyes: 3 excluded
- Mediyes: 1 missing
- Zbot: 2 excluded
