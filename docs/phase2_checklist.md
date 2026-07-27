# Phase 2 Checklist — Family Pattern Discovery (O4)

Tracks execution of the runbook in `docs/family_pattern_discovery_plan.md` §8,
on the Linux box (conda env `malware-analysis`). Update this file as steps
complete — check off items and fill in actual numbers/paths so the log stays
honest.

**Last updated:** 2026-07-27

> **⚠️ Checkpoint update (2026-07-27) — read before running P3.** The rigor GNN
> checkpoints were **retrained under tuned hyperparameters** (GIN now
> `hidden=128, num_layers=3`, was `64/3`; see the Phase 1 checklist addendum).
> `gnn_explainer_runner.py` loads `best_gin_{tool}_{fcg,cfg}_rigor_seed{0..4}.pt`,
> so a P3 run now explains the **tuned** GIN — which is what we want, since Phase 2
> here is still unrun (steps 1–5 below). Nothing is stale; but if any P3 output ever
> predates 2026-07-27 it must be regenerated against the tuned checkpoints. The P1/P2
> tracks are unaffected (they use handcrafted features / raw graphs, not the GNN).

---

## Status at a glance

| # | Step | Status | Notes |
|---|------|--------|-------|
| 0 | Implement `src/explainability/` (6 scripts) + tests | ✅ done | implemented on Windows 2026-07-17; all 16 unit tests pass |
| 1 | `family_signatures.py` (P1, ×3 tools ×2 graph types) | ⬜ not started | dry-run validated on Windows against the real feature matrices (see below) |
| 2 | `motif_analysis.py` (P2 + null model) | ⬜ not started | needs graph pickles (Linux only); ~1 h CPU — **pin to E-cores** |
| 3 | `gnn_explainer_runner.py` (P3, 5 seeds × 3 tools) | ⬜ not started | needs rigor checkpoints + GPU; do the 10-graph smoke run first |
| 4 | `validate_signatures.py` | ⬜ not started | after 1–3 |
| 5 | `build_signature_cards.py`; commit `results/patterns/` | ⬜ not started | refuses to run if upstream meta files are missing (gate) |

---

## Step 0 — implementation: done

- `src/explainability/pattern_utils.py` — shared statistics engine (Cliff's
  delta, Mann-Whitney + Holm, pre-registered inclusion rule), the 22-dim motif
  vector (6 base motifs from `stability_analysis.extract_motif_features` +
  16-triad census), the degree-preserving null model
  (`nx.directed_edge_swap`), split/fold discipline helpers, run-meta stamping.
- `family_signatures.py`, `motif_analysis.py`, `gnn_explainer_runner.py`,
  `validate_signatures.py`, `build_signature_cards.py` — one per plan §7 row.
- `tests/test_signatures.py` — 16 tests, all passing on Windows
  (`python tests/test_signatures.py`): planted motifs detected, null model
  rejects degree-only effects (z ≈ 0 for degree-determined motifs; z = 8.8
  for planted cycles), inclusion thresholds enforced, Holm correction against
  a hand-computed example.

**Split discipline implemented:** P1/P2 discovery runs on the TRAIN portion of
the canonical group-aware 70/15/15 split (seed 42), on WL-cluster
representatives; fold-wise sign consistency uses the 25 shared CV training
sets intersected with the discovery pool; the 15% test split stays untouched
until `validate_signatures.py` (P3 explains test graphs — model behavior on
unseen data — per plan §4).

**Windows dry-run (real data, 2026-07-17):** P1 + validation + cards were
exercised locally using a manifest/cluster-map reconstructed from
`results/rigor/cv_fold_assignments.csv` and the committed feature matrices:
70–124 signature features per tool/graph-type pass the inclusion rule;
sanity floor beats chance on all 6 combos (0.46–0.60 vs 0.167); 171/354 P1
entries decompiler-robust; webapp audit refutes the Zeroaccess "dense star"
rule and confirms the Zbot cycles rule (cfg). Scratch outputs only — the
canonical run below must use the real `data/processed/` paths.

---

## Runbook (Linux box)

All commands from the repo root, env `malware-analysis`. Given the machine's
Raptor Lake instability, run the CPU-heavy steps pinned to E-cores.

```bash
# 1 — P1 feature signatures (~minutes; RF/XGB importances included)
taskset -c 16-31 python src/explainability/family_signatures.py

# 2 — P2 motif analysis (~1 h CPU; null model is the slow part)
taskset -c 16-31 python src/explainability/motif_analysis.py --workers 8

# 3 — P3 explainer: 10-graph smoke run FIRST (gate), then the full pass
python src/explainability/gnn_explainer_runner.py --tools ghidra --seeds 0 --limit 10
python src/explainability/gnn_explainer_runner.py                  # fcg, GIN, 5 seeds, 3 tools
python src/explainability/gnn_explainer_runner.py --graph-type cfg # optional second matrix

# 4 — validation (fidelity, stability, robustness, sanity floor)
taskset -c 16-31 python src/explainability/validate_signatures.py

# 5 — cards + triangulation + webapp audit (refuses if upstream missing)
python src/explainability/build_signature_cards.py --primary-tool ghidra

# then commit results/patterns/
```

Defaults already point at the canonical inputs: manifest v2
(`data/processed/balanced_family_manifest_v2.txt`), cluster map,
`results/rigor/cv_fold_assignments.csv`, feature matrices v2, and the
`best_gin_{tool}_{fcg,cfg}_rigor_seed{0..4}.pt` checkpoints — **now the tuned
GIN (128/3), retrained and committed 2026-07-27 in `2bba0cf`.**

## Outputs (plan §6) — all under `results/patterns/`

- `p1_feature_signatures_{tool}_{gt}.{csv,json}` + `p1_summary.md`
- `motif_matrix_{tool}_{gt}.csv`, `p2_motif_signatures_{tool}_{gt}.{csv,json}` + `p2_summary.md`
- `explanations/raw/*.jsonl`, `explanations/{family}/*.png`,
  `p3_explanation_signatures_{tool}_{gt}.{json,md}`
- `validation_report.{md,json}`
- `family_signatures.{md,json}` (webapp-loadable), `triangulation_matrix.md`,
  `webapp_rules_audit.md`, `pattern_run_meta.json`

## Gotchas

- `motif_analysis.py` caches per-graph vectors to `motif_matrix_{tool}_{gt}.csv`;
  pass `--reuse-matrix` on re-runs to skip recomputation.
- `gnn_explainer_runner.py` recomputes each seed's test split with that seed —
  matching how the rigor checkpoints were trained. Don't mix seeds/checkpoints.
- P2's null model only runs on inclusion-rule survivors and samples 30
  graphs/family × 20 randomizations; `--skip-null` exists for a quick pass but
  the final run must include it (it is what makes P2 academically sound).
- markdown tables no longer require `tabulate` (fallback renderer added), but
  the Linux env already has it.
