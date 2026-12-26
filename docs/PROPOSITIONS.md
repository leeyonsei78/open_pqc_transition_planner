# Propositions (E8) — formal statements, proof sketches, numerical checks

- **Author:** Jongjae Lee — Independent Researcher — `privat@naver.com` — ORCID `0009-0001-2693-1482`
- **Repository:** `leeyonsei78/open_pqc_transition_planner` — Phase 1 (2026-12-26)
- **Status:** theoretical statements + proof sketches for the model of
  `src/pqc_planner/model_milp.py`; numerical checks live in `tests/test_phase1.py`
  (tests prefixed `test_proposition_*`). All instances used in the numerical
  checks are **synthetic** (`synthetic: true`); no real-institution or personal
  data is used.

This document closes the E8 item of the preregistered experiment matrix
(`docs/PREREGISTRATION.md` §7): **P1** special-case knapsack reduction,
**P2** hybrid dominance condition, **P3** worst-case lower bound for static
ranking, **P4** LP relaxation lower bound.

---

## 0. Notation

Fix the horizon `T` (benchmark: `T = 36`), quarter length `Δ = 0.25` yr and the
exposure curve `F(t) = 1 / (1 + exp(-k (year_t - Z)))` with
`year_t = 2027 + Δ (t+1)`, `Z = 2035`, `k = 1`. Define the *clearing credit*

```
A(m) = sum_{t = m}^{T-1} Δ · F(t)        (non-increasing in m, A(0) = Σ_t Δ F(t))
ΔF(t) = Δ · F(t)                          (the exposure of one unit weight in quarter t)
```

For a transition-required asset `i` with confidentiality weight `w_c,i`, signature
weight `w_s,i`, direct duration `L^D_i`, hybrid stage-1 duration `L^H_i` and vendor
readiness lag `ℓ_i`:

- direct route at milestone `m`: credit `B^D_i(m) = (w_c,i + w_s,i) · A(m)`;
- hybrid-first route at hybrid milestone `m`: credit
  `B^H_i(m) = w_c,i · A(m) + w_s,i · A(m + ℓ_i)`;
- direct downtime `r^D_i`, hybrid stage-1 downtime `r^H_i`, route cost
  `c^D_i`, `c^H_i = (1 + h_i) c^D_i` with hybrid overhead `h_i ≥ 0`.

The weighted residual exposure of a plan `x` (an assignment of at most one
route/milestone option to every transition-required asset) is

```
RHEY(x) = RHEY_0 - Σ_i credit_i(route_i, m_i),      RHEY_0 = Σ_i (w_c,i + w_s,i) A(0),
```

which equals `metrics.compute_rhey` up to floating-point rounding (verified in
`tests/test_phase1.py::test_milp_objective_matches_metrics_rhey_identity`).
The feasible set of the **Full** model is given by constraints (C1)–(8) of the
module docstring of `model_milp.py`; write `P` for the corresponding MILP.

---

## P1 — Special-case knapsack reduction (NP-hardness)

### Statement P1

Let `P(T)` be the time-indexed MILP with horizon length `T` (all other data as
in `model_milp.py`), and let `DEC(P(T))` be its decision version: *given an
instance and a rational `K`, is there a feasible plan with `RHEY(x) ≤ K`?*

1. `DEC(P(T)) ∈ NP` for every `T ≥ 1` (a plan is a certificate: option choice
   per asset, verified against the budget/workforce/window rows, precedence,
   RTO caps, deadlines and the evidence equalities in polynomial time).
2. `DEC(P(1))` is NP-complete. In particular, for `T = 1`, one route (direct
   only), no precedence edges, non-binding RTO caps and deadlines, zero
   evidence work (`ev_i = 0`), and workforce/window caps set above the total
   load, `P(1)` reduces exactly to the 0-1 knapsack problem
   `max { Σ_i v_i y_i : Σ_i c_i y_i ≤ B, y ∈ {0,1}^n }` with `v_i = (w_c,i + w_s,i) A(0)`
   and `c_i = cost_direct_ncu,i`, and `RHEY = RHEY_0 - Σ_i v_i y_i`.
3. Hence computing an optimal transition plan is NP-hard already in the
   one-period, single-route, precedence-free case; the branch-and-bound / LP
   bounds are the natural solution technique (HiGHS in `model_milp.py`).

### Proof sketch

*Membership.* A plan is the binary vector `(x^D, x^H)` with at most one option
per asset; `RHEY(x)` and every constraint (C1)–(8) are linear in it, and the
number of nonzeros is polynomial in the input size. Hence verification is
polynomial.

