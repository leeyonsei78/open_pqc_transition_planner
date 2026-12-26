# Preregistration — PQC Transition Portfolio Planning Benchmark

- **Version:** 0.1.0 (Phase 0 freeze)
- **Date frozen:** 2026-12-26 (KST)
- **Author:** Jongjae Lee — Independent Researcher — `privat@naver.com` — ORCID `0009-0001-2693-1482`
- **Repository:** `leeyonsei78/open_pqc_transition_planner`
- **Status:** design frozen **before** running the main experiments (E1–E8). Phase 0 contains only
  the synthetic-data generator, metrics, baseline policies and a deterministic **smoke** benchmark
  (seeds 1000–1001). The main experiment (MILP model, E1–E8) is Phase 1–2.
- **Freeze record:** the SHA-256 of this file is recorded as `preregistration_sha256` in
  `results/smoke/smoke_meta.json`. Any change after this freeze must be logged in
  [`docs/DEVIATIONS.md`](DEVIATIONS.md) with a date and a reason **before** the affected
  experiment is run.

> **Synthetic data only.** Every benchmark record carries `"synthetic": true` and
> `"provenance": "generated"`. No real-institution data, no personal data, no proprietary
> institutional inventories are used. All cost, RTO and distribution values are modelling
> **assumptions** (`assumed`), not measurements.

---

## 1. Research questions (fixed)

- **RQ1.** When budget, workforce, precedence, per-asset RTO caps and tiered regulatory deadlines
  bind simultaneously, how should the *timing* and *route* (direct PQC vs. hybrid-first two-phase)
  of every cryptographic asset in an institution-wide estate be chosen?
- **RQ2.** How much residual HNDL exposure-years (RHEY) does explicit time-indexed optimization
  remove relative to prioritization heuristics, and which mechanism (route choice, timing spread,
  tier deadlines, precedence) drives the gain?
- **RQ3.** What does it cost (extra exposure, delay, audit cost) to satisfy audit-evidence
  completeness (evidence gate) and per-asset downtime / RTO caps?
- **RQ4.** Under uncertainty over the quantum timeline `Z`, transition costs, hybrid overhead and
  budget level, how stable are the plan and the top-priority set — and at which thresholds does
  the optimal plan change?

## 2. Contributions targeted (fixed)

- **C1 (Model).** Time-indexed MILP: route choice (direct / hybrid-first), completion quarter,
  per-asset RTO caps, precedence, quarterly budget and workforce, tiered deadlines, evidence gate.
  Objective: residual HNDL exposure-years + signature-trust exposure. Propositions P1–P4
  (NP-hardness special case, hybrid dominance condition, worst-case bound for static rankings,
  LP lower bound).
- **C2 (Evidence schema & metrics).** Control→evidence schema EV-01..EV-12 linked to CycloneDX
  CBOM 1.6/1.7 / CDXA, metrics **CRS** and **AEC**, rule "completion may be claimed only when the
  evidence bundle verifies".
- **C3 (Benchmark).** Four institution archetypes × 500–2,000 assets; 20 main seeds + 5 holdout
  seeds; generator, seeds, manifest and SHA-256 published; every record `synthetic: true`.
- **C4 (Evaluation).** Five baselines, six ablations, Monte Carlo (E3), scalability (E4),
  weight sensitivity (E5), regulatory scenarios (E6), audit cost (E7), propositions (E8).

Out of scope (not claimed): new cryptographic primitives, a new transition engine, legislative
proposals, real-institution data, human-subject evaluation, predictions of the CRQC arrival time.
White-box optimization only — no ML/LLM components.

---

## 3. Synthetic benchmark design (fixed)

### 3.1 Archetypes (asset counts fixed)

| ID | Archetype | Assets | Budget (NCU) | Workforce (FTE-quarter)† | Change window (min-quarter) | Tier split T1/T2/T3 | T2 deadline rule |
|---|---|---:|---:|---:|---:|---|---|
| A1 | Tier-1 bank (`bank`) | 2,000 | 12,000 | 24 | 2,500 | 0.30 / 0.35 / 0.35 | 2031Q4 if harvestable & shelf ≥ 10 yr, else 2035Q4 |
| A2 | Life insurer (`insurer`) | 1,200 | 7,000 | 12 | 1,500 | 0.35 / 0.35 / 0.30 | 2031Q4 |
| A3 | Regional public agency (`public_agency`) | 800 | 4,000 | 8 | 1,200 | 0.25 / 0.35 / 0.40 | 2031Q4 |
| A4 | Mid-size fintech (`fintech`) | 500 | 2,500 | 4 | 600 | 0.25 / 0.40 / 0.35 | 2035Q4 |

