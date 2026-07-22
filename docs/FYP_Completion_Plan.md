# FYP Completion Plan
## Static Analysis of Malware Binary Files — All Supervisor Requirements

> **Extended by [`Final_Evaluation_Master_Plan.md`](Final_Evaluation_Master_Plan.md)** — the one-month master plan covering the balanced dataset expansion, the panel-requested zero-day identification track, and the final-evaluation demo. Phases A–F below remain the base work it builds on.

**Supervisor:** Dr. Kaveen Liyanage (kaveen.l@eie.ruh.ac.lk)
**Date:** 2026-07-01

---

## Supervisor Requirements Status

| # | Requirement | Status |
|---|-------------|--------|
| O1 | Explore decompilers & graph generators to identify stability issues | ✅ DONE |
| O2 | Explore data structure representations to improve ML performance | ✅ DONE |
| O3 | Train different ML models to classify malware types | ⚠️ PARTIAL |
| O4 | Identify unique data structures associated with specific malware types | ❌ TODO |
| O5 | Create UI to analyze a binary file and generate a report | ⚠️ PARTIAL |

---

## What Is Already Done

### O1 — Decompiler Stability ✅
- Three decompilers compared: **angr, Ghidra, radare2**
- Both CFG and FCG graph types evaluated
- All results in `results/stability_report_cfg/` and `results/stability_report_fcg/`
- Key finding: all 3 decompilers are 100% deterministic (Jaccard similarity = 1.0); Ghidra + radare2 most structurally similar

### O2 — Graph Representation Methods ✅
- CFG (Control Flow Graph) and FCG (Function Call Graph) extracted from all 1800 PE binaries
- 36-feature matrix computed per graph (10 topological + 26 spectral features)
- All results in `results/feature_report_pe/` — feature importance plots, correlation heatmaps, violin distributions, ablation studies
- All 6 graph types covered: angr/ghidra/radare2 × cfg/fcg

### O3 — Traditional ML (Partial) ✅
- Random Forest, SVM, XGBoost evaluated with 5-fold StratifiedKFold
- Best result: **XGBoost 95.94% accuracy** (radare2_cfg)
- Confusion matrices and ROC curves in `results/evaluation/`
- Evaluation report in `results/evaluation/evaluation_report.md`

### Binary GNN Classification (Supplementary) ✅
- GCN + GIN trained for Benign vs Malware (binary) on FCG graphs
- Best result: **GIN + angr + FCG → 95.93% accuracy, AUC = 0.9943**
- Report: `results/binary_gnn_results/FCG_GNN_Binary_Classification_Report.md`

### O5 — Web App (Partial) ⚠️
- Backend exists: `webapp/backend/app.py` with `/api/analyze` endpoint
- Uses radare2 to extract FCG → classify → return result
- Needs: per-family probabilities + graph statistics added to response

---

## What Needs To Be Done

---

## Phase A — Fix 6-Class GNN Results

**Problem:** GIN 6-class checkpoints are stale — trained before `global_add_pool → global_mean_pool` fix. GIN results are near-random (0.39–0.63). `gnn_models.py` is already fixed; checkpoints just need retraining.

**Action:** Re-train GIN for 6-class family classification (6 runs):

```bash
conda activate malware-analysis

# FCG runs (faster — small graphs)
python src/models/train.py --model GIN --tool angr --graph-type fcg \
  --processed-dir data/common_graphs \
  --manifest data/common_graphs/common_manifest_labeled.txt \
  --epochs 100 --patience 20 --hidden-channels 128 --num-layers 3

python src/models/train.py --model GIN --tool ghidra --graph-type fcg \
  --processed-dir data/common_graphs \
  --manifest data/common_graphs/common_manifest_labeled.txt \
  --epochs 100 --patience 20 --hidden-channels 128 --num-layers 3

python src/models/train.py --model GIN --tool radare2 --graph-type fcg \
  --processed-dir data/common_graphs \
  --manifest data/common_graphs/common_manifest_labeled.txt \
  --epochs 100 --patience 20 --hidden-channels 128 --num-layers 3

# CFG runs (slower — larger graphs, run on HPC if possible)
python src/models/train.py --model GIN --tool ghidra --graph-type cfg ...
python src/models/train.py --model GIN --tool radare2 --graph-type cfg ...
# Skip angr_cfg — graphs avg 7,853 nodes, impractical on CPU
```

