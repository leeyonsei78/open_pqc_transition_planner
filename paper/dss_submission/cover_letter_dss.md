28 December 2026

The Editor-in-Chief
Decision Support Systems

Dear Editor,

I am pleased to submit the manuscript entitled "Budget-, Downtime-, and Evidence-Constrained Planning of Post-Quantum Cryptography Migration: A Decision Support Model and Audit-Evidence Pack for Financial and Public-Sector Critical Infrastructure", which presents a decision support model that helps a cryptographic-asset manager in a bank, insurer or public agency decide when, and through which route, each asset of an institution's estate should migrate to post-quantum cryptography (PQC) under quarterly budget, staffing and change-window limits, so that the resulting plan meets tiered regulatory deadlines, recovery-time (RTO) caps and audit-evidence requirements. I request consideration under the subscription (non-open-access) publishing route, for which no article publishing charge (APC) applies.

Decision Support Systems publishes work on the theoretical and technical issues in the support of enhanced decision making, including solver, model and data management in DSSs and the evaluation and impact of DSSs on decision makers and organizational processes. This manuscript addresses these areas for a decision that financial and public-sector institutions now face under national transition timelines: it formalises a budget-, downtime- and evidence-constrained transition-planning problem, provides a time-indexed mixed-integer decision model with a reproducible solver protocol, and couples it with a machine-readable audit-evidence pack (EV-01–EV-12; metrics AEC and CRS) that turns a completion claim into something an internal auditor or supervisor can verify.

The paper is organised around the four elements of a decision support artifact: (a) a model — solver, model and data management for the transition plan (Section 3); (b) a decision workflow — from the manager's cryptographic bill of materials (CBOM) through plan generation and what-if review to the audit-evidence pack used by internal audit (Section 4); (c) an evaluation — five prioritization baselines, six constraint ablations, 1,000-draw Monte Carlo uncertainty propagation, weight sensitivity, regulatory what-if scenarios and scalability tests up to 4,500 assets on a released four-archetype synthetic CBOM benchmark of 500–2,000 assets (Sections 5–6); and (d) impact — implications for decision makers, organizational processes and regulatory response (Section 7). Across 80 (archetype × seed) cells, the planner lowers residual HNDL exposure-years by a median 16.8% relative to the strongest baseline (100% of cells; holdout 12.1–24.2%) with zero constraint violations.

The scope is bounded in two ways. First, a related line of work (cited as Q-Migrate, under review) establishes the operational mechanism for zero-downtime, rollback-safe key transition inside a single database/HSM; the present paper addresses a different decision layer — which of the heterogeneous assets across an institution's estate transitions, when, through which route, under RTO caps, tiered deadlines and audit-evidence requirements — and re-uses no result, table or metric of that work as a contribution. Second, for the regulatory analysis, the Korean NIS/NSRI and MSIT/KISA draft guides, Article 18-2 of the Act on Fostering Quantum Science and Technology and the Quantum Industry, and the EU, US and UK timelines were checked against primary sources; no financial-sector deadline is asserted, and the financial-sector (KR-FSS) parameters in the scenarios are explicitly modelling assumptions.

The submission follows the journal's double-anonymized review process: the title page (with author details, acknowledgments, competing-interests declaration and corresponding-author information) and the anonymized manuscript are provided as separate files, together with a separate highlights file and separate figure files (Figure_1–Figure_9). All data are synthetic and generated deterministically; the generator, seeds, manifests, SHA-256 hashes and code (MIT licence) are publicly available at https://github.com/leeyonsei78/open_pqc_transition_planner (branch paper/dss-submission, commit __COMMIT__).

I am the sole author and an independent researcher (Independent Researcher). The work received no external funding and I have no competing interests to declare. The use of generative AI tools in the manuscript preparation process is disclosed in the manuscript. The manuscript is original, has not been published, and is not under consideration elsewhere. Thank you for considering this submission.

Sincerely,

Jongjae Lee
Independent Researcher
ORCID: 0009-0001-2693-1482
E-mail: privat@naver.com
