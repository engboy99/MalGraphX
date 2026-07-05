# Final Evaluation Master Plan
## Balanced Dataset Expansion + Zero-Day Malware Identification

**Timeline:** 1 month to final evaluation (plan date: 2026-07-05)
**Supervisor:** Dr. Kaveen Liyanage (kaveen.l@eie.ruh.ac.lk)
**Extends:** `docs/FYP_Completion_Plan.md` (Phases A–F remain the base work; this plan does not repeat their details)

---

## 1. Purpose & Requirements Map

The progress-evaluation panel asked for a **zero-day malware identification** capability. This plan delivers that as the centerpiece, on top of a **balanced, expanded dataset**, while completing all five supervisor objectives.

| # | Requirement | Source | Status today | What this plan adds |
|---|-------------|--------|--------------|---------------------|
| O1 | Decompiler stability | Supervisor | ✅ Done (1,800 set) | Optional spot-check at expanded scale |
| O2 | Graph representations / features | Supervisor | ✅ Done (1,800 set) | Re-run feature pipeline on balanced expanded set |
| O3 | ML models to classify malware types | Supervisor | ⚠️ Partial (stale 6-class GIN; single-seed results) | Retrain on balanced set, multi-seed mean±std, significance tests |
| O4 | Unique data structures per family | Supervisor | ❌ Not started | Run Phase B (of Completion Plan) on the **balanced** manifest — the balance is *for* this objective |
| O5 | UI to analyze a binary + report | Supervisor | ⚠️ Partial (**serving a heuristic, not a model** — see §3) | Real model serving + zero-day verdict + demo script |
| P1 | **Zero-day identification** | **Panel** | ❌ Not started | LOFO + open-set rejection + anomaly baseline + live webapp demo |

"Impressing at the final evaluation" concretely means three things:
1. **A live demo** that flags a malware family the model has *never seen* as "Unknown / novel malware".
2. **Rigorous numbers** — balanced dataset, mean±std over seeds, honest metrics.
3. **Framing that survives pushback** — see §2. The fastest way to lose a panel is to overclaim "zero-day detection" and get dismantled in Q&A.

---

## 2. Zero-Day Framing — What We Claim and What We Don't