**Then regenerate evaluation output:**
```bash
python src/models/evaluate.py --skip-baselines
```

**Expected output:** Updated confusion matrices + ROC curves for GIN in `results/evaluation/`; updated `evaluation_report.md`. GIN FCG should reach ~85–92%.

---

## Phase B — Unique Data Structures Analysis (O4)

This is the only supervisor requirement with zero existing output. Three complementary analyses:

---

### B1 — Per-Family Graph Statistics

**Script to create:** `scripts/graph_stats_per_family.py`

**What it does:**
- Load all 1800 PKLs from `data/common_graphs/ghidra_fcg_graphs/` (also run for radare2_fcg)
- Group samples by family using `data/common_graphs/common_manifest_labeled.txt`
- Compute per-graph structural metrics:

| Metric | What it reveals |
|--------|----------------|
| `num_nodes` | Binary size proxy |
| `num_edges` | Call complexity |
| `graph_density` | How tightly connected the FCG is |
| `avg_in_degree` | Average function fan-in |
| `avg_out_degree` | Average function fan-out |
| `leaf_node_ratio` | Proportion of functions with no outgoing calls (stubs/payloads) |
| `avg_clustering_coeff` | Local grouping of function calls |
| `num_components` | Graph fragmentation |
| `largest_component_ratio` | Fraction of graph in main component |

- Run **Kruskal-Wallis H-test** (scipy.stats) for each metric across 6 families → report p-values
- **Output files** → `results/unique_structures/`:
  - `per_family_stats_raw.csv` — one row per binary
  - `family_stats_summary.csv` — mean ± std per family per metric
  - `boxplot_{metric}.png` — box plot per metric (6 families)
  - `graph_stats_report.md` — summary table with p-values

**Key finding this answers:** e.g., "Zeroaccess has significantly higher graph density (p < 0.001) than all other families; Zbot has the highest leaf_node_ratio (p < 0.01), indicating payload-stub structure."

---

### B2 — t-SNE Embedding Visualization

**Script to create:** `scripts/tsne_embeddings.py`

**What it does:**
- Load best trained 6-class GIN checkpoint (e.g., `models/checkpoints/best_gin_ghidra_fcg.pt`)
- Load GIN model; hook output **before** the final classification layer to extract 128-dim graph embeddings
- Run inference on the full test set → collect (embedding, true_family_label) pairs
- Run t-SNE (sklearn, n_components=2, perplexity=30)
- Scatter plot: 6 colors (one per family), with legend
- **Output:** `results/unique_structures/tsne_family_embeddings.png`

**Key finding this answers:** If each family forms a distinct, compact cluster in the 2D t-SNE space, it visually proves the GNN has learned unique structural representations per malware type — directly satisfying O4.

---

### B3 — GNNExplainer Subgraph Signatures

**Script to create:** `scripts/gnn_explainer.py`

**What it does:**
- Use PyG's built-in `GNNExplainer` (`from torch_geometric.explain import Explainer, GNNExplainer`)
- Load best trained 6-class GIN model (ghidra_fcg after Phase A)
- For each of the 5 malware families: select 3 representative test samples (closest to family mean embedding)
- Run explainer → get node importance mask + edge importance mask
- Extract top-10 highest-importance edges as the "structural signature subgraph"
- Visualize each subgraph (matplotlib + networkx), node sizes proportional to importance score
- **Output files** → `results/unique_structures/explainer/`:
  - `subgraph_{family}.png` × 5 families
  - `avg_node_importance_per_family.csv` — which structural role (hub, leaf, bridge) dominates per family
  - `explainer_report.md` — written description of each family's structural signature

**Key finding this answers:** "Winwebsec predictions are driven by dense hub clusters with high out-degree; Zeroaccess predictions are driven by isolated high-fan-out dispatcher nodes" — this directly answers *which* data structures are unique to each type.

---

## Phase C — Decompiler Impact Matrix

**Script to create:** `scripts/decompiler_impact_matrix.py`

