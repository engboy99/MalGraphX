# Zero-Day Malware Identification — Research Evaluation and Recommended Direction

**Status:** analysis + recommendation document (no code changed) · **Date:** 2026-07-15 · **Branch:** `finalize-decompiler`
**Subject:** the teammate's zero-day/novel-malware detection implementation in `src/anomaly/`, requested by the evaluation panel.
**Companion documents:** `docs/Final_Evaluation_Master_Plan.md` (the panel-facing Z1/Z2/Z3 methodology), `docs/decompiler_comparison_plan.md`, `docs/family_pattern_discovery_plan.md`, `docs/webapp_report_plan.md`.

> **Framing rule carried through this whole document** (from the Master Plan §2): static analysis cannot *prove* literal zero-day detection — no one has tomorrow's malware today. The academically accepted proxies are **leave-one-family-out (LOFO)** evaluation ("pretend family X was never seen; can we flag it as unknown?") and **open-set recognition** ("classify known families, but *reject* inputs that belong to none"). Everything below uses that framing.

---

## Phase 1 — Understanding the Existing Work

### 1.1 Overall architecture

`src/anomaly/` is a "Phase 2" open-set detection track: **six detectors** orchestrated by one script, all consuming artifacts the main project already produces.

```
                    ┌─ 36 handcrafted features (CSV) ──► 2a Isolation Forest
                    │  (feature_matrix_ghidra_fcg.csv)   2b Deep SVDD
raw graphs ─────────┤
(ghidra FCG, PyG)   └─ 64-dim GCN embeddings ──────────► 2c MC Dropout
                       (penultimate layer of              2d Mahalanobis distance
                        best_gcn_ghidra_fcg.pt)           2f UMAP + HDBSCAN clustering

2a+2b+2c+2d ──► 2e Ensemble (equal weights 0.25 each, threshold 0.5) ──► alert JSON
```

Entry point: `src/anomaly/run_phase2.py` (`main()` at line 410), writing to a timestamped `results/phase2/<timestamp>/` directory.

### 1.2 Workflow

1. Load the 36-feature CSV; split 70/15/15 with seed 42 (`run_phase2.py:481-487`).
2. Load PyG graph loaders via the existing `get_train_val_test_loaders` (`run_phase2.py:108-117`).
3. Extract 64-dim graph embeddings by manually re-running the GCN's convolution layers + mean pooling, stopping before the classification head (`mahalanobis.py:145-169`, `novel_clustering.py:141-156` — correct against the real architecture in `src/models/gnn_models.py:15-23`).
4. Run each detector, compute a leave-one-family-out ROC-AUC where implemented, save JSONs/plots.
5. Ensemble the four scores; cluster the embeddings; flag "Novel" clusters.

### 1.3 Algorithms and ML techniques (with the decision rules)

| Detector | Technique | Decision rule | Reference cited |
|----------|-----------|---------------|-----------------|
| 2a | **Isolation Forest** (200 trees) on 36 features | normalized anomaly score ≥ tuned threshold; contamination grid-searched over {0.05–0.20} | standard sklearn |
| 2b | **Deep SVDD** — a small MLP (36→128→64→32) trained to pull all training points toward one fixed centre; far = anomalous | raw distance-to-centre (the computed radius/ν is **never used** — dead code, `deep_svdd.py:296-322`) | Ruff et al. 2018 |
| 2c | **MC Dropout** — run the GCN 50 times with dropout active; high disagreement (predictive entropy) = unfamiliar input | entropy ≥ 95th percentile of validation entropy | Gal & Ghahramani 2016 |
| 2d | **Mahalanobis distance** — fit one Gaussian per family in embedding space (shared covariance); distance to the *nearest* family = novelty score | distance ≥ 95th percentile of validation | Lee et al. 2018 |
| 2e | **Ensemble** — weighted mean of the four scores | 0.25 each, flag if ≥ 0.5 (uncalibrated) | — |
| 2f | **UMAP (2-D) + HDBSCAN** clustering of embeddings | a cluster is "Novel" if its centroid is > **1.5** (Euclidean, in UMAP space) from every known-family centroid (`novel_clustering.py:81,257-286`) | — |

