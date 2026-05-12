# O1: Decompiler Stability Report (CFG)

**Binaries analyzed:** 289

**Graph type:** CFG


## Per-Tool Summary

| Tool | Avg Nodes | Avg Edges | Avg Density | Avg Degree |
|------|-----------|-----------|-------------|------------|
| angr | 6767 | 7874 | 0.0185 | 2.53 |
| ghidra | 2335 | 3916 | 0.0181 | 3.09 |
| radare2 | 1952 | 2661 | 0.0052 | 2.49 |

## Pairwise Similarity (Inter-tool)

| Pair | Addr Jaccard | Degree EMD ↓ | Spectral Dist ↓ | Motif Cosine ↑ | Node Diff |
|------|-------------|-------------|----------------|---------------|-----------|
| angr vs ghidra | 0.000 | 0.76 | 0.0268 | 0.870 | 4443 |
| angr vs radare2 | 0.372 | 0.72 | 0.0163 | 0.856 | 4822 |
| ghidra vs radare2 | 0.000 | 0.67 | 0.0237 | 0.949 | 454 |

## Per-Family Pairwise Similarity


### angr vs ghidra

| Family | Address Jaccard | Node Jaccard | Edge Jaccard | Count |
|--------|----------------|--------------|--------------|-------|
| Unknown | 0.000 | 0.000 | 0.000 | 289 |

### angr vs radare2

| Family | Address Jaccard | Node Jaccard | Edge Jaccard | Count |
|--------|----------------|--------------|--------------|-------|
| Unknown | 0.372 | 0.372 | 0.178 | 289 |

### ghidra vs radare2

| Family | Address Jaccard | Node Jaccard | Edge Jaccard | Count |
|--------|----------------|--------------|--------------|-------|
| Unknown | 0.000 | 0.000 | 0.000 | 289 |

## Intra-tool Consistency (Repeated Runs)

| Tool | Mean Node Jaccard | Mean Edge Jaccard | Mean Node Diff | Mean Edge Diff |
|------|-------------------|-------------------|----------------|----------------|
| angr | 1.000 | 1.000 | 0 | 0 |
| ghidra | 1.000 | 1.000 | 0 | 0 |
| radare2 | 1.000 | 1.000 | 0 | 0 |

## Execution Time

| Tool | Mean Time (s) | Median Time (s) | Failure Rate |
|------|---------------|-----------------|--------------|
| angr | 18.0 | 3.3 | 3.3% |
| ghidra | 15.7 | 10.8 | 1.0% |
| radare2 | 0.5 | 0.3 | 0.0% |

## Recommendation

> Based on the analysis above, the recommended decompiler for this pipeline is: **[TO BE FILLED BASED ON RESULTS]**