*Hardness.* Reduce PARTITION: given positive integers `a_1, ..., a_n` with
`Σ a_i = 2W`, construct a `T = 1` instance with `n` assets:

- asset `i`: `L^D_i = 1`, `rto_i ≤ cap_i`, `deadline_i = 0`, no parents,
  `cost_direct_ncu,i = a_i` (and no hybrid option), `ev_i = 0`;
- weights: `w_c,i = a_i / M`, `w_s,i = 0`, where `M ≥ max_i a_i` is chosen so
  that `w_c,i ∈ (0,1]` (the instance can be scaled by `1/M` without changing
  the partition question);
- single budget cap `B_0 = W`; workforce `K_0` and window `R_0` large enough
  not to bind;
- threshold `K = RHEY_0 - W / M · A(0)`.

A plan is a subset `S ⊆ {1,...,n}` with `Σ_{i∈S} a_i ≤ W`, and its credit is
`(A(0)/M) Σ_{i∈S} a_i`. A plan with `RHEY ≤ K` exists iff `Σ_{i∈S} a_i = W`,
i.e. iff the PARTITION instance has a solution. The reduction is polynomial.
Since `P(1)` is a restriction of `P(T)` (set every asset's duration to 1 and
all other constraints loose), `P(T)` contains this NP-hard special case.

*Remarks.*
(a) With the hybrid route present, the one-period reduction is a
multiple-choice knapsack, still NP-hard. (b) With two resource rows (budget
and workforce having different per-asset loads) the one-period problem is the
two-dimensional knapsack, which is strongly NP-hard; the benchmark's tight
staffing regime (Phase 0: workforce utilisation ≈ 99 %, budget unspent) is
precisely such a multi-resource selection problem. (c) The benchmark fixes
`T = 36`; P1 is a statement about the model *family* (with `T` a parameter),
which is what the E2 "static 1-period knapsack" ablation exploits.

### Numerical check

`tests/test_phase1.py::test_proposition_p1_single_period_knapsack_reduction_arithmetic`
— five-item instance `(cost, benefit) = (3, 4.0), (2, 2.5), (4, 4.5), (1, 1.0), (3, 3.5)`,
`B = 7`: exhaustive subset optimum is `8.5` (items 1 and 3), whereas the
density-ordered greedy (the `greedy_rhey_per_cost` rule) attains `7.5`.

---

## P2 — Hybrid dominance condition

### Statement P2

Let asset `i` have `w_c, w_s ≥ 0`, durations `L^D, L^H`, lag `ℓ ≥ 0`, and
assume both routes are RTO-feasible (`r^D ≤ cap`, `r^H ≤ cap`).

**(a) Same-milestone dominance.** For every milestone `m`,
`B^H(m) ≤ B^D(m)` with equality iff `w_s = 0` or `ℓ = 0`-and-`A(m+ℓ)=A(m)`-like
degenerate cases (`A(m+ℓ) = A(m)` iff no exposure remains after `m`). Moreover
`c^H ≥ c^D` and total hybrid work `c^H + ev ≥ c^D + ev`. Consequently, if
`L^H ≥ L^D` (so replacing hybrid at `m` by direct at `m` does not violate
precedence), hybrid at the same milestone is never strictly better than direct:
it gives weakly less credit, weakly more budget/workforce and weakly more
window (since `r^H ≤ r^D` is the reverse inequality in the benchmark table, the
window usage of the direct route can be higher; the comparison is therefore
conditional on the window cap not binding).

**(b) Earlier-completion condition (`L^H < L^D`).** Suppose both routes start at
the same quarter `s`, so `m_H = s + L^H - 1` and `m_D = s + L^D - 1 = m_H + Δ`
with `Δ = L^D - L^H ≥ 1`. Then

```
B^H(m_H) - B^D(m_D) = w_c · G1(s) - w_s · G2(s),
G1(s) = Σ_{t = m_H}^{m_D - 1} ΔF(t)      (confidentiality quarters bought by the shorter stage 1),
G2(s) = Σ_{t = m_D}^{m_H + ℓ - 1} ΔF(t)  (signature exposure carried until stage 2 clears; empty if ℓ ≤ Δ).
```

Hence, ignoring capacity prices, hybrid-first at `m_H` strictly dominates
direct at `m_D` iff

```
G2(s) = 0   or   w_s / w_c  <  G1(s) / G2(s).
```

