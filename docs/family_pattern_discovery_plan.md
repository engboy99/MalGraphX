# Family Pattern-Discovery Plan — Identifying Unique Graph Structures per Malware Family (O4)

**Status:** planning document (no code implemented yet) · **Date:** 2026-07-15 · **Branch:** `finalize-decompiler`
**Supervisor requirement addressed:** *"Identify unique data structures associated with specific malware types"* (Dr. Kaveen Liyanage, project summary).
**Depends on:** the dataset and training infrastructure defined in `docs/decompiler_comparison_plan.md` (manifest v2, `cluster_map.csv`, shared CV folds, multi-seed GNN checkpoints). This plan **consumes** those artifacts; it never redefines them.
**Execution machine:** the Linux box (all graph data lives there); documents and scripts are developed on Windows.

---

## 1. Purpose

This plan fills objective **O4** — the only project objective with zero implementation today (`src/explainability/` does not exist). The goal is to move from *"the classifier says this is Zbot"* to *"Zbot binaries share **this** structural fingerprint, here is the statistical evidence, and here is the part of the graph the model actually looks at."*

"Unique data structure" is interpreted as a **family signature**: a set of graph properties (features, motifs, subgraph patterns) that occur in one family significantly more than in the others, verified at multiple independent levels of evidence.

### Research questions

| RQ             | Question                                                                                                                           | Evidence level            |
| -------------- | ---------------------------------------------------------------------------------------------------------------------------------- | ------------------------- |
| **RQ-A** | Which of the 36 handcrafted graph features are*distinctively* characteristic of each family — not just globally discriminative? | P1 (feature statistics)   |
| **RQ-B** | Which structural motifs (small recurring subgraph shapes) are significantly enriched in each family?                               | P2 (motif analysis)       |
| **RQ-C** | Do trained GNNs attend to family-consistent subgraph structures, and do those agree with RQ-A/RQ-B?                                | P3 (GNN explainability)   |
| **RQ-D** | Are the discovered signatures robust — across random seeds, across decompilers, and on held-out data?                             | Validation protocol (§5) |

**Core principle — triangulation:** a claim that "family X has unique structure Y" is only made when **at least two independent evidence levels agree**. One level alone (e.g. only a GNN explanation) is reported as tentative.

---

## 2. Methodological grounding (literature precedents)

- **Ying et al. (2019), GNNExplainer** — the standard method for asking a trained GNN *which* nodes/edges drove its prediction. It learns a soft mask over the graph that preserves the prediction with as few nodes/edges as possible. Already sketched in `implementation_plan.md` Phase 5 and configured in `config/config.yaml` (`explainability.gnn_explainer`).
- **Yuan et al. (2022), explainability survey** — defines the accepted quality metrics for explanations: **fidelity** (does removing the "important" part actually change the prediction?), **sparsity** (is the explanation small enough to be readable?), and **stability** (do you get the same explanation twice?). §5 pre-registers all three.
- **Milo et al. (2002), network motifs** — a motif only counts as "enriched" if it appears more often than in **randomized graphs with the same size and degrees** (a *null model*). Without this check, "Zeroaccess has many stars" might just mean "Zeroaccess graphs are dense," which is a feature-level fact, not a motif discovery.
- **MalNet / MAGIC line of work** — precedent that function-call-graph structure carries family identity, and that per-family structural characterization is publishable.
- **Statistical regime carried over from the decompiler plan** — effect sizes (Cliff's delta) with Holm-corrected non-parametric tests, α = 0.05, pre-registered thresholds; "no significant pattern" is a valid, reportable outcome.

---

## 3. Anti-leakage and dedup rules (inherited, non-negotiable)

1. **Discovery on training data only.** All pattern mining (P1/P2 statistics, P3 explanation aggregation) runs on **training folds/splits only**; the held-out test binaries are touched only in validation (§5). Otherwise the signatures merely *describe* the test set instead of *predicting* it — circular reasoning.
2. **Duplicate-aware statistics.** Malware builder kits produce many structurally identical binaries. If 100 identical Locker graphs all contain motif M, that is *one* observation, not 100. Therefore every frequency and effect-size statistic is computed on **cluster representatives** (one binary per WL-hash cluster, from `cluster_map.csv`). Full-set numbers are reported alongside as a sensitivity check — if they differ strongly, the report says so.
3. **Known small-graph artifact.** radare2 often recovers only the unpacker stub of packed binaries (tiny 5–24 node graphs). Motif statistics on such degenerate graphs describe the *packer*, not the family. Graphs below a minimum-size threshold (default: 10 nodes, recorded in the output) are excluded from P2/P3 with counts documented per family and tool.

---

## 4. Three evidence levels (experiment matrix)

### P1 — Feature-level signatures (traditional statistics + ML importances)

For each family, a **one-vs-rest** comparison (this family vs all other binaries) on each of the 36 features (10 topological + 26 spectral, defined in `config/config.yaml` and `src/features/pe_feature_pipeline.py`):

**Cliff's delta** effect size per feature (how consistently the family's value exceeds the rest; range −1…1).

