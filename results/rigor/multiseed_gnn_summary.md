# Multi-seed GNN results (mean ± std over seeds)

| Model | Tool | Graph | n | F1 full (mean±std) | F1 dedup | Acc full |
|---|---|---|---|---|---|---|
| GCN | angr | cfg | 5 | 0.469±0.074 | 0.469±0.074 | 0.500±0.061 |
| GCN | angr | fcg | 5 | 0.726±0.022 | 0.726±0.022 | 0.733±0.020 |
| GCN | ghidra | cfg | 5 | 0.740±0.068 | 0.740±0.068 | 0.762±0.067 |
| GCN | ghidra | fcg | 5 | 0.795±0.038 | 0.795±0.038 | 0.804±0.035 |
| GCN | radare2 | cfg | 5 | 0.686±0.021 | 0.686±0.021 | 0.717±0.016 |
| GCN | radare2 | fcg | 5 | 0.702±0.042 | 0.702±0.042 | 0.727±0.035 |
| GIN | angr | cfg | 5 | 0.751±0.069 | 0.751±0.069 | 0.760±0.068 |
| GIN | angr | fcg | 5 | 0.843±0.027 | 0.843±0.027 | 0.845±0.027 |
| GIN | ghidra | cfg | 5 | 0.863±0.033 | 0.863±0.033 | 0.869±0.033 |
| GIN | ghidra | fcg | 5 | 0.907±0.018 | 0.907±0.018 | 0.907±0.017 |
| GIN | radare2 | cfg | 5 | 0.878±0.025 | 0.878±0.025 | 0.883±0.022 |
| GIN | radare2 | fcg | 5 | 0.853±0.020 | 0.853±0.020 | 0.858±0.018 |

## Hyperparameter provenance

- **GCN**: hidden=256, layers=4, lr=0.001, weight_decay=0.0001 — {"hidden_channels": "tuned", "lr": "tuned", "num_layers": "tuned", "weight_decay": "default"} (tuned config applied)
- **GIN**: hidden=128, layers=3, lr=0.001, weight_decay=0.0001 — {"hidden_channels": "tuned", "lr": "tuned", "num_layers": "tuned", "weight_decay": "default"} (tuned config applied)