In particular: (i) when the asset has no signature role (`w_s = 0`) and `ℓ`
is irrelevant, hybrid is strictly better whenever `Δ ≥ 1` and feasible;
(ii) when `ℓ ≤ Δ`, hybrid clears both confidentiality and signature no later
than direct, so `G2 = 0` and hybrid strictly dominates;
(iii) when `ℓ > Δ`, hybrid trades `Δ` early confidentiality quarters against
`ℓ − Δ` late signature quarters; the threshold `w_s / w_c < G1 / G2` separates
the two regimes. Because `ΔF(t)` is small far before `Z` and large near `Z`,
the condition is easiest to satisfy when `m_H` is in the steep part of the
curve (late in the horizon), where `G1` is large.

**(c) Capacity-price (reduced-cost) form.** In the full model let
`λ^B_q, λ^K_q, λ^R_q ≥ 0` be optimal dual multipliers of the budget, staffing
and window rows and let `β^r_q, κ^r_q, ω^r_q` be the per-quarter loads of route
`r`. A hybrid decision `(i, m)` can be optimal only if its credit advantage
over every direct alternative covers its additional priced resource use:

```
B^H_i(m) - B^D_i(m') ≥ Σ_q [ λ^B_q (β^H_{i,m,q} - β^D_{i,m',q})
                           + λ^K_q (κ^H_{i,m,q} - κ^D_{i,m',q})
                           + λ^R_q (ω^H_{i,m,q} - ω^D_{i,m',q}) ].
```

### Proof sketch

(a) is immediate from `A(m+ℓ) ≤ A(m)` and `w_s ≥ 0`; costs follow from
`h_i ≥ 0` and because the hybrid stage 2 books `0.4 c^H` on top of stage 1
while direct books `c^D` and evidence work `ev` is identical. Precedence: the
child constraint is `start_i = m - L + 1 ≥ milestone_parent`; replacing
`L^H` with `L^D ≤ L^H` keeps the start weakly later, and the children's
constraint depends only on the milestone `m` (unchanged). For (b), evaluate
`B^H - B^D` with `A(m_H) - A(m_D) = Σ_{t=m_H}^{m_D-1} ΔF(t)` and
`A(m_D) - A(m_H + ℓ) = Σ_{t=m_D}^{m_H+ℓ-1} ΔF(t)`; rearranging gives the
threshold. (c) is the standard reduced-cost optimality condition of the LP
relaxation of `P` for the variable `x^H_{i,m}` (complementary slackness):
an option with negative reduced cost cannot be positive in an optimal LP
solution, hence not in an optimal integer solution.

### Numerical illustration (benchmark curve, quarter 28)

Using the benchmark's `F` (`Z = 2035, k = 1`): `ΔF(28) = 0.0802`,
`ΔF(29) = 0.0944`, `ΔF(30) = 0.1095`, `ΔF(31) = 0.1250`. For all three
non-config paths `Δ = L^D - L^H = 1` (software 2→1, firmware 3→2, hardware
4→3), so at `m_H = 28`, `m_D = 29`:

| vendor lag `ℓ` | `G1 = ΔF(28)` | `G2` | threshold `w_s / w_c` for hybrid to win |
|---:|---:|---:|---:|
| 0 | 0.0802 | 0 | hybrid dominates (∞) |
| 1 | 0.0802 | 0 | hybrid dominates (∞) |
| 2 | 0.0802 | 0.0944 | `< 0.85` |
| 4 | 0.0802 | 0.3288 | `< 0.24` |

Example synthetic asset `FIN-0107` (fintech seed 1000, scaled 150): firmware,
`w_c = 0.0744`, `w_s = 0.578`, `ℓ = 2` ⇒ `w_s / w_c = 7.8 ≫ 0.85`: direct
dominates at the same start, and the planner should only use hybrid for such
an asset when the shorter stage 1 buys capacity-feasible earlier completion
(case (c)). This is the structural reason behind the hybrid share of only
~10–37 % in the Phase 1 smoke, versus ~80–95 % for `hybrid_first_all`
(see `results/phase1_smoke/phase1_ablation.csv`, `no_hybrid` row).

Numerical check: `tests/test_phase1.py::test_proposition_p2_hybrid_dominance_boundary`.

---

## P3 — Worst-case lower bound for static rankings

### Definition (static ranking policy)

A *static ranking policy* `π` is a class of the Phase 0 baselines
(`baselines.simulate`): it orders the transition-required assets by a fixed
priority key computed from static attributes only (deadline, tier, Mosca
margin, criticality, static exposure-per-cost, …) and schedules them greedily
at the earliest feasible quarter under the shared constraint-enforcing
simulator. The priority order does not respond to the capacity realization
nor to the objective's marginal credit `A(m) - A(m+1)`.

