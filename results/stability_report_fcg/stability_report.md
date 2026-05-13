# O1: Decompiler Stability Report (FCG)

**Binaries analyzed:** 1800

**Graph type:** FCG


## Dataset Composition

| Family | Count |
|--------|-------| 
| Benign | 831 |
| Locker | 146 |
| Mediyes | 331 |
| Winwebsec | 167 |
| Zbot | 159 |
| Zeroaccess | 166 |

## Per-Tool Summary

| Tool | Avg Nodes | Avg Edges | Avg Density | Avg Degree |
|------|-----------|-----------|-------------|------------|
| angr | 983 | 1710 | 0.0077 | 3.26 |
| ghidra | 486 | 1016 | 0.0209 | 3.24 |
| radare2 | 339 | 845 | 0.0229 | 3.56 |

## Pairwise Similarity (Inter-tool)

| Pair | Addr Jaccard | Degree EMD ↓ | Spectral Dist ↓ | Motif Cosine ↑ | Node Diff |
|------|-------------|-------------|----------------|---------------|-----------|
| angr vs ghidra | 0.139 | 0.80 | 0.0569 | 0.863 | 499 |
| angr vs radare2 | 0.117 | 0.91 | 0.0625 | 0.864 | 644 |
| ghidra vs radare2 | 0.632 | 0.56 | 0.0247 | 0.976 | 151 |

## Per-Family Pairwise Similarity


### angr vs ghidra

| Family | Address Jaccard | Node Jaccard | Edge Jaccard | Count |
|--------|----------------|--------------|--------------|-------|
| Benign | 0.172 | 0.173 | 0.001 | 831 |
| Locker | 0.000 | 0.181 | 0.000 | 146 |
| Mediyes | 0.324 | 0.042 | 0.000 | 331 |
| Winwebsec | 0.003 | 0.160 | 0.000 | 167 |
| Zbot | 0.000 | 0.061 | 0.000 | 159 |
| Zeroaccess | 0.000 | 0.025 | 0.000 | 166 |

### angr vs radare2

| Family | Address Jaccard | Node Jaccard | Edge Jaccard | Count |
|--------|----------------|--------------|--------------|-------|
| Benign | 0.125 | 0.000 | 0.000 | 831 |
| Locker | 0.005 | 0.000 | 0.000 | 146 |
| Mediyes | 0.313 | 0.000 | 0.000 | 331 |
| Winwebsec | 0.009 | 0.000 | 0.000 | 167 |
| Zbot | 0.001 | 0.000 | 0.000 | 159 |
| Zeroaccess | 0.000 | 0.000 | 0.000 | 166 |

### ghidra vs radare2

| Family | Address Jaccard | Node Jaccard | Edge Jaccard | Count |
|--------|----------------|--------------|--------------|-------|
| Benign | 0.616 | 0.000 | 0.000 | 831 |
| Locker | 0.563 | 0.000 | 0.000 | 146 |
| Mediyes | 0.545 | 0.000 | 0.000 | 331 |
| Winwebsec | 0.668 | 0.000 | 0.000 | 167 |
| Zbot | 0.703 | 0.000 | 0.000 | 159 |
| Zeroaccess | 0.837 | 0.000 | 0.000 | 166 |

## Execution Time

| Tool | Mean Time (s) | Median Time (s) | Failure Rate |
|------|---------------|-----------------|--------------|
| angr | 36.4 | 8.0 | 2.7% |
| ghidra | 35.8 | 27.1 | 0.9% |
| radare2 | 0.6 | 0.3 | 2.2% |

## Recommendation

> Based on the analysis above, the recommended decompiler for this pipeline is: **[TO BE FILLED BASED ON RESULTS]**