† 1 FTE-quarter = 12 person-weeks; 1 NCU = 1 FTE-week. Quarterly caps are uniform:
`B_q = budget / 36`, `K_q = workforce × 12 pw`, `R_q = change window`.
T1 deadline = 2031Q4 (quarter index 19); T3 deadline = 2035Q4 (index 35) — jurisdiction profile
`kr_2026_draft` (provisional).

### 3.2 Horizon and quantum-arrival prior (fixed)

- 36 quarters, 2027Q1 (index 0) … 2035Q4 (index 35), `Δ = 0.25` years; quarter `q` ends at year
  `2027 + 0.25 (q+1)`.
- `F(t) = G(t) = 1 / (1 + exp(-k (year(t) - Z)))`, base case `Z = 2035.0`, `k = 1.0`.
- RHEY baseline terminates at the end of the horizon (no exposure beyond 2035Q4).

### 3.3 Asset attributes (assumed distributions; generator v0.1.0)

- **Algorithm family** (`RSA/ECDSA/ECDH/DH` require transition; `symmetric/hash/PQC` do not;
  `unknown` = not-yet-discovered asset, treated as requiring transition with weak evidence grade).
  Bank example: RSA 42%, ECDSA 17%, ECDH 16%, DH 8%, symmetric 6%, hash 5%, PQC 1.5%, unknown 4.5%.
- **Migration path** config/software/firmware/hardware: bank 15/45/25/15; insurer 10/35/30/25;
  public agency 15/30/30/25; fintech 25/55/15/5.
- **Exposure class** internet/partner/internal/airgapped/third_party (bank 15/20/40/15/10;
  insurer 8/15/45/22/10; public 12/13/40/20/15; fintech 28/25/35/4/8).
- **Confidentiality shelf life X** buckets 1–3, 5, 10, 20–30, 50–60 years (archetype-specific
  probabilities; insurer skews long: 8/14/18/32/28%).
- **RTO cap** classes `{0, 5, 60, 480}` min: bank 3/7/60/30%, insurer 4/8/58/30%,
  public 4/8/58/30%, fintech 10/15/45/30% (480 = quarterly batch window).
- **Discovery evidence grade** E1 25%, E2 35%, E3 20%, E4 10%, E5 10%; `unknown` family → E4/E5.
- **Vendor readiness lag** (quarters) `{0,1,2,3,4,6,8}` (bank 24/24/20/13/9/6/4%; other archetypes
  slightly shifted toward longer lags).
- **Evidence maturity** ~ Beta(2.0, 2.2) for bank/insurer, Beta(1.8, 2.4) public,
  Beta(2.4, 2.0) fintech (clipped to [0.02, 0.98]).