**What it does:**
- Read existing `results/evaluation/all_evaluation_results.csv` (no new training needed)
- Build 3×2 heatmap (rows = angr/ghidra/radare2, cols = cfg/fcg) showing best model accuracy per graph type
- Build separate heatmaps for RF, XGBoost, GCN, GIN
- **Output:** `results/unique_structures/decompiler_impact_heatmap.png`

This ties O1 (stability) and O3 (classification) together — showing not just which decompiler is stable, but which produces the most discriminative graphs for ML.

---

## Phase D — Web App Completion (O5)

**File to modify:** `webapp/backend/app.py` (around `/api/analyze` endpoint, line 482+)

**What to add to the response JSON:**
```json
{
  "predicted_family": "Zeroaccess",
  "confidence": 0.94,
  "probabilities": {
    "Benign": 0.01, "Locker": 0.02, "Mediyes": 0.01,
    "Winwebsec": 0.01, "Zbot": 0.01, "Zeroaccess": 0.94
  },
  "risk_level": "HIGH",
  "graph_stats": {
    "num_nodes": 142, "num_edges": 187, "density": 0.0093
  },
  "graph_type": "FCG",
  "decompiler": "radare2"
}
```

**Also verify:**
- Upload a benign .exe (e.g., `notepad.exe`) → expect `predicted_family: Benign`, `risk_level: LOW`
- Upload a known malware sample → expect correct family, `risk_level: HIGH`
- Frontend displays family name, confidence bar, graph stats

No architecture changes needed — the inference pipeline already exists.

---

## Phase E — Final Comprehensive Research Document

**File to create:** `docs/FYP_Final_Report.md`

| Section | Content | Source |
|---------|---------|--------|
| Abstract | 150-word summary of methods + key results | — |
| 1. Introduction | Problem, motivation, supervisor requirements | — |
| 2. Dataset | 1800 PE binaries, 6 families, 3 decompilers × 2 graphs | `common_manifest_labeled.txt` |
| 3. O1 Stability | Decompiler comparison methodology + findings | `results/stability_report_cfg/fcg/stability_report.md` |
| 4. O2 Representations | CFG vs FCG, 36 features, feature importance | `results/feature_report_pe/feature_report_*.md` |
| 5. O3 Classification | Traditional ML table + GNN table + binary GNN | `results/evaluation/evaluation_report.md` |
| 6. O4 Unique Structures | Graph stats + t-SNE clusters + GNNExplainer signatures | Phase B outputs |
| 7. O5 Web Prototype | Architecture + demo screenshot + example report | `webapp/` |
| 8. Discussion | CFG vs FCG trade-off; decompiler recommendation; limitations | — |
| 9. Conclusions | All 5 requirements addressed + future work | — |
| 10. References | BODMAS, DikeDataset, GIN paper, stability papers | — |

---

## Phase F — Research Rigor Upgrades (Recommended)

Phases A–E complete the supervisor requirements. Phase F is what lifts the work from
"solid FYP" to "research-grade": the gaps below are about *rigor of evidence*, not
missing features. Ordered by value-per-effort.

### Tier 1 — Cheap fixes that harden the science (do before submission)

#### F1 — Multi-seed GNN results (variance, not single numbers)

**Problem:** GNN results come from a single train/test split. One seed's 95.93% is
fragile evidence, and the asymmetry with the baselines (which use 5-fold CV) will be
noticed by examiners.

**Action:** Re-run each reported GNN config with 3–5 random seeds; report **mean ± std**
for every headline number. Costs only compute — add a `--seed` sweep around existing
`train.py` calls (script: `scripts/run_multiseed_gnn.py`).

**Output:** `results/rigor/multiseed_gnn_results.csv` + updated tables in the final report.

#### F2 — Near-duplicate / leakage check

**Problem:** Malware corpora are full of repacked variants of the same binary. If
near-identical samples land in both train and test, the 95%+ numbers are partly inflated.

**Action** (script: `scripts/dedup_check.py`):
- Compute a **Weisfeiler-Lehman graph hash** per FCG (`networkx.weisfeiler_lehman_graph_hash`)
- Count exact-duplicate graphs within and across the train/test split
- Re-evaluate the best model on a deduplicated split; report both numbers

