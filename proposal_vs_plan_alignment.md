# Proposal ↔ Implementation Plan: Research Alignment Analysis

> [!NOTE]
> This analysis evaluates whether the current implementation plan adequately addresses the **4 research questions** and **5 objectives** stated in the project proposal, from a research standpoint.

---

## Executive Summary

The implementation plan covers the **mechanics** of all five objectives well (O1–O5), but has **significant gaps from a research methodology perspective** — particularly around RQ1 (decompiler consistency), RQ2 (graph representation impact), and RQ4 (explainability). The plan is engineering-strong but research-thin in several areas that an examiner would probe during a defense.

| Research Element | Coverage | Verdict |
|:---|:---:|:---:|
| **RQ1** — Decompiler consistency & quality | 🟡 Partial | Stability metrics exist; consistency definition is weak |
| **RQ2** — Best graph representations & features | 🟡 Partial | CFG vs FCG experiment exists; feature analysis is shallow |
| **RQ3** — ML/GNN classification reliability | 🟢 Strong | Well-structured, clear methodology |
| **RQ4** — Explainable pattern discovery | 🔴 Weak | Tooling listed but no research framing |
| **O1** — Decompiler stability assessment | 🟡 Partial | Missing intra-tool determinism, missing graph similarity metrics from proposal |
| **O2** — Discriminative feature identification | 🟢 Strong | Topological + spectral features well-planned |
| **O3** — Graph-based classification ≥85% | 🟢 Strong | Both ML tracks + evaluation well-defined |
| **O4** — Explainable pattern discovery | 🔴 Weak | GNNExplainer mentioned but research contribution unclear |
| **O5** — Prototype analysis system | 🟢 Strong | Architecture is clear, realistic scope |

---

## Detailed Analysis by Research Question

### RQ1: "How do different decompilation tools affect the consistency and quality of generated graph structures for malware analysis?"

**What the proposal asks for:**
- Systematic evaluation of Angr, Ghidra, Radare2
- Graph similarity metrics: **graph edit distance, node/edge overlap** (O1 text, line 359)
- Measure variability and identify the most stable tool
- Focus on **CFG generation consistency** (proposal line 358)

**What the plan delivers:**
- ✅ 3-Level Assessment Framework (operational, structural, downstream)
- ✅ Wasserstein distance, KS-test, spectral distance, motif similarity, feature CV
- ✅ Phase 4b ties decompiler choice to downstream ML accuracy (novel contribution)
- ⚠️ **Missing: Graph Edit Distance (GED)** — explicitly mentioned in the proposal as a metric
- ⚠️ **Missing: Intra-tool consistency testing** — the task list shows `--runs 3` consistency runs are still `[ ]` unchecked. The proposal specifically asks about "consistency" — this means repeated runs of the *same* tool on the *same* binary. Without this, you can't claim a tool is "consistent"
- ⚠️ **Missing: CFG stability** — the proposal specifically mentions "CFG generation" consistency (line 358), but the plan's stability analysis is primarily on FCGs. CFG stability is only partially addressed in Phase 4c

> [!WARNING]
> **Critical gap:** The proposal says O1 evaluates "consistency in **Control Flow Graph (CFG) generation**" (line 358). But your plan evaluates stability primarily on **FCGs**. An examiner could ask: *"Your proposal says you'd evaluate CFG consistency, but your stability report is on FCGs. Why the discrepancy?"*

