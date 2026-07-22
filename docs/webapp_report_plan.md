# Webapp Report Plan — A UI that Analyzes a Binary File and Generates a Report (O5)

**Status:** planning document (no code implemented yet) · **Date:** 2026-07-15 · **Branch:** `finalize-decompiler`
**Supervisor requirement addressed:** *"Create a UI that could analyze a binary file and generate a report"* (Dr. Kaveen Liyanage, project summary).
**Depends on:** `docs/decompiler_comparison_plan.md` (supplies the real trained model) and `docs/family_pattern_discovery_plan.md` (supplies the per-family signature explanations). The webapp must **degrade gracefully** when those artifacts don't exist yet — the demo never breaks.
**Runs on:** any machine (Windows dev / Linux box); inference uses radare2 only (no JVM/Ghidra needed at serve time).

---

## 1. Purpose and requirement mapping

The supervisor's sentence decomposes into three capabilities:

| # | Capability | Status today |
|---|-----------|--------------|
| a | **Analyze** an uploaded binary end-to-end with a *real* trained model | ✗ — the advertised model file doesn't exist; every verdict comes from a hard-coded heuristic |
| b | **Explain** the verdict — *why* does the app say Zbot? | ✗ — only a one-line canned family description |
| c | **Generate a report** — a downloadable, citable artifact | ✗ — results exist only on screen and vanish on refresh |

A prototype already exists (`webapp/` — FastAPI backend, vanilla HTML/JS frontend, vis.js graph view) and covers upload → extraction → features → verdict → visualization. `implementation_plan.md` (Phase 6) scoped O5 as "minimal acceptable"; this plan defines the full version while keeping the app runnable at every intermediate stage.

---

## 2. Current-state audit

**Implemented ✓** (keep as-is):
- Drag-and-drop upload with extension/size checks (`webapp/backend/app.py:97`).
- Pipeline: save to sandbox → radare2 `extract_cfg()`/`extract_cg()` → 36 features (reuses `src/features/topological_features.py` + `spectral_features.py`) → verdict → cleanup (`app.py:482-640`).
- Interactive graph visualization (vis.js, top-500 nodes by degree, centrality coloring, `app.py:329`, `app.js:265`).
- Per-family probability bars, feature tables, file metadata (SHA-256), health endpoint.

**Missing / broken ✗** (what this plan fixes):

| Gap | Evidence |
|-----|----------|
| **Phantom model** — loads `models/checkpoints/xgboost_radare2_cfg.pkl`, which does not exist; always falls back to `_heuristic_classify`; `/api/models` shows hard-coded fake accuracies | `app.py:203`, `app.py:230`, `app.py:449` |
| **No report artifact** — no download, no persistence; every analysis is ephemeral | `app.js:146`, cleanup at `app.py:643` |
| **No explainability** — Phase 6 planned explainer-highlighted subgraphs; absent | `implementation_plan.md:725-775` |
| **No decompiler timeout** — a packed/pathological binary can hang the request thread indefinitely | `app.py:121` (no timeout parameter anywhere) |
| **Weak upload validation** — trusts the client-declared size header; no PE magic-byte check (extension only) | `app.py:97` |
| **Config ignored** — `config/config.yaml:107-113` webapp block exists but `app.py` re-hardcodes every value | `app.py:44,70-71` |
| **Frontend nits** — API base hard-coded to `127.0.0.1` while backend binds `0.0.0.0`; progress bar animation is fake timings, not real progress | `app.js:6`, `app.js:81-143` |
| **No tests** — `tests/` has nothing that touches the webapp | — |

---

## 3. Target pipeline (per-stage specification)

```
upload → validate → extract (radare2, timeout) → 36 features
       → classify (real model; labeled fallback) → explain (family signatures)
       → report JSON → on-screen panel + downloadable HTML report
```

### 3.1 Validate
- Check the **actual byte count** of the saved file, not the client-supplied header.
- **PE magic-byte check**: file must start with `MZ` and contain a valid `PE\0\0` signature at the header offset (a 4-line check with the `pefile` library or plain `struct`). Extension checks alone are trivially spoofable.
- Size/extension limits read from `config.yaml` (`webapp.max_upload_size_mb`, `webapp.allowed_extensions`) instead of hard-coded constants.

