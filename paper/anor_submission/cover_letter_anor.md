30 December 2026

The Editor-in-Chief
Annals of Operations Research

Dear Editor,

I am pleased to submit the manuscript entitled "Budget-, Downtime-, and Evidence-Constrained Planning of Post-Quantum Cryptography Migration: A Time-Indexed Mixed-Integer Portfolio Optimization Model and Computational Study for Financial and Public-Sector Critical Infrastructure". The paper addresses a planning problem faced by cryptographic-asset managers in banks, insurers and public agencies: deciding when, and through which route, each cryptographic asset of an institution's estate should migrate to post-quantum cryptography (PQC) under quarterly budget, staffing and change-window limits while meeting tiered regulatory deadlines, recovery-time (RTO) caps and audit-evidence requirements. I request consideration under the subscription (non-open-access) publishing route, for which no article publishing charge (APC) applies.

Annals of Operations Research is the appropriate venue for this work because its scope covers operations research in theory, practice and computation, including reports on computational studies as full-length research articles. The paper is an operations research study of a portfolio selection and scheduling problem: it formulates a time-indexed mixed-integer linear program with precedence, capacity, per-asset RTO caps, tiered deadlines and an evidence gate; states structural results on NP-hardness, hybrid dominance, worst-case behaviour of static rankings and the LP lower bound; and reports a computational study.

The computational study evaluates the model on a released four-archetype synthetic CBOM benchmark (500–2,000 assets; 20 main and 5 holdout seeds) against five prioritization baselines with paired non-parametric tests, five constraint ablations, what-if regulatory scenarios, weight sensitivity, 1,000-draw Monte Carlo uncertainty propagation and scalability tests up to 4,500 assets. Across 80 (archetype × seed) cells the planner lowers residual harvest-now-decrypt-later (HNDL) exposure-years by a median 16.8% relative to the strongest baseline (100% of cells; holdout 12.1–24.2% by archetype median) with zero constraint violations. The model is coupled with a machine-readable audit-evidence pack (EV-01–EV-12; metrics AEC and CRS) that makes a completion claim verifiable, while keeping the decision-support framing of the artifact (model, decision workflow, evaluation and impact).

The scope is bounded in two ways. First, a companion manuscript (currently under review elsewhere; reference withheld for anonymity) establishes the operational mechanism for zero-downtime, rollback-safe key transition inside a single database/HSM; the present paper addresses a different decision layer — which assets of an institution's estate transition, when, and through which route, under RTO caps, tiered deadlines and audit-evidence requirements — and re-uses no result, table or metric of that work as a contribution. Second, for the regulatory analysis, Article 18-2 of the Act on Fostering Quantum Science and Technology and the Quantum Industry, the MSIT/KISA draft guide, and the EU, US and UK timelines were checked against primary sources; the Korean NIS/NSRI guidebook is cited from its press release only (draft text not independently read); no financial-sector deadline is asserted, and the financial-sector (KR-FSS) parameters in the scenarios are explicitly modelling assumptions.

The submission follows the journal's double-anonymized review process: the title page (author details, acknowledgments, competing interests, funding, CRediT and the corresponding author's full address) and the anonymized manuscript are provided as separate files, together with separate figure files (Figure_1–Figure_9). All data are synthetic and generated deterministically; the generator, seeds, manifests, SHA-256 hashes and code (MIT licence) are publicly available at https://github.com/leeyonsei78/open_pqc_transition_planner (branch paper/anor-submission, commit __COMMIT__). The editable source files are provided as DOCX.

I am the sole author and an independent researcher. The work received no external funding and I have no competing interests to declare. The use of generative AI tools in the manuscript preparation process is disclosed in the manuscript. The manuscript is original, has not been published, and is not under consideration elsewhere. Thank you for considering this submission.

Sincerely,

Jongjae Lee
Independent Researcher
Naebalsan-dong, Gangseo-gu, Seoul 07645, Republic of Korea
ORCID: 0009-0001-2693-1482
E-mail: privat@naver.com