**Recommendation:**
1. Run the `--runs 3` consistency tests — even on a small subset (100 binaries × 3 runs × 3 tools). This is low-effort but high-value for defending RQ1.
2. Either add GED to your metrics, or explicitly justify in your thesis why you chose alternative metrics (Wasserstein/spectral/motif are arguably better, but you need to address the proposal's language).
3. Consider adding a brief CFG stability sub-section using the Phase 4c CFG data.

---

### RQ2: "Which graph-based representations and structural features most effectively capture discriminative patterns for malware family classification?"

**What the proposal asks for:**
- Compare graph representations (CFGs, CGs, hybrid)
- Identify which **structural features** discriminate best
- The word "most effectively" implies a **ranking or comparative study**

**What the plan delivers:**
- ✅ Phase 4c: CFG vs FCG comparison experiment with matched methodology
- ✅ Phase 3 (O2): Feature importance analysis (correlation, mutual information)
- ⚠️ **Missing: Systematic feature ablation** — the plan extracts 36 features but doesn't describe ablation studies (e.g., "topological only" vs "spectral only" vs "combined")
- ⚠️ **Missing: Hybrid representations** — the proposal mentions "hybrid representations" (line 417) but the plan explicitly scopes them out (line 64: "not in scope for implementation")
- ⚠️ **Missing: Feature-level comparison across graph types** — do the same features (e.g., clustering coefficient) discriminate differently when extracted from a CFG vs an FCG?

**Recommendation:**
1. Add a simple **feature ablation experiment**: train the best model with (a) topological features only, (b) spectral features only, (c) combined. This directly answers "which features most effectively capture discriminative patterns."
2. In your thesis, explicitly justify why hybrid graphs are out of scope (computational cost, single-person project) and mention them as future work.
3. Consider one table showing feature importance rankings for CFG-based features vs FCG-based features — this directly addresses RQ2.

---

### RQ3: "Can machine learning models, particularly Graph Neural Networks, reliably classify malware families using structural graph features while maintaining generalization to unseen variants?"

**What the proposal asks for:**
- Train traditional ML + GNN models
- Achieve ≥85% accuracy
- Demonstrate **generalization to unseen variants**

**What the plan delivers:**
- ✅ Track A (RF, SVM, XGBoost) + Track B (GIN, GCN) — well-structured
- ✅ 5-fold cross-validation + hold-out test set
- ✅ Statistical significance testing (Wilcoxon)
- ✅ Multiple evaluation metrics (accuracy, precision, recall, F1, ROC)
- ⚠️ **Missing: Explicit generalization testing** — the proposal says "generalization to unseen variants." Standard cross-validation tests in-distribution performance. True generalization would require:
  - A **temporal split** (train on older samples, test on newer) — but your dataset may not have timestamps
  - A **family-held-out split** (train on N-1 families, test on the held-out one)
  - At minimum, stratified hold-out with explicit discussion of what "generalization" means in your context

> [!TIP]
> You don't necessarily need to do temporal splitting (your dataset may not support it). But you should **acknowledge** this in your thesis discussion and frame your cross-validation results carefully. An examiner might ask: *"You claimed generalization — how do you know your model works on malware it hasn't seen?"*

**Recommendation:**
1. In the thesis discussion, explicitly define what "generalization" means in your experimental context (i.e., generalizing to unseen *samples* from known families, not to entirely new families).
2. If feasible, add one held-out family experiment (e.g., train on 5 families, predict the 6th) as an appendix result. This is a strong defense point.

---

### RQ4: "What are the convincing explanations of the mechanisms that provide interpretable insights into the decisions of graph-based malware classification?"

**What the proposal asks for:**
- Use explainability strategies (GNNExplainer, attention visualization)
- Identify **family-specific structural patterns**
- Document **recurring subgraph motifs**
- Connect automated detection with **human-understandable reasoning**

**What the plan delivers:**
- ✅ GNNExplainer wrapper code (Phase 5)
- ✅ Pattern discovery module
- ✅ Attention visualization for GAT
- 🔴 **No research framing** — the plan treats explainability as a "run this tool, show some plots" task. There is no:
  - Definition of what makes an explanation "convincing"
  - Methodology for validating explanations (e.g., comparing GNNExplainer output to known malware behaviors)
  - Quantitative evaluation of explanation quality (fidelity, sparsity, stability metrics)
  - Systematic comparison of explanation methods

> [!CAUTION]
> **This is the weakest area.** RQ4 is a research question, not a feature request. An examiner will ask: *"How do you know your explanations are correct? What makes them convincing?"* Showing a highlighted subgraph without validation is not research — it's a demo.

**Recommendation:**
1. Define a **validation strategy** for explanations: pick 5–10 samples where you know the malware behavior (from literature or manual analysis), run GNNExplainer, and check if the highlighted subgraph aligns with the known behavior. This is a qualitative validation but is standard practice.
2. Add **explanation fidelity metrics**: if you mask the "important" subgraph, does the classification confidence drop? This is a simple quantitative test.
3. Frame the expected catalog of motifs as a **research contribution**, not just an output. E.g., *"We discovered that ransomware samples consistently show high attention on encryption-related API call clusters."*

---

## Detailed Analysis by Objective

### O1: Decompiler Stability Assessment

| Proposal Requirement | Plan Coverage | Status |
|:---|:---|:---:|
| Evaluate Angr, Ghidra, Radare2 | All 3 included | ✅ |
| CFG generation consistency | Plan focuses on FCGs; CFGs in Phase 4c only | ⚠️ |
| Graph similarity metrics (GED, node/edge overlap) | Uses Wasserstein, spectral, motif, Jaccard instead | ⚠️ |
| Measure variability | 3-level framework is comprehensive | ✅ |
| Identify most stable tool | Report generation planned | ✅ |
| Reproducible graph representations | Intra-tool consistency runs not yet done | 🔴 |

### O2: Discriminative Feature Identification

| Proposal Requirement | Plan Coverage | Status |
|:---|:---|:---:|
| Extract from CFGs and Call Graphs | Both graph types covered | ✅ |
| Topological metrics | 10+ features listed | ✅ |
| Spectral features | HKS, WKS, eigenvalues | ✅ |
| Subgraph patterns | Motif analysis in stability, not in features | ⚠️ |
| Feature importance analysis | Correlation + mutual information planned | ✅ |
| Feature ablation | Not explicitly planned | 🔴 |

### O3: Graph-Based Classification

| Proposal Requirement | Plan Coverage | Status |
|:---|:---|:---:|
| Traditional ML (RF, SVM) | RF, SVM, XGBoost included | ✅ |
| GNN (GCN, GIN) | Both implemented | ✅ |
| ≥85% accuracy baseline | Explicit target | ✅ |
| Standard metrics (Acc, P, R, F1) | All included + ROC | ✅ |
| Cross-validation | 5-fold stratified | ✅ |
| Statistical testing | Wilcoxon signed-rank | ✅ |

### O4: Explainable Pattern Discovery

| Proposal Requirement | Plan Coverage | Status |
|:---|:---|:---:|
| GNNExplainer | Wrapper code planned | ✅ |
| Attention visualization | Planned for GAT | ✅ |
| Family-specific structural patterns | Listed as output | ⚠️ |
| Recurring subgraph motifs | Pattern discovery module planned | ⚠️ |
| Validation of explanations | **Not addressed** | 🔴 |
| "Convincing explanations" methodology | **Not addressed** | 🔴 |

### O5: Prototype Analysis System

| Proposal Requirement | Plan Coverage | Status |
|:---|:---|:---:|
| Web-based interface | FastAPI + HTML/CSS/JS | ✅ |
| Binary upload | Endpoint planned | ✅ |
| Automated pipeline (graph gen → classify) | Architecture defined | ✅ |
| Reports with visualizations | Graph viz with explainer highlights | ✅ |
| Explainability in reports | Integrated in API response | ✅ |

---

## Dataset Discrepancy

> [!WARNING]
> The proposal lists datasets as: **MalNet, BODMAS, Microsoft BIG 2015** (line 413–414). The implementation plan uses a **local PE dataset** (`Dataset.rar`, 9,937 binaries, 6 classes) that is **not mentioned in the proposal**.

This is not necessarily a problem — datasets change during research — but you **must** justify this in your thesis methodology:
- Why was the local dataset chosen over the proposed ones?
- How does it compare in terms of diversity, class balance, and sample quality?
- MalNet-Tiny is still being used for GNN experiments — good, this maintains partial alignment.

---

## Scope Adjustments to Acknowledge

The following items from the proposal are scoped out in the plan. All are reasonable for a solo project, but should be explicitly mentioned in the thesis as **scope adjustments with justification**:

| Proposal Item | Plan Status | Justification Needed |
|:---|:---:|:---|
| Hybrid graph representations (CFG+CG) | Out of scope | Computational complexity, solo project |
| BODMAS dataset | Replaced by local dataset | Availability/access issues |
| Microsoft BIG 2015 | Replaced by local dataset | Same binary format, more accessible |
| GAT architecture | Optional (only if time) | Focus on GIN/GCN as theoretically motivated |
| Adversarial robustness (mentioned in lit review) | Not in plan | Out of scope per proposal |

---

## Priority Recommendations (by Impact on Defense)

### 🔴 Must-Do (High Risk if Missing)

1. **Run intra-tool consistency tests** (`--runs 3` on ≥100 binaries). Without this, you cannot claim any tool is "consistent." This is central to RQ1. *Effort: ~1 day of compute, 1 hour of analysis.*

2. **Add a brief CFG stability discussion.** Your proposal specifically says O1 evaluates CFG consistency. Even if your main analysis is on FCGs, you need CFG stability results or an explicit justification. *Effort: You already have CFG data from Phase 4c — just run stability metrics on it.*

3. **Define explainability validation methodology** (for RQ4). Even a qualitative validation (5 case studies) is sufficient. Without any validation, RQ4 is unanswered. *Effort: 2–3 days.*

### 🟡 Should-Do (Strengthens Defense Significantly)

4. **Add a feature ablation experiment** (topological-only vs spectral-only vs combined). This directly strengthens RQ2. *Effort: ~half a day, reusing existing pipeline.*

5. **Add explanation fidelity metric** (mask important subgraph → measure confidence drop). This is a quantitative answer to RQ4. *Effort: ~1 day.*

6. **Justify dataset change** in thesis methodology. Write 1–2 paragraphs explaining why the local dataset was used instead of BODMAS/BIG2015. *Effort: 30 minutes.*

### 🟢 Nice-to-Have (Extra Polish)

7. **Held-out family experiment** for generalization claim in RQ3. Train on 5 families, test on the 6th. *Effort: ~half a day.*

8. **Graph Edit Distance** computation on a subset (e.g., 50 binaries). The proposal explicitly mentions this metric. *Effort: ~1 day (GED is computationally expensive).*

---

## Bottom Line

The implementation plan is a **solid engineering blueprint** that covers the mechanical steps of all five objectives. However, from a **research standpoint**, it is missing:

1. **Consistency ≠ Stability** — The plan measures inter-tool differences (stability) but doesn't verify intra-tool reproducibility (consistency). RQ1 asks about both.
2. **Feature analysis depth** — Features are extracted but not systematically ablated. RQ2 asks which features "most effectively" discriminate — this requires comparative evidence.
3. **Explainability as research** — RQ4 is treated as a tooling task, not a research question. There's no methodology for validating or evaluating explanation quality.
4. **Generalization claims** — RQ3 mentions "generalization to unseen variants" but the evaluation design only tests in-distribution performance.

Addressing the **3 red items** above would take approximately **4–5 days of work** and would significantly strengthen the research narrative for your July defense.