### 3.2 Extract
- Wrap the radare2 call in a **timeout** (reuse `config.decompiler.timeout_seconds`, currently 300 s), via `concurrent.futures` with a worker or a subprocess — a hung decompiler must return a structured stage-failure JSON, not freeze the server.
- On failure, the response says *which stage* failed and why (validation / extraction / features / classification), so the UI can show a precise message.

### 3.3 Classify — the credibility fix
- **Primary model:** a real `models/checkpoints/xgboost_radare2_cfg.pkl` — trained once by a new one-off script (`scripts/train_webapp_model.py`) on the **balanced v2 feature matrix** (radare2 CFG features, cluster-aware split from the decompiler plan), saved together with a `webapp_model_metrics.json` (test macro-F1, per-class F1, training manifest, git hash, date). The load path already exists in the code (`app.py:203`) — only the artifact is missing.
- **Optional GNN path:** reuse the committed `.pt` checkpoints with `nx_to_pyg` from `src/models/malware_graph_dataset.py` (the 5 topology-derived node features are computable for any uploaded graph, so checkpoints are input-compatible).
- **Heuristic fallback stays** but only as an explicit *demo mode*: the UI shows a visible amber banner "No trained model loaded — heuristic demo result", and the report marks the verdict as non-model-based. No more silent substitution.
- `/api/models` becomes truthful: it reports the metrics from `webapp_model_metrics.json` for models actually present on disk, and lists absent ones as "unavailable".

### 3.4 Explain — the O4 tie-in
- Load `results/patterns/family_signatures.json` (output of the family pattern-discovery plan). For the uploaded binary, compute its signature-relevant features/motifs and render a **"Why this verdict"** panel: which of the predicted family's signature criteria matched (✓) or didn't (✗), each with the plain-language sentence from the signature card (e.g. "Dense star topology: this graph's density 0.081 is in the typical Zeroaccess range 0.05–0.12 ✓").
- Highlight the signature-relevant nodes (hubs / motif participants) in the existing vis.js graph view.
- **Fallback:** if the signatures JSON doesn't exist yet, show today's static family description with a note that pattern-based explanation is pending.

### 3.5 Report — the deliverable artifact
- A versioned `report` block in the analyze response and persisted to disk, containing: file metadata + SHA-256, verdict + confidence + all per-family probabilities, graph statistics, top features compared against family-typical ranges, the signature-match explanation, **model provenance** (model file, training manifest, metrics, git hash), timestamp, and a fixed disclaimer ("static analysis of a suspected malware sample; do not execute").
- Server renders it to a **self-contained HTML report** (single file, inline CSS, embedded graph snapshot) via a Jinja2 template at `GET /api/report/{analysis_id}`, with a **Download report** button in the UI. HTML is chosen over a PDF library to avoid heavy dependencies — the browser's print-to-PDF produces the PDF for the thesis demo.
- **Light persistence:** report JSONs (never binaries) stored in `data/webapp_reports/{analysis_id}.json`; `GET /api/history` lists recent analyses (filename, verdict, time, link to report). The uploaded binary itself is still deleted immediately after analysis — unchanged security posture.

---

## 4. Security and safety (static-analysis posture)

**Nothing is ever executed.** The decompilers parse bytes; the binary never runs. This is the core safety property and is stated in the UI and the report. Hardening beyond that:

1. PE magic-byte + true-size validation (§3.1) — reject disguised uploads early.
2. Per-request extraction timeout (§3.2) — no denial-of-service via pathological binaries.
3. Sandbox cleanup on **all** paths, including exceptions (context-manager/`finally`), UUID-prefixed filenames (already present, `app.py:519`).
4. CORS restricted to configured origins (currently `*`), origins listed in `config.yaml`.
5. Simple per-IP rate limit and a concurrent-analysis cap (protects the single-machine demo).
6. No binary retention; only derived JSON reports are stored.
7. Live-sample handling still follows `docs/malware_handling_sop.md` (isolated VM for the demo).

---

## 5. Frontend upgrades

