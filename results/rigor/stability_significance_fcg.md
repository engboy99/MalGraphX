# Stability significance — stability_report_fcg_v2

## node_jaccard (higher=more similar)
- Friedman: stat=952.7326852976889, p=1.308e-207
- Mean per pair: angr_vs_ghidra=0.2630, angr_vs_radare2=0.1419, ghidra_vs_radare2=0.3248
- Cliff's delta: angr_vs_ghidra_vs_angr_vs_radare2=+0.340, angr_vs_ghidra_vs_ghidra_vs_radare2=-0.184, angr_vs_radare2_vs_ghidra_vs_radare2=-0.469

## address_jaccard (higher=more similar)
- Friedman: stat=954.0608065532422, p=6.735e-208
- Mean per pair: angr_vs_ghidra=0.2283, angr_vs_radare2=0.2369, ghidra_vs_radare2=0.6902
- Cliff's delta: angr_vs_ghidra_vs_angr_vs_radare2=-0.008, angr_vs_ghidra_vs_ghidra_vs_radare2=-0.744, angr_vs_radare2_vs_ghidra_vs_radare2=-0.743

## edge_jaccard (higher=more similar)
- Friedman: stat=366.0351111854199, p=3.285e-80
- Mean per pair: angr_vs_ghidra=0.1543, angr_vs_radare2=0.1232, ghidra_vs_radare2=0.2306
- Cliff's delta: angr_vs_ghidra_vs_angr_vs_radare2=+0.108, angr_vs_ghidra_vs_ghidra_vs_radare2=-0.266, angr_vs_radare2_vs_ghidra_vs_radare2=-0.333

## degree_wasserstein (lower=more similar)
- Friedman: stat=983.5209869113866, p=2.699e-214
- Mean per pair: angr_vs_ghidra=0.8929, angr_vs_radare2=0.9516, ghidra_vs_radare2=0.4143
- Cliff's delta: angr_vs_ghidra_vs_angr_vs_radare2=-0.052, angr_vs_ghidra_vs_ghidra_vs_radare2=+0.527, angr_vs_radare2_vs_ghidra_vs_radare2=+0.569

## spectral_distance (lower=more similar)
- Friedman: stat=1358.2254534552533, p=1.162e-295
- Mean per pair: angr_vs_ghidra=0.0771, angr_vs_radare2=0.0832, ghidra_vs_radare2=0.0340
- Cliff's delta: angr_vs_ghidra_vs_angr_vs_radare2=-0.095, angr_vs_ghidra_vs_ghidra_vs_radare2=+0.301, angr_vs_radare2_vs_ghidra_vs_radare2=+0.397

## motif_cosine_sim (higher=more similar)
- Friedman: stat=1835.2397414700124, p=0
- Mean per pair: angr_vs_ghidra=0.8850, angr_vs_radare2=0.8605, ghidra_vs_radare2=0.9553
- Cliff's delta: angr_vs_ghidra_vs_angr_vs_radare2=+0.075, angr_vs_ghidra_vs_ghidra_vs_radare2=-0.659, angr_vs_radare2_vs_ghidra_vs_radare2=-0.699
