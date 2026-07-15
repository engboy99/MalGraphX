# Research Overview — Graph-Based Static Malware Analysis

**A single, finalized picture of the research flow across all four phases.**
**Date:** 2026-07-15 · **Branch:** `finalize-decompiler`
**Detailed methodology for each phase lives in its own document** (linked below) — this page is the map, not the territory.

---

## 1. The research question

> Which decompiler produces the most reliable graph representation of a malware binary, and can that representation be used to classify known families, explain what makes each family structurally distinct, detect families never seen before, and be delivered through a usable tool?

One dataset, three decompilers (**angr, Ghidra, radare2**), two graph types (**CFG, FCG**) — everything downstream is built on this shared 3×2 foundation, so every phase compares like-for-like.

---

## 2. The four phases, in the order they run

```
        ┌────────────────────────────────────────────────────────────────┐
        │   PHASE 0 — Shared dataset foundation                          │
        │   balanced, cluster-aware manifest (250–300 samples/family)    │
        │   + shared CV folds + multi-seed GNN checkpoints                │
        └───────────────┬─────────────────────┬──────────────┬───────────┘
                         │                     │              │
                         ▼                     ▼              ▼
        ┌───────────────────────┐ ┌──────────────────────┐ ┌─────────────────────┐
        │ PHASE 1                │ │ PHASE 2               │ │ PHASE 4              │
        │ Decompiler Comparison  │ │ Pattern Discovery      │ │ Zero-Day Detection    │
        │ "which tool is best?"  │ │ "what makes each       │ │ "can we flag an       │
        │                        │ │  family unique?"       │ │  unseen family?"      │
        └───────────┬────────────┘ └──────────┬─────────────┘ └──────────┬────────────┘
                    │                          │                          │
                    └──────────────┬───────────┴──────────────────────────┘
                                    ▼
                    ┌───────────────────────────────────┐
                    │ PHASE 3 — Web Application            │
                    │ "show it working, generate a report" │
                    └───────────────────────────────────┘
```

Phase 3 (the webapp) is drawn last because it **consumes** the outputs of the other three — the trained model from Phase 1, the family signatures from Phase 2, and the novelty alerts from Phase 4 — but it can run in a labeled "demo mode" before those are ready, so development isn't blocked.

---

## 3. Phase 1 — Decompiler Comparison (which tool is best?)

**Full plan:** `docs/decompiler_comparison_plan.md`

- **Dataset:** cluster-aware balanced manifest — near-duplicate malware variants are kept, but every duplicate cluster is forced into a single train/test split, giving 250–300 samples/family without leakage.
- **Method:** traditional ML (RF/SVM/XGBoost on 36 graph features) and GNNs (GCN/GIN), each run across 5 seeds and 5×5 stratified cross-validation, so every number is a distribution, not a single lucky run.
- **Decision:** a pre-registered statistical test (Friedman + Nemenyi) compares the three decompilers over matched folds, feeding a transparent weighted scorecard (performance, transfer, stability, cost) — not a bare "biggest number wins."
- **Output:** a defensible answer to "best decompiler," plus the trained model artifact that Phases 3 and 4 both reuse.

## 4. Phase 2 — Pattern Discovery (what makes each family unique?)

**Full plan:** `docs/family_pattern_discovery_plan.md`

- **Method:** three independent evidence levels must agree before a "unique structure" claim is made — (1) statistical feature signatures (which of the 36 features are distinctly characteristic of a family), (2) motif/subgraph enrichment tested against randomized null graphs, (3) GNN explainability (which subgraphs the trained model actually looks at).
- **Output:** one "signature card" per family (e.g. Zeroaccess = dense star topology, confirmed at all three levels) plus a validated JSON file the webapp can render as an explanation.

## 5. Phase 3 — Web Application (show it working)

**Full plan:** `docs/webapp_report_plan.md`

- **Upgrade target:** the existing FastAPI + vis.js prototype currently returns a heuristic guess dressed as an ML result. This phase replaces it with the real trained model (from Phase 1), adds a "why this verdict" explanation panel (from Phase 2), and produces an actual downloadable report (HTML, print-to-PDF) instead of an on-screen-only result.
- **Output:** upload a binary → get a classification, an explanation, and a citable report artifact.

## 6. Phase 4 — Zero-Day Detection (flag the unknown)

**Full plan:** `docs/zero_day_research_evaluation.md`

- **Starting point:** a teammate's existing six-detector implementation (`src/anomaly/`) was audited and found methodologically broken in places (an inactive dropout detector, leaking evaluation protocol) — documented with evidence, not discarded.
- **Direction:** keep the sound parts (detector scaffolding, two correct leave-one-family-out implementations, embedding extraction), rebuild the evaluation into one leakage-free harness, and add the project's most original angle — **does zero-day detectability depend on which decompiler produced the graph?** — using the same statistical rigor as Phase 1.
- **Output:** a validated novelty/anomaly score per binary, feeding the webapp's alert mechanism.

---

## 7. What ties it together

- **One dataset, one split discipline** (cluster-aware, shared across all four phases) — no phase can leak duplicates into its own test set.
- **One statistical standard** (Friedman/Nemenyi, multi-seed, Holm-corrected) — used identically in Phase 1's decompiler comparison, Phase 2's signature validation, and Phase 4's detector comparison.
- **One artifact chain** — Phase 1's model → Phase 2's explanations → Phase 4's novelty scores → all surfaced together in Phase 3's report.

---

## 8. Status

| Phase | Plan | Code |
|-------|------|------|
| 0 — Dataset foundation | done | not started |
| 1 — Decompiler comparison | done | not started (baseline results exist from the earlier, less rigorous pipeline) |
| 2 — Pattern discovery | done | not started |
| 3 — Web application | done | prototype exists, upgrade not started |
| 4 — Zero-day detection | done | detector scaffolding exists (audited, needs the evaluation rebuild) |

All four methodology documents are finalized and committed. Implementation proceeds phase by phase, starting with Phase 0/1 on the Linux box since every later phase depends on its dataset and model artifacts.
