# O1: Decompiler Stability Report

**Binaries analyzed:** 5

## Per-Tool Summary

| Tool | Avg Nodes | Avg Edges | Avg Density | Avg Degree |
|------|-----------|-----------|-------------|------------|
| angr | 438 | 605 | 0.0053 | 2.76 |
| ghidra | 120 | 268 | 0.0252 | 4.21 |
| radare2 | 87 | 163 | 0.0242 | 3.17 |

## Pairwise Similarity

| Pair | Mean Node Jaccard | Mean Edge Jaccard | Mean Node Diff | Mean Edge Diff |
|------|-------------------|-------------------|----------------|----------------|
| angr vs ghidra | 0.145 | 0.085 | 318 | 336 |
| angr vs radare2 | 0.000 | 0.000 | 351 | 441 |
| ghidra vs radare2 | 0.000 | 0.000 | 33 | 105 |

## Execution Time

| Tool | Mean Time (s) | Median Time (s) | Failure Rate |
|------|---------------|-----------------|--------------|
| angr | 7.3 | 5.3 | 0.0% |
| ghidra | 32.9 | 31.9 | 0.0% |
| radare2 | 0.8 | 0.3 | 0.0% |

## Recommendation

> Based on the analysis above, the recommended decompiler for this pipeline is: **[TO BE FILLED BASED ON RESULTS]**
