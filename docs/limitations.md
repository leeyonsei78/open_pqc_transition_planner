# Limitations and threats to validity (Phase 0 + Phase 1)

1. **Synthetic data only.** Every record is generated (`synthetic: true`). Distributions, cost
   medians, RTO tables, deadline profiles and evidence maturity are modelling assumptions drawn
   from public guidance summaries — they are **not** measurements of any real institution. External
   validity is limited to "what the assumed distributions imply".
2. **Phase 1 is a small-scale smoke, not the main run.** Phase 1 adds the time-indexed MILP
   (`model_milp.py`), the six-ablation interface and a 150-asset scaled-instance smoke
   (`results/phase1_smoke/`, seed 1000 only). There is still no Monte Carlo, no scalability
   study, no holdout evaluation. Neither the Phase 0 smoke (`results/smoke/`) nor the Phase 1
   smoke (`results/phase1_smoke/`) is **evidence for H1–H6**.
3. **Capacity assumption tension (Phase 1 capacity sensitivity).** Under the blueprint's
   budget/workforce figures (e.g. bank 12,000 NCU and 24 FTE-quarter per quarter), total
   transition + evidence workload of the estate exceeds the 36-quarter workforce capacity by
   roughly 2–3×. In the Phase 1 smoke the quarterly workforce binds at ≈ 99.9 % while budget
   utilisation is 52–73 %; raising `K_q` by 1.5× (or 2×) lowers RHEY by 19–39 % and moves the
   bottleneck to the budget (max-quarter budget utilisation 0.998–0.999). The tight
   `K_q × 1.0` regime is kept as the "selection" regime; the sensitivity table is reported in
   `results/phase1_smoke/phase1_capacity_sensitivity.csv`.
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

12. **Time-limited MILP runs are environment-dependent.** Phase 1 smoke solves are stopped by
    the HiGHS time limit (60 s `MILP-Full`, 30 s ablations/sensitivity) plus a deterministic
    large-neighborhood polish, so incumbents, gaps and runtimes are not byte-reproducible across
    machines (the LP relaxation bounds and baseline rows are deterministic; the committed CSVs
    re-finalise byte-identically from `results/phase1_smoke/_progress.json`). Reported gaps are
    2–8 % of the objective value (MIP-gap convention) on the 150-asset instances; the RHEY-relative
    gap to the lower bound is 4–13 %. Phase 2 E2 must use longer limits or report incumbent
    comparisons alongside dual bounds.