### 1.4 Feature extraction

Two representations: (a) the project's **36 handcrafted graph features** (10 topological + 20 Laplacian eigenvalues + 3 HKS + 3 WKS) for IF/SVDD; (b) **64-dim GCN penultimate embeddings** (learned from 5 topology-derived node features, mean-pooled per graph) for the rest. Both reuse existing project components — a genuine strength.

### 1.5 Strengths

- **Clean modular engineering:** one module per detector, consistent APIs, save/load round-trips, lazy imports, seed 42 everywhere, a 20+ test suite.
- **Sensible, correctly cited detector choices** — these are the standard families of OOD (out-of-distribution) methods.
- **Two of the six LOFO protocols are correct:** Isolation Forest (`isolation_forest.py:213-263`) and Deep SVDD (`deep_svdd.py:337-383`) genuinely refit without the held-out family — the honest way to simulate a zero-day.
- **Reuses project infrastructure** (features, dataset loaders, GCN checkpoint) instead of reinventing it.
- **Webapp hook ready:** `generate_alert()` (`ensemble_ood.py:376`) emits a dict shaped for the FastAPI backend.

### 1.6 Weaknesses (each verified in code)

1. **It has never been run.** Neither `results/phase2/` nor `results/zero_day/` exists. Every number in `README_phase2.md`'s results table (lines 139–152: IF 0.70–0.82 … Ensemble 0.80–0.92) is explicitly a *literature-based target*, not a measurement. Nothing here may be presented to the panel as an achieved result.
2. **MC Dropout is a silent no-op.** `_enable_dropout` (`mc_dropout.py:45-53`) switches `nn.Dropout` *modules* to train mode — but the GCN has **no** dropout module; it uses functional `F.dropout(..., training=self.training)` (`gnn_models.py:21`). With the model in eval mode, dropout never activates, so all 50 "stochastic" passes are identical. The reported "uncertainty" is just the entropy of one deterministic softmax. The detector measures nothing.
3. **The Mahalanobis "LOFO" leaks.** Its class Gaussians are fitted once on **all six families**; "holding out family X" only relabels the test set — the model has already seen X (`mahalanobis.py:313-350`). That is not leave-one-family-out; its AUC would be invalid as a zero-day proxy.
4. **The Ensemble LOFO mixes valid and invalid folds.** IF and SVDD are correctly refit per fold, but the MC and Mahalanobis scores are computed once on full data and reused in every fold (`ensemble_ood.py:229-283`) — half the ensemble leaks the "unseen" family every time.
5. **The novelty threshold is a magic number.** "Distance > 1.5 in 2-D UMAP space" is scale-arbitrary: UMAP coordinates have no fixed units and the layout changes between fits. Clustering in 2-D also throws away most of the 64-dim structure.
6. **Calibration uses the wrong proxy.** Contamination/thresholds are tuned by treating *known* malware families as "novel" (`run_phase2.py:147`) — the model tunes against data it will later be trained on.
7. **A label-alignment landmine:** the Mahalanobis labels come from re-iterating the graph loader while the clustering labels come from the CSV split (`run_phase2.py:542,566`); the two orderings are not guaranteed to match — scores could be silently paired with wrong labels.
8. **Tests validate plumbing, not science.** All tests use synthetic Gaussian data; they check shapes, ranges, and file round-trips. They pass today with every bug above present; `novel_clustering.py` has no test at all.
9. **The code diverges from the panel-facing plan.** `Final_Evaluation_Master_Plan.md` §5 specifies Z1 (LOFO), Z2 (open-set threshold sweep with OSCR curves), Z3 (One-Class SVM + IF trained on *benign only*), outputs in `results/zero_day/`. The code implements a different detector set, trains IF on all families, has no One-Class SVM, no OSCR, and writes elsewhere.

### 1.7 Scalability, novelty, expected accuracy, contribution (as-is)

