# Limitations and threats to validity (Phase 0 + Phase 1 + Phase 2)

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

## Phase 2 update (2026-12-26)

Phase 2 runs the full archetype scale (500 / 800 / 1,200 / 2,000 assets; 20 main + 5 holdout
seeds; 1,000 Monte Carlo draws; 4,500-asset scalability) and confirms or updates the points
above:

13. **Full-scale solves are matheuristic, not exact MILP.** At bank scale (2,000 assets,
    89,359 binary option variables, 55,549 rows) the full-option exact HiGHS MILP exceeds the
    2 GB per-process memory limit of the experiment container; exact HiGHS is reported only for
    500–1,200 assets (30 s limit: 1.5–2.2 % MIP gap at 500–800, up to 10.1 % at 1,200 — H6 not
    met as stated). Full-scale runs use the LP-guided restricted-option matheuristic + LNS
    (`solver_mode = matheuristic`); every plan satisfies the frozen checkers (0 violations), the
    LP bound is valid (392/392 checks), and the RHEY gap to the LP bound is 0.95–4.8 % mean by
    archetype (2,000 assets: 1.49 % mean, 1.96 % max; 20.6 s mean runtime). The restricted-MIP gap
    recorded in the CSVs is **not** a bound on the full model.
14. **Workforce is the binding resource at the base capacities.** 20-seed E1: max-quarter
    workforce utilisation is 0.98–1.00 while budget utilisation is 0.56–0.75 (max-quarter
    0.65–0.83). Budget becomes binding only at ≤ 0.5–0.75×B; raising staffing by 1.25–2.0× moves
    the bottleneck to the budget and lowers RHEY by 15–46 % (`phase2_e3_threshold_summary.csv`).
    The tight capacity regime is kept as the "selection" regime (as in Phase 1).
15. **RTO caps, precedence and the evidence gate have measurable exposure shadow prices.**
    E2 ablations (4 seeds): removing precedence lowers RHEY by 30–35 % (172–716 violations per
    instance), removing RTO caps by 8–21 % (54–160 violations), removing evidence work by 9–20 %
    (evidence debt 327–1,277 assets), removing staffing by 18–48 % (36 violating quarters).
    Removing the hybrid route (a restriction) raises RHEY by 24–78 %.
16. **Hypotheses H2, H4 and H6 are rejected on their frozen thresholds; H3 is partially
    supported.** Details and numbers in `results/phase2/phase2_hypotheses.json` and the
    manuscript §6.9: the share of RTO-violating assets in `no_rto` is 15.9 % (< 20 %), the audit
    cost of the evidence gate is 13.2 % (> 10 %), the hybrid-route benefit is broad (only 11.9 %
    of the reduction comes from X ≥ 10 yr & lag ≥ 4 assets), and exact HiGHS cannot reach a
    2,000-asset solution in this container. H1 and H5 are supported (H1: 80/80 cells, median
    16.8 % reduction; H5: Kendall τ mean 0.913, min 0.880 across Z).
17. **Monte Carlo uncertainty is dominated by the quantum timeline.** One-way η² of RHEY for
    fixed plans: Z 54–59 %, k 43–46 %, deadline shift ≤ 0.3 %, budget level ≤ 0.3 % (budget and
    deadline shift affect feasibility/compliance, not the exposure of a fixed plan). The fixed
    seed-1000 plans are near the re-optimised oracle (mean regret −0.024 to −0.001 across 10
    oracle draws per archetype; the oracle uses fast settings).
18. **Scope reductions from the preregistered Phase 2 grid (see `docs/DEVIATIONS.md`):** E2 at
    4 seeds with six arms (the static 1-period knapsack and budget carry-over arms are pending);
    E3 Monte Carlo on fixed seed-1000 plans with a 10-draw oracle subset; E6 at 2 seeds; E7 at
    3 seeds; E4 exact at 2 seeds, 30 s; the 4,500-asset combined instance solved by exact block
    decomposition; CBC comparison unavailable. The 2026-12-23 FSC outcome, Quantum Technology
    Industry Act Article 18-2 text, NIS/KISA draft guides and the EV→regime mapping remain
    unverified against primary sources (`docs/PREREGISTRATION.md` §10).