- **Download report** button (links to `/api/report/{id}`).
- **Explanation panel** — signature criteria with ✓/✗ marks (§3.4).
- **Honest model badge** — green "Model: XGBoost (test macro-F1 0.xx)" vs amber "Demo heuristic — no model loaded".
- **History view** — a simple list from `/api/history`.
- **Real progress** — replace the fake animated step timings (`app.js:81-143`) with stage results from the response (or a lightweight status endpoint); a step turns green only when its stage actually finished.
- **Same-origin API base** — derive from `window.location` instead of the hard-coded `http://127.0.0.1:8000` (`app.js:6`), so the app works when served from the Linux box.

---

## 6. Files to create/modify (deferred until go-ahead)

| # | File | Kind | Purpose |
|---|------|------|---------|
| 1 | `scripts/train_webapp_model.py` | new | one-off: fit XGBoost on the balanced-v2 radare2-CFG feature matrix (cluster-aware split) → the pkl + `webapp_model_metrics.json`; run on the Linux box |
| 2 | `webapp/backend/validation.py` | new | PE magic-byte + size checks, config-driven |
| 3 | `webapp/backend/pipeline.py` | new | extraction-with-timeout, features, classification (model registry + labeled fallback) — logic moved out of `app.py` |
| 4 | `webapp/backend/report.py` | new | report JSON assembly, persistence, history listing |
| 5 | `webapp/backend/signatures.py` | new | signature loading + match evaluation (graceful when JSON absent) |
| 6 | `webapp/backend/templates/report.html` | new | Jinja2 self-contained HTML report |
| 7 | `webapp/backend/app.py` | modify | thin route layer over 2–5; config wiring; new `/api/report/{id}`, `/api/history`; truthful `/api/models`; CORS from config |
| 8 | `webapp/frontend/{index.html,app.js,style.css}` | modify | §5 items |
| 9 | `tests/test_webapp.py` | new | FastAPI `TestClient`, Windows-runnable with mocked extractor: health; non-PE rejected (magic bytes); analyze round-trip on a crafted minimal PE stub / mocked graph; report endpoint returns valid HTML; heuristic fallback is labeled |

A modest module split (2–5) is recommended over keeping the 660-line single file — each stage becomes independently testable; routes stay in `app.py` so the launch command is unchanged.

---

## 7. Rollout & degradation matrix

The app must be demo-able at every stage of the other pipelines:

| State | Classifier | Explanation | Report |
|-------|-----------|-------------|--------|
| **Today** (no artifacts) | heuristic, amber "demo mode" banner | static family description + "pattern explanation pending" | full report generated, provenance says "heuristic — not model-based" |
| **After O3 pipeline** (trained pkl committed) | real XGBoost verdict + true metrics badge | as above | provenance shows model file, metrics, manifest, git hash |
| **After O4 pipeline** (signatures JSON committed) | as above | full ✓/✗ signature-match panel + highlighted graph nodes | report includes the signature-match explanation |

Rollout order: implement §6 items 2–9 first (works immediately in demo mode) → run `train_webapp_model.py` after the decompiler-comparison pipeline's feature matrix exists → signature integration activates automatically when `family_signatures.json` appears.

---

## 8. Limitations (stated in the report footer and the thesis)

- **radare2-only inference** — chosen because it is the fastest extractor with no JVM/`GHIDRA_HOME` requirement at serve time; verdicts may differ from angr/Ghidra-based training results (quantified by the decompiler comparison's transfer experiment E4).
- **Packed binaries** — static extraction may recover only an unpacker stub; when the graph is degenerate (below the O4 minimum-size threshold), the report displays an explicit low-confidence caveat instead of a confident verdict.
- **Prototype scope** — single-user demo: no authentication, no multi-tenancy; rate limiting is a courtesy guard, not production security.
- **Families** — the model knows exactly 6 classes (Benign + 5 families from a ~2012 corpus); anything else is forced into the nearest class. The report states this.

---

## 9. References

- FastAPI documentation (uploads, `TestClient`); vis.js Network documentation.
- Pendlebury, F. et al. *TESSERACT: Eliminating Experimental Bias in Malware Classification.* USENIX Security 2019 — deployment-realism framing for the report's caveats.
- Internal: `docs/decompiler_comparison_plan.md` (model + dataset artifacts), `docs/family_pattern_discovery_plan.md` (signature JSON contract), `docs/malware_handling_sop.md` (sample handling), `implementation_plan.md` Phase 6 (original O5 scope).
