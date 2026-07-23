# Webapp heuristic rules audit (§5 external alignment)

Each hard-coded rule in webapp/backend/app.py::_heuristic_classify, measured on train-split cluster representatives of the webapp's own extraction tool (radare2). family_frac / rest_frac = fraction of that family / of all other binaries the rule fires on.

## radare2 / cfg

| family | rule | family_frac | rest_frac | verdict |
|---|---|---|---|---|
| Benign | num_nodes > 200 and density > 0.005 | 0.015 | 0.015 | refuted |
| Benign | clustering_coefficient > 0.1 | 1 | 0.786 | refined |
| Benign | num_nodes > 500 | 0.754 | 0.591 | refined |
| Zeroaccess | max_degree > 50 and num_nodes < 200  ("dense star") | 0 | 0 | refuted |
| Zeroaccess | density > 0.1 and num_nodes < 100 | 0 | 0.003 | refuted |
| Zbot | betweenness > 0.05 and 50 < num_nodes < 300  ("C&C hub") | 0 | 0.002 | refuted |
| Zbot | num_cycles > 20 and num_nodes < 250 | 0.383 | 0.035 | confirmed |
| Locker | num_nodes < 80 and num_edges < 100 | 0.031 | 0.094 | refuted |
| Locker | num_connected_components <= 3 and num_nodes < 100 | 0.031 | 0 | refuted |
| Winwebsec | 100 < num_nodes < 400 and avg_degree > 3 | 0 | 0.027 | refuted |
| Winwebsec | clustering_coefficient > 0.05 and density < 0.05 | 0.821 | 0.928 | refuted |
| Mediyes | 50 < num_nodes < 250 and 0.01 < density < 0.08 | 0.042 | 0.055 | refuted |
| Mediyes | num_cycles > 10 and betweenness < 0.03 | 1 | 0.919 | refined |

## radare2 / fcg

| family | rule | family_frac | rest_frac | verdict |
|---|---|---|---|---|
| Benign | num_nodes > 200 and density > 0.005 | 0.262 | 0.059 | refined |
| Benign | clustering_coefficient > 0.1 | 0.313 | 0.214 | refined |
| Benign | num_nodes > 500 | 0.149 | 0.108 | refined |
| Zeroaccess | max_degree > 50 and num_nodes < 200  ("dense star") | 0 | 0.008 | refuted |
| Zeroaccess | density > 0.1 and num_nodes < 100 | 0 | 0.053 | refuted |
| Zbot | betweenness > 0.05 and 50 < num_nodes < 300  ("C&C hub") | 0 | 0.018 | refuted |
| Zbot | num_cycles > 20 and num_nodes < 250 | 0.019 | 0.324 | refuted |
| Locker | num_nodes < 80 and num_edges < 100 | 0.439 | 0.427 | refined |
| Locker | num_connected_components <= 3 and num_nodes < 100 | 0.469 | 0.487 | refuted |
| Winwebsec | 100 < num_nodes < 400 and avg_degree > 3 | 0.472 | 0.15 | confirmed |
| Winwebsec | clustering_coefficient > 0.05 and density < 0.05 | 0.604 | 0.584 | refined |
| Mediyes | 50 < num_nodes < 250 and 0.01 < density < 0.08 | 0 | 0.379 | refuted |
| Mediyes | num_cycles > 10 and betweenness < 0.03 | 0.975 | 0.59 | refined |