**Mann-Whitney U test** per feature, Holm-corrected across the 36 × 6 tests.

**RF/XGBoost one-vs-rest feature importances**, fitted per training fold using the shared `cv_fold_assignments.csv` (5 repeats × 5 folds) so importances come with a mean ± std, reusing `build_models()` from `src/models/baseline_classifiers.py` (importances exist today but are never extracted).

**Inclusion rule (pre-registered):** a feature enters a family's signature only if **|delta| ≥ 0.33** (medium effect) **and** corrected **p < 0.05** **and** the effect has the **same sign in every fold**. This is deliberately conservative — a viva-proof signature is a short one.

This closes a known gap: `pe_feature_pipeline.py` currently produces only *global* MI/Pearson rankings ("which features separate the classes overall") — per-family rankings do not exist anywhere.

### P2 — Motif-level signatures (structural patterns)

- **Base motif vector:** reuse `extract_motif_features()` from `src/decompiler/stability_analysis.py` (high-fanout nodes, linear chains, leaves, self-loops, cyclomatic complexity, branch nodes), normalized by graph size.
- **Directed triad census:** `networkx.triadic_census` — counts of all 16 possible 3-node connection patterns (chains, fans, cycles, etc.), normalized. This is the standard, cheap, exhaustive small-motif inventory for directed graphs.
- **Enrichment test:** per family, one-vs-rest comparison of each motif frequency with the same Cliff's delta + Holm-Mann-Whitney regime and thresholds as P1.
- **Null-model check (what makes this academically sound):** for each candidate enriched motif, compare its count in real graphs against **degree-preserving randomized versions** of the same graphs (edge-swap randomization, ~20 randomizations per graph on a sampled subset). A motif is only reported as a *structural* signature if it exceeds the null expectation (z-score ≥ 2); otherwise it is annotated as "explained by size/degree profile" and folded back into P1.

### P3 — GNN explanation signatures (what the model actually uses)

- Run PyG's `Explainer` + `GNNExplainer` (epochs = 200, top-k node/edge masks from `config.yaml`) on the **best rigor checkpoint per tool** from the decompiler-comparison pipeline, over all **5 seeds**.
- For every *correctly classified* test-fold graph: extract the top-k explanation subgraph, then **characterize it with the P2 motif vector** — this turns thousands of individual explanation subgraphs into a comparable numeric fingerprint.
- Aggregate per family: the dominant explanation motif profile, plus **coverage** = fraction of that family's graphs whose explanation matches the dominant profile (cosine similarity ≥ 0.8). High coverage = the model uses one consistent structure to recognize the family; low coverage = the family is recognized by heterogeneous cues (also a finding).

### Cross-level triangulation

A final table per family lines the three levels up. Example of the target form (illustrative, not a result):

