# Binary GNN Classification Results

**Task:** Benign (0) vs Malware (1)  |  **Dataset:** 1800 graphs (831 Benign / 969 Malware)

## All Configurations (sorted by AUC-ROC)

| Model | Tool | Graph | Accuracy | F1 | Precision | Recall | AUC-ROC | Config |
|-------|------|-------|----------|----|-----------|--------|---------|--------|
| GIN | angr | FCG | 0.9593 | 0.9649 | 0.9869 | 0.9437 | 0.9943 | h=128, l=3 |
| GIN | radare2 | FCG | 0.9222 | 0.9320 | 0.9664 | 0.9000 | 0.9870 | h=128, l=3 |
| GIN | ghidra | FCG | 0.9444 | 0.9515 | 0.9866 | 0.9187 | 0.9801 | h=128, l=3 |
| GCN | ghidra | FCG | 0.8667 | 0.8800 | 0.9429 | 0.8250 | 0.9336 | h=128, l=3 |
| GCN | angr | FCG | 0.8556 | 0.8738 | 0.9060 | 0.8438 | 0.9332 | h=128, l=3 |
| GCN | radare2 | FCG | 0.8630 | 0.8847 | 0.8820 | 0.8875 | 0.9218 | h=128, l=3 |

## GCN Results

| Tool | Graph | Accuracy | F1 | Precision | Recall | AUC-ROC | Config |
|------|-------|----------|----|-----------|--------|---------|--------|
| ghidra | FCG | 0.8667 | 0.8800 | 0.9429 | 0.8250 | 0.9336 | h=128, l=3 |
| angr | FCG | 0.8556 | 0.8738 | 0.9060 | 0.8438 | 0.9332 | h=128, l=3 |
| radare2 | FCG | 0.8630 | 0.8847 | 0.8820 | 0.8875 | 0.9218 | h=128, l=3 |

## GIN Results

| Tool | Graph | Accuracy | F1 | Precision | Recall | AUC-ROC | Config |
|------|-------|----------|----|-----------|--------|---------|--------|
| angr | FCG | 0.9593 | 0.9649 | 0.9869 | 0.9437 | 0.9943 | h=128, l=3 |
| radare2 | FCG | 0.9222 | 0.9320 | 0.9664 | 0.9000 | 0.9870 | h=128, l=3 |
| ghidra | FCG | 0.9444 | 0.9515 | 0.9866 | 0.9187 | 0.9801 | h=128, l=3 |

## Verdict

- **Best GCN:** `ghidra` / `FCG`  → AUC-ROC=0.9336, Acc=0.8667
- **Best GIN:** `angr` / `FCG`  → AUC-ROC=0.9943, Acc=0.9593
- **Overall best model:** GIN + `angr` / `FCG`  → AUC-ROC=0.9943, Acc=0.9593
- **Best decompiler:** `angr` (avg AUC-ROC=0.9638 across all graph types)
- **Best graph type:** `FCG` (avg AUC-ROC=0.9583)