### Statement P3

1. **Unbounded worst-case value ratio.** For every static ranking `π` and
   every `ε ∈ (0,1)` there is an instance of the `T = 1` reduction (P1) on
   which
   ```
   (RHEY_0 - RHEY(π)) / (RHEY_0 - RHEY*)  <  ε,
   ```
   where `RHEY*` is the optimal value of `P(1)`. The worst case is attained by
   a *blocking* item whose density is marginally higher than a large item's
   density: the ranking schedules the small item first and exhausts the
   budget so that the large item no longer fits.
2. **Deadline-blind rankings and tier compliance.** For rankings that ignore
   the tier deadline (e.g. `mosca_only`, whose key is the Mosca margin
   `X + 0.25 L^D - Z`), there are instances of the time-indexed model with
   `RHEY(π) > RHEY*` and tier-1 deadline compliance `0` while the optimal plan
   achieves compliance `1`: give all tier-1 assets the lowest static score and
   let the pre-deadline capacity (`q ≤ 19`) be exhausted by tier-2/tier-3
   assets ranked earlier.
3. **Consequence for H1/H2.** No static ranking admits a constant-factor
   guarantee on the benchmark model; the Phase 1 smoke's
   `greedy_rhey_per_cost` is the strongest of the five baselines, but its gap
   to `MILP-Full` grows with the tightness of the selection regime
   (Phase 1 smoke: RHEY reduction of 29 % bank, 11 % fintech, 6 % insurer and
   public agency relative to the best baseline; see README §6).

### Proof sketch

(1) Work in the `T = 1` knapsack reduction. For a density-ordered ranking
(`greedy_rhey_per_cost`), take capacity `W`, one *small* item with
`(cost, value) = (1, 1)` (density 1) and one *blocking* item with
`(cost, value) = (W, α W)`, `α ∈ (1/W, 1)` (density `α < 1`). The ranking takes
the small item first, leaving capacity `W - 1 < W`; the blocking item no
longer fits, so the ranking's credit is `1` while the optimum is `α W`; the
ratio is `1 / (α W) < ε` for `W > 1/(α ε)`. For a ranking that is not
value-aware (deadline, Mosca margin, criticality, `hybrid_first_all`), the
ranked-first asset can simply be given `w_c,i = ε'` while the blocking item
carries the value, which yields the same ratio. (2) Follows by construction:
with uniform per-quarter caps and `T = 36`, the capacity in quarters `0..19`
is `20 K_0`; assign to the tier-1 assets a score below all tier-2/tier-3
assets and let the latter fill `0..19`. The ranking then schedules the tier-1
assets only after quarter 19 (or not at all), while the optimizer puts the
tier-1 assets in `0..19` first. Note that in the benchmark's `T = 36` model the
number of options (`L ≤ 4`) limits the blocking effect in RHEY terms; the
unbounded ratio of (1) is a statement about the model family (with `T` a
parameter) and is realised exactly by the E2 "static 1-period knapsack"
ablation.

### Numerical check

`tests/test_phase1.py::test_proposition_p3_static_ranking_blocking_example`
(`W = 100`, `α = 0.5`: greedy credit `1` vs optimum `50`, ratio 0.02).

---

## P4 — LP relaxation lower bound

### Statement P4

Let `LP` be the relaxation of `P` obtained by replacing `x ∈ {0,1}^n`,
`e ∈ [0,1]^m` with `0 ≤ x, e ≤ 1` (the evidence equalities `e_{i,k,t} = C_i(t)`
and all linear constraints unchanged). Then:

1. **Valid lower bound.** `LP` is feasible (the all-zero assignment is
   feasible) and bounded, and
   ```
   RHEY_LB := RHEY_0 + min_{LP} c^T x  ≤  RHEY*  ≤  RHEY(x̂)  for every feasible plan x̂,
   ```
   where `c` is the negative-credit objective of `model_milp.py`. HiGHS also
   returns a dual bound after cuts and branching, which is a valid lower bound
   as well; `solve_milp` reports `rhey_lower_bound = max(RHEY_LP, RHEY_dual)`.
2. **Exact monotonicity under ablation.** If `LP'` is obtained from `LP` by
   removing constraints (the ablations `no_precedence`, `no_rto`, `no_staffing`,
   `no_evidence`), then `RHEY_LB(LP') ≤ RHEY_LB(LP)`. If `LP'` removes
   variables/options (`no_hybrid`), then `RHEY_LB(LP') ≥ RHEY_LB(LP)`. The
   relation holds *exactly* (no time-limit noise), unlike incumbent comparisons
   of time-limited MILP runs.
