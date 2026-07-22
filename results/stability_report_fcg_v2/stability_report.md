# O1: Decompiler Stability Report (FCG)

**Binaries analyzed:** 1674

**Graph type:** FCG


## Dataset Composition

| Family | Count |
|--------|-------| 
| Benign | 279 |
| Locker | 279 |
| Mediyes | 279 |
| Winwebsec | 279 |
| Zbot | 279 |
| Zeroaccess | 279 |

## Per-Tool Summary

| Tool | Avg Nodes | Avg Edges | Avg Density | Avg Degree |
|------|-----------|-----------|-------------|------------|
| angr | 990 | 1366 | 0.0112 | 2.84 |
| ghidra | 301 | 625 | 0.0367 | 3.01 |
| radare2 | 231 | 540 | 0.0356 | 3.13 |

## Pairwise Similarity (Inter-tool)

| Pair | Addr Jaccard | Degree EMD ↓ | Spectral Dist ↓ | Motif Cosine ↑ | Node Diff |
|------|-------------|-------------|----------------|---------------|-----------|
| angr vs ghidra | 0.228 | 0.89 | 0.0771 | 0.885 | 690 |
| angr vs radare2 | 0.237 | 0.95 | 0.0832 | 0.860 | 759 |
| ghidra vs radare2 | 0.690 | 0.41 | 0.0340 | 0.955 | 76 |

## Per-Family Pairwise Similarity


### angr vs ghidra

| Family | Address Jaccard | Node Jaccard | Edge Jaccard | Count |
|--------|----------------|--------------|--------------|-------|
| Benign | 0.417 | 0.462 | 0.325 | 279 |
| Locker | 0.213 | 0.318 | 0.153 | 279 |
| Mediyes | 0.164 | 0.167 | 0.067 | 279 |
| Winwebsec | 0.435 | 0.470 | 0.313 | 279 |
| Zbot | 0.121 | 0.117 | 0.046 | 279 |
| Zeroaccess | 0.019 | 0.044 | 0.022 | 279 |

### angr vs radare2

| Family | Address Jaccard | Node Jaccard | Edge Jaccard | Count |
|--------|----------------|--------------|--------------|-------|
| Benign | 0.333 | 0.174 | 0.158 | 279 |
| Locker | 0.251 | 0.145 | 0.134 | 279 |
| Mediyes | 0.151 | 0.123 | 0.119 | 279 |
| Winwebsec | 0.542 | 0.326 | 0.280 | 279 |
| Zbot | 0.124 | 0.065 | 0.033 | 279 |
| Zeroaccess | 0.021 | 0.018 | 0.014 | 279 |

### ghidra vs radare2

| Family | Address Jaccard | Node Jaccard | Edge Jaccard | Count |
|--------|----------------|--------------|--------------|-------|
| Benign | 0.613 | 0.208 | 0.186 | 279 |
| Locker | 0.554 | 0.142 | 0.105 | 279 |
| Mediyes | 0.752 | 0.623 | 0.530 | 279 |
| Winwebsec | 0.663 | 0.303 | 0.187 | 279 |
| Zbot | 0.709 | 0.354 | 0.137 | 279 |
| Zeroaccess | 0.850 | 0.319 | 0.238 | 279 |

## Execution Time

| Tool | Mean Time (s) | Median Time (s) | Failure Rate |
|------|---------------|-----------------|--------------|
| angr | nan | nan | 0.0% |
| ghidra | 10.4 | 7.9 | 1.4% |
| radare2 | nan | nan | 0.0% |

## Recommendation

> Based on the analysis above, the recommended decompiler for this pipeline is: **[TO BE FILLED BASED ON RESULTS]**
