# Decompiler decision matrix

**Winner: ghidra** (rank-stable)

## Weighted scores

| Tool | Score | Rank |
|---|---|---|
| ghidra | 0.7934 | 1 |
| radare2 | 0.6723 | 2 |
| angr | 0.1250 | 3 |

## Normalized criteria (higher = better)

| Criterion | Weight | angr | ghidra | radare2 |
|---|---|---|---|---|
| gnn_f1 | 0.30 | 0.000 | 1.000 | 0.755 |
| baseline_f1 | 0.15 | 0.000 | 1.000 | 0.339 |
| transfer | 0.15 | 0.000 | 0.456 | 1.000 |
| stability | 0.15 | 0.000 | 1.000 | 0.799 |
| failure_rate | 0.10 | 0.500 | 0.500 | 0.500 |
| time | 0.10 | 0.500 | 0.500 | 0.500 |
| richness | 0.05 | 0.500 | 0.500 | 0.500 |

## Sensitivity analysis

- Equal weights → winner: **ghidra**
- ±50% single-weight perturbations that flip the winner: **0 / 14**
- Overall: **rank-stable**