3. **Polynomial size.** `|x| = Σ_i (|M^D_i| + |M^H_i|) = O(|A| T)`, the evidence
   variables are `|e| = Σ_i |E_i^rem| · |V_i| = O(|A| |K| T)`, and the number
   of rows is `|A|` (assignment) `+ 3T` (capacity) `+ |E| T` (precedence)
   `+ |e|` (evidence equalities) `= O(|A| + |E| T + |A| |K| T)`; the matrix is
   sparse with `O(|A| T (L_max + |E|/|A|))` nonzeros.
4. **Exactness observation.** If the capacity rows are non-binding at the
   relaxation's optimum and the precedence constraints are satisfiable
   simultaneously, then `LP` has an integral optimal solution (each asset at
   its highest-credit admissible option) and `RHEY_LB = RHEY*`.
5. **Gap bookkeeping.** `mip_gap = |RHEY-based primal - dual| / |primal|`
   (HiGHS convention, objective-scaled) and
   `rhey_gap_vs_bound = (RHEY(x̂) - RHEY_LB) / RHEY(x̂)`; both are recorded per
   solve in `results/phase1_smoke/phase1_meta.json` (`solver_summary`).

### Proof sketch

(1) Every integer plan is LP-feasible, so the minimum over the larger LP set
is no larger than the minimum over the integer set; `c^T x = -Σ credit`, so
`RHEY_0 + c^T x` is RHEY. Boundedness holds because the zero assignment is
feasible with objective 0 and `c ≤ 0` with `0 ≤ x ≤ 1` bounds the objective
below. (2) Enlarging the feasible set cannot increase the minimum; deleting
variables restricts the feasible set. (3) Counting the columns/rows listed
above. (4) Without binding capacity rows every asset independently picks its
best option by `A` and the assignment polytope `Σ_options x ≤ 1` is integral;
the precedence rows only forbid combinations, and the optimal unconstrained
choice (complete every asset as early as its route allows, parents before
children) is feasible. (5) Definition.

### Numerical illustration (Phase 1 smoke, 150-asset scaled instances, seed 1000)

Normalised RHEY (`RHEY / RHEY_0`), lower is better:

| Archetype | `MILP-Full` incumbent | HiGHS dual bound | LP bound `RHEY_LB` | `rhey_gap_vs_bound` |
|---|---:|---:|---:|---:|
| bank | 0.2410 | 0.2108 | 0.2106 | 12.5 % |
| insurer | 0.5094 | 0.4755 | 0.4704 | 6.7 % |
| public_agency | 0.4103 | 0.3933 | 0.3913 | 4.1 % |
| fintech | 0.3332 | 0.3152 | 0.3125 | 5.4 % |

The LP bound is valid but loose in the tight-selection regime (a large share
of the LP solution splits an asset's fraction over several milestones and
packs capacity across quarters in a way integer plans cannot reproduce — the
classical integrality gap of time-indexed capacity models). Since the bound
is valid, it certifies that the true optimum is **at least** `rhey_gap_vs_bound`
below the reported incumbent and never worsens when a constraint is relaxed
(checked on the smoke ablation table: e.g. fintech `LP` bound 0.3125 for
`MILP-Full` vs 0.2004 for `no_precedence`, 0.2073 for `no_rto`, 0.2177 for
`no_staffing`, 0.2612 for `no_evidence`, and 0.5066 for `no_hybrid`).

Numerical check: `tests/test_phase1.py::test_lp_bound_valid_against_incumbent`,
`::test_ablation_lp_bound_monotonicity`.

---

## 5. Mapping to the preregistered experiment matrix

| Proposition | Preregistered item | Phase 1 artifact |
|---|---|---|
| P1 | E2 "time-indexing (static 1-period knapsack)" ablation; C1 | `model_milp.py` (`deadline_mode`, `ablation`), this §P1 |
| P2 | E2 `no_hybrid` ablation; H3 | `ablation='no_hybrid'`, `results/phase1_smoke/phase1_ablation.csv` |
| P3 | E1/E2 baseline failure modes; H1, H2 | `results/phase1_smoke/phase1_smoke_summary.csv` |
| P4 | E4/H6 bound reporting | `lp_bound_rhey`, `rhey_lower_bound`, `mip_gap` in `phase1_meta.json` |

All statements are about the *modelled* problem with synthetic parameters; they
are not claims about any real institution. Regulatory parameters remain
provisional (`docs/PREREGISTRATION.md` §10).
