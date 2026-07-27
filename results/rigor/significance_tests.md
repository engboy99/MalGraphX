# Decompiler significance tests (RQ2)

Metric: **f1_full**. Friedman across the 3 tools; winner reported only when p < 0.05.

## RQ2a_baseline — Random Forest / cfg
- Friedman: stat=28.879999999999995, p=5.355e-07
- Mean f1_full: angr=0.910, ghidra=0.930, radare2=0.902
- Avg ranks: angr=2.20, ghidra=1.16, radare2=2.64
- Post-hoc (nemenyi): angr_vs_ghidra p=0.000691, angr_vs_radare2 p=0.265, ghidra_vs_radare2 p=5.01e-07
- **Winner:** ghidra

## RQ2a_baseline — Random Forest / fcg
- Friedman: stat=7.28000000000003, p=0.02625
- Mean f1_full: angr=0.910, ghidra=0.924, radare2=0.912
- Avg ranks: angr=2.20, ghidra=1.56, radare2=2.24
- Post-hoc (nemenyi): angr_vs_ghidra p=0.0612, angr_vs_radare2 p=0.989, ghidra_vs_radare2 p=0.0428
- **Winner:** ghidra

## RQ2a_baseline — SVM / cfg
- Friedman: stat=31.920000000000016, p=1.171e-07
- Mean f1_full: angr=0.814, ghidra=0.868, radare2=0.820
- Avg ranks: angr=2.52, ghidra=1.08, radare2=2.40
- Post-hoc (nemenyi): angr_vs_ghidra p=1.06e-06, angr_vs_radare2 p=0.906, ghidra_vs_radare2 p=9.13e-06
- **Winner:** ghidra

## RQ2a_baseline — SVM / fcg
- Friedman: stat=29.120000000000005, p=4.75e-07
- Mean f1_full: angr=0.812, ghidra=0.860, radare2=0.862
- Avg ranks: angr=2.88, ghidra=1.60, radare2=1.52
- Post-hoc (nemenyi): angr_vs_ghidra p=1.8e-05, angr_vs_radare2 p=4.55e-06, ghidra_vs_radare2 p=0.957
- **Winner:** radare2

## RQ2a_baseline — XGBoost / cfg
- Friedman: stat=21.840000000000032, p=1.809e-05
- Mean f1_full: angr=0.908, ghidra=0.929, radare2=0.911
- Avg ranks: angr=2.44, ghidra=1.24, radare2=2.32
- Post-hoc (nemenyi): angr_vs_ghidra p=6.56e-05, angr_vs_radare2 p=0.906, ghidra_vs_radare2 p=0.000395
- **Winner:** ghidra

## RQ2a_baseline — XGBoost / fcg
- Friedman: stat=2.240000000000009, p=0.3263
- Mean f1_full: angr=0.909, ghidra=0.920, radare2=0.913
- Avg ranks: angr=2.16, ghidra=1.76, radare2=2.08
- Post-hoc (nemenyi): angr_vs_ghidra p=0.333, angr_vs_radare2 p=0.957, ghidra_vs_radare2 p=0.495
- **Winner:** no significant difference

## RQ2b_gnn — GCN / cfg  _(low power)_
- Friedman: stat=8.400000000000006, p=0.015
- Mean f1_full: angr=0.469, ghidra=0.740, radare2=0.686
- Avg ranks: angr=3.00, ghidra=1.20, radare2=1.80
- Post-hoc (nemenyi): angr_vs_ghidra p=0.0123, angr_vs_radare2 p=0.139, ghidra_vs_radare2 p=0.609
- **Winner:** ghidra

## RQ2b_gnn — GCN / fcg  _(low power)_
- Friedman: stat=7.6000000000000085, p=0.02237
- Mean f1_full: angr=0.726, ghidra=0.795, radare2=0.702
- Avg ranks: angr=2.40, ghidra=1.00, radare2=2.60
- Post-hoc (nemenyi): angr_vs_ghidra p=0.0689, angr_vs_radare2 p=0.946, ghidra_vs_radare2 p=0.0307
- **Winner:** ghidra

## RQ2b_gnn — GIN / cfg  _(low power)_
- Friedman: stat=7.6000000000000085, p=0.02237
- Mean f1_full: angr=0.751, ghidra=0.863, radare2=0.878
- Avg ranks: angr=3.00, ghidra=1.60, radare2=1.40
- Post-hoc (nemenyi): angr_vs_ghidra p=0.0689, angr_vs_radare2 p=0.0307, ghidra_vs_radare2 p=0.946
- **Winner:** radare2

## RQ2b_gnn — GIN / fcg  _(low power)_
- Friedman: stat=8.400000000000006, p=0.015
- Mean f1_full: angr=0.843, ghidra=0.907, radare2=0.853
- Avg ranks: angr=2.80, ghidra=1.00, radare2=2.20
- Post-hoc (nemenyi): angr_vs_ghidra p=0.0123, angr_vs_radare2 p=0.609, ghidra_vs_radare2 p=0.139
- **Winner:** ghidra
