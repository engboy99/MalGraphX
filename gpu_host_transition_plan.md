# Transition to GPU Host Machine

> **For the Antigravity Agent running on the Host Machine:** 
> Read this document to get immediately up to speed on the project state and the exact next steps for the thesis experiment.

---

## 1. Project State Summary

The heavy lifting for data extraction was completed in the VM sandbox environment. We have successfully extracted structural graphs from malware binaries using three different decompilers.

**Data Ready for ML:**
* **Dataset:** 1,975 balanced PE malware binaries (Benign + 5 Malware families).
* **Graph Representations:** Function Call Graphs (FCG) and Control Flow Graphs (CFG).
* **Decompilers Used:** Angr, Ghidra, Radare2.
* **Extraction Success:**
  * Angr FCG: 9,698 / CFG: 1,926
  * Radare2 FCG: 9,747 / CFG: 1,973
  * Ghidra FCG: 1,975 / CFG: 1,944

**Code Infrastructure Ready:**
* `src/models/malware_graph_dataset.py`: PyTorch Geometric custom dataset loader that converts `.pkl` NetworkX graphs into `Data` objects with 5 topological node features.
* `src/models/train.py`: GNN training loop (GCN and GIN) with early stopping, dynamic loading, and checkpointing.
* `src/models/decompiler_impact_experiment.py`: Orchestration script to run the full 3 decompilers × 2 graph types experiment matrix.

---

## 2. Pre-Requisites (Data Transfer)

Before continuing, the user must transfer the following from the VM to the Host Machine workspace:

1. **The Codebase:** The entire `malware-static-analysis` repository.
2. **Processed Data:** The `data/processed/` directory. This is critical as it contains:
   * `balanced_manifest.txt`
   * `batch_results_fcg.csv`
   * All 6 graph folders:
     * `angr_fcg_graphs/`
     * `angr_cfg_graphs/`
     * `radare2_fcg_graphs/`
     * `radare2_cfg_graphs/`
     * `ghidra_fcg_graphs/`
     * `ghidra_cfg_graphs/`

*(Note: The raw binaries in `data/raw/` are no longer strictly necessary unless further graph extraction is needed).*

---

## 3. Immediate Next Steps for Host Agent

Once the repository and data are on the host machine (which has the RTX 5090 GPU), execute the following tasks:

### Task 1: Run the Decompiler Impact Experiment Matrix (RQ1 & RQ2)
Run the script to train the GNN models across all combinations. This will leverage CUDA to drastically speed up the training that was too slow on the VM's CPU.

```bash
conda activate malware-analysis
python src/models/decompiler_impact_experiment.py --epochs 100 --batch-size 64
```
* **Goal:** This will output a JSON file and a Markdown matrix (`results/classification_report/decompiler_impact_matrix.md`) comparing the downstream ML accuracy of Angr vs Ghidra vs Radare2, and FCG vs CFG.

### Task 2: Model Evaluation
Once the matrix is complete and the best performing models are saved in `models/checkpoints/`:
* Update/Refactor `src/models/evaluate.py` to generate Confusion Matrices and ROC curves using the new `malware_graph_dataset.py` instead of the old MalNet-Tiny dataset.
* Run statistical significance tests (paired t-test or Wilcoxon) to prove if one decompiler's accuracy advantage is statistically significant.

### Task 3: Complete Phase 2 Stability Checks
* Run the intra-tool determinism test. This involves running `batch_runner.py` with `--runs 3` on a small subset (e.g., 50 binaries) to verify that the same decompiler produces the exact same graph structure across multiple runs.

### Task 4: Move to Explainability (Phase 5)
* Implement GNNExplainer to visualize *why* the GNN made its classifications. Extract the most important structural subgraphs for specific malware families.