- **Scalability:** fine at project scale (≈2,000 binaries; embeddings are 64-dim; all detectors train in minutes on CPU except SVDD/GCN passes which want a small GPU). No obstacle.
- **Novelty:** low-to-moderate. Every individual detector is a standard method from 2016–2018. The combination (ensemble over graph embeddings from decompiled binaries) is a reasonable *application*, not a new method.
- **Expected accuracy:** unknown — nothing has been measured. The literature-target table suggests LOFO AUC 0.70–0.92 is *plausible* for this kind of data, but two of the four LOFO protocols are invalid as written, so even a run today would produce partly meaningless headline numbers.
- **Research contribution as-is:** engineering scaffolding. Without a valid, executed evaluation there is no defensible claim.

---

## Phase 2 — Research Evaluation (vs 2023–2026 literature)

**Where the field is:** zero-day/unknown-malware detection research has consolidated around a few themes: (i) **open-set recognition** — classifiers with a principled "none of the above" option (OpenMax lineage; Vaze et al. 2022 showed a well-trained closed-set classifier with simple scores is a very strong open-set baseline); (ii) **post-hoc OOD scores** on trained networks — energy scores (Liu et al. 2020) and Mahalanobis variants remain top baselines through 2023–2025 benchmark suites (OpenOOD); (iii) **concept drift** handling in malware specifically — CADE (USENIX Sec. 2021) uses contrastive embeddings + distance to detect drifting/new families, with continual-learning follow-ups through 2023–2025; (iv) **sound evaluation** — TESSERACT's leakage/temporal-bias critique is now a de-facto reviewing checklist; (v) **graph-level OOD** benchmarks (GOOD and successors) formalize exactly the "train on some graph classes, detect unseen ones" setting this project needs; (vi) **conformal prediction** wrappers that give distribution-free error guarantees are increasingly used to make rejection thresholds principled rather than magic numbers.

Evaluation of the teammate's approach against that landscape:

| Criterion | Assessment |
|-----------|-----------|
| **Research novelty** | The detector set is standard (2016–2018 methods). What *is* uncommon — and this project uniquely enables — is (a) zero-day detection on **decompiler-derived graphs** with (b) **duplicate-aware (cluster-aware) evaluation** and (c) a **cross-decompiler** comparison of detectability. The novelty lives in the evaluation design, not the detectors. |
| **Practicality** | High — all inputs already exist in the project; the webapp hook exists. |
| **Complexity** | Moderate and appropriate for undergraduates; no exotic training, mostly post-hoc scoring on an existing GNN. |
| **Publication potential** | As-is: none (unvalidated). With the fixed protocol + cross-decompiler angle + statistics: a solid **workshop paper or strong FYP chapter** (e.g., security workshops or a regional conference). Not a top-venue method paper — and it shouldn't try to be. |
| **Evaluation difficulty** | Tractable: 5 malware families → 5 LOFO folds; with 3 decompilers × 5 seeds it is a few hundred cheap detector fits + reuse of existing GNN checkpoints. The hard part is *discipline* (no leakage, dedup honesty), not compute. |
| **Dataset requirements** | Already satisfied: balanced manifest v2 + `cluster_map.csv` (decompiler plan). Optional external validation on MalNet-Tiny would strengthen generality claims. No new data collection needed. |
| **Computational requirements** | Hours, not days: detectors are CPU-cheap; only GNN embedding extraction and optional retraining want the Linux GPU box. |

**Suitability verdict:** yes — this is a suitable undergraduate research extension, **provided the evaluation is rebuilt**. Panels reward sound protocol + honest claims far more than exotic models.

---

## Phase 3 — Identified Improvements

Ranked. "Difficulty" and "realistic?" are judged for an undergraduate team with ~10 weeks alongside other objectives.

