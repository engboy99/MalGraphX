# Decompiler significance tests (RQ2)

Metric: **f1_full**. Friedman across the 3 tools; winner reported only when p < 0.05.

## RQ2a_baseline — Random Forest / cfg
- Friedman: stat=19.519999999999982, p=5.771e-05
- Mean f1_full: angr=0.910, ghidra=0.930, radare2=0.900
- Avg ranks: angr=2.32, ghidra=1.28, radare2=2.40
- Post-hoc (nemenyi): angr_vs_ghidra p=0.000691, angr_vs_radare2 p=0.957, ghidra_vs_radare2 p=0.000221
- **Winner:** ghidra

## RQ2a_baseline — Random Forest / fcg
- Friedman: stat=7.28000000000003, p=0.02625
- Mean f1_full: angr=0.910, ghidra=0.924, radare2=0.912
- Avg ranks: angr=2.24, ghidra=1.56, radare2=2.20
- Post-hoc (nemenyi): angr_vs_ghidra p=0.0428, angr_vs_radare2 p=0.989, ghidra_vs_radare2 p=0.0612
- **Winner:** ghidra

## RQ2a_baseline — SVM / cfg
- Friedman: stat=42.56, p=5.731e-10
- Mean f1_full: angr=0.736, ghidra=0.823, radare2=0.780
- Avg ranks: angr=2.96, ghidra=1.12, radare2=1.92
- Post-hoc (nemenyi): angr_vs_ghidra p=2.32e-10, angr_vs_radare2 p=0.000691, ghidra_vs_radare2 p=0.013
- **Winner:** ghidra

## RQ2a_baseline — SVM / fcg
- Friedman: stat=34.879999999999995, p=2.666e-08
- Mean f1_full: angr=0.732, ghidra=0.791, radare2=0.789
- Avg ranks: angr=2.96, ghidra=1.60, radare2=1.44
- Post-hoc (nemenyi): angr_vs_ghidra p=4.55e-06, angr_vs_radare2 p=2.31e-07, ghidra_vs_radare2 p=0.838
- **Winner:** radare2

## RQ2a_baseline — XGBoost / cfg
- Friedman: stat=11.759999999999991, p=0.002795
- Mean f1_full: angr=0.912, ghidra=0.928, radare2=0.912
- Avg ranks: angr=2.28, ghidra=1.44, radare2=2.28
- Post-hoc (nemenyi): angr_vs_ghidra p=0.00838, angr_vs_radare2 p=1, ghidra_vs_radare2 p=0.00838
- **Winner:** ghidra

## RQ2a_baseline — XGBoost / fcg
- Friedman: stat=4.560000000000002, p=0.1023
- Mean f1_full: angr=0.908, ghidra=0.920, radare2=0.914
- Avg ranks: angr=2.28, ghidra=1.68, radare2=2.04
- Post-hoc (nemenyi): angr_vs_ghidra p=0.0855, angr_vs_radare2 p=0.673, ghidra_vs_radare2 p=0.411
- **Winner:** no significant difference

## RQ2b_gnn — GCN / cfg  _(low power)_
- Friedman: stat=10.0, p=0.006738
- Mean f1_full: angr=0.418, ghidra=0.699, radare2=0.552
- Avg ranks: angr=3.00, ghidra=1.00, radare2=2.00
- Post-hoc (nemenyi): angr_vs_ghidra p=0.00446, angr_vs_radare2 p=0.254, ghidra_vs_radare2 p=0.254
- **Winner:** ghidra

## RQ2b_gnn — GCN / fcg  _(low power)_
- Friedman: stat=5.200000000000003, p=0.07427
- Mean f1_full: angr=0.590, ghidra=0.624, radare2=0.681
- Avg ranks: angr=2.80, ghidra=1.80, radare2=1.40
- Post-hoc (nemenyi): angr_vs_ghidra p=0.254, angr_vs_radare2 p=0.0689, ghidra_vs_radare2 p=0.802
- **Winner:** no significant difference

## RQ2b_gnn — GIN / cfg  _(low power)_
- Friedman: stat=7.6000000000000085, p=0.02237
- Mean f1_full: angr=0.751, ghidra=0.849, radare2=0.860
- Avg ranks: angr=3.00, ghidra=1.60, radare2=1.40
- Post-hoc (nemenyi): angr_vs_ghidra p=0.0689, angr_vs_radare2 p=0.0307, ghidra_vs_radare2 p=0.946
- **Winner:** radare2

## RQ2b_gnn — GIN / fcg  _(low power)_
- Friedman: stat=6.400000000000006, p=0.04076
- Mean f1_full: angr=0.818, ghidra=0.887, radare2=0.850
- Avg ranks: angr=2.80, ghidra=1.20, radare2=2.00
- Post-hoc (nemenyi): angr_vs_ghidra p=0.0307, angr_vs_radare2 p=0.415, ghidra_vs_radare2 p=0.415
- **Winner:** ghidra