- **DAG**: 3 layers — layer 0 infrastructure (15%), layer 1 platform (35%), layer 2 application
  (50%); parents are drawn only from strictly lower layers (acyclic by construction);
  expected parents per asset ≈ 1.3 (layer 1) / 1.1 (layer 2); edges ≈ 1.0 × |A| (within the
  blueprint's 0.8–1.2 range), mean out-degree ≈ 2.5.
- **Tier assignment**: score = 0.35·criticality/5 + 0.25·sensitivity/4 + 0.20·exposure risk +
  0.20·min(shelf, 30)/30 + U(−0.03, 0.03) jitter; top-k by score per tier split.
- **Hidden exposure weights** (computed deterministically from the CBOM fields):
  - `w_conf = min(1, exposure_mult · harvest_factor · sensitivity/4 · (0.6 + 0.1·stream_volume))`,
    with harvest_factor 1.0 if harvestable else 0.25, exposure_mult
    internet 1.0 / partner 0.85 / internal 0.65 / airgapped 0.45 / third_party 0.60.
  - `w_sig = min(1, exposure_mult · criticality/5 · (0.8 + 0.05·stream_volume))` if
    `signature_role`, else 0.
  - `w_conf = w_sig = 0` for assets that do not require transition.
  - *Phase 0 simplification:* the planner observes these weights directly (as risk-assessment
    output EV-03). Estimation-error sensitivity is deferred to E5 (Phase 2).

### 3.4 Route parameters (assumed)

| Migration path | Direct duration `L^D` (q) | Hybrid stage 1 duration `L^H` (q) | Direct downtime (min) | Hybrid stage 1 downtime (min) | Cost median (pw) |
|---|---:|---:|---:|---:|---:|
| config | 1 | 1 | 5 | 0 | 1.5 |
| software | 2 | 1 | 20 | 0 | 4 |
| firmware | 3 | 2 | 60 | 20 | 12 |
| hardware | 4 | 3 | 240 | 60 | 24 |

- `cost_effort_pw ~ LogNormal(ln(median), σ = 0.6)`; `cost_direct_ncu = cost_effort_pw`;
  `cost_hybrid_ncu = cost_effort_pw · (1 + hybrid_overhead)`,
  `hybrid_overhead ~ Triangular(0.15, 0.30, 0.60)`.
- Hybrid-first stage 1 books 60% of `cost_hybrid_ncu` over `L^H` quarters ending at the
  quantum-safe milestone; stage 2 books the remaining 40% at quarter
  `milestone + vendor_readiness_lag_q` (pure-PQC completion).
- Route feasibility: route is allowed only if its downtime ≤ `rto_cap_minutes`.
- Direct route: confidentiality and signature trust clear at the milestone quarter.
  Hybrid-first route: confidentiality clears at the hybrid milestone, signature trust only at the
  pure-PQC completion quarter (hybrid key exchange = confidentiality quantum-safe; signatures
  finish in stage 2).
- Evidence work `evidence_work_pw = 0.25·#missing + 0.125·#partial` (person-weeks) is executed
  alongside the transition (spread over the first-stage window) and counts against workforce.

### 3.5 Seed splits (fixed)

| Split | Seeds | Use |
|---|---|---|
| Main | 1000–1019 (20 seeds) | E1–E7 main runs (Phase 2) |
| Holdout | 2000–2004 (5 seeds) | single final test in Phase 2 only |
| Phase 0 smoke | 1000–1001 (subset of main) | `results/smoke/` only — not evidence for H1–H6 |

Seeds are keyed per (seed, archetype); generation is deterministic and platform-independent
(PCG64 via NumPy `default_rng`). No seed cherry-picking; the holdout seeds must not be inspected
before the final Phase 2 run.

---

## 4. Baseline policies (fixed names and definitions)

All policies share one **constraint-enforcing list-scheduling simulator**: assets are scheduled
in the policy's priority order at the *earliest feasible quarter* subject to the hard constraints
(quarterly budget, quarterly workforce, quarterly change window, precedence, per-asset RTO cap,
horizon). Deadlines are measured, not enforced. If a parent is unscheduled, descendants are
unscheduled (`precedence_blocked`).

| Policy | Priority order (descending priority) | Route preference |
|---|---|---|
| `deadline_first` | (deadline_quarter asc, tier T1<T2<T3, criticality desc, asset_id) | direct, hybrid as fallback |
| `mosca_only` | (Mosca margin `X + 0.25·L^D − Z` asc, deadline asc, asset_id) | direct, hybrid as fallback |
| `criticality_first` | (criticality desc, tier, deadline, w_conf+w_sig desc, asset_id) | direct, hybrid as fallback |
| `greedy_rhey_per_cost` | static no-action exposure `Σ_t Δ·F(t)·(w_conf+w_sig)` divided by `cost_direct_ncu`, desc | direct, hybrid as fallback |
| `hybrid_first_all` | same order as `deadline_first` | **hybrid wherever feasible**, direct only as fallback |

"Direct, hybrid as fallback" means: use the direct route if any quarter can host it; otherwise
try hybrid-first. A route is hostable if it respects all hard constraints.

## 5. Metrics (fixed definitions; machine-computed, no human annotators)

- **RHEY** (weighted): `Σ_i Σ_t Δ · [ w_conf_i · F(t) · (1 − z_conf_{i,t})
  + w_sig_i · G(t) · (1 − z_sig_{i,t}) ]`.
  Unweighted RHEY: `Σ_i Σ_t Δ · (1 − z_conf_{i,t})` (asset-years). Normalised:
  `RHEY / RHEY_no_action`.
- **AEC_i** = mean over required evidence items of `m ∈ {0, 0.5, 1}` (missing/partial/valid);
  after transitioned, all required items are `valid` → AEC_i = 1.
- **CRS** = `Σ_i tier_weight_i · AEC_i / Σ_i tier_weight_i`, tier weights T1 = 3, T2 = 2, T3 = 1
  (over the full inventory).
- **Evidence-gate pass rate** = share of transition-required assets with all required evidence
  valid.
- **Budget utilisation** = total used / total budget; max quarterly utilisation reported too.
- **Workforce utilisation** = total used person-weeks / total capacity.
- **RTO violations**: scheduled assets whose route downtime exceeds `rto_cap_minutes` (target 0);
  `rto_blocked_assets` = transition-required assets for which no route satisfies the cap.
- **Deadline compliance** = transition-required assets whose quantum-safe milestone quarter
  ≤ tier deadline quarter (also per tier; Tier-1 reported separately).
- **Precedence violations** = scheduled child starting before a scheduled parent's milestone.
- **Change-window violations** = quarters where aggregate downtime load exceeds `R_q`.

## 6. Hypotheses and frozen decision criteria

All thresholds below are **frozen** for the main experiment. A hypothesis is *supported* only if
its stated criteria are met; otherwise it is reported as rejected (including null results).

| ID | Hypothesis | Frozen decision criteria |
|---|---|---|
| **H1** (risk efficiency) | Under identical budget/capacity/deadlines, the time-indexed MILP attains lower RHEY than every static baseline. | In ≥ 80% of 80 (archetype × seed) cells the MILP RHEY is strictly lower than the strongest of the five baselines in that cell, **and** the median relative RHEY reduction vs. that baseline is ≥ 15%. |
| **H2** (RTO compliance) | Modelling per-asset RTO caps yields zero violations, while an optimizer without the caps violates them on a non-trivial share of assets. | In the E2 ablation removing the per-asset RTO cap, ≥ 20% of transitioned assets would use a route exceeding its cap; the RTO-constrained MILP has 0 violations; its median RHEY increase vs. the RTO-relaxed MILP is ≤ 5%. |
| **H3** (hybrid-first) | Allowing hybrid-first route selection lowers RHEY relative to a direct-only model at equal budget. | RHEY reduction ≥ 10% at equal budget; ≥ 50% of the reduction is contributed by assets with X ≥ 10 yr and vendor lag ≥ 4 quarters. |
| **H4** (evidence gate) | A hard Tier-1 evidence gate achieves full Tier-1 evidence completeness and has a quantifiable audit cost. | Tier-1 evidence-gate pass rate = 1.0; audit cost (RHEY increase vs. the no-gate model) ≤ **10%** of the no-gate plan's RHEY (Y = 10, frozen here). |
| **H5** (uncertainty) | Across quantum-timeline scenarios the top-priority set is stable, but budget / hybrid-overhead thresholds change the optimal plan. | Over Z ∈ [2032, 2045] (E3) the top-10% priority set keeps Kendall τ ≥ 0.8; switching thresholds (B*, h*) are reported. |
| **H6** (scalability) | 2,000-asset instances are solved by HiGHS (`scipy.optimize.milp`) to a tight gap quickly. | MIP gap ≤ 1% within 60 s wall-clock per instance (median of 5 seeds); gap–time curve and LP lower bound reported even if missed. |

## 7. Experimental matrix (E1–E8; frozen)

| ID | Question | Manipulation | Scale · seeds | Main outputs |
|---|---|---|---|---|
| **E1** main comparison | RQ1, RQ2 | 6 policies: 5 baselines + proposed MILP | 4 archetypes × 20 seeds × 6 policies (+ 5 holdout seeds, one shot) | RHEY reduction, budget utilisation, deadline compliance, RTO violations, top-10% agreement |
| **E2** ablation | RQ2, RQ3 | Remove one element each: RTO caps, precedence, hybrid route, evidence gate, time-indexing (static 1-period knapsack), budget carry-over | 4 archetypes × 10 seeds | shadow price (RHEY increase) of each constraint |
| **E3** Monte Carlo | RQ4 | Z distribution, cost × LogN(0, .25), hybrid overhead, budget 5 levels, deadlines ±1 yr | 1,000 draws per archetype | mean/median/CVaR90/max regret, thresholds B*, h*, rank stability τ |
| **E4** scalability | RQ1, H6 | 500 / 800 / 1,200 / 2,000 / 4,500 assets; HiGHS vs CBC; LP bound & gap | 5 seeds | solve time, MIP gap, variable/constraint counts |
| **E5** weight sensitivity | RQ4 | weights ±50%, weight error | 10 seeds | Kendall τ, top-100 Jaccard |
| **E6** regulatory scenarios | RQ1 | KR 2031/2035 · EU 2030/2035 · US 2030/2031/2035 · UK 2028/2031/2035 · no deadline | 4 archetypes × 5 seeds × 5 profiles | plan shift, extra cost |
| **E7** evidence / audit cost | RQ3 | evidence gate 0 / 50 / 100%, evidence workload 0.5×/1×/2× | 4 archetypes × 10 seeds | audit cost (extra RHEY, delayed quarters), CRS, AEC |
| **E8** propositions / counterexamples | P1–P4 | constructed counterexamples (worst case static ranking), dominance boundary | — | proofs + numerical examples |

Analysis: paired comparison per (archetype, seed) cell; report median, IQR, and win rate;
two-sided Wilcoxon signed-rank where a paired test is applicable (α = 0.05); no p-hacking across
configurations; all generated tables must be reproducible from scripts; SHA-256 manifest of results.
The holdout seeds (2000–2004) are evaluated once at the end of Phase 2 and are not used to tune.

## 8. Phase 0 scope and what is deliberately absent

- Present in Phase 0: deterministic synthetic CBOM generator (4 archetypes), metric and
  constraint-checker functions, five baseline policies with a shared constraint-enforcing
  simulator, JSON schemas (`schemas/cbom_asset.schema.json`, `schemas/evidence_pack.schema.json`),
  unit tests, and a deterministic smoke benchmark (`results/smoke/`, seeds 1000–1001).
- Absent in Phase 0: the MILP model itself (`model_milp.py`), Monte Carlo, ablations, the
  evidence-gate optimization variables, propositions' numerical checks. These are Phase 1–2.
- **The smoke benchmark is not evidence for H1–H6.** It only demonstrates that the generator,
  metrics and baselines run deterministically and that all baseline plans satisfy the hard
  constraints (0 budget/workforce/change-window/RTO/precedence violations).
- MILP solver stack checked in this environment: `scipy 1.16.0` → `scipy.optimize.milp` (HiGHS)
  available; `pulp`, `ortools`, `highspy` not installed (see `results/smoke/smoke_meta.json`
  `solver_availability`).

## 9. Deviation policy

Any change to hypotheses, thresholds, metrics, seed splits, baseline definitions or archetype
parameter tables after this freeze must be recorded in [`docs/DEVIATIONS.md`](DEVIATIONS.md)
with date, reason, and the commit hash of the change, before the affected experiment is run.
Changes that favor the proposed model (e.g. tuning thresholds after seeing results) invalidate
the affected hypothesis and must be reported as exploratory.

## 10. Pending primary-source verification (explicit caveats)

The following items were **not verified against primary sources** as of 2026-12-26 and must be
verified before any of them is cited in a manuscript or used to justify a regulatory claim.
Deadlines and mappings derived from them are provisional parameters, not legal findings.

| Item | Status / caveat |
|---|---|
| Financial Services Commission (FSC) quantum-security meeting and "financial-sector PQC transition plan" (reported as scheduled 2026-12-23) | No official press release confirmed in searches up to 2026-12-26 morning. KR-FSS tier/deadline parameters are provisional and must not be cited as policy until the FSC release is read. |
| Quantum Technology Industry Act Article 18-2 (Act No. 21649, effective 2026-11-20); "600+ public institutions must establish plans" | Based on press summaries only. Article text and scope must be checked against the Korean National Law Information Center original. |
| NIS / NSR "cryptographic safety criteria" and "PQC transition guidebook" (draft reported 2026-11-16); KISA "private-sector PQC transition guide" (draft 2026-12-09) | Drafts; wording may change (finalisation reported for H1 2027). Cite as "draft as of <date>". |
| Target journals — IJCIP (1st), DSS (2nd), CAIE (3rd) | Guides for Authors (scope exclusions, empirical-study requirements, AI-use policy) not yet verified from publisher pages; recent-2-year DOI comparison table not yet completed; journal choice remains open. JCR IF/quartile and APC figures come from third-party aggregators (Dec 2026) and must be re-checked against Clarivate / publisher. |
| Regime → evidence mapping (EV-01..EV-12 ↔ KR-NIS/KR-KISA/KR-FSS/EU-NIS2/US-NIST/UK-NCSC) | Provisional draft mapping in `schemas/evidence_pack.schema.json` / `docs/evidence-mapping.md`; requires primary-source confirmation. |
| US NIST IR 8547 final (2026-10-27), EU NIS CG roadmap (2025-06-23), UK NCSC timelines (2025-03-20) | Cited from public pages as summarised on 2026-12-26; dates re-check before submission. |

## 11. What Phase 1 does next (for reference)

1. `model_milp.py`: time-indexed MILP formulated in blueprint §3.3 with `scipy.optimize.milp`
   (HiGHS), time limit 60 s/instance, MIP gap and LP lower bound reported, plus the evidence-gate
   variables `e_{i,k,t}` and compliance credit.
2. Small-scale E1/E2 smoke (e.g. 200–500 assets) confirming 0 constraint violations and solver
   feasibility; ablation table of shadow prices.
3. E8 propositions: NP-hardness special case (T=1 knapsack), hybrid dominance boundary,
   worst-case construction for static rankings, LP lower bound check.
4. First sketches of model/evidence sections of the manuscript.