| Family     | P1 says                       | P2 says                             | P3 says                                       | Verdict                                                 |
| ---------- | ----------------------------- | ----------------------------------- | --------------------------------------------- | ------------------------------------------------------- |
| Zeroaccess | high density, high max-degree | star-like triads enriched over null | explainer selects hub subgraphs, coverage 0.9 | **confirmed "dense star" signature (3/3 levels)** |
| Zbot       | high mean betweenness         | no motif survives null model        | mixed explanations, coverage 0.4              | tentative — feature-level only (1/3)                   |

---

## 5. Validation protocol (pre-registered)

| Check                                  | Method                                                                                                                                                                                                             | Pass criterion                                                                                                                                              |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Fidelity**                     | Mask each explanation subgraph → measure the model's confidence drop; compare against masking a*random* subgraph of equal size                                                                                  | explanation drop significantly exceeds random drop (Wilcoxon, Holm-corrected per family)                                                                    |
| **Stability across seeds**       | Jaccard overlap of top-k explanation nodes for the same graph across the 5 seed checkpoints                                                                                                                        | reported as mean ± std per family; low stability is disclosed, not hidden                                                                                  |
| **Cross-decompiler consistency** | Repeat P1 + P2 independently on angr, Ghidra, and radare2 graphs                                                                                                                                                   | a signature is labeled**decompiler-robust** if it survives in ≥ 2 of 3 tools; this also feeds the decompiler comparison's "graph richness" criterion |
| **Held-out sanity floor**        | A trivial nearest-centroid classifier using*only* the signature features, evaluated on the untouched test set                                                                                                    | must beat chance (16.7%) by a wide, reported margin — proves signatures generalize, not memorized                                                          |
| **External alignment**           | Compare signatures against (a) literature descriptions of these families and (b) the hand-tuned rules in`webapp/backend/app.py::_heuristic_classify` (e.g. Zeroaccess "dense star", Zbot "high betweenness C&C") | each webapp rule is marked**confirmed / refuted / refined** with the measured statistics — an audit the report can cite                              |

---

## 6. Outputs

All under `results/patterns/`:

| File                                 | Content                                                                                                                                                                                                                                               |
| ------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `family_signatures.md` + `.json` | One**signature card** per family: distinctive features (effect sizes + CIs), enriched motifs (with null-model z-scores), dominant GNN explanation pattern + coverage, fidelity/stability scores, and a plain-language one-paragraph description |
| `triangulation_matrix.md`          | The §4 cross-level agreement table                                                                                                                                                                                                                   |
| `explanations/{family}/`           | Top explanation-subgraph visualizations per family (PNG)                                                                                                                                                                                              |
| `webapp_rules_audit.md`            | Confirmed/refuted/refined verdict per hard-coded webapp rule                                                                                                                                                                                          |
| `pattern_run_meta.json`            | Seeds, checkpoints used, manifest/cluster-map paths, git hash, thresholds                                                                                                                                                                             |