**Key point:** even if accuracy drops after dedup, *showing the check was done* is worth
more than the higher number. Report honestly.

**Output:** `results/rigor/dedup_report.md` — duplicate counts + before/after accuracy.

#### F3 — Non-graph baseline

**Problem:** Every current model uses graphs, so the project can claim graphs *work*
but not that they *help*.

**Action:** Add one trivial baseline — PE-level features (file size, entropy, section
count, import count) into the same RF/XGBoost harness, same manifest, same folds.
If graph features beat it, the central premise is proven; if not, that is an honest
and interesting finding.

**Output:** one extra row per graph-type table in `results/evaluation/`.

#### F4 — Statistical significance of model/decompiler comparisons

**Problem:** Differences like XGBoost 95.94% (radare2_cfg) vs 95.39% (ghidra_fcg) may
not be significant; the report currently implies rankings it cannot support.

**Action:** McNemar's test (or paired t-test across folds) for the key comparisons:
best model per graph type, and best graph type per model. State explicitly when
differences are **not** significant — "decompiler choice does not significantly affect
accuracy, but does affect extraction success rate and speed" is itself a strong finding.

**Output:** `results/rigor/significance_tests.md`.

### Tier 2 — Experiments that make the research distinctive

#### F5 — Cross-decompiler generalization matrix ⭐ highest value

**Idea:** Train on one decompiler's graphs, test on another's (all 3×3 pairings, FCG).
This directly connects O1 (stability) to O3 (classification): if a model transfers
across decompilers, the learned structures are real malware properties, not decompiler
artifacts. **No project with a single decompiler can run this experiment** — it is the
one this project is uniquely positioned to do, and needs no new infrastructure (all six
graph sets share the same manifest).

**Script to create:** `scripts/cross_decompiler_eval.py` — load checkpoint trained on
tool A, evaluate on tool B's graphs for the same manifest samples.

**Output:** `results/rigor/cross_decompiler_matrix.png` (3×3 heatmap) + summary table.

#### F6 — Obfuscation-robustness test (validates the topology-only claim) ⭐

