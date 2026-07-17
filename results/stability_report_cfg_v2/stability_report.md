# O1: Decompiler Stability Report (CFG)

**Binaries analyzed:** 1674

**Graph type:** CFG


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
| angr | 7681 | 8757 | 0.0016 | 2.52 |
| ghidra | 2523 | 4227 | 0.0107 | 3.14 |
| radare2 | 2130 | 2907 | 0.0043 | 2.53 |

## Pairwise Similarity (Inter-tool)

| Pair | Addr Jaccard | Degree EMD ↓ | Spectral Dist ↓ | Motif Cosine ↑ | Node Diff |
|------|-------------|-------------|----------------|---------------|-----------|
| angr vs ghidra | 0.381 | 0.82 | 0.0218 | 0.861 | 5160 |
| angr vs radare2 | 0.364 | 0.72 | 0.0187 | 0.854 | 5552 |
| ghidra vs radare2 | 0.727 | 0.66 | 0.0208 | 0.950 | 465 |

## Per-Family Pairwise Similarity


### angr vs ghidra

| Family | Address Jaccard | Node Jaccard | Edge Jaccard | Count |
|--------|----------------|--------------|--------------|-------|
| Benign | 0.540 | 0.540 | 0.315 | 279 |
| Locker | 0.424 | 0.424 | 0.193 | 279 |
| Mediyes | 0.646 | 0.646 | 0.367 | 279 |
| Winwebsec | 0.503 | 0.503 | 0.278 | 279 |
| Zbot | 0.090 | 0.090 | 0.051 | 279 |
| Zeroaccess | 0.084 | 0.084 | 0.095 | 279 |

### angr vs radare2

| Family | Address Jaccard | Node Jaccard | Edge Jaccard | Count |
|--------|----------------|--------------|--------------|-------|
| Benign | 0.484 | 0.484 | 0.234 | 279 |
| Locker | 0.417 | 0.417 | 0.173 | 279 |
| Mediyes | 0.615 | 0.615 | 0.287 | 279 |
| Winwebsec | 0.493 | 0.493 | 0.243 | 279 |
| Zbot | 0.092 | 0.092 | 0.045 | 279 |
| Zeroaccess | 0.082 | 0.082 | 0.089 | 279 |

### ghidra vs radare2

| Family | Address Jaccard | Node Jaccard | Edge Jaccard | Count |
|--------|----------------|--------------|--------------|-------|
| Benign | 0.667 | 0.667 | 0.554 | 279 |
| Locker | 0.660 | 0.660 | 0.519 | 279 |
| Mediyes | 0.905 | 0.905 | 0.720 | 279 |
| Winwebsec | 0.823 | 0.823 | 0.618 | 279 |
| Zbot | 0.446 | 0.446 | 0.355 | 279 |
| Zeroaccess | 0.862 | 0.862 | 0.823 | 279 |

## Execution Time

| Tool | Mean Time (s) | Median Time (s) | Failure Rate |
|------|---------------|-----------------|--------------|
| angr | nan | nan | 0.0% |
| ghidra | 10.4 | 7.9 | 1.4% |
| radare2 | nan | nan | 0.0% |

## Recommendation

> Based on the analysis above, the recommended decompiler for this pipeline is: **[TO BE FILLED BASED ON RESULTS]**