The `family_signatures.json` schema is designed so `webapp/backend` can load it directly and replace the hard-coded heuristics — connecting O4's findings into O5's report generation (the supervisor's "generate a report" requirement).

---

## 7. Scripts to implement (none exist yet — deferred until go-ahead)

| # | File                                            | Purpose                                                                                                                                                         |
| - | ----------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1 | `src/explainability/family_signatures.py`     | P1: per-family one-vs-rest effect sizes, tests, fold-wise RF/XGB importances                                                                                    |
| 2 | `src/explainability/motif_analysis.py`        | P2: motif vector (imports`extract_motif_features`), triad census, enrichment + null-model check                                                               |
| 3 | `src/explainability/gnn_explainer_runner.py`  | P3: PyG Explainer over rigor checkpoints × seeds; explanation-subgraph motif fingerprints                                                                      |
| 4 | `src/explainability/validate_signatures.py`   | §5: fidelity, seed stability, cross-tool consistency, held-out sanity floor                                                                                    |
| 5 | `src/explainability/build_signature_cards.py` | §6: aggregate everything into cards, triangulation matrix, webapp audit                                                                                        |
| 6 | `tests/test_signatures.py`                    | Windows-runnable unit tests on synthetic graphs (planted motifs must be detected; null model must reject size-only effects; inclusion-rule thresholds enforced) |

Conventions carried over from the decompiler plan: binaries keyed on `Path(line).name`; project-root `sys.path` import pattern; every output stamped with seed(s), git hash, and input paths; config values read from `config/config.yaml` (`explainability.*` and `pattern_discovery.*` blocks already exist there, currently unread by any code).

---

## 8. Execution runbook (Linux box, after the decompiler-comparison pipeline)

This pipeline **starts where the decompiler-comparison runbook ends** — it needs manifest v2 + `cluster_map.csv` (its step 3), the feature matrix v2 (its step 5), and the multi-seed rigor checkpoints (its step 6).

| # | Step                                                                  | Est. runtime    | Depends on                  |
| - | --------------------------------------------------------------------- | --------------- | --------------------------- |
| 1 | `family_signatures.py` (×3 tools ×2 graph types)                  | minutes         | feature matrix v2, CV folds |
| 2 | `motif_analysis.py` (null model is the slow part; sampled)          | ~1 h CPU        | manifest v2, cluster map    |
| 3 | `gnn_explainer_runner.py` (per test graph × best model × 5 seeds) | a few GPU-hours | rigor checkpoints           |
| 4 | `validate_signatures.py`                                            | ~1 h            | 1–3                        |
| 5 | `build_signature_cards.py`; commit `results/patterns/`            | minutes         | 4                           |

Gates: unit tests pass on Windows first; a 10-graph smoke run of the explainer before the full pass; step 5 refuses to run if any upstream meta file is missing.

---

## 9. Threats to validity (to reproduce in the final report)

- **Explanation instability:** GNN explanations vary with training randomness → mitigated by 5-seed aggregation and an explicit stability metric; instability is reported per family.
- **Circularity:** patterns mined on data used to evaluate them → discovery restricted to training folds; held-out sanity floor.
- **Duplicate inflation:** builder-kit copies inflating pattern prevalence → cluster-representative statistics with full-set sensitivity check.
- **Decompiler bias:** a "family signature" might be an artifact of one tool's disassembly → 3-tool consistency labeling; radare2 stub-graph exclusion rule with documented counts.
- **Multiple testing:** 36 features + 22 motif dimensions × 6 families → Holm correction throughout; conservative pre-registered inclusion thresholds.
- **Small families / dataset era:** 6 families from a ~2012 corpus; signatures may not transfer to modern malware — stated, not hidden.

---

## 10. Reproducibility rules

1. Every output records seed(s), checkpoint paths, manifest + cluster-map paths, git commit hash, timestamp, and the exact thresholds used.
2. All randomization (null-model edge swaps, sampling) is seeded (seed 42).
3. Thresholds (|delta| ≥ 0.33, p < 0.05, z ≥ 2, coverage cosine ≥ 0.8, min graph size 10) are fixed **here, before any result is seen** — changing them later requires documenting why.

## References

- Ying, R. et al. (2019). *GNNExplainer: Generating Explanations for Graph Neural Networks.* NeurIPS.
- Yuan, H. et al. (2022). *Explainability in Graph Neural Networks: A Taxonomic Survey.* IEEE TPAMI.
- Milo, R. et al. (2002). *Network Motifs: Simple Building Blocks of Complex Networks.* Science 298.
- Demšar, J. (2006). *Statistical Comparisons of Classifiers over Multiple Data Sets.* JMLR 7.
- Freitas, S. et al. *MalNet: A Large-Scale Cybersecurity Graph Database.*
- Yan, J. et al. (2019). *Classifying Malware Represented as Control Flow Graphs using Deep Graph Convolutional Neural Network (MAGIC).* DSN.
- Shervashidze, N. et al. (2011). *Weisfeiler-Lehman Graph Kernels.* JMLR.