**Problem:** The claim that topology-only node features are obfuscation-resistant
(vs Gao et al.'s text embeddings) is currently a *hypothesis*, stated but never tested.

**Action:**
- Pack a subset (~50–100) of test binaries with **UPX**
- Re-extract FCGs (radare2 — fastest), re-run inference with existing checkpoints
- Report accuracy on packed vs unpacked versions of the same samples
- Optionally contrast with an import/string-feature baseline to show it degrades more

**Output:** `results/rigor/obfuscation_robustness.md`. ~1–2 days total; the whole
extraction pipeline already exists.

#### F7 — Node-feature ablation

**Action:** Add one middle option between the current 5 topology features and Gao
et al.'s 384-dim text embeddings — e.g. API/import names on FCG nodes or
opcode-category histograms on CFG blocks — and quantify the accuracy-vs-robustness
trade-off. Turns a design decision into an experiment.

**Output:** ablation table in the final report.

### Tier 3 — Stretch goals (only if time allows)

- **F8 — Modern dataset validation:** current families are ~2013-era (Malicia).
  BODMAS request already drafted (`docs/bodmas_access_request.md`); even a small
  held-out evaluation on newer samples answers the inevitable "does this work on
  modern malware?" question. Frame dataset age as a limitation regardless.
- **F9 — Validate explanations, don't just show them:** when running Phase B3, report
  **fidelity/sparsity metrics** (PyG's `Explainer` supports these), not only subgraph
  pictures. "The top-10-edge subgraph alone retains 80% of prediction confidence" is
  evidence; a picture is an illustration.
- **F10 — Workshop paper:** with Tier 1 + one Tier 2 item done, the work is plausibly
  submittable (IEEE regional conference / security workshop). Framing: *"How does
  decompiler choice affect graph-based malware classification?"* — a question with no
  good published answer; use the Gao et al. differentiation table below as the skeleton.

**Recommended Phase F priority if only 2–3 extra days exist:**
F1 (multi-seed) → F2 (dedup) → F5 (cross-decompiler) → F6 (UPX robustness).
F5 and F6 are the two that transform "we built a pipeline and got 95%" into
"we answered a research question."

---

## Execution Timeline

| Phase | Task | Est. Compute | Est. Coding | When |
|-------|------|-------------|-------------|------|
| A | Re-train GIN 6-class (6 runs) | 6–12 hrs | 0 (run existing train.py) | Overnight / HPC |
| A | Re-run evaluate.py | 30 min | 0 | After training |
| B1 | graph_stats_per_family.py | 20 min | 2 hrs | Today |
| B2 | tsne_embeddings.py | 15 min | 1 hr | Today |
| B3 | gnn_explainer.py | 1 hr | 3 hrs | Tomorrow |
| C | decompiler_impact_matrix.py | instant | 1 hr | Today |
| D | Fix /api/analyze response | 30 min | 2 hrs | Tomorrow |
| E | FYP_Final_Report.md | — | 4 hrs | After all results |
| F1 | Multi-seed GNN reruns | 6–12 hrs | 1 hr | Overnight, with Phase A |
| F2 | Dedup / leakage check | 30 min | 2 hrs | Any time |
| F3 | Non-graph baseline | 20 min | 2 hrs | Any time |
| F4 | Significance tests | instant | 1–2 hrs | After F1 |
| F5 | Cross-decompiler matrix | 1 hr | 2–3 hrs | After Phase A |
| F6 | UPX robustness test | 2–4 hrs | 3–4 hrs | If time allows |

**Total remaining:** ~2–3 focused days for Phases A–E; +2–3 days for Phase F Tiers 1–2

---

## Output Files Summary

| File | Addresses |
|------|-----------|
| `results/evaluation/evaluation_report.md` (updated) | O3 |
| `results/unique_structures/family_stats_summary.csv` | O4 |
| `results/unique_structures/boxplot_{metric}.png` × 9 | O4 |
| `results/unique_structures/tsne_family_embeddings.png` | O4 |
| `results/unique_structures/explainer/subgraph_{family}.png` × 5 | O4 |
| `results/unique_structures/decompiler_impact_heatmap.png` | O1+O3 |
| `docs/FYP_Final_Report.md` | All 5 |
| `results/rigor/multiseed_gnn_results.csv` | F1 — result robustness |
| `results/rigor/dedup_report.md` | F2 — leakage check |
| `results/rigor/significance_tests.md` | F4 — honest rankings |
| `results/rigor/cross_decompiler_matrix.png` | F5 — O1↔O3 link |
| `results/rigor/obfuscation_robustness.md` | F6 — validates topology-only claim |

---

## Key Design Decisions (Do Not Change)

- **5 families is sufficient** for O4 — quality of analysis matters more than quantity; 146 samples/family is well above the threshold for statistical significance
- **FCG is the primary graph** for O4 analysis — smaller, interpretable, sufficient signal proven by binary GNN results
- **ghidra_fcg** is the recommended decompiler+graph for O4 analysis — well-supported, GUI-accessible, high stability
- **Topology-only node features** (5 features: in/out degree, total degree, clustering, is_leaf) are retained — makes approach obfuscation-resistant and decompiler-agnostic; explicitly different from Gao et al. (2022) who used MiniLM text embeddings
- **Do not retrain GCN** — existing 6-class GCN checkpoints are valid (GCN used mean pooling all along)
- **Do not attempt angr_cfg GNN** — graphs average 7,853 nodes, impractical on CPU; cite as limitation

---

## Related Work Differentiation (vs Gao et al. 2022, IEEE Access)

The paper "Malware Detection by CFG Level Representation Learning with GIN" (Gao et al.) covers similar ground. Your project differs in:

| Aspect | Gao et al. | This FYP |
|--------|-----------|----------|
| Decompilers | angr only | angr + Ghidra + radare2 (stability study) |
| Classification | Binary only (benign/malware) | 6-class family + binary |
| Node features | MiniLM 384-dim text embeddings | 5 topology features (obfuscation-resistant) |
| GNN models | GIN only | GCN vs GIN comparison |
| Explainability | None | GNNExplainer per family (O4) |
| Unique structures | Not addressed | Core objective — graph stats + t-SNE + GNNExplainer |

Cite Gao et al. as related work; present your multi-decompiler + 6-class + explainability contributions as extensions.
