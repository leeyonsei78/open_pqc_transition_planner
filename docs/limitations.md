# Limitations and threats to validity (Phase 0)

1. **Synthetic data only.** Every record is generated (`synthetic: true`). Distributions, cost
   medians, RTO tables, deadline profiles and evidence maturity are modelling assumptions drawn
   from public guidance summaries — they are **not** measurements of any real institution. External
   validity is limited to "what the assumed distributions imply".
2. **No optimization results yet.** Phase 0 contains only the generator, metrics, constraint
   checks and five baseline policies. There is no MILP, no ablation, no Monte Carlo. The smoke
   benchmark (`results/smoke/`, seeds 1000–1001) is **not evidence for H1–H6**.
3. **Capacity assumption tension (to revisit in Phase 1).** Under the blueprint's budget/workforce
   figures (e.g. bank 12,000 NCU and 24 FTE-quarter per quarter), total transition + evidence
   workload of the estate exceeds the 36-quarter workforce capacity by roughly 2×. Consequently
   quarterly workforce binds at ≈ 99% while budget utilisation reaches only 57–80%, about 36–57%
   of transition-required assets can be scheduled, and deadline compliance is 0.25–0.57 in the
   smoke run. Phase 1 should decide whether to keep these figures as the tight "selection"
   regime or to report a capacity sensitivity (scaling `K_q` / `B`).
4. **RTO caps and cascading precedence.** Assets whose downtime exceeds the cap on every route
   are `rto_blocked` (bank 63, insurer 73, public agency 46, fintech 21 per seed). Because a
   child cannot start before its parent's milestone, an unscheduled parent blocks descendants
   (`precedence_blocked`; e.g. bank ≈ 525 of 1,756 transition-required assets for
   `deadline_first`, seed 1000). The model has no exception route / hardware-refresh route yet
   (the EV-11 exception register is catalogued but not optimised).
5. **Hybrid semantics simplified.** Hybrid-first stage 1 is treated as confidentiality
   quantum-safe; signature trust clears at stage 2 (`milestone + vendor_readiness_lag_q`).
   Hybrid stage 2 books 40% of `cost_hybrid_ncu` in a single quarter. Cost overhead is
   Triangular(0.15, 0.30, 0.60) applied per asset, independent across assets.
6. **Weights observed directly.** The planner sees `w_conf`, `w_sig` (risk-assessment output);
   weight-estimation error is deferred to E5.
7. **Evidence model simplified.** Per-asset evidence items follow fixed rules; institution-level
   items (EV-05, EV-11, EV-12) are catalogued but not required per asset. Evidence work is always
   executed alongside the transition in Phase 0 baselines (so `AEC_i = 1` after transition);
   the evidence-gate trade-off becomes an optimization variable in Phase 1.
8. **Deadlines are soft for baselines.** Late assets are still scheduled and counted as misses;
   a deadline-hard MILP is Phase 1.
9. **Regulatory parameters are provisional.** The 2026-12-23 FSC quantum-security meeting
   outcome, the text of Quantum Technology Industry Act Article 18-2, the NIS/KISA draft guides
   and the EV → regime mapping are not verified against primary sources as of 2026-12-26
   (see `docs/PREREGISTRATION.md` §10).
10. **Journal targets unverified.** Guides for Authors, recent-2-year DOI comparisons and JCR/APC
    figures for IJCIP / DSS / CAIE still need verification; the journal choice remains open.
11. **No human evaluation.** All metrics are machine-computed.