Static analysis on a fixed corpus **cannot prove literal zero-day detection** (that would require malware that didn't exist at training time, verified in the wild). The research community uses two accepted proxies, and both are implemented in this plan:

1. **Unseen-family generalization (LOFO):** train with one malware family completely excluded; measure whether the detector still flags that family as malicious. This simulates "a family of malware the system has never encountered."
2. **Open-set recognition:** the classifier outputs **"Unknown"** when a sample matches no known family confidently, instead of forcing a wrong label. This is the operational behavior a zero-day defense needs.

### Terminology table (use in report, slides, and viva)

| ✅ Say | ❌ Avoid |
|--------|----------|
| "Detection of previously **unseen malware families** (zero-day proxy)" | "Detects zero-day attacks" |
| "Open-set recognition with an Unknown verdict" | "Identifies any new malware" |
| "The detector generalizes structural malware traits beyond trained families" | "Signature-free protection against future threats" |
| "LOFO evaluation, the standard proxy for novel-malware detection" | Unqualified "zero-day detection system" |

### Claim / no-claim box

> **We will claim:** the GNN detector, trained without family X, still detects X samples at R% (measured for all 5 families); the deployed system flags low-confidence samples as *Unknown (possible novel malware)* with a threshold calibrated on validation data only.
>
> **We will not claim:** detection of true in-the-wild zero-days, resistance to adversarial evasion, or generalization beyond Windows PE malware of the studied era.

---

## 3. Week-1 Reality Fixes (blockers found by code audit)

These are defects that would embarrass us at the final demo if left unfixed. All are small.

| # | Gap | Fix |
|---|-----|-----|
| G1 | **The webapp is not serving a trained model.** `webapp/backend/app.py` (`_classify_features`, ~line 194) tries to load `models/checkpoints/xgboost_radare2_cfg.pkl`, which does not exist; it silently falls back to `_heuristic_classify` ("demo mode"). The advertised 95.94% XGBoost is not what the demo runs. | New `scripts/export_sklearn_model.py`: train XGBoost on radare2_cfg features via the existing baseline pipeline and pickle model+scaler to exactly that path. Verify `/api/analyze` reports `model_used: XGBoost`. |
| G2 | **`train.py` has no `--seed` argument** — seed is hardcoded to 42 inside `get_train_val_test_loaders`, single 70/15/15 split, no CV. Blocks all multi-seed rigor work. | Add `--seed` CLI arg to `src/models/train.py`, thread through to the loader. ~10 lines. |
| G3 | **`data/raw/` does not exist on the dev machine** and `data/processed/balanced_manifest.txt` (train.py's default `--manifest`) doesn't exist either. Only the pre-extracted graphs in `data/common_graphs/` are present. | Raw binaries live on the HPC box only (also correct from a safety standpoint). All extraction happens there (§5). Update `train.py` default or always pass `--manifest` explicitly. |
| G4 | **README/proposal advertise the wrong datasets** (MalNet-Tiny, BODMAS, BIG-2015) while all experiments actually use the figshare 6-family set. | Correct README `## Datasets` and state the real dataset (with figshare citation) in the final report. |

**Also in Week 1:** execute Phases A–E of `docs/FYP_Completion_Plan.md` (retrain stale 6-class GIN checkpoints, O4 scripts B1–B3, decompiler impact matrix, webapp response fields, report skeleton). Those phases are the non-negotiable supervisor base; everything below builds on them.

---

## 4. The Dataset: Balanced Expansion Design

### 4.1 Source and rationale

**Source:** figshare — *"Malware Detection PE-Based Analysis Using Deep Learning Algorithm Dataset"* (id 6635642): 8,970 malware + 1,000 benign PE files. Family counts: Locker 300, Mediyes 1,450, Winwebsec 4,400, Zbot 2,100, Zeroaccess 690. Malware collected from VirusShare and the Malicia project; benign from CNET downloads; all VirusTotal-verified.

**Why balanced, not "all of it":** O4 (unique structures per family) is the objective that dictates the design. Unequal family counts confound every O4 analysis — statistical tests lose power for small families, t-SNE clusters look denser purely from sample count, and a GNN trained on imbalanced data yields less trustworthy explainer signatures for minority families. **Locker (300 samples) is the hard ceiling**, so the maximal balanced design is:

| Class | Current (1,800 set) | Target download | Expected usable* |
|-------|--------------------:|----------------:|-----------------:|
| Benign | 831 | 1,000 (all) | ~850–950 |
| Locker | 146 | 300 (all — ceiling) | ~250–270 |
| Mediyes | 331 | 331 (already have ≥300) | 331 |
| Winwebsec | 167 | 300 (sampled) | ~250–270 |
| Zbot | 159 | 300 (sampled) | ~250–270 |
| Zeroaccess | 166 | 300 (sampled) | ~250–270 |

\* after typical 10–15% extraction failures. The balanced 6-class manifest trims every class to the smallest family's final count.

**Sampling rule for the large families** (Mediyes/Winwebsec/Zbot/Zeroaccess): keep all samples already in the current manifest, then top up to 300 by **seeded random sampling after near-duplicate removal** (Weisfeiler-Lehman graph hash, `networkx.weisfeiler_lehman_graph_hash`, on the radare2 FCG). This prevents "300 Winwebsec samples" from being 300 repacks of the same binary, and makes the sample reproducible (record the seed).

**Report caveat to state:** sampled families describe a *random deduplicated sample* of that family (e.g., 300 of 4,400 Winwebsec); findings characterize the family as represented in this sample.

### 4.1a Acquiring additional data (optional / stretch)

The balanced figshare expansion covers O1–O4 and the LOFO zero-day track without any new dataset. A *new* dataset is only needed for the **Z2 open-set stretch goal** (modern malware → Unknown). Sources, ranked by ease of fit to this pipeline:

| Source | Access | Family labels | Best use here |
|--------|--------|---------------|---------------|
| **MalwareBazaar** (abuse.ch) | Free **Auth-Key** (auth.abuse.ch); REST API | Yes (signature tags) | **Z2 unknown-families set** — 50–100 samples from 2–3 modern families |
| **BODMAS** | Request form (draft in `docs/bodmas_access_request.md`) | Yes + **timestamps** | Temporal-split zero-day proxy; large-scale detection |
| **MOTIF** (Booz Allen) | Free, GitHub | Yes (454, expert) | Extending clean-labelled family classification |
| **VirusShare** | Invite request | No (label via VT + AVClass) | Bulk raw PE |
| SOREL-20M / EMBER | Free | No / features-only | Overkill / not raw binaries (EMBER = features, won't decompile) |

**Helper provided:** `scripts/fetch_malwarebazaar.py` pulls N family-tagged samples via the API into a gitignored dir (default `data/external/malwarebazaar/`), with `--list-only` (metadata, no download) and `--extract` (unzip the `infected`-protected archives). Needs a free `MB_AUTH_KEY`. **Run on the HPC/sandbox box only** — never the laptop or webapp host.

**Two caveats for the report:**
- **Benign is the real bottleneck**, not malware — every source above is malware-heavy. For a realistic detector, harvest clean PEs (fresh Windows `System32`/Program Files, PortableApps, BODMAS benign side) and document their provenance.
- **Family labels ≠ raw VT names.** If self-labelling, normalize AV labels with **AVClass** so "family" is consistent across samples.

### 4.2 Delta extraction (HPC)

Only **new** binaries need decompilation; the existing 1,800 graphs are reused as-is.

| Class | New binaries needed |
|-------|--------------------:|
| Locker | +154 |
| Winwebsec | +133 |
| Zbot | +141 |
| Zeroaccess | +134 |
| Mediyes | +0 |
| Benign | +~169 |
| **Total** | **~730** |

Extraction: **all 3 decompilers × CFG + FCG** (decision confirmed — keeps the entire 3×2 matrix consistent at the new scale so O1/O2/O3/O4 all remain comparable), via the existing `src/decompiler/batch_runner.py` (multiprocessing, 300 s/binary timeout, failures logged to `batch_results.csv`). On the HPC box (~24–32 threads, run in tmux with `--workers 24`) this is roughly **one day**, with angr CFG the slowest component. Skip any hash already present in the graph directories.

Then regenerate the intersection manifest with the existing `scripts/generate_manifest.py` (a binary counts only if **all** tools succeeded on it) → `data/common_graphs/common_manifest_v2_labeled.txt`, extending `data/common_graphs/` in place.

**Safety:** raw malware binaries stay on the HPC box only — never on the dev laptop, never in git (`.gitignore` already excludes `*.exe/.dll/.bin` and `data/`). Only graph pickles and manifests move.

### 4.3 One corpus, three manifest views

Manifests are the project's experiment router (family labels are parsed from `Family/<sha1>` lines; the dataset loader silently skips families not in `FAMILY_TO_LABEL` — a property we exploit for LOFO). Build three views:

| Manifest | Contents | Serves |
|----------|----------|--------|
| `manifest_v2_balanced6.txt` | ~250–270 per class × 6 (benign subsampled to match) | O3 6-class, **all of O4**, O2 feature reports |
| `manifest_v2_binary.txt` | all benign + all malware (≈ 850 + 1,450) | Binary detection, Z2, Z3; class weights handle the ratio |
| `manifest_v2_lofo_{family}.txt` × 5 | binary manifest minus one malware family | Z1 LOFO training (held-out family = test set) |

Small helper script: `scripts/build_manifests_v2.py` (dedup → sample → emit all seven files, one seed, logged).

### 4.4 Re-runs at the new scale

Once `manifest_v2_*` exists, re-run with existing entry points (no new code):

- **O2:** `python src/features/pe_feature_pipeline.py --manifest ...balanced6 --output results/feature_report_pe_v2`
- **O3:** `python src/models/evaluate.py` against v2 manifest → `results/evaluation_v2/` (RF/SVM/XGBoost + GCN/GIN, all 6 graph types)
- **O4:** all of Completion Plan Phase B (B1 stats + Kruskal–Wallis, B2 t-SNE, B3 GNNExplainer) on the balanced manifest — this is where the balance pays off
- **O1 (optional):** stability spot-check on ~50 new binaries to confirm determinism holds on fresh samples

---

## 5. Zero-Day Detection System (P1 — the centerpiece)

Three complementary experiments, ordered by evidential weight. All outputs → `results/zero_day/`.

### Z1 — Leave-One-Family-Out (LOFO) generalization ⭐ the headline result

**Question answered:** *"If a brand-new malware family appears, does the detector still flag it?"*

**Design:** 5 experiments. In each, train the **binary** (benign-vs-malware) detector with one malware family entirely excluded from train/val; the held-out family becomes the test set (plus held-out benign for the FPR side).

- Model: GIN, FCG, h=128, l=3 — the configuration already proven at 95.93% acc / 0.9943 AUC on the full binary task (`results/binary_gnn_results/comparison_table.md`). Also run GCN as a secondary.
- Implementation: `scripts/run_lofo.py`, cloned from the orchestration pattern in `scripts/run_binary_gnn_search.py` (subprocess over `src/models/train.py --binary`, `--checkpoint-suffix lofo_{family}`, aggregate to JSON). LOFO manifests come free from §4.3 — the loader's skip-unknown-families behavior means excluding a family is just filtering manifest lines.
- **Metrics:** per-family detection rate (recall on the unseen family), AUROC, TPR@1%FPR. Report per family — a table like:

| Held-out family | Detection rate | AUROC | TPR@1%FPR |
|-----------------|---------------|-------|-----------|
| Locker | … | … | … |
| Mediyes | … | … | … |
| Winwebsec | … | … | … |
| Zbot | … | … | … |
| Zeroaccess | … | … | … |

**Schedule:** run first on the current 1,800 set (Week 2 — cheap, immediate result, de-risks the panel requirement early), re-run on the expanded set (Week 3) for the final numbers.

**Outputs:** `results/zero_day/lofo_results.csv`, `lofo_report.md`, per-family ROC plot.

### Z2 — Open-set recognition ("Unknown" verdict)

**Question answered:** *"Can the deployed system say 'I don't know this family' instead of guessing?"*

**Design:** take the 6-class model (fresh Phase-A GIN, plus XGBoost for the webapp path) and add a rejection rule: if max class probability < τ (or energy score below threshold), output **Unknown**. τ is calibrated on the **validation split only** (e.g., the value giving 95% acceptance of correctly-classified validation samples) — never tuned on the unknowns.

- Evaluation unknowns, two tiers:
  1. **LOFO-held-out family** as the unknown class (reuses Z1 checkpoints; zero new data).
  2. *Stretch:* 50–100 samples from 2–3 **modern families via MalwareBazaar** (abuse.ch, CC0, family-tagged) — "our 2013-era-trained model flags 2026 malware as Unknown-but-suspicious" is a memorable demo line. Handle on HPC only.
- Implementation: `scripts/run_openset_eval.py` — load checkpoint, sweep τ, emit curves.
- **Metrics:** unknown-detection rate at fixed known-class accuracy; OSCR-style curve (correct-known-classification rate vs false-unknown rate).

**Outputs:** `results/zero_day/openset_report.md`, threshold-sweep plot, chosen τ recorded for the webapp.

### Z3 — Anomaly-detection baseline

**Question answered:** *"Does the learned model actually beat a classical novelty detector?"*

One-Class SVM and Isolation Forest trained on **benign only**, applied to all malware: run once on the 36 handcrafted features (existing O2 pipeline output) and once on GNN graph embeddings (extract via forward hook before the classifier head — same hook Phase B2's t-SNE needs, write it once). Cheap (~half a day), and gives Z1/Z2 a baseline to beat — panels respect a beaten baseline far more than a lone number.

**Output:** `results/zero_day/anomaly_baseline.md`.

---

## 6. Webapp Zero-Day Demo (O5 + P1)

The final-evaluation demo runs through `webapp/backend/app.py`. Changes, in order:

1. **Serve a real model (G1 fix):** export XGBoost + scaler to `models/checkpoints/xgboost_radare2_cfg.pkl`. The response's `model_used` field must show the real model — check this before every demo rehearsal.
2. **Open-set verdict:** in `_classify_features`, apply the Z2-calibrated threshold τ: if max probability < τ → `predicted_class: "Unknown (possible novel malware)"`, `risk_level: "HIGH"`, and add a `novelty_score` field (e.g., `1 − max_prob`) to the `classification` object. The response schema already carries `probabilities`, `graph_stats`, and `graph_visualization` — the verdict slots in without restructuring.
3. **Frontend (`webapp/frontend/app.js` / `index.html`):** display novelty score against the threshold (simple bar with a marked cutoff), and style the Unknown verdict distinctly (amber/red).

### Demo script for the panel (rehearse this)

| Step | Upload | Expected result | Point being made |
|------|--------|-----------------|------------------|
| 1 | Clean benign .exe (e.g., a portable app) | `Benign`, risk LOW | System doesn't cry wolf |
| 2 | Known-family sample (e.g., Zbot from test set) | Correct family, risk HIGH, family probabilities shown | 6-class classification works |
| 3 | **Sample from a family excluded at training time** (LOFO checkpoint serving) | `Unknown (possible novel malware)`, risk HIGH | **Zero-day proxy, live** |
| 4 | *(stretch)* Modern MalwareBazaar sample | Unknown/HIGH | Generalizes beyond the studied era |

Step 3 is the money shot — it demonstrates, live, exactly what the panel asked for.

---

## 7. Rigor Upgrades (strengthens O3; condensed from Completion Plan Phase F)

| Item | Action | Depends on |
|------|--------|-----------|
| Multi-seed results | After G2 (`--seed`), rerun each headline config with 3–5 seeds; report **mean ± std** everywhere. Orchestrator `scripts/run_multiseed_gnn.py` (clone the `run_binary_gnn_search.py` pattern). | G2 |
| Dedup honesty check | WL-hash duplicate rate within/across splits; accuracy before/after dedup (§4.1 does the dedup; this reports it). | §4.1 |
| Significance tests | McNemar's test on key model/decompiler comparisons; state explicitly when rankings are **not** significant. | multi-seed |
| Non-graph baseline | PE-level features (size, entropy, section/import counts) into the same RF/XGBoost harness — proves graphs *help*, not just *work*. | — |
| Cross-decompiler matrix | Train on tool A's graphs, test on tool B's (3×3, FCG) — links O1 to O3; the experiment only a multi-decompiler project can run. | — |

**Related-work framing update:** Gao et al. (2022) used DikeDataset; we now use the figshare set, so the comparison is repositioned as *"same GIN architecture, topology-only node features (5-dim) vs MiniLM text embeddings (384-dim)"* — an architecture/feature comparison, not a same-dataset benchmark. Our additions over Gao et al.: multi-decompiler stability, 6-class families, explainability (O4), and unseen-family generalization (P1).

---

## 8. Week-by-Week Timeline

### Week 1 — Base completion + unblock everything
- Execute Completion Plan **Phases A–E** (GIN 6-class retrain overnight on HPC; O4 scripts B1–B3; impact matrix; webapp response fields; report skeleton)
- Fix **G1** (export webapp model) and **G2** (`--seed`); correct README (G4)
- Download figshare set on HPC; build download list per §4.1; **start delta extraction** (~730 binaries × 3 tools × 2 graphs, tmux)

### Week 2 — Zero-day first results (on the current 1,800 set)
- **Z1 LOFO on 1,800** → first per-family unseen-detection table (de-risks the panel ask immediately)
- **Z3 anomaly baseline**; write the GNN embedding hook (shared with B2 t-SNE)
- Extraction completes → `generate_manifest.py` → build the three v2 manifest views (`build_manifests_v2.py`); dedup report
- Multi-seed reruns overnight

### Week 3 — Expanded-scale results + open-set + webapp
- Re-run O2 features, O3 full evaluation, O4 Phase B on **balanced v2 manifest**
- **Z1 re-run at v2 scale** (final headline numbers); **Z2 open-set** eval + τ calibration
- Webapp: Unknown verdict + novelty score + frontend display; end-to-end test of all 4 demo steps
- Cross-decompiler matrix; significance tests

### Week 4 — Freeze, write, rehearse
- *(stretch)* MalwareBazaar modern-family unknowns
- **Freeze all results**; final report (`docs/FYP_Final_Report.md`, per Completion Plan Phase E, now including a Zero-Day chapter with Z1/Z2/Z3)
- Slides + **two full demo rehearsals** (check `model_used` is not "Heuristic" each time)
- Buffer for slips — nothing new starts in Week 4

---

## 9. Deliverables Checklist & Evaluation-Day Storyline

| Artifact | Serves | Week |
|----------|--------|------|
| `results/evaluation/` refresh (Phase A fix) | O3 | 1 |
| `results/unique_structures/` (stats, t-SNE, explainer) on balanced v2 | **O4** | 1→3 |
| `data/common_graphs/common_manifest_v2_labeled.txt` + 3 manifest views | foundation | 2 |
| `results/zero_day/lofo_results.csv` + `lofo_report.md` | **P1** | 2→3 |
| `results/zero_day/openset_report.md` + calibrated τ | **P1** | 3 |
| `results/zero_day/anomaly_baseline.md` | P1 rigor | 2 |
| `results/evaluation_v2/`, `results/feature_report_pe_v2/` | O2, O3 | 3 |
| `results/rigor/` (multi-seed, dedup, significance, cross-decompiler) | O3 | 2–3 |
| Webapp with real model + Unknown verdict | O5 + P1 | 3 |
| `docs/FYP_Final_Report.md` incl. Zero-Day chapter | all | 4 |

**10-minute presentation storyline:**
1. *Problem & objectives* (1 min) — five supervisor objectives + panel's zero-day requirement.
2. *Pipeline* (1 min) — 3 decompilers × 2 graphs, shared manifest, balanced expanded dataset.
3. *O1–O3 results* (2 min) — stability finding; balanced 6-class results with mean±std; graphs beat the non-graph baseline.
4. *O4* (2 min) — per-family structural signatures: stats + t-SNE + explainer subgraphs.
5. *Zero-day* (3 min) — LOFO table, open-set curve, **live demo step 3: unseen family → Unknown/HIGH**.
6. *Limitations & future work* (1 min) — dataset era, sampled families, adversarial robustness — stated *before* the panel asks.

---

## 10. Risks & Fallbacks

| Risk | Mitigation / fallback |
|------|----------------------|
| Extraction failures shrink a family below target | Manifest = successes only; balanced manifest trims all classes to the smallest family — the design degrades gracefully (e.g., 240/class instead of 270) |
| Locker ceiling (300) caps the whole balanced design | Accepted by design; state as a dataset limitation. Do **not** oversample/duplicate Locker |
| HPC unavailable at a critical moment | LOFO/open-set on the existing 1,800 graphs runs on the laptop (FCGs are small); only extraction and multi-seed sweeps truly need the HPC |
| Live-malware handling | Raw binaries on HPC only; `.gitignore` already blocks binaries/data; webapp demo uses archived samples locally, never fresh downloads on the presentation machine |
| Threshold τ overfits to known unknowns | Calibrate on validation knowns only; report sensitivity of results to τ ± 20% |
| MalwareBazaar stretch goal slips | It's a stretch for a reason — Z1+Z2 on figshare families fully satisfy P1 without it |
| Timeline slip | Priority order is fixed: Phases A–E → Z1@1,800 → v2 dataset → Z1/Z2@v2 → webapp → stretch. **Z1 on the 1,800 set alone already answers the panel's requirement** — everything after amplifies it |

---

*This plan was designed around verified repository state (code audit of `train.py`, `malware_graph_dataset.py`, `webapp/backend/app.py`, manifests, and checkpoints) and the published figshare dataset statistics. Key numbers: current manifest 1,800 samples (Benign 831 / Locker 146 / Mediyes 331 / Winwebsec 167 / Zbot 159 / Zeroaccess 166); expansion target 300/malware-family + 1,000 benign ≈ 730 new binaries to extract.*
