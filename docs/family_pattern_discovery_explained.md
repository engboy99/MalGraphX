# Family Pattern Discovery — Simple Explanation

## What Is This Plan About?

This plan answers one big question: **"What makes each malware family structurally unique?"**

Right now, the classifier can say *"this file is Zbot"*, but it can't explain **why**. This plan adds the *why* — by finding specific graph patterns (fingerprints) that each malware family tends to have.

---

## The Core Idea

Every malware binary is turned into a **graph** (a network of function calls). Different malware families build their code differently, so their graphs look different. This plan finds those differences using **three independent methods** and only trusts a result when **at least two methods agree**.

---

## The Three Methods

### 1. Feature Analysis (P1) — *"Which numbers stand out?"*

Each graph already has 36 measured properties (e.g. density, degree, betweenness). For every family, compare its values against all other families using statistical tests.

> **Example:** *"Zeroaccess graphs have unusually high density compared to the rest."*

### 2. Motif Analysis (P2) — *"Which small shapes keep appearing?"*

Look for recurring small patterns (3-node shapes like chains, stars, cycles) in each family's graphs. To make sure a pattern is real and not just a side-effect of graph size, compare against **randomised versions** of the same graphs.

> **Example:** *"Locker graphs have an unusually high number of star-shaped substructures, even after controlling for size."*

### 3. GNN Explainability (P3) — *"What does the AI actually look at?"*

Use **GNNExplainer** to ask the trained neural network which part of the graph it focuses on when making a prediction. Aggregate these explanations per family to see if the model consistently looks at the same kind of structure.

> **Example:** *"When the model classifies something as Zeroaccess, it consistently focuses on a dense hub subgraph (90% of the time)."*

---

## How Results Are Combined (Triangulation)

A final summary table lines up all three methods for each family:

| Family     | Features say…      | Motifs say…              | GNN says…                 | Verdict              |
| ---------- | ------------------- | ------------------------- | -------------------------- | -------------------- |
| Zeroaccess | High density        | Star triads enriched      | Selects hub subgraphs      | ✅ Confirmed (3/3)   |
| Zbot       | High betweenness    | No motif survives check   | Mixed explanations         | ⚠️ Tentative (1/3)  |

A finding is only called **confirmed** if 2+ methods agree. Otherwise it's labelled **tentative**.

---

## Safety Rules (Avoiding Bad Science)

| Rule | Why It Matters |
| ---- | -------------- |
| **Discover on training data only** | Prevents circular reasoning — you can't "discover" patterns on data you also test on |
| **Deduplicate** | Malware kits produce identical copies; 100 identical graphs count as 1 observation |
| **Exclude tiny graphs** | Very small graphs (< 10 nodes) usually represent the packer, not the actual malware |

---

## How Results Are Validated

| Check | What It Does |
| ----- | ------------ |
| **Fidelity** | Remove the "important" subgraph — does the model's prediction actually change? |
| **Stability** | Run the explainer with 5 different random seeds — do you get the same answer? |
| **Cross-tool** | Repeat on graphs from all 3 decompilers (angr, Ghidra, radare2) — does the pattern hold? |
| **Held-out test** | Use only the signature features to classify unseen samples — beats random chance? |
| **Webapp audit** | Compare findings against the hard-coded rules in the web app — confirmed or wrong? |

---

## What Gets Produced

| Output | Description |
| ------ | ----------- |
| **Signature cards** | A profile for each family: its distinctive features, enriched motifs, and GNN explanation pattern |
| **Triangulation matrix** | The cross-method agreement table |
| **Explanation visualisations** | Pictures of the subgraphs the GNN focuses on |
| **Webapp rules audit** | Which hard-coded classification rules in the app are correct vs. wrong |

---

## Pipeline Steps (Run Order)

```
Step 1: Feature statistics    (minutes)
Step 2: Motif analysis        (~1 hour)
Step 3: GNN explanations      (few GPU-hours)
Step 4: Validation checks     (~1 hour)
Step 5: Build signature cards (minutes)
```

Each step depends on the previous one. Unit tests must pass before running anything.

---

## Key Thresholds (Fixed Before Seeing Results)

| Threshold | Value | Meaning |
| --------- | ----- | ------- |
| Effect size | \|delta\| ≥ 0.33 | At least a medium-sized difference |
| Significance | p < 0.05 | Statistically significant after correction |
| Null-model z-score | ≥ 2 | Motif exceeds what random chance would produce |
| Explanation coverage | cosine ≥ 0.8 | GNN explanations are consistent within a family |
| Minimum graph size | 10 nodes | Smaller graphs excluded from motif/GNN analysis |

---

## In One Sentence

> Find what makes each malware family's code structure unique by checking graph features, recurring patterns, and AI explanations — and only trust the answer when multiple methods agree.