| # | Improvement | Why it improves zero-day detection | Research value | Difficulty | Impact | Realistic? |
|---|------------|------------------------------------|----------------|-----------|--------|------------|
| 1 | **One shared, correct LOFO harness** used by *every* detector: for each held-out family, refit (or refit class statistics) strictly without it | Makes the headline numbers actually mean "can we flag an unseen family" — currently 2 of 4 protocols leak | Mandatory foundation | Low-Med (a driver script + refactor) | Critical | Yes |
| 2 | **Fix or drop MC Dropout** (simplest fix: call the model with a forward pass that applies functional dropout in training mode, or add an `nn.Dropout` module and reload weights) | Restores a real uncertainty signal — or removes a fake one | Honesty; a nice "we found and fixed this" story | Low | High (removes an invalid detector) | Yes |
| 3 | **Energy-based OOD score** from the existing GNN logits (one formula: `-logsumexp(logits)`) | The standard strong post-hoc baseline in 2023–2025 benchmarks; near-free since checkpoints exist | Modernizes the method set | Low | High | Yes |
| 4 | **Principled threshold calibration** — percentile-of-validation in the 64-dim embedding space, plus a **conformal prediction** wrapper (guaranteed false-alarm rate under exchangeability) instead of "1.5 in UMAP space" | Turns magic numbers into statistically defensible operating points; UMAP demoted to visualization only | Strong viva material (distribution-free guarantees) | Med | High | Yes |
| 5 | **Proper open-set metrics:** AUROC, FPR@95%TPR, and OSCR curves (as the Master Plan's Z2 already specifies) | AUC alone hides the operating point a real system must choose | Aligns with the panel-facing plan | Low | Med-High | Yes |
| 6 | **Dedup-honest zero-day evaluation:** all LOFO statistics on cluster representatives via `cluster_map.csv`; report full-set numbers as sensitivity | Prevents builder-kit duplicates from inflating "detection" of a held-out family (a TESSERACT-style bias no baseline paper handles for this corpus) | The project's most *original* evaluation asset | Low (artifact exists) | High | Yes |
| 7 | **Cross-decompiler zero-day matrix:** run the fixed LOFO across angr/Ghidra/radare2 graphs | Answers a question nobody else can: *does zero-day detectability depend on the decompiler?* Ties O1–O3 into the new requirement | The headline novelty | Med | High | Yes |
| 8 | **Multi-seed + statistics** (5 seeds, Friedman/Nemenyi across detectors — regime already defined in the decompiler plan) | Single-run OOD numbers are noisy; matched statistics make "detector A beats B" defensible | Consistency across the whole thesis | Low | Med | Yes |
| 9 | **Fix the label-alignment risk** (single source of truth for test-set names/labels shared by CSV and loader streams) | Prevents silently wrong scores | Correctness | Low | Critical if triggered | Yes |
| 10 | **Align outputs with the Master Plan** (Z1/Z2/Z3 naming, `results/zero_day/`, One-Class-SVM-on-benign baseline added) | One consistent story for the panel; benign-only training is the classic anomaly-detection framing currently missing | Coherence | Low | Med | Yes |

---

## Phase 4 — Recommended Direction: **Option B**

**Keep parts of the existing work and redesign the rest.**

**Keep** (roughly 60% of the code): the modular detector scaffolding; the correct IF/SVDD LOFO implementations; the Mahalanobis mathematics (means/tied covariance/min-distance — only its *evaluation* is wrong); the embedding-extraction code (verified correct against the GCN architecture); the seeding discipline; the test scaffolding; the `generate_alert()` webapp hook.

**Redesign:** the evaluation layer (one shared LOFO driver + calibration + open-set metrics + dedup honesty + statistics); MC Dropout (fix or drop); the novelty decision (embedding-space distance with conformal calibration — UMAP/HDBSCAN kept only as the *visualization* of discovered novel clusters); output layout aligned to the Master Plan.

**Why not Option A** (continue and improve incrementally): the defects are not rough edges — the two headline evaluators are *invalid by construction* (leaked LOFO) and one detector is a no-op. Building results on top of them would produce numbers that collapse under one sharp viva question. The evaluation layer must be rebuilt, not patched.

**Why not Option C** (start from scratch): the scaffolding, two valid LOFO protocols, embedding extraction, and tests represent weeks of competent work; the detector choices are the right ones. Discarding them buys no novelty (the novelty is in the evaluation design, which must be written either way) and adds timeline risk in an FYP with four other objectives.

Option B also gives the thesis an honest, attractive narrative: *"we audited an initial implementation, identified concrete methodological flaws (with evidence), and rebuilt the evaluation to current standards"* — that is exactly what panels want to see undergraduates able to do.

---

## Phase 5 — High-Impact Research Ideas (brainstorm)

Rated for: novelty, difficulty, expected gain, data, compute, time, undergrad suitability. ✅ = recommended, ◻ = optional stretch, ⚠ = too ambitious here.

1. ✅ **Energy-based OOD on the existing GNN** — post-hoc score from logits. Novelty: low alone (standard baseline) but mandatory for credibility. Difficulty: trivial. Expected: typically matches/beats softmax and MC approaches. Data/compute: existing checkpoints, minutes. Time: <1 week. *Do it.*
2. ✅ **Cross-decompiler zero-day detectability study** — the fixed LOFO matrix over angr/Ghidra/radare2 (+ CFG vs FCG). Novelty: **high in context** — no published work asks whether the decompiler changes unseen-family detectability; it unifies the whole FYP. Difficulty: medium (orchestration, not new math). Expected: new *findings*, whatever the numbers are. Time: 2–3 weeks on existing artifacts. *The headline.*
3. ✅ **Conformal prediction wrapper** for the rejection threshold — calibrate on a held-out set so "flag as novel" has a guaranteed false-alarm rate. Novelty: moderate (conformal OOD is a 2023+ trend, rare in malware graphs). Difficulty: low-medium (a few dozen lines; the subtlety is the calibration split). Time: 1 week. *Strong viva differentiator.*
4. ◻ **Supervised contrastive embedding + distance rejection (CADE-style)** — retrain the GNN with a contrastive loss so families form tight clusters, then distance-based novelty. Novelty: moderate (applying CADE's idea to decompiler graphs). Difficulty: medium-high (new training loop, loss tuning). Expected: literature suggests notable LOFO gains over softmax-based scores. Compute: GPU retraining (hours × seeds). Time: 2–3 weeks. *Best stretch goal if ahead of schedule.*
5. ◻ **Open-set head (entropic open-set / OpenMax)** — train the classifier itself to produce calibrated "unknown" behavior. Novelty: moderate. Difficulty: medium. Overlaps heavily with what energy + Mahalanobis already provide post-hoc; lower priority than #4.
6. ◻ **Few-shot novel-family adaptation** — after flagging a novel cluster, learn it from k=5–10 examples via prototypical networks on embeddings. Novelty: good story ("detect, then rapidly learn"). Difficulty: medium. Time: 2 weeks. Nice future-work chapter if not implemented.
7. ◻ **LLM-generated analyst explanations** — feed the flagged sample's signature features (O4) + detector scores to an LLM to draft a plain-language analyst note in the webapp report. Novelty: presentation-level, not research. Difficulty: low. Panel appeal: high in a demo. Keep clearly labeled as a usability feature, not a contribution.
8. ⚠ **Self-supervised graph pretraining (GraphCL-style) before OOD** — pretraining on unlabeled graphs then detecting. Real research value but needs careful augmentation design + compute; risky in the remaining time.
9. ⚠ **Hybrid static + dynamic analysis** — would require *executing* malware; violates the project's static-only safety posture and `docs/malware_handling_sop.md`. Rejected on safety and scope grounds.
10. ⚠ **Transformer/LLM binary-code embeddings trained from scratch** — data- and compute-hungry (weeks of GPU); pre-trained assembly models exist but integrating them properly is a project of its own. Too ambitious.

---

## Phase 6 — Comparison Table (ranked best → worst for THIS project)

| Rank | Method | Novelty | Difficulty | Expected performance | Research contribution | Time | Risk | Panel impression |
|------|--------|---------|-----------|----------------------|----------------------|------|------|------------------|
| 1 | **Option B core + cross-decompiler LOFO + conformal calibration** (ideas 1+2+3) | High (in context) | Medium | Valid AUROC/OSCR with CIs; findings either way | Sound zero-day proxy eval on decompiler graphs + a question no one has answered | 4–6 wks | Low | **Very high** — rigor + originality + builds on all prior objectives |
| 2 | + **Contrastive embedding (CADE-style)** on top of rank 1 | High | Med-High | Literature suggests best LOFO scores | Method + evaluation contribution | +2–3 wks | Medium | High (if it works) |
| 3 | **Energy + Mahalanobis post-hoc only** (minimal fix, single decompiler) | Low-Med | Low | Valid but unremarkable | Competent baseline study | 2–3 wks | Very low | Moderate |
| 4 | Open-set training head (entropic/OpenMax) | Medium | Medium | Comparable to post-hoc scores | Incremental over rank 1 | 2–3 wks | Medium | Moderate |
| 5 | Few-shot novel-family adaptation | Medium | Medium | Demo-level | Good future-work; thin as core | 2 wks | Medium | Moderate-high as add-on |
| 6 | **Option A** — run the existing code as-is and improve incrementally | Low | Low | *Invalid headline numbers* (leaked LOFO, no-op detector) | Negative — indefensible under questioning | 1–2 wks | **High (credibility)** | Poor once probed |
| 7 | Self-supervised pretraining first | High | High | Uncertain | Real but risky | 4+ wks | High | High only if successful |
| 8 | **Option C** — rebuild everything from scratch | — | High | Same as rank 1 at best | Same as rank 1, minus reuse | 6–8 wks | High (timeline) | No gain over B |
| 9 | Hybrid static+dynamic | High | Very high | Unknown | Violates safety SOP | ∞ here | Unacceptable | N/A |
| 10 | From-scratch binary transformers | High | Very high | Unknown | Out of scope | ∞ here | Very high | N/A |

---

## Phase 7 — Final Recommendation and Roadmap

> **"If this were my undergraduate project and I wanted to maximize marks, demonstrate innovation, and still finish on time:"**
>
> I would choose **rank 1: Option B — keep the teammate's scaffolding, rebuild the evaluation, and extend it with the cross-decompiler zero-day study and conformal calibration.** Reasons: (1) the marks in a research evaluation come from *defensible methodology* — a rebuilt, leakage-free LOFO with dedup honesty survives any viva question, while the current numbers would not survive one; (2) the innovation comes nearly free — the project already owns three decompilers' graphs, cluster-aware splits, and multi-seed checkpoints, so asking "does the decompiler change zero-day detectability?" is a genuinely novel question that costs orchestration, not invention; (3) the risk is low — every component either exists or is a small, well-understood piece; if the stretch goal (contrastive embeddings) fails, the core study still stands alone.

### System architecture

```
balanced manifest v2 + cluster_map.csv  (from decompiler-comparison plan)
        │
        ├─ 36-feature matrices (3 tools × 2 graph types)      ┐
        ├─ GNN checkpoints, 5 seeds per tool (rigor pipeline) ┤ inputs
        │                                                     ┘
   LOFO HARNESS (single driver, results/zero_day/)
        │  for each held-out family F (5 folds) × tool × seed:
        │    train/calibrate on families ≠ F (cluster-aware, dedup-honest)
        │    score all test binaries; label = (family == F)
        ├─ Detectors: IF · Deep SVDD · Mahalanobis (fixed) · Energy · [stretch: contrastive]
        ├─ Calibration: validation percentile + conformal wrapper (target FPR 5%)
        ├─ Metrics: AUROC · FPR@95TPR · OSCR · per-family tables · Friedman across detectors
        └─ Outputs: lofo_results.csv · significance_tests.md · novel-cluster visualizations (UMAP, viz-only)
                 └─► webapp alert (existing generate_alert() hook) + O5 report "Novelty" section
```

### ML pipeline & model selection
- **Detectors:** Isolation Forest (36 features), Deep SVDD (36 features), Mahalanobis (64-dim embeddings, refit per fold), Energy score (GNN logits), plus the Master Plan's benign-only One-Class SVM baseline (Z3). MC Dropout: fixed if cheap, else dropped with the bug documented.
- **Feature extraction:** unchanged — reuse the 36 handcrafted features and the verified embedding extractor.
- **Model selection:** the "best detector per tool" is chosen by mean LOFO AUROC across seeds *with* Friedman/Nemenyi confirmation, mirroring the decompiler plan's statistics regime.

### Evaluation strategy
5 malware families held out one at a time × 3 decompilers × 5 seeds; all statistics on cluster representatives (full-set as sensitivity); AUROC + FPR@95TPR + OSCR; conformal guarantee reported at the chosen operating point; explicit leakage-check PASS line, as in the other plans. Optional external check on MalNet-Tiny.

### Timeline (≈10 weeks, parallel with other objectives where possible)

| Weeks | Work |
|-------|------|
| 1–2 | Fixes: shared LOFO harness, Mahalanobis refit-per-fold, MC Dropout fix-or-drop, label-alignment single source of truth; unit tests that *would* catch these bugs |
| 3 | Energy score + One-Class SVM baseline; calibration + conformal wrapper |
| 4–5 | Full LOFO matrix on one decompiler (ghidra FCG) — validate the pipeline end-to-end, smoke → full |
| 6–7 | Cross-decompiler + CFG/FCG matrix on the Linux box; statistics + report generation |
| 8 | Webapp integration (novelty section in the O5 report) + documentation |
| 9–10 | Buffer / stretch goal (contrastive embedding) / thesis chapter writing |

### Risks
- **Only 5 LOFO folds** → wide confidence intervals; mitigated by 5 seeds and by reporting effect sizes, and honestly flagged (same low-power caveat as the GNN Friedman test in the decompiler plan).
- **Packed binaries** (radare2 stub graphs) may make "novelty" trivially detectable for some tool/family cells — the dedup-honest + minimum-graph-size rules from the O4 plan apply, and the cross-decompiler design turns this from a bug into a *finding*.
- **Dependency on the rigor pipeline** (manifest v2, checkpoints): if delayed, weeks 1–5 can run on the current common manifest with the caveat documented, then re-run.

### Future extensions
Few-shot adaptation of flagged novel families; temporal (date-based) splits if timestamps become available; contrastive pretraining; LLM-drafted analyst notes in the webapp report.

---

## References

- Lee, K. et al. (2018). *A Simple Unified Framework for Detecting Out-of-Distribution Samples and Adversarial Attacks* (Mahalanobis). NeurIPS.
- Ruff, L. et al. (2018). *Deep One-Class Classification* (Deep SVDD). ICML.
- Gal, Y. & Ghahramani, Z. (2016). *Dropout as a Bayesian Approximation.* ICML.
- Liu, W. et al. (2020). *Energy-based Out-of-Distribution Detection.* NeurIPS.
- Bendale, A. & Boult, T. (2016). *Towards Open Set Deep Networks* (OpenMax). CVPR.
- Vaze, S. et al. (2022). *Open-Set Recognition: A Good Closed-Set Classifier Is All You Need.* ICLR.
- Yang, L. et al. (2021). *CADE: Detecting and Explaining Concept Drift Samples for Security Applications.* USENIX Security.
- Pendlebury, F. et al. (2019). *TESSERACT: Eliminating Experimental Bias in Malware Classification.* USENIX Security.
- Angelopoulos, A. & Bates, S. (2023). *Conformal Prediction: A Gentle Introduction.* FnT ML.
- Gui, S. et al. (2022). *GOOD: A Graph Out-of-Distribution Benchmark.* NeurIPS D&B.
- Zhang, J. et al. (2023). *OpenOOD: Benchmarking Generalized Out-of-Distribution Detection.* NeurIPS D&B.
