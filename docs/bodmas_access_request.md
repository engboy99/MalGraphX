# BODMAS Malware Binary — Access Request Letter

Formal request for access to the raw malware **binary** files of the BODMAS dataset
(Blue Hexagon Open Dataset for Malware AnalysiS), required because our pipeline
decompiles raw PE binaries to extract CFG/FCG graphs (the open feature-vector release
is not sufficient).

## Send to

- **To:** Zhi Chen — `zhic4@illinois.edu`
- **CC:** Dr. Gang Wang — `gangw@illinois.edu`, and supervisor Dr. Kaveen Liyanage

> **Important:** Send from your **university email address** (not Gmail) — BODMAS requires
> an institutional email and a university-domain webpage listing your name. The request is
> strongest sent by, or CC'ing, Dr. Liyanage (permanent university page). Fill in every
> `[bracketed]` field before sending. Requests not following these conditions may be ignored.

---

**Subject:** Request for Access to BODMAS Malware Binaries — Academic Research, University of Ruhuna

Dear Mr. Chen,

I am writing to request access to the raw malware binary files of the **BODMAS dataset**
(Blue Hexagon Open Dataset for Malware AnalysiS) for academic research.

**Requester and affiliation**

- Name: [Your Full Name]
- Role: Undergraduate researcher (Final Year Project), Student ID [EG/2021/XXXX]
- Department: Department of Computer Engineering, Faculty of Engineering, University of Ruhuna, Sri Lanka
- Institutional email: [your.name]@engug.ruh.ac.lk
- University-affiliated webpage (name and affiliation): [https://www.eng.ruh.ac.lk/…/your-profile-page]
- Gmail address (as requested in your instructions): usudarasubodhitha@gmail.com
- Supervisor: Dr. Kaveen Liyanage, Department of Computer Engineering, University of Ruhuna (CC'd)

**Intended use of the binaries**

Our Final Year Project develops a graph-based static malware analysis framework. We use three
decompilers (angr, Ghidra, radare2) to extract Control Flow Graphs and Function Call Graphs from
PE binaries, then engineer structural features and train machine-learning and graph-neural-network
models to classify malware families and study which decompiler produces the most stable and
discriminative graphs. We require the **raw binaries** (rather than the pre-extracted feature
vectors) specifically because our method depends on decompiling each sample to reconstruct its
graph structure. The BODMAS family labels are essential for our per-family structural analysis.
All analysis is **static only** — the samples will never be executed — and processing will be
performed on an isolated institutional HPC environment.

**Confidentiality commitment**

I confirm that I will not share the dataset with anyone outside this project, except my named
co-authors and supervisor, and that the data will be used solely for the academic research
described above. I will cite the BODMAS dataset and its accompanying paper (Yang et al., DLS 2021)
in any resulting publications.

Thank you for making this dataset available to the research community. I would be grateful for
access and am happy to provide any further documentation you may require.

Respectfully,

[Your Full Name]
[Student ID] · Department of Computer Engineering, University of Ruhuna
[Institutional email] · [phone, optional]

Supervisor: Dr. Kaveen Liyanage · [supervisor institutional email]

---

## Pre-send checklist

- [ ] Sending from institutional email (`…@engug.ruh.ac.lk`), not Gmail
- [ ] University webpage URL with your name is live and reachable
- [ ] Gmail address included in the body
- [ ] Supervisor Dr. Kaveen Liyanage CC'd
- [ ] Dr. Gang Wang (`gangw@illinois.edu`) CC'd
- [ ] All `[bracketed]` placeholders filled in

## References

- BODMAS dataset: https://whyisyoung.github.io/BODMAS/
- Paper: Yang et al., "BODMAS: An Open Dataset for Learning based Temporal Analysis of PE Malware," DLS 2021 — https://gangw.cs.illinois.edu/DLS21_BODMAS.pdf
