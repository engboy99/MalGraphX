# Stability significance — stability_report_cfg_v2

## node_jaccard (higher=more similar)
- Friedman: stat=2269.041828503134, p=0
- Mean per pair: angr_vs_ghidra=0.3813, angr_vs_radare2=0.3638, ghidra_vs_radare2=0.7273
- Cliff's delta: angr_vs_ghidra_vs_angr_vs_radare2=+0.052, angr_vs_ghidra_vs_ghidra_vs_radare2=-0.668, angr_vs_radare2_vs_ghidra_vs_radare2=-0.694

## address_jaccard (higher=more similar)
- Friedman: stat=2269.041828503134, p=0
- Mean per pair: angr_vs_ghidra=0.3813, angr_vs_radare2=0.3638, ghidra_vs_radare2=0.7273
- Cliff's delta: angr_vs_ghidra_vs_angr_vs_radare2=+0.052, angr_vs_ghidra_vs_ghidra_vs_radare2=-0.668, angr_vs_radare2_vs_ghidra_vs_radare2=-0.694

## edge_jaccard (higher=more similar)
- Friedman: stat=2600.2820397786745, p=0
- Mean per pair: angr_vs_ghidra=0.2165, angr_vs_radare2=0.1785, ghidra_vs_radare2=0.5982
- Cliff's delta: angr_vs_ghidra_vs_angr_vs_radare2=+0.161, angr_vs_ghidra_vs_ghidra_vs_radare2=-0.780, angr_vs_radare2_vs_ghidra_vs_radare2=-0.820

## degree_wasserstein (lower=more similar)
- Friedman: stat=127.42293906809937, p=2.14e-28
- Mean per pair: angr_vs_ghidra=0.8224, angr_vs_radare2=0.7246, ghidra_vs_radare2=0.6575
- Cliff's delta: angr_vs_ghidra_vs_angr_vs_radare2=-0.068, angr_vs_ghidra_vs_ghidra_vs_radare2=+0.101, angr_vs_radare2_vs_ghidra_vs_radare2=+0.128

## spectral_distance (lower=more similar)
- Friedman: stat=204.47362916479736, p=3.973e-45
- Mean per pair: angr_vs_ghidra=0.0218, angr_vs_radare2=0.0187, ghidra_vs_radare2=0.0208
- Cliff's delta: angr_vs_ghidra_vs_angr_vs_radare2=-0.240, angr_vs_ghidra_vs_ghidra_vs_radare2=-0.253, angr_vs_radare2_vs_ghidra_vs_radare2=-0.030

## motif_cosine_sim (higher=more similar)
- Friedman: stat=1045.3918757467145, p=9.909e-228
- Mean per pair: angr_vs_ghidra=0.8610, angr_vs_radare2=0.8541, ghidra_vs_radare2=0.9497
- Cliff's delta: angr_vs_ghidra_vs_angr_vs_radare2=+0.238, angr_vs_ghidra_vs_ghidra_vs_radare2=-0.325, angr_vs_radare2_vs_ghidra_vs_radare2=-0.636
