# O2: Feature Ablation Summary — All 6 Graph Types

## Accuracy by Feature Set

| graph_type   |   Combined (All) |   Spectral Only |   Topological Only |
|:-------------|-----------------:|----------------:|-------------------:|
| angr_cfg     |           0.9331 |          0.7473 |             0.9349 |
| angr_fcg     |           0.9391 |          0.779  |             0.9415 |
| ghidra_cfg   |           0.9528 |          0.8507 |             0.951  |
| ghidra_fcg   |           0.9516 |          0.9104 |             0.9421 |
| radare2_cfg  |           0.9427 |          0.8316 |             0.9469 |
| radare2_fcg  |           0.9385 |          0.9092 |             0.9403 |


## Full Results

| graph_type   | feature_set      |   n_features |   accuracy |   f1_macro |   precision |   recall |
|:-------------|:-----------------|-------------:|-----------:|-----------:|------------:|---------:|
| angr_cfg     | Topological Only |           10 |   0.934891 |   0.934772 |    0.937215 | 0.934913 |
| angr_cfg     | Spectral Only    |           26 |   0.747336 |   0.747669 |    0.751066 | 0.747413 |
| angr_cfg     | Combined (All)   |           36 |   0.933104 |   0.932971 |    0.935724 | 0.933139 |
| angr_fcg     | Topological Only |           10 |   0.941464 |   0.941369 |    0.942898 | 0.941526 |
| angr_fcg     | Spectral Only    |           26 |   0.778992 |   0.780264 |    0.786526 | 0.778972 |
| angr_fcg     | Combined (All)   |           36 |   0.939072 |   0.93877  |    0.93958  | 0.939123 |
| ghidra_cfg   | Topological Only |           10 |   0.951018 |   0.950809 |    0.951695 | 0.951017 |
| ghidra_cfg   | Spectral Only    |           26 |   0.850668 |   0.849253 |    0.851974 | 0.850649 |
| ghidra_cfg   | Combined (All)   |           36 |   0.952811 |   0.952773 |    0.953974 | 0.952814 |
| ghidra_fcg   | Topological Only |           10 |   0.942057 |   0.942029 |    0.943617 | 0.942067 |
| ghidra_fcg   | Spectral Only    |           26 |   0.910407 |   0.910685 |    0.911748 | 0.910433 |
| ghidra_fcg   | Combined (All)   |           36 |   0.951617 |   0.951524 |    0.952209 | 0.951623 |
| radare2_cfg  | Topological Only |           10 |   0.946851 |   0.946534 |    0.947272 | 0.946883 |
| radare2_cfg  | Spectral Only    |           26 |   0.831567 |   0.829831 |    0.833227 | 0.831558 |
| radare2_cfg  | Combined (All)   |           36 |   0.942667 |   0.942549 |    0.943193 | 0.942684 |
| radare2_fcg  | Topological Only |           10 |   0.940277 |   0.940046 |    0.940721 | 0.940314 |
| radare2_fcg  | Spectral Only    |           26 |   0.909204 |   0.90883  |    0.910096 | 0.909167 |
| radare2_fcg  | Combined (All)   |           36 |   0.938484 |   0.938235 |    0.939062 | 0.938539 |