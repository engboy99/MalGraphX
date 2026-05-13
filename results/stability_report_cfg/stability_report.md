# O1: Decompiler Stability Report (CFG)

**Binaries analyzed:** 1800

**Graph type:** CFG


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
| angr | 7853 | 11008 | 0.0009 | 2.81 |
| ghidra | 4089 | 6875 | 0.0050 | 3.17 |
| radare2 | 3283 | 4510 | 0.0030 | 2.59 |

## Pairwise Similarity (Inter-tool)

| Pair | Addr Jaccard | Degree EMD ↓ | Spectral Dist ↓ | Motif Cosine ↑ | Node Diff |
|------|-------------|-------------|----------------|---------------|-----------|
| angr vs ghidra | 0.000 | 0.58 | 0.0142 | 0.923 | 3764 |
| angr vs radare2 | 0.437 | 0.62 | 0.0159 | 0.906 | 4570 |
| ghidra vs radare2 | 0.000 | 0.64 | 0.0153 | 0.964 | 857 |

## Per-Family Pairwise Similarity


### angr vs ghidra

| Family | Address Jaccard | Node Jaccard | Edge Jaccard | Count |
|--------|----------------|--------------|--------------|-------|
| Benign | 0.000 | 0.000 | 0.000 | 831 |
| Locker | 0.000 | 0.000 | 0.000 | 146 |
| Mediyes | 0.000 | 0.000 | 0.000 | 331 |
| Winwebsec | 0.000 | 0.000 | 0.000 | 167 |
| Zbot | 0.000 | 0.000 | 0.000 | 159 |
| Zeroaccess | 0.000 | 0.000 | 0.000 | 166 |

### angr vs radare2

| Family | Address Jaccard | Node Jaccard | Edge Jaccard | Count |
|--------|----------------|--------------|--------------|-------|
| Benign | 0.478 | 0.478 | 0.233 | 831 |
| Locker | 0.442 | 0.442 | 0.179 | 146 |
| Mediyes | 0.600 | 0.600 | 0.272 | 331 |
| Winwebsec | 0.536 | 0.536 | 0.266 | 167 |
| Zbot | 0.129 | 0.129 | 0.061 | 159 |
| Zeroaccess | 0.099 | 0.099 | 0.100 | 166 |

### ghidra vs radare2

| Family | Address Jaccard | Node Jaccard | Edge Jaccard | Count |
|--------|----------------|--------------|--------------|-------|
| Benign | 0.000 | 0.000 | 0.000 | 831 |
| Locker | 0.000 | 0.000 | 0.000 | 146 |
| Mediyes | 0.000 | 0.000 | 0.000 | 331 |
| Winwebsec | 0.000 | 0.000 | 0.000 | 167 |
| Zbot | 0.000 | 0.000 | 0.000 | 159 |
| Zeroaccess | 0.000 | 0.000 | 0.000 | 166 |

## Execution Time

| Tool | Mean Time (s) | Median Time (s) | Failure Rate |
|------|---------------|-----------------|--------------|
| angr | 14.6 | 3.7 | 3.4% |
| ghidra | 20.6 | 13.1 | 1.2% |
| radare2 | 0.8 | 0.4 | 0.1% |

## Recommendation

> Based on the analysis above, the recommended decompiler for this pipeline is: **[TO BE FILLED BASED ON RESULTS]**
