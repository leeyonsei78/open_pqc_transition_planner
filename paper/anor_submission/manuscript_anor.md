# Budget-, Downtime-, and Evidence-Constrained Planning of Post-Quantum Cryptography Migration: A Time-Indexed Mixed-Integer Portfolio Optimization Model and Computational Study for Financial and Public-Sector Critical Infrastructure

## Abstract

Cryptographic-asset managers in banks, insurers and public agencies must decide when, and through which route, to migrate hundreds to thousands of heterogeneous cryptographic assets to post-quantum cryptography (PQC) within quarterly budget, staffing and change-window limits while meeting tiered regulatory deadlines, recovery-time (RTO) caps and audit-evidence requirements. Existing guidance offers timelines, asset-level risk scores or single-period portfolio selection, but not an integrated optimization model that turns these constraints into an executable, verifiable transition plan. We formulate an evidence-gated, RTO-constrained, time-indexed mixed-integer portfolio optimization model that selects the completion quarter and route (direct PQC vs. hybrid-first two-phase) of every transition-required asset, coupled with a machine-readable audit-evidence pack (EV-01–EV-12; metrics AEC and CRS) that an auditor can verify. A computational study analyses the model through what-if scenarios, weight sensitivity, 1,000-draw Monte Carlo uncertainty propagation and scalability tests. We release a reproducible four-archetype synthetic CBOM benchmark (500–2,000 assets; 20 main and 5 holdout seeds) and evaluate the planner against five prioritization baselines with paired non-parametric tests, five constraint ablations and scalability tests up to 4,500 assets. Across 80 (archetype × seed) cells the planner lowers residual harvest-now-decrypt-later (HNDL) exposure-years by a median 16.8% relative to the strongest baseline (100% of cells; holdout 12.1–24.2% across archetype medians) with zero constraint violations. Ablations quantify the value of precedence, RTO caps, staffing, hybrid routing and the evidence gate: removing evidence work lowers exposure by an average 13.2% but leaves hundreds of assets with unverified completion claims.

**Keywords:** operations research; post-quantum cryptography; PQC migration planning; portfolio optimization; mixed-integer programming; audit evidence

---

## 1. Introduction

A cryptographic-asset manager in a bank, insurer or public agency faces a recurring decision problem. A cryptographic bill of materials (CBOM) lists hundreds to thousands of heterogeneous assets — TLS endpoints, certificates, HSM keys, code signing, database encryption, firmware and legacy mainframe cryptography — and the manager must decide, within a fixed quarterly budget, workforce and change-window capacity, which assets move to post-quantum cryptography (PQC) in which quarter and through which route: a one-shot direct replacement or a hybrid-first two-phase transition. The decision must respect a precedence DAG, per-asset downtime caps (RTO), tiered regulatory deadlines and audit-evidence requirements, and it must be defensible: when an auditor or regulator asks how a completion claim is supported, the manager needs a plan and an evidence pack that can be verified. Deciding only *which* assets are urgent is not enough. This paper develops a decision support model (a planner) with a machine-readable audit-evidence pack (EV-01–EV-12) and evaluates it through what-if scenarios, sensitivity analysis and Monte Carlo simulation. From an operations research perspective, the transition decision is a multi-period, multi-route portfolio selection and scheduling problem with coupled resource capacities, precedence, deadline and audit-evidence constraints; we formulate it as a mixed-integer linear program (MILP) and report a computational study on a reproducible synthetic benchmark.

### 1.1 Regulatory motivation and decision context

Governments and standards bodies now publish concrete timelines for retiring quantum-vulnerable
public-key cryptography. Because banking and finance, public administration and other critical
infrastructure sectors depend on this cryptography for payments, identity and communications,
these timelines turn PQC transition into a critical infrastructure protection problem that
couples law and policy with quantitative planning. NIST IR 8547 (final, 2026-10-27) deprecates
quantum-vulnerable algorithms after 2030 and disallows them after 2035; under EO 14412 and OMB
M-26-15, high value assets and high impact systems (HVA/HIS) must adopt PQC for key establishment
by 2030-12-31 and for digital signatures by 2031-12-31, and TLS 1.3 must be supported by
2030-01-02 (NIST, 2026). The EU NIS Cooperation Group roadmap (2025-06-23) asks Member States
to start by the end of 2026 and targets high-risk systems by 2030 and full migration by 2035
(EU NIS Cooperation Group, 2025). The UK NCSC (2025-03-20) sets discovery and planning by 2028,
high-priority migration by 2031 and full completion by 2035 (NCSC, 2025). In the Republic of Korea, draft guides from the National Intelligence
Service and the National Security Research Institute (2026-11-16) and from MSIT and KISA
(2026-12-09) set 2031 as the transition target for critical systems (a policy target and
recommendation, not a statutory deadline; NIS & NSRI, 2026; MSIT & KISA, 2026). Article 18-2 of the Act on Fostering Quantum
Science and Technology and the Quantum Industry (inserted by Act No. 21649, in force
2026-11-20) does not set a date; it requires the government to prepare measures for major
information and communication infrastructure and allows it to require public institutions and
infrastructure management agencies to establish and implement quantum-security transition
plans (Republic of Korea, 2026). For the financial sector, press reports announced a Financial Services Commission
(FSC) meeting on the financial-sector PQC transition plan for 2026-12-23, but no FSC press
release had been published as of 2026-12-26; the FSC weekly schedule of 2026-12-26 lists the
meeting for 2026-12-28. No financial-sector deadline is therefore treated as established, and
financial-sector (KR-FSS) parameters in our scenarios are modelling assumptions.

For a bank, insurer, public agency or fintech — operators of financial and public-sector
critical infrastructure — these dates translate into a portfolio decision over an estate of
hundreds to thousands of cryptographic assets. Regulatory deadlines and policy requirements
become actionable only when translated into an asset-level plan that fits a fixed budget and
workforce, respects per-asset downtime caps (RTO), follows a precedence DAG (libraries and
HSMs before platforms, platforms before applications), produces audit evidence that
compliance can verify, and states an explicit quarter, route and evidence requirement for
every asset.

### 1.2 Gap

A review of the 2026 literature (Section 2) shows four separated literatures:
(a) regulatory timelines and high-level roadmaps (NIST, 2026; EU NIS Cooperation Group,
2025; NCSC, 2025; NIS & NSRI, 2026; MSIT & KISA, 2026; Republic of Korea, 2026); (b) asset-level
risk scores such as Mosca's inequality (Mosca, 2018) or the QARS score (Grigaliūnas &
Brūzgienė, 2025); (c) one-shot budget-constrained portfolio selection, e.g.
QuantumShield-Finance (96 assets; Mishra, 2026) and a 1,609-asset ML + MILP/QUBO selection
(Figueira et al., 2026); and (d) precedence-only scheduling (Gyawali, 2026). None of them jointly decides, for an
*institution-wide* estate, the timing and route of every asset while respecting per-asset RTO
caps, quarterly budget and workforce, tiered regulatory deadlines, and machine-readable
audit-evidence requirements — nor evaluates that decision layer on a reproducible
multi-archetype benchmark. In decision support terms, the literature offers scoring aids and
single-period selection tools but no integrated decision support artifact — a model, solver
and data layer, a decision workflow, and an evaluation with evidence of impact — for the
transition decision.

### 1.3 Contributions: an OR model and computational study of a decision support artifact

Taken as an operations research study, the paper contributes a decision support artifact for the PQC transition decision — a time-indexed mixed-integer optimization model with structural propositions and an LP-guided solver protocol, evaluated in a computational study on a reproducible benchmark — organized into four elements of the decision support artifact: **(a) model** — decision model, solver and data layer (Section 3); **(b) decision workflow** — from the asset manager's CBOM through plan generation and what-if review to the audit-evidence pack used by internal audit (Section 4); **(c) evaluation** — baselines, ablations, what-if scenarios, sensitivity and scalability on a reproducible benchmark (Sections 5–6); and **(d) impact** — for decision makers, organizational processes and regulatory response (Section 7).

The contributions follow the artifact from model to evidence:

- **C1 (Decision model).** A time-indexed mixed-integer portfolio optimization model (MILP) that selects the completion quarter and route (direct / hybrid-first) of every transition-required asset under per-asset RTO caps, a precedence DAG, quarterly budget and workforce, change-window capacity, tiered regulatory deadlines and an evidence gate. Objective: residual HNDL exposure-years (RHEY) including signature-trust exposure. Structural results P1–P4 (NP-hardness special case, hybrid dominance, worst-case bound for static rankings, LP lower bound) are stated in Section 3.5.
- **C2 (Machine-readable audit-evidence pack).** A control→evidence schema EV-01–EV-12 linked to CycloneDX CBOM 1.6/1.7 and CycloneDX Attestations (CDXA), the metrics **AEC** (Audit-Evidence Completeness) and **CRS** (Compliance Readiness Score), and the rule "completion may be claimed only when the evidence bundle verifies".
- **C3 (Reproducible benchmark).** Four institution archetypes × 500–2,000 assets, 20 main seeds + 5 holdout seeds, schema-validated synthetic CBOM records, deterministic generator, manifest and SHA-256; every record carries `synthetic: true`.
- **C4 (Evaluation).** Five prioritization baselines, five constraint ablations, 1,000-draw Monte Carlo uncertainty propagation, weight sensitivity, regulatory what-if scenarios, audit cost analysis, and scalability up to 4,500 assets, with paired non-parametric statistics and effect sizes.

### 1.4 Related work boundary and scope

A companion manuscript (under review; reference withheld for anonymity) establishes the
operational mechanism for zero-downtime, rollback-safe key transition inside a single
database/HSM and an offline four-stage pipeline for one enterprise. The present paper addresses a different
decision layer — which of the heterogeneous assets across an institution's estate transitions,
when, through which route, under RTO caps, tiered deadlines and audit-evidence requirements.
No result, table or metric of that work is re-used as a contribution; only its
measured latency figures serve as calibrated cost priors and its execution engine is the
*downstream "treatment"* for the *diagnosis* produced here.

Out of scope: new cryptographic primitives, a new transition engine, legislative drafting,
real-institution data, human-subject evaluation, and prediction of the cryptographically
relevant quantum computer (CRQC) arrival date. The
method is white-box optimization; no ML or LLM components are used.

---

## 2. Related work

### 2.1 Timelines, frameworks and governance

NIST IR 8547 (NIST, 2026), the EU NIS Cooperation Group roadmap (EU NIS Cooperation Group,
2025), the UK NCSC migration timelines (NCSC, 2025) and the Korean draft guides (NIS & NSRI,
2026; MSIT & KISA, 2026) define dates and high-level steps. NIST CSWP 39upd1 (crypto
agility) and CSWP 48 (risk-framework mapping), and the NCCoE migration-to-PQC resources
(NCCoE, 2026), describe discovery, prioritization and inventory practices. Hasan et al.
(2024) and the Fraunhofer AISEC formalization (Loebenberger et al., 2025) propose migration
frameworks. These works provide
requirements, not an optimization model.

### 2.2 Prioritization and risk scoring

Mosca's inequality X + Y > Z (Mosca, 2018) remains the canonical per-asset test. The
Quantum-Adjusted Risk Score (QARS; Grigaliūnas & Brūzgienė, 2025) extends it with multiple
factors; AdaptivePQC (Phuong et al., 2026) and "field-informed" risk frameworks propose
discovery-driven prioritization, and a capability-driven framework (Wanko Naa et al., 2026)
and PMMP-PQC (von Nethen et al., 2024) describe process-level prioritization. All score assets individually and do not allocate
scarce budget, staffing or downtime across an estate.

### 2.3 Portfolio selection and scheduling

QuantumShield-Finance (Mishra, 2026) is the closest single-period portfolio model: dependency-aware,
budget-constrained robust optimization over 96 assets, without downtime, route choice or
audit evidence. Figueira et al. (2026) combine an ML predictor with MILP/QUBO selection on a
synthetic 1,609-asset inventory, in a single period. Gyawali (2026) schedules precedence-aware
migration to minimize HNDL exposure for a single team without budget, RTO or route choice.
Shaw (2026) and Baradziej (2026) analyse the cost of delay. Roy (2026) proposes
crypto-agility indices, and Malikova et al. (2026) model an adversarial differential game.
Costing frameworks (QRWG, 2026a) and discovery studies (Ikwuogu et al., 2026) complete the
picture. None solves the multi-period, route-and-
evidence-constrained portfolio problem on a multi-archetype benchmark. From a decision
support perspective, these are single-decision models: none combines a transition plan with a
decision workflow and auditable evidence, nor evaluates impact for decision makers.

Within operations research, problems of this shape — scheduling and assignment under scarce
resources — are addressed by strengthening the mixed-integer formulation and, when the full
model does not fit the solver, by decomposition. Recent studies in *Annals of Operations
Research* illustrate this argument. Abreu & Prata (2026) compare formulations in a computational
study of single-machine scheduling with controllable processing times and limited resource
consumption; Chen et al. (2026) strengthen a makespan-minimizing MILP for unrelated
parallel-machine scheduling with valid inequalities and symmetry-breaking constraints and solve
it with logic-based Benders decomposition; and Blanco et al. (2026) derive compact mixed-integer
formulations for ordered measures and compare alternative representations computationally.
These studies treat generic scheduling, assignment and aggregation models in which the items,
the resources and the objective are given; none of them addresses a multi-period portfolio of
transition options with route choice, tiered regulatory deadlines and an evidence gate. For the
PQC transition model the same lesson applies: the option-expanded formulation is kept for the
LP bound and the integer search is restricted (Section 5.4) because the full model exceeds
memory at 2,000 assets.

### 2.4 CBOM and audit evidence

CycloneDX 1.6 introduced the Cryptography Bill of Materials (CBOM) (OWASP Foundation, 2024,
2025); the CycloneDX CBOM guide (2nd ed., 2025-10-21) and CycloneDX Attestations (CDXA)
define machine-readable inventory and attestation formats. Independent frameworks map CBOMs
to crypto-agility assessment and risk management (Wanko Naa et al., 2026; QRWG, 2026b), but
no prior work connects a control→evidence schema to *completion claims* and to an
optimization constraint; the present paper provides that connection.

---

## 3. Decision model: formulation, solver and data

This section covers element (a) of the decision support artifact: the decision model, its solver and its data — CBOM, institutional parameters and cost assumptions (Sections 3.1–3.4), structural properties (Section 3.5) and the LP relaxation and solver protocol (Section 3.6).

### 3.1 Sets and parameters

- Assets `i ∈ A` (transition-required subset `A^T`), quarters `t ∈ T = {0,…,35}` (2027Q1–2035Q4,
  `Δ = 0.25` yr); quarter `q` ends at year `2027 + Δ(q+1)`.
- For asset `i`: confidentiality shelf life `X_i`; migration path `p_i ∈ {config, software,
  firmware, hardware}` with direct duration `L_i^D`, hybrid stage-1 duration `L_i^H`, direct
  downtime `r_i^D`, hybrid stage-1 downtime `r_i^H`, effort `c_i^D` (NCU = 1 full-time-equivalent (FTE) week) and
  hybrid effort `c_i^H = c_i^D (1 + h_i)`; RTO cap `cap_i`; vendor readiness lag `ℓ_i`
  (quarters); confidentiality weight `w_i^C` and signature-trust weight `w_i^S`; tier
  `τ_i ∈ {T1,T2,T3}` with deadline quarter `d_i`; precedence parents `dep(i)`; evidence work
  `ev_i = 0.25·#missing + 0.125·#partial` person-weeks.
- Quarter `q` ends at year `year_q`. Arrival curve `F(t) = 1/(1 + exp(−k(year_t − Z)))`, base
  case `Z = 2035`, `k = 1`, and clearing credit `A(m) = Σ_{t≥m} Δ F(t)`.
- Quarterly caps: budget `B_q = B/36`, workforce `K_q = 12·FTE_quarters` person-weeks
  (1 FTE-quarter = 12 person-weeks),
  change-window `R_q` downtime minutes.

### 3.2 Decision variables

`x^D_{i,m} ∈ {0,1}` (direct transition of asset `i` completes at milestone `m`),
`x^H_{i,m} ∈ {0,1}` (hybrid stage-1 completes at `m`), `z_{i,t} ∈ [0,1]` (cumulative
quantum-safe state), and evidence indicators `e_{i,k,t}` for required evidence items
`k ∈ E_i` (status valid at end of quarter `t`, pinned to the completion indicator by the
evidence gate).

### 3.3 Objective: residual HNDL exposure-years

```
RHEY(x) = Σ_i Σ_t Δ · [ w_i^C · F(t) · (1 − z^C_{i,t}) + w_i^S · F(t) · (1 − z^S_{i,t}) ]
        = RHEY_0 − Σ_i credit_i(route_i, m_i)
RHEY_0  = Σ_i (w_i^C + w_i^S) · A(0)
credit_i = (w_i^C + w_i^S) A(m)              (direct, at milestone m)
         = w_i^C A(m) + w_i^S A(m + ℓ_i)    (hybrid-first: confidentiality at m, signature trust at m + ℓ_i)
```

The MILP minimises `−Σ credit_i`, i.e. maximises cleared exposure. `RHEY/RHEY_0` (normalised
RHEY) is the reported headline metric; the unweighted asset-years variant is also computed.

### 3.4 Constraints

- **(C1) Assignment.** `Σ_{r∈{D,H}, m} x_{i,r,m} ≤ 1` for every transition-required asset.
- **(C2–C4) Quarterly capacity.** For every quarter `q`: budget `Σ β x ≤ B_q`; workforce
  `Σ κ x ≤ K_q`. (in the Full model the staffing row also carries evidence work `ev_i`);
  change window `Σ ω x ≤ R_q`. Loads follow `route_quarter_loads`: direct spreads `c_i^D`
  and `r_i^D` over `L_i^D` quarters; hybrid-first spreads `0.6 c_i^H` and `r_i^H` over
  `L_i^H` quarters and books `0.4 c_i^H` at `m + ℓ_i`.
- **(C5) Precedence.** For every edge `p → i` and every quarter `t`:
  `S_i(t) ≤ C_p(t)`, where `S_i(t)` is "child `i` started by `t`" and `C_p(t)` is "parent `p`
  completed by `t`". A scheduled child therefore requires a scheduled parent and cannot start
  before its parent's milestone.
- **(C6) Per-asset RTO cap.** Options with route downtime above `cap_i` are not generated.
  Assets for which no route satisfies the cap are *RTO-blocked* (reported, not a violation).
- **(C7) Tier deadlines (hard).** `x_{i,r,m} = 0` whenever `m > d_i`.
- **(C8) Evidence gate.** `e_{i,k,t} = C_i(t)` for every remediable evidence item; a
  transition may be claimed complete only when its required evidence bundle verifies
  (`evidence_complete = True`); otherwise the asset stays in *evidence debt* (initial AEC).

### 3.5 Complexity and structural propositions

- **P1 (NP-hardness).** With `T = 1`, a single route, no precedence, non-binding RTO caps and
  zero evidence work, the model reduces exactly to the 0-1 knapsack problem (decision version
  NP-complete). With the hybrid route it becomes a multiple-choice knapsack.
- **P2 (hybrid dominance).** If `c_i^H + c_i^{F} ≤ c_i^D`, `L_i^H ≤ L_i^D`, `r_i^H ≤ cap_i`
  and `m + ℓ_i ≤ T−1`, the hybrid-first route weakly dominates the direct route at the same
  milestone.
- **P3 (worst-case static ranking).** For each static ranking rule (deadline-first,
  Mosca-only, weighted risk rank) there is a family of instances whose RHEY ratio to the
  optimal plan grows without bound in |A| (the static rule postpones a few high-exposure,
  long-shelf-life assets). A blocking-item numerical check (W = 100, α = 0.5: static credit 1
  vs. optimal 50, ratio 0.02) is reported in Section 6.8 (E8).
- **P4 (LP lower bound).** The LP relaxation objective is a valid lower bound on RHEY.
  Across 392 Phase 2 matheuristic solves, the LP bound was valid in 392/392 cases
  (Section 6.8).

### 3.6 LP relaxation and solver protocol

The LP relaxation (`integrality = 0`, `0 ≤ x ≤ 1`) is solved with HiGHS; its objective defines
`RHEY_LP`. Full-option MILP enumeration at bank scale (2,000 assets) yields 89,359 binary
option variables and 55,549 rows after dropping the auxiliary evidence variables (which carry
no decision and only add equality rows `e = C_i(t)`). Because exact HiGHS MIP is tractable in
this environment only up to about 800 assets (Section 5.4 and 6.4), the full-scale runs use an
LP-guided restricted-option matheuristic, described next, and every plan is re-checked with
the frozen `metrics.py` constraint checkers.

---

## 4. Decision workflow and machine-readable audit-evidence pack

This section covers element (b): how the decision maker and the audit function use the model of Section 3, and the evidence pack that makes a completion claim verifiable — decision workflow (Section 4.1), control→evidence schema EV-01–EV-12 (Section 4.2, Table 1) and evidence metrics and gate (Section 4.3).

### 4.1 Decision workflow: from CBOM to audit sign-off

The planner supports the workflow of a cryptographic-asset manager (the decision maker), a planning analyst, an internal auditor or supervisor, and a risk and compliance function:

1. **Inventory and scoring (asset manager).** The manager imports a CycloneDX CBOM snapshot (EV-01, EV-02: each asset's migration path, shelf life, RTO cap, tier, precedence and evidence maturity) and applies the asset-level risk conventions of Section 2.2 (EV-03, EV-04).
2. **Plan generation (decision support model).** The model of Section 3 selects a completion quarter and route for every transition-required asset under all constraints and returns a decision table — asset, quarter, route, quarterly load, evidence work — not only a priority list.
3. **What-if and sensitivity review (asset manager).** Before approval the manager probes the plan under alternative quantum-arrival and capacity assumptions (Section 6.3), risk weights (Section 6.5), regulatory deadlines (Section 6.6) and evidence-gate settings (Section 6.7): which resource binds, how much the plan moves and where it is stable (Section 7.1).
4. **Evidence pack (planning analyst).** For every transition the planner emits EV-01–EV-12 (Section 4.2) with per-asset completeness AEC and a Compliance Readiness Score (CRS) (Section 4.3); evidence work is booked in the plan's workload, so the manager sees the exposure cost of verification.
5. **Audit sign-off (internal audit, supervisor).** The auditor checks the bundle; an asset counts as compliant only when its bundle verifies (the evidence gate). Transitioned assets without a verified bundle remain *evidence debt*, visible to the manager and to the supervisor through the exception and deferral register (EV-11) rather than as a completed claim.

### 4.2 Control→evidence schema (EV-01–EV-12)

Table 1 lists the twelve evidence items, linked to CycloneDX CBOM 1.6/1.7 and CDXA. The
jurisdiction mapping is a synthesised proposal by the authors; no jurisdiction prescribes
these identifiers.

| ID | Control area | Artifact | Proposed source anchor |
|---|---|---|---|
| EV-01 | Cryptographic asset inventory | CycloneDX CBOM snapshot + scan time, SHA-256, coverage denominator | OMB M-23-02; KISA guide draft 2026-12-09; NIST CSWP 48 |
| EV-02 | Discovery evidence grade | E1 runtime observation … E5 estimate | NIST CSWP 48 |
| EV-03 | Quantum risk assessment | X, Y, Z and risk weights with basis | Mosca 2018; NIST IR 8547; QARS 2025 |
| EV-04 | Prioritization record | scoring formula, weight version, approver, tier rationale | KISA guide draft; NIS guidebook draft |
| EV-05 | Management approval & budget | board/committee approval, budget/workforce report | KISA draft; EU roadmap |
| EV-06 | Transition plan | milestones, roadmap, RACI | EU roadmap; UK NCSC timelines |
| EV-07 | Change & test evidence | tests, zero-downtime/rollback rehearsal, performance | UK NCSC; companion study (calibration only; reference withheld for anonymity) |
| EV-08 | Key management & ceremonies | key generation/re-wrapping/destruction records, HSM/KMS logs | NIS key-management guideline (announced); KISA draft |
| EV-09 | Post-migration verification | post-transition cipher-suite scan; downgrade blocking check | UK NCSC; NIST CSWP 39upd1 |
| EV-10 | Vendor & third party | supplier CBOM, PQC roadmap, contract/warranty | EU roadmap; KISA draft |
| EV-11 | Exception & deferral register | reason, expiry, compensating control, approval | EU roadmap FAQ; NIST |
| EV-12 | Regulatory reporting | KISA/NIS/FSS report; annual KRI | Proposed: KISA/NIS/FSS reporting (no prescribing instrument identified) |

**Table 1.** Control→evidence schema (EV-01–EV-12). The source anchors are a proposed synthesis
by the authors; the KR-FSS linkage (EV-12) is proposed and not a prescribed reporting duty.

### 4.3 Metrics and the evidence gate

- **AEC_i** = mean over required evidence items of `m ∈ {0, 0.5, 1}` (missing / partial /
  valid). After a verified transition, all required items are valid: `AEC_i = 1`.
- **CRS** = `Σ_i τ_w(i) · AEC_i / Σ_i τ_w(i)`, tier weights T1 = 3, T2 = 2, T3 = 1.
- **Evidence-gate pass rate** = share of transition-required assets whose required evidence
  is entirely valid; **verified completion** = share of *transitioned* assets that carry a
  verified bundle (1.0 under the Full model; 0 under the no-evidence ablation).
- Rule: an asset counts as *compliant* only when the bundle verifies. Transitioned assets
  without a verified bundle are reported as *evidence debt*.

---

## 5. Evaluation design

This section specifies element (c) of the decision support artifact — the benchmark, baselines, experiments and statistics used to evaluate the planner as a decision aid.

### 5.1 Synthetic benchmark

Four archetypes with fixed asset counts and capacity parameters (Table 2). Every record
carries `synthetic: true`, `provenance: "generated"`, generator version 0.1.0 and the seed.
Asset attributes follow the preregistered distributions: algorithm family, migration path,
exposure class, shelf life, RTO cap class, discovery grade, vendor lag, evidence maturity,
hidden exposure weights (deterministic functions of the CBOM fields), and a three-layer DAG
(layer 0 infrastructure 15%, layer 1 platforms 35%, layer 2 applications 50%; parents only
from lower layers; ~1.0 edges per asset). Route parameters and costs are modelling
assumptions (Table 3). All values are synthetic and no real institution is represented.

| ID | Archetype | Assets | Budget (NCU) | Workforce (FTE-qtr/qtr) | Change window (min/qtr) | Tier split T1/T2/T3 |
|---|---|---:|---:|---:|---:|---|
| A1 | Tier-1 bank | 2,000 | 12,000 | 24 | 2,500 | 0.30 / 0.35 / 0.35 |
| A2 | Life insurer | 1,200 | 7,000 | 12 | 1,500 | 0.35 / 0.35 / 0.30 |
| A3 | Regional public agency | 800 | 4,000 | 8 | 1,200 | 0.25 / 0.35 / 0.40 |
| A4 | Mid-size fintech | 500 | 2,500 | 4 | 600 | 0.25 / 0.40 / 0.35 |

**Table 2.** Archetype parameters (assumptions; T1 deadline 2031Q4, T3 deadline 2035Q4, KR
draft profile; T2 per archetype rule).

| Path | L^D (q) | L^H (q) | r^D (min) | r^H (min) | Cost median (pw) |
|---|---:|---:|---:|---:|---:|
| config | 1 | 1 | 5 | 0 | 1.5 |
| software | 2 | 1 | 20 | 0 | 4 |
| firmware | 3 | 2 | 60 | 20 | 12 |
| hardware | 4 | 3 | 240 | 60 | 24 |

**Table 3.** Route and cost parameters (costs lognormal with σ = 0.6; hybrid overhead
Triangular(0.15, 0.30, 0.60); 1 NCU = 1 FTE-week; 1 FTE-quarter = 12 person-weeks).

Seeds: main 1000–1019 (20), holdout 2000–2004 (5, evaluated once), never reused for tuning.

### 5.2 Baseline policies

All baselines share one constraint-enforcing list scheduler (earliest feasible quarter subject
to quarterly budget, workforce, change window, precedence, RTO cap and horizon; deadlines are
measured, not enforced):

1. `deadline_first` — tier deadline, then tier, criticality;
2. `mosca_only` — smallest Mosca margin `X + 0.25 L^D − Z`;
3. `criticality_first` — business criticality descending;
4. `greedy_rhey_per_cost` — static no-action HNDL exposure per direct-route NCU, descending;
5. `hybrid_first_all` — deadline-first order with hybrid-first route wherever feasible.

All four ordering baselines prefer the direct route and fall back to hybrid-first; 
`hybrid_first_all` uses the opposite preference.

### 5.3 Experiment matrix

Table 4 lists the Phase 2 experiment matrix: the question each experiment addresses, its
manipulation and its scale.

| ID | Question | Manipulation | Scale |
|---|---|---|---|
| E1 | RQ1, RQ2 | 6 policies (5 baselines + MILP-Full) | 4 archetypes × 20 main seeds; holdout 5 seeds |
| E2 | RQ2, RQ3 | 5 ablations + Full: `no_precedence`, `no_rto`, `no_hybrid`, `no_staffing`, `no_evidence` | 4 archetypes × 4 seeds |
| E3 | RQ4 | 1,000 scenario draws/archetype; budget/hybrid/staffing sweeps; Z ∈ {2032, 2040, 2045}; 10-draw re-optimised oracle | 4 archetypes |
| E4 | RQ1, H6 | sizes 500/800/1,200/2,000/4,500; matheuristic vs exact MILP; LP bound | 5 seeds (matheuristic), 2 seeds (exact, 30 s) |
| E5 | RQ4 | weights ±50% (confidentiality / signature) and per-asset lognormal error; plan-level check | 4 archetypes × 20 seeds (rank), seed 1000 (plan) |
| E6 | RQ1 | KR (base), EU, US, UK, no-deadline | 4 archetypes × 2 seeds |
| E7 | RQ3 | evidence gate {0.5, 1.0} × workload {0.5×, 1×, 2×} (+ gate 0 from E2) | 4 archetypes × 3 seeds |
| E8 | P1–P4 | knapsack arithmetic, P3 scaling family, LP-bound validity | constructed + all Phase 2 solves |

**Table 4.** Phase 2 experiment matrix (actual scale; deviations from the preregistration are
listed in Section 7.4 and `docs/DEVIATIONS.md`).

### 5.4 Solver protocol: exact MILP and LP-guided matheuristic

- **Exact MILP.** Full-option model with `scipy.optimize.milp` (HiGHS), 30 s limit in E4.
- **LP-guided restricted-option matheuristic** (full-scale runs, `solver_mode = matheuristic`):
  (1) solve the LP relaxation with HiGHS and take `RHEY_LP` as a valid lower bound;
  (2) per asset keep a candidate pool = all options with LP value `x* > 1e-7` plus the
  `K = 3` options with the smallest LP reduced cost;
  (3) solve the restricted MIP (same rows, candidate columns only) with HiGHS (time limit
  5–15 s by archetype, relative gap target 1%);
  (4) fix-and-optimize LNS: repeatedly free 10–12% of assets (deterministic RNG, seed 12345),
  fix the rest to the incumbent and re-solve the restricted MIP (≤ 3 s; accept strict
  improvements; stop after 6 non-improving rounds).
  Every returned plan is feasible for the full model; the reported bound is the LP relaxation
  bound and `gap vs LP bound = (RHEY − RHEY_LP)/RHEY`. The restricted-subproblem gap
  (`rmip_gap`) is recorded for transparency but is not a full-model bound. The LP is
  near-integral (typically one `x* = 1` option per asset), which is why the pool is small
  (3–5 options per asset; 1,246–5,014 candidates at 500–2,000 assets).

Strengthened formulations and decomposition are the standard operations research remedies for
hard scheduling MILPs (Blanco et al., 2026; Chen et al., 2026). Here the binding limits are the
memory footprint of the full option-expanded model at 2,000 assets and the 30 s limit at
500–1,200 assets, so the protocol keeps the full formulation for the LP bound and restricts
the integer columns for the full-scale solves.

### 5.5 Monte Carlo design (E3)

1,000 draws per archetype over the fixed E1 seed-1000 plans (6 policies), without
re-optimisation: `Z ~ {2030, 2032, 2035, 2040, 2045, 2050}` with probabilities
{0.05, 0.15, 0.25, 0.25, 0.15, 0.15}; `k ~ Uniform{0.5, 1, 2}`; deadline shift
`δ ~ Uniform{−4, 0, +4}` quarters; budget level `b ~ Uniform{0.5, 0.75, 1.0, 1.25, 1.5}`;
per-asset cost multipliers `log m_i = 0.25(√0.3 g_0 + √0.7 e_i)` clipped to [0.5, 2.0]
(ρ = 0.3); hybrid overhead shock `h_mult ~ Triangular(0.85, 1.0, 1.5)` applied as
`c_D(1 + h_i h_mult)`. On 10 draws per archetype (40 total) the planner is re-optimised under
the drawn scenario (Z, k, δ, b, realised costs, hybrid shock) with the same matheuristic
(fast settings) to measure regret against a re-optimised oracle.

### 5.6 Statistics

Paired comparisons per (archetype, seed) cell: mean difference, 95% t-interval, relative
reduction `(RHEY_baseline − RHEY_MILP)/RHEY_baseline`, two-sided Wilcoxon signed-rank test,
matched-pairs rank-biserial correlation and Cohen's `d_z`. Holm correction is applied within
the family of 25 baseline tests (5 baselines × 4 archetypes + pooled). Kendall's τ-b and
top-10% Jaccard measure rank stability across Z (E3) and weight perturbations (E5).

---

## 6. Evaluation results

All numbers below are computed from `results/phase2/` (synthetic data). "RHEY" denotes the
normalised weighted residual HNDL exposure-years (lower is better).

The results answer the evaluation questions of a decision support assessment: are the recommendations better than the rules a manager would otherwise use (E1–E2), do they hold under what-if assumptions about quantum arrival, capacity, weights and deadlines (E3, E5, E6) and at larger estate size (E4), and what does the audit-evidence gate cost and buy (E7)? E8 verifies the structural propositions; Section 6.9 records the verdicts.

### 6.1 E1 — Decision quality: main comparison

Table 5 reports normalised RHEY (mean, SD, 95% CI, n = 20 main seeds per archetype), Table 6
reports deadline and Tier-1 compliance, and Figure 1 compares the six policies.

| Archetype | Deadline-first | Mosca-only | Criticality-first | Risk/cost greedy | Hybrid-first-all | **MILP-Full** |
|---|---:|---:|---:|---:|---:|---:|
| Bank (2,000) | 0.511 (0.018) [0.503, 0.520] | 0.550 (0.021) [0.540, 0.559] | 0.524 (0.021) [0.515, 0.534] | 0.336 (0.016) [0.328, 0.344] | 0.573 (0.019) [0.565, 0.582] | **0.249 (0.013) [0.243, 0.255]** |
| Insurer (1,200) | 0.664 (0.019) [0.656, 0.673] | 0.708 (0.022) [0.698, 0.718] | 0.665 (0.024) [0.654, 0.676] | 0.485 (0.022) [0.475, 0.495] | 0.708 (0.016) [0.701, 0.716] | **0.432 (0.019) [0.423, 0.441]** |
| Public (800) | 0.649 (0.025) [0.638, 0.661] | 0.665 (0.024) [0.654, 0.676] | 0.655 (0.027) [0.642, 0.667] | 0.475 (0.031) [0.461, 0.490] | 0.695 (0.022) [0.685, 0.706] | **0.407 (0.027) [0.394, 0.419]** |
| Fintech (500) | 0.484 (0.035) [0.468, 0.500] | 0.504 (0.043) [0.484, 0.524] | 0.481 (0.039) [0.463, 0.499] | 0.332 (0.035) [0.316, 0.348] | 0.553 (0.034) [0.537, 0.569] | **0.262 (0.035) [0.245, 0.278]** |

**Table 5.** E1 normalised RHEY by policy (mean (SD) [95% CI], 20 main seeds; Figure 1).

| Archetype | Metric | Deadline-first | Mosca-only | Criticality-first | Risk/cost greedy | Hybrid-first-all | **MILP-Full** |
|---|---|---:|---:|---:|---:|---:|---:|
| Bank | Deadline compliance | 0.456 | 0.444 | 0.446 | 0.576 | 0.387 | **0.686** |
| Bank | Tier-1 compliance | 0.487 | 0.186 | 0.464 | 0.493 | 0.465 | **0.671** |
| Insurer | Deadline compliance | 0.201 | 0.239 | 0.218 | 0.358 | 0.166 | **0.478** |
| Insurer | Tier-1 compliance | 0.399 | 0.094 | 0.315 | 0.365 | 0.384 | **0.465** |
| Public | Deadline compliance | 0.243 | 0.296 | 0.253 | 0.380 | 0.199 | **0.503** |
| Public | Tier-1 compliance | 0.405 | 0.124 | 0.340 | 0.381 | 0.395 | **0.495** |
| Fintech | Deadline compliance | 0.516 | 0.517 | 0.521 | 0.606 | 0.434 | **0.679** |
| Fintech | Tier-1 compliance | 0.516 | 0.219 | 0.499 | 0.488 | 0.485 | **0.694** |

**Table 6.** E1 deadline compliance and Tier-1 compliance by policy (mean over 20 seeds).

- The strongest baseline in every one of the 80 cells is `greedy_rhey_per_cost` (risk-per-cost
  greedy); the MILP-Full is lower than that baseline in **80/80 cells** (win rate 100%).
- Relative RHEY reduction vs. the best baseline: bank mean 25.9% (median 26.0%), fintech 21.4%
  (21.4%), public agency 14.4% (13.8%), insurer 10.9% (11.5%); pooled median **16.8%**,
  mean 18.1%.
- Paired Wilcoxon tests (n = 20 per archetype, n = 80 pooled) are all significant after Holm
  correction (p ≤ 3.8 × 10⁻⁵ per archetype; pooled p = 7.9 × 10⁻¹⁵; adjusted 2.0 × 10⁻¹³);
  rank-biserial correlation = 1.0 and Cohen's d_z = 3.8–20.3 (Table 7).
- Holdout (5 seeds, one shot): win rate vs. best baseline 100%; mean relative reduction
  23.8% / 12.1% / 14.7% / 22.6% and archetype median 24.2% / 12.1% / 14.4% / 23.6%
  (bank / insurer / public / fintech).
- Deadline compliance (Table 6) is 0.48–0.69 for MILP-Full vs 0.17–0.61 for the baselines (the
  MILP is the only policy with *hard* deadlines); Tier-1 compliance is 0.47–0.69 vs 0.09–0.52.
- Hybrid share of MILP-Full is 20–27% (vs 93–95% for `hybrid_first_all`, whose RHEY is the
  worst at 0.55–0.71): blanket hybrid-first burns capacity through overhead and delayed
  signature trust, whereas the optimizer is selective.
- Feasibility: 0 budget / workforce / change-window / RTO / precedence violations across all
  20 main and 5 holdout MILP-Full rows (and all baselines).
- Solver: mean runtime 22.1 s (bank), 12.1 s (insurer), 12.2 s (public), 9.8 s (fintech);
  mean gap to the LP lower bound 1.40% / 0.96% / 1.63% / 4.80%.
- Priority-set agreement (seed 1000): top-10% Jaccard between MILP-Full and the best baseline
  0.50–0.59; Kendall τ on full priority order 0.50–0.61 against greedy and 0.27–0.49 against
  the other baselines — the optimizer does not merely reorder the same top set.

**Table 7 (paired tests, pooled).**

| Baseline (pooled, n=80) | Mean rel. reduction | Median rel. reduction | Wilcoxon p | Holm p | Rank-biserial | Cohen d_z |
|---|---:|---:|---:|---:|---:|---:|
| deadline_first | 42.4% | 42.4% | 7.9e-15 | 2.0e-13 | 1.00 | 8.63 |
| mosca_only | 45.1% | 43.2% | 7.9e-15 | 2.0e-13 | 1.00 | 7.73 |
| criticality_first | 42.8% | 42.0% | 7.9e-15 | 2.0e-13 | 1.00 | 7.62 |
| greedy_rhey_per_cost | 18.1% | 16.8% | 7.9e-15 | 2.0e-13 | 1.00 | 3.84 |
| hybrid_first_all | 47.5% | 47.2% | 7.9e-15 | 2.0e-13 | 1.00 | 9.98 |

**H1 verdict: supported.** 100% of 80 cells strictly better than the best baseline, with a
median reduction of 16.8% (preregistered criterion: ≥ 80% of cells and median ≥ 15%).

![Figure 1: E1 main comparison across the four archetypes (20 main seeds per archetype; mean ± 95% CI). Left: normalised residual HNDL exposure-years (RHEY, lower is better) by policy. Right: deadline compliance rate (higher is better) by policy. Within each archetype (Bank 2,000; Insurer 1,200; Public agency 800; Fintech 500) the six bars are deadline-first, Mosca-only, criticality-first, risk/cost greedy, hybrid-first-all and MILP-Full (proposed). Values are in Table 5 and Table 6.](results/phase2/figures/fig1_e1_policy_comparison.png)

### 6.2 E2 — Value of the decision constraints: ablations

Table 8 reports the mean ΔRHEY vs. MILP-Full (%) over 4 seeds and the violations induced by
each relaxation (Figure 2).

| Ablation | Bank | Insurer | Public | Fintech | Violation / debt induced (mean per instance) |
|---|---:|---:|---:|---:|---|
| `no_precedence` | −34.7% | −30.3% | −31.9% | −30.6% | precedence violations 716 / 383 / 240 / 172 |
| `no_rto` | −21.4% | −8.2% | −9.9% | −13.0% | RTO violations 160 / 85 / 54 / 59 |
| `no_hybrid` | +61.3% | +23.8% | +24.4% | +78.0% | restriction: direct route only |
| `no_staffing` | −27.6% | −27.3% | −18.4% | −48.0% | workforce violations 36 / 36 / 36 / 36 quarters |
| `no_evidence` | −15.3% | −8.6% | −9.4% | −20.0% | evidence-gate pass rate 0; evidence debt 1,277 / 559 / 381 / 327 assets |

**Table 8.** E2 constraint ablations: mean ΔRHEY vs MILP-Full (%) and constraint violations.

- Removing any relaxation lowers RHEY (shadow prices): precedence (−30 to −35%), staffing
  (−18 to −48%), RTO caps (−8 to −21%), evidence gate (−9 to −20%). Removing the hybrid option
  (a restriction) raises RHEY by +24% to +78%.
- **H2 verdict: rejected.** In `no_rto`, 15.9% of transitioned assets on average use a route
  above their RTO cap (12.8% / 16.2% / 15.1% / 19.6% bank / insurer / public / fintech) —
  below the preregistered 20% threshold — and the median RHEY increase of the constrained MILP
  vs. the RTO-relaxed one is 11.5% (threshold ≤ 5%). The RTO-constrained MILP has 0
  violations (criterion met). RTO caps therefore bind meaningfully in exposure terms but fewer
  assets violate them than expected.
- **H3 verdict: partially supported (criterion 1 yes, criterion 2 no).** In the E2
  `no_hybrid` ablation (4 seeds; Table 8), removing the hybrid route raises RHEY by a mean of
  46.9% (median 42.9%; +23.8% to +78.0% across the four archetypes) — clearly above the 10%
  criterion. A separate two-seed re-solved credit decomposition (seeds 1000–1001;
  `phase2_hypotheses.json` H3, `phase2_h3_hybrid_decomposition.csv`) gives a mean 30.0%
  reduction (median 26.9%; 19.2–43.4% by archetype) and attributes only 4.6–31.2% (mean
  11.9%) of the reduction to assets with shelf life X ≥ 10 yr and vendor lag ≥ 4 quarters,
  below the preregistered 50% threshold: the hybrid benefit is broad, not concentrated in
  long-shelf, long-lag assets.

![Figure 2: E2 constraint ablations: mean change in normalised RHEY relative to MILP-Full (ΔRHEY, %) over 4 seeds per archetype. Bars are the four archetypes (Bank, Insurer, Public agency, Fintech) for each ablation: no_precedence, no_rto, no_hybrid, no_staffing and no_evidence. Negative values mean that removing the constraint lowers RHEY; no_hybrid removes the hybrid-first route and is the only ablation that raises RHEY (+24% to +78%). Values are in Table 8.](results/phase2/figures/fig2_e2_ablation.png)

### 6.3 E3 — What-if and uncertainty analysis: Monte Carlo, thresholds and Z stability

Table 9 summarises the 1,000-draw out-of-sample evaluation of the seed-1000 plans
(Figure 4).

| Archetype | Policy | Mean RHEY | SD | CVaR90 | Median | Deadline compliance | Budget feasible rate | Regret (mean) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Bank | MILP-Full | **0.272** | 0.048 | 0.368 | 0.257 | 0.644 | 0.594 | 0.000 |
| Bank | Risk/cost greedy | 0.344 | 0.044 | 0.429 | 0.332 | 0.561 | 0.596 | 0.071 |
| Bank | Deadline-first | 0.540 | 0.045 | 0.626 | 0.530 | 0.427 | 0.585 | 0.268 |
| Insurer | MILP-Full | **0.461** | 0.032 | 0.527 | 0.449 | 0.445 | 0.692 | 0.000 |
| Insurer | Risk/cost greedy | 0.530 | 0.032 | 0.590 | 0.524 | 0.327 | 0.697 | 0.069 |
| Insurer | Deadline-first | 0.690 | 0.037 | 0.757 | 0.684 | 0.147 | 0.648 | 0.230 |
| Public | MILP-Full | **0.376** | 0.036 | 0.453 | 0.365 | 0.484 | 0.556 | 0.000 |
| Public | Risk/cost greedy | 0.422 | 0.034 | 0.491 | 0.416 | 0.393 | 0.570 | 0.046 |
| Public | Deadline-first | 0.623 | 0.037 | 0.693 | 0.620 | 0.231 | 0.497 | 0.247 |
| Fintech | MILP-Full | **0.259** | 0.046 | 0.352 | 0.243 | 0.669 | 0.727 | 0.000 |
| Fintech | Risk/cost greedy | 0.328 | 0.045 | 0.416 | 0.315 | 0.580 | 0.732 | 0.069 |
| Fintech | Deadline-first | 0.480 | 0.051 | 0.576 | 0.470 | 0.491 | 0.724 | 0.222 |

**Table 9.** E3 Monte Carlo (1,000 draws/archetype; fixed seed-1000 plans; selected policies;
the full 24-row table is in `phase2_e3_mc_summary.csv`). Regret is measured against the
in-hindsight best fixed policy per scenario.

- MILP-Full has the lowest mean, CVaR90 and worst-case RHEY in every archetype and never has
  positive regret against the fixed-plan oracle; the mean regret of the best baseline is
  4.6–7.1% of the normalised scale (bank/fintech/public) and 6.9% (insurer).
- Mean budget feasibility is 56–73% because scenarios draw budget levels below 1× and cost
  shocks; the MILP plan is not more fragile than the baselines (59.4% vs 58.5–59.6% at bank).
- Variance decomposition (one-way η² of RHEY, MILP-Full draws): quantum arrival `Z` explains
  54–59% and logistic slope `k` 43–46%; deadline shift (≤ 0.3%) and budget level (≤ 0.4%) do
  not affect the RHEY of a *fixed* plan (budget affects feasibility, not exposure).
- Re-optimised oracle (10 draws/archetype, fast settings): regret of the fixed MILP plan is
  −0.024 to −0.001 on average (max +0.03 to +0.10) — the fixed plan is close to the
  re-optimised plan; small negative values come from the time-limited fast settings of the
  oracle solve.
- **Thresholds** (Table 10, Figure 3): the budget is the binding resource when
  `b ≤ B*` (B* = 0.75 bank, 0.5 insurer, 0.75 public, 0.5 fintech × B); at b = 1 the
  max-quarter budget utilisation is 0.65–0.83 while staffing utilisation is ≈ 0.98–1.00.
  Staffing stops binding at a multiplier `K* = 2.0` (bank, insurer, public); the budget
  becomes binding at a staffing multiplier of 1.25 (bank, public), 1.5 (insurer) and 2.0
  (fintech). For hybrid overhead no switching threshold occurs within the tested range
  [0.5×, 1.5×]: hybrid share decreases smoothly (e.g. insurer 0.389 → 0.219; bank 0.246 →
  0.150) and RHEY changes by +3.3% to +8.9% across the range (bank +6.5%, insurer +4.9%,
  public +3.3%, fintech +8.9%); `h*` is therefore reported as "not reached in [0.5, 1.5]".
- **Z stability (H5, Table 11, Figure 5):** across Z ∈ {2032, 2040, 2045} the priority order
  (milestone ascending, tie-break by cleared credit) keeps Kendall τ-b 0.89–0.95 against the
  Z = 2035 order (mean 0.913, min 0.880) and top-10% set Jaccard 0.81–0.93. **H5 verdict:
  supported** (τ ≥ 0.8), with the thresholds reported above.

| Threshold | Bank | Insurer | Public | Fintech | Definition |
|---|---:|---:|---:|---:|---|
| B* (budget binding max multiplier) | 0.75 | 0.50 | 0.75 | 0.50 | largest b with max-quarter budget util ≥ 0.99 |
| K* (staffing no longer binding min multiplier) | 2.0 | 2.0 | 2.0 | > 2.0 | smallest K multiplier with max-quarter workforce util ≤ 0.99 |
| Staffing multiplier at which budget binds | 1.25 | 1.50 | 1.25 | 2.00 | min K multiplier with max-quarter budget util ≥ 0.99 |
| h* (hybrid share ≤ half of share at 0.5×) | not reached | not reached | not reached | not reached | within [0.5, 1.5] |
| Hybrid share at 0.5× → 1.5× | 0.246 → 0.150 | 0.389 → 0.219 | 0.317 → 0.179 | 0.289 → 0.212 | — |

**Table 10.** E3 switching thresholds (seed 1000, fast settings).

| Archetype | Z = 2032 τ / Jaccard | Z = 2040 | Z = 2045 | min τ |
|---|---:|---:|---:|---:|
| Bank | 0.886 / 0.923 | 0.897 / 0.843 | 0.891 / 0.824 | 0.886 |
| Insurer | 0.921 / 0.815 | 0.953 / 0.929 | 0.936 / 0.929 | 0.921 |
| Public | 0.880 / 0.813 | 0.924 / 0.863 | 0.922 / 0.813 | 0.880 |
| Fintech | 0.909 / 0.955 | 0.915 / 0.955 | 0.927 / 1.000 | 0.909 |

**Table 11.** E3 priority-rank stability across the quantum-arrival timeline (fast-solved
plans, seed 1000; full table in `phase2_e3_z_stability.csv`).

![Figure 3: E3 bottleneck sweeps (seed 1000, fast settings). Top: normalised RHEY against the budget multiplier (× B; left) and the quarterly staffing multiplier (× K_q; right) for Bank, Insurer, Public agency and Fintech. Bottom: max-quarter budget utilisation (left) and max-quarter workforce utilisation (right); the dashed line marks full utilisation (1.0). Staffing is binding at the base capacity level and stops binding at K* = 2.0 for bank, insurer and public agency (above 2.0 for fintech); budget binds at b ≤ B* (0.50–0.75 × B). Thresholds are in Table 10.](results/phase2/figures/fig3_bottleneck_curves.png)

![Figure 4: E3 out-of-sample Monte Carlo RHEY distributions of the fixed seed-1000 plans (1,000 scenario draws per archetype; boxplots, whiskers 1.5 × IQR, outliers not drawn). Panels: Tier-1 bank (2,000 assets), life insurer (1,200), public agency (800) and fintech (500). For each archetype the six policies are deadline-first, Mosca-only, criticality-first, risk/cost greedy, hybrid-first-all and MILP-Full (proposed). Summary statistics (mean, SD, CVaR90, median, regret) are in Table 9.](results/phase2/figures/fig4_montecarlo_rhey.png)

![Figure 5: E3 priority-rank stability across the quantum-arrival timeline Z (fast-solved plans, seed 1000). Left: Kendall τ-b between the priority order at each Z ∈ {2032, 2035, 2040, 2045} and the Z = 2035 order; the dashed line marks τ = 0.8. Right: top-10% priority-set Jaccard overlap against the Z = 2035 set. Values at Z ∈ {2032, 2040, 2045} are in Table 11.](results/phase2/figures/fig9_z_stability.png)

### 6.4 E4 — Scalability

Table 12 and Figure 6 report the E4 scalability results: solve time and gap to the LP
relaxation bound as a function of estate size.

| Instance | Solver | Seeds | Solve time (s) | Gap to LP bound | Restricted-MIP gap | x-vars full | Rows |
|---|---|---:|---:|---:|---:|---:|---:|
| Fintech 500 | matheuristic | 5 | 9.8 (0.1) | 4.78% (max 5.68%) | 2.0% | 23,028 | 13,296 |
| Public 800 | matheuristic | 5 | 11.3 (3.1) | 1.38% (max 1.67%) | 1.2% | 28,866 | 21,033 |
| Insurer 1,200 | matheuristic | 5 | 13.0 (5.1) | 0.95% (max 1.25%) | 1.1% | 41,485 | 33,098 |
| Bank 2,000 | matheuristic | 5 | 20.6 (2.7) | 1.49% (max 1.96%) | 0.8% | 87,421 | 54,095 |
| Combined 4,500 | block-decomposed matheuristic | 5 | 54.8 (9.0) | 1.62% (max 1.84%) | — | 182,723 | 122,289 |
| Fintech 500 | exact MILP, 30 s | 2 | 30.6 | 5.05–6.58% | 2.1–2.2% | 22,713–22,880 | 12,613–13,444 |
| Public 800 | exact MILP, 30 s | 2 | 30.7 | 2.58–2.94% | 1.5–2.0% | 28,754–28,789 | 20,219–20,397 |
| Insurer 1,200 | exact MILP, 30 s | 2 | 31.1–31.4 | 2.16–10.31% | 1.7–10.1% | 40,624–41,862 | 32,383–34,232 |
| Bank 2,000 | exact MILP | — | MemoryError | — | — | 89,359 | 55,549 |

**Table 12.** E4 scalability (Figure 6). Gap to LP bound = (RHEY − RHEY_LP)/RHEY. x-vars full
and Rows for the exact-MILP rows are the range over the two seeds (minimum–maximum).

- The matheuristic solves the 2,000-asset bank in 20.6 s on average with a 1.49% mean gap to
  the LP bound (max 1.96%), and the 4,500-asset combined estate (exactly block-decomposable
  by archetype: no cross-block precedence, capacities additive) in 54.8 s with 1.62% gap.
- **H6 verdict: rejected as stated (exact MILP)** — the full-option exact HiGHS model at
  2,000 assets exceeds the 2 GB per-process memory limit in this environment, and at 500–1,200
  assets a 30 s limit yields 1.5–2.2% MIP gaps at 500–800 and up to 10.1% at 1,200 (not the
  ≤ 1% target). With the matheuristic, the 2,000-asset instance is solved to a 1.49% mean RHEY
  gap in 20.6 s (well inside 60 s). No CBC run was possible: no CBC/PuLP installation was
  available in the environment.

![Figure 6: E4 scalability. Left: solve time (s) against estate size (assets). Right: gap to the LP relaxation lower bound, (RHEY − RHEY_LP)/RHEY, against estate size. Series: LP-guided matheuristic (circles; 500–2,000 assets; mean of 5 seeds), block-decomposed matheuristic (square; 4,500 assets; mean of 5 seeds) and exact MILP with a 30 s time limit (triangles; two seeds at 500, 800 and 1,200 assets, overlapping in the runtime panel; no 2,000-asset point because the exact model exceeded the memory limit). Values are in Table 12.](results/phase2/figures/fig5_scalability.png)

### 6.5 E5 — Weight sensitivity

Table 13 summarises rank stability under ±50% perturbations of the confidentiality or
signature weight and under per-asset lognormal weight error (σ = 0.25, clipped [0.5, 1.5]),
20 seeds × 4 archetypes (priority score = (w^C + w^S)/c^D). Figure 7 shows the corresponding
Kendall τ-b and top-100 Jaccard values for each perturbation and archetype.

| Archetype | w^conf ×1.5 | w^conf ×0.5 | w^sig ×1.5 | w^sig ×0.5 | per-asset error |
|---|---|---|---|---|---|
| Bank | τ 0.957 / J 0.829 | 0.928 / 0.705 | 0.957 / 0.820 | 0.928 / 0.736 | 0.900 / 0.729 |
| Insurer | 0.957 / 0.840 | 0.926 / 0.729 | 0.956 / 0.840 | 0.927 / 0.757 | 0.896 / 0.766 |
| Public | 0.959 / 0.882 | 0.930 / 0.777 | 0.959 / 0.865 | 0.931 / 0.806 | 0.903 / 0.826 |
| Fintech | 0.953 / 0.884 | 0.921 / 0.773 | 0.953 / 0.863 | 0.922 / 0.817 | 0.891 / 0.804 |

**Table 13.** E5 Kendall τ-b and top-100 Jaccard (mean) vs. the base ranking.

- Global ±50% perturbations leave the priority order largely stable (τ 0.92–0.96), though the
  top-100 set changes by 12–30% (Jaccard 0.70–0.88). Per-asset weight error gives τ 0.89–0.90
  and Jaccard 0.73–0.83.
- Plan-level check (seed 1000, per-asset error): re-optimising under the perturbed weights
  lowers RHEY by only 0.3–1.6% relative to keeping the base plan — the plan is robust to
  moderate weight estimation error.

![Figure 7: E5 weight sensitivity (mean over 20 seeds × 4 archetypes). Left: Kendall τ-b between the base priority ranking and the ranking under each perturbation. Right: top-100 Jaccard overlap. Perturbations: confidentiality weight ×1.5 and ×0.5 (w_conf_x1.5, w_conf_x0.5), signature weight ×1.5 and ×0.5 (w_sig_x1.5, w_sig_x0.5), and per-asset lognormal weight error (σ = 0.25, clipped to [0.5, 1.5]; asset_lognormal_error). Values are in Table 13.](results/phase2/figures/fig8_weight_sensitivity.png)

### 6.6 E6 — Regulatory what-if: deadline profiles

Table 14 and Figure 8 report the mean normalised RHEY and deadline compliance under each
deadline profile.

| Profile | Bank RHEY / compliance | Insurer | Public | Fintech |
|---|---:|---:|---:|---:|
| KR draft (base) | 0.262 / 0.665 | 0.439 / 0.475 | 0.385 / 0.522 | 0.265 / 0.682 |
| EU (2030/2035) | 0.326 / 0.595 | 0.473 / 0.446 | 0.414 / 0.497 | 0.338 / 0.605 |
| US (2030/2031/2035) | 0.295 / 0.628 | 0.445 / 0.473 | 0.391 / 0.521 | 0.302 / 0.637 |
| UK (2031/2035) | 0.289 / 0.630 | 0.440 / 0.475 | 0.387 / 0.520 | 0.297 / 0.647 |
| No deadline | 0.255 / 0.652 | 0.405 / 0.504 | 0.362 / 0.532 | 0.265 / 0.666 |

**Table 14.** E6 mean normalised RHEY / deadline compliance by profile (2 seeds per archetype).
US: T1 2030Q4, T2 2031Q4, T3 2035Q4; UK: T1/T2 2031Q4, T3 2035Q4; EU: T1/T2 2030Q4, T3 2035Q4;
no deadline: T = 35 for all. These profiles are simplified model parameters derived from
NIST (2026), the EU NIS Cooperation Group (2025), NCSC (2025) and NIS & NSRI (2026); they are
not statutory deadlines, and the UK profile collapses the NCSC priority
classes into T1/T2.

- The EU profile is the most demanding: RHEY is 3–7 points higher than KR on the archetype
  means (extra exposure of 0.029–0.073 normalised units; 2.5–7.7 points across the seed-1000
  plans) and compliance falls to 0.45–0.60. US and UK profiles sit between KR and EU; for
  insurer and public agency the UK profile nearly coincides with the KR draft (both
  2031/2035), with differences of at most 0.2 point (0.001–0.002 normalised units).
- Plan shift (seed 1000, `phase2_e6_plan_shift.csv`): moving from KR to EU changes the
  milestone or route of 40–63% of transition-required assets (mean absolute milestone shift
  3.1–5.8 quarters; 5–14% of assets become newly unscheduled; 2–7% newly scheduled). The
  no-deadline profile relaxes Tier-1 compliance to 0.60–0.74 and lowers RHEY by at most
  7.7% (insurer; 6.0% public agency, 3.0% bank, 0.3% fintech; Table 14), i.e. the hard deadlines
  cost relatively little exposure but force large re-planning.

![Figure 8: E6 regulatory deadline profiles (2 seeds per archetype; mean values). Left: normalised RHEY by profile. Right: deadline compliance. Profiles: KR draft (kr_2026_draft, base), EU (eu_2025: T1/T2 2030Q4, T3 2035Q4), US (us_nist_8547: T1 2030Q4, T2 2031Q4, T3 2035Q4), UK (uk_ncsc_2025: T1/T2 2031Q4, T3 2035Q4) and no deadline. These profiles are simplified model parameters derived from NIST (2026), the EU NIS Cooperation Group (2025), NCSC (2025) and NIS & NSRI (2026), not statutory deadlines. Values are in Table 14.](results/phase2/figures/fig6_regulatory_scenarios.png)

### 6.7 E7 — Evidence gate and audit cost

Table 15 and Figure 9 report the evidence gate fraction × evidence workload experiment.

| Gate fraction | Workload × | RHEY | CRS | Gate pass rate (all TR) | Verified completion | Evidence debt | Audit cost vs Full |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 (no gate) | — | 0.296 | 0.479 | 0.000 | 0.000 | 636 | −12.9% |
| 0.5 | 0.5 | 0.308 | 0.673 | 0.309 | 0.490 | 315 | −9.3% |
| 0.5 | 1.0 | 0.320 | 0.665 | 0.296 | 0.480 | 314 | −5.5% |
| 0.5 | 2.0 | 0.344 | 0.652 | 0.277 | 0.471 | 305 | +2.1% |
| 1.0 | 0.5 | 0.317 | 0.766 | 0.615 | **1.000** | 0 | −6.4% |
| 1.0 (Full) | 1.0 | 0.337 | 0.753 | 0.588 | **1.000** | 0 | 0.0% |
| 1.0 | 2.0 | 0.380 | 0.724 | 0.527 | **1.000** | 0 | +13.9% |

**Table 15.** E7 evidence gate fraction × evidence workload (12 rows per cell: 4 archetypes ×
3 seeds; Figure 9). Gate 0 = E2 `no_evidence`; gate 1 × workload 1 = E1 Full.

- Under the full gate every completion claim carries a verified bundle (verified completion
  1.000); CRS rises from 0.479 (no gate) to 0.753.
- **H4 verdict: rejected (audit-cost criterion).** The evidence gate achieves full verified
  completion (criterion 1 satisfied: 1.000), but the audit cost — RHEY increase vs. the
  no-gate model — is 13.2% (same-settings E2 comparison; 12.0% from the E7 cross-comparison as
  a ratio of means, or 12.9% as the mean of per-instance ratios shown in Table 15), above the
  frozen 10% threshold. Doubling the evidence workload raises RHEY by a further
  13.9% (workload 2× at full gate).

![Figure 9: E7 evidence gate and audit cost (12 instances per point: 4 archetypes × 3 seeds). Left: mean normalised RHEY against evidence workload multiplier (0.5×, 1×, 2×) for gate fractions 0.5 (solid) and 1.0 (dashed); the dotted line is the gate-0 (no evidence work) reference from E2 no_evidence. Right: compliance readiness score (CRS) for the same settings. Under gate fraction 1.0, verified completion is 1.000. Values are in Table 15.](results/phase2/figures/fig7_evidence_gate.png)

### 6.8 E8 — Propositions

- **P1** arithmetic check: exhaustive optimum 8.5 vs density-greedy 7.5 on the 5-item
  knapsack.
- **P2** hybrid dominance boundary: numerical illustration in `docs/PROPOSITIONS.md`.
- **P3** blocking-item check (`docs/PROPOSITIONS.md`, P3): with capacity W = 100 and α = 0.5,
  the static ranking earns credit 1 vs. the optimum 50 (ratio 0.02); Statement P3 shows that
  the static-to-optimal credit ratio can be made arbitrarily small as W grows. The E8
  `P3_scaling_family` rows (n = 10…320: 0.900, 0.950, 0.975, 0.9875, 0.99375, 0.996875) are
  the complementary deadline-first family in which the static credit n − 1 approaches the
  optimum n; its gap shrinks as 1/n, so that family is *not* a worst-case instance of P3.
- **P4** LP-bound validity: `RHEY_LP ≤ RHEY_incumbent` held in **392 / 392** Phase 2
  matheuristic solves (max gap 12.7%, median 1.64%, mean 2.48%).

### 6.9 Hypothesis verdicts

Table 16 records the verdicts against the preregistered criteria.

| Hypothesis | Criterion (frozen) | Observed | Verdict |
|---|---|---|---|
| H1 risk efficiency | ≥ 80% of 80 cells below best baseline; median reduction ≥ 15% | 100% of cells; median 16.8% (mean 18.1%) | **supported** |
| H2 RTO compliance | ≥ 20% violating assets in no-RTO; 0 violations in Full; median RHEY increase ≤ 5% | 15.9% violating; 0 violations; 11.5% increase | **rejected** |
| H3 hybrid-first | reduction ≥ 10%; ≥ 50% from X ≥ 10 & lag ≥ 4 assets | 46.9% mean ΔRHEY in the `no_hybrid` ablation (median 42.9%); 11.9% contributed by that group | **partially supported** |
| H4 evidence gate | completeness 1.0; audit cost ≤ 10% | verified completion 1.000; cost 13.2% | **rejected** |
| H5 uncertainty | τ ≥ 0.8 across Z; thresholds reported | τ mean 0.913 (min 0.880); B*, K*, h* reported | **supported** |
| H6 scalability | 2,000 assets exact HiGHS ≤ 1% gap in 60 s | exact: MemoryError; matheuristic: 1.49% gap in 20.6 s | **rejected (exact)** |

**Table 16.** Hypothesis verdicts against the preregistered criteria.

---

## 7. Impact: decision makers, organizations and regulatory response

This section covers element (d) of the decision support artifact: what the evaluation implies
for decision makers (Section 7.1), for organizational processes and regulatory response
(Section 7.2), and the limits of these claims (Sections 7.3–7.4).

### 7.1 Implications for decision makers

1. **Static priority rules leave 10–26% of avoidable exposure on the table.** The strongest
   static rule (risk-per-cost greedy) is beaten in every cell by 10.9% (insurer) to 25.9%
   (bank) and by 16.8% median. The gain comes from timing, route choice, precedence
   awareness and deadline discipline — not from a different risk score (the priority sets
   agree only partly: top-10% Jaccard 0.50–0.59).
2. **Workforce, not budget, is the bottleneck at the blueprint capacity levels.** With
   budget and staffing at their base values, max-quarter workforce utilisation is 0.98–1.00
   while budget utilisation is 0.56–0.75 (max-quarter 0.65–0.83). Budget becomes binding only
   below 0.5–0.75×B; raising staffing to 1.25–2.0× moves the bottleneck to the budget and
   lowers RHEY by 15–46%. An institution with unspent budget should convert it into staffing
   or supplier capacity before adding budget.
3. **RTO caps and precedence are the most expensive constraints in exposure terms.**
   Relaxing precedence would lower RHEY by 30–35% (at the cost of 172–716 precedence
   violations per instance); relaxing RTO caps by 8–21% (54–160 violations). In reverse,
   enforcing them costs exposure but buys a plan that operations can actually execute.
4. **Selective hybrid routing, not blanket hybrid.** Blanket hybrid-first (`hybrid_first_all`)
   is the worst policy: its RHEY is 64–130% higher than MILP-Full on the archetype means of
   Table 5 (equivalently, the planner lowers RHEY by 39–57% relative to it), because the
   15–60% overhead consumes scarce capacity and signature trust clears only in stage 2. The
   optimizer uses hybrid on 20–27% of assets; removing the hybrid route entirely (the E2
   `no_hybrid` ablation) raises RHEY by a mean of 46.9% (Table 8), so selective hybrid routing
   captures a large part of that value.
5. **Audit evidence has a measurable price: about 13% more exposure.** Booking evidence work
   with the transition consumes workforce; removing it lowers RHEY by 12–13% but leaves every
   transitioned asset with an unverified completion claim (evidence debt 327–1,277 assets).
   Doubling evidence workload costs a further 14% RHEY. Evidence work should be budgeted
   explicitly in the staffing plan.
6. **Deadlines reshape plans more than exposure.** Moving from the KR draft profile to the EU
   profile changes the milestone or route of 40–63% of assets and adds 2.5–7.7 exposure
   points (0.025–0.077 normalised units), while removing deadlines entirely lowers RHEY by at
   most 7.7% (insurer; 6.0% public agency, 3.0% bank, 0.3% fintech; Table 14). Compliance
   checking (tier-1 compliance 0.47–0.69 at hard deadlines) depends on capacity, not just on
   the deadline date.

### 7.2 Organizational workflow and regulatory response: a diagnosis-to-treatment path

The planner is a *diagnosis* layer: it ingests a CBOM, scores risk, assigns tiers, optimises
timing and route under budget/RTO/evidence constraints, and exports an audit-evidence pack
(CRS/AEC, EV-01–EV-12). Its output (asset, quarter, route, evidence work) can be handed to a
separate execution engine (from the companion manuscript under review; reference withheld
for anonymity) that performs zero-downtime,
rollback-safe key transitions for individual databases/HSMs. We keep the link general: the
present paper measures neither the execution engine nor real institution data. For regulatory
response, the same record supplies the exception and deferral register (EV-11) and the
proposed reporting anchor (EV-12, Section 4.2), so the plan, its exceptions and its
verification state are reported from one auditable source.

### 7.3 Limitations and threats to validity

- **Synthetic data only.** All distributions, costs, RTO values, deadlines and evidence
  maturity are modelling assumptions; external validity is limited to "what the assumed
  distributions imply". No real institution's inventory is represented.
- **Matheuristic at full scale.** Full-option exact MILP is tractable in this environment only
  up to ~800 assets; full-scale results come from an LP-guided restricted-option matheuristic
  + LNS. All plans satisfy the frozen constraint checkers (0 violations), the LP bound is
  valid, and the reported gap to the LP bound is ≤ 4.8% mean (2,000 assets: 1.49%). The
  restricted-subproblem MIP gap is reported separately and is not a full-model bound.
  Time-limited HiGHS incumbents are not byte-deterministic across machines (the committed
  CSVs re-finalise from the record shards; a re-solve of seed-1000 plans differed by
  ≤ 0.0023 normalised RHEY for E1 and up to 0.028 at Z = 2045).
- **Evidence gate is modelled as a workforce cost and a completion-claim flag.** EV-05, EV-11
  and EV-12 are institution-level items and are not required per asset. The gate does not
  change the RHEY of an asset directly; it changes the workforce needed to claim completion.
- **Hybrid semantics simplified.** Hybrid stage 1 is treated as confidentiality quantum-safe;
  signature trust clears at stage 2 (milestone + vendor lag). Stage 2 books 40% of the hybrid
  cost in a single quarter.
- **Weights observed directly** (EV-03); E5 quantifies ranking sensitivity and a one-seed
  plan-level check.
- **Regulatory parameters.** The FSC financial-sector plan was not available in primary form
  as of 2026-12-26. The Article 18-2 text, the MSIT/KISA draft guide and the EU/US/UK
  timelines were checked against primary sources; the NIS/NSRI guidebook was checked through
  its press release only (draft text not independently read; NIS & NSRI, 2026). The
  EV→regime mapping is a proposed synthesised mapping by the authors (Section 4.2).
- **No human evaluation**; all metrics are machine-computed.

### 7.4 Deviations from the preregistration

The frozen design (`docs/PREREGISTRATION.md`, hash 46e5ab…fbb) was kept; the deviations are
documented in `docs/DEVIATIONS.md`:

1. Full-scale runs use the LP-guided restricted-option matheuristic + LNS instead of exact
   HiGHS (memory limit at 2,000 assets); exact MILP is reported for 500–1,200 assets.
2. E2 uses 4 seeds (not 10) and the five constraint ablations plus MILP-Full as the reference
   (the six Phase 1 arms; the preregistered "time-indexing / static 1-period knapsack" and
   "budget carry-over" arms are not implemented; `no_staffing` is an extra arm).
3. E3 Monte Carlo uses the seed-1000 plans (one per archetype) rather than per-seed
   re-optimisation, with a 10-draw re-optimised oracle subset; the oracle uses fast settings.
4. E6 uses 2 seeds per archetype (not 5); the US profile maps T1 to 2030Q4, T2 2031Q4,
   T3 2035Q4 (model mapping, not a statutory schedule).
5. E7 uses 3 seeds per archetype (not 10); "gate fraction" is implemented as the top share of
   transition-required assets by tier priority whose evidence work is booked and verified.
6. E4 uses 2 seeds (exact, 30 s limit) and 5 seeds (matheuristic); CBC is unavailable in the
   environment; the 4,500-asset combined instance is solved by exact block decomposition
   because its joint LP exceeds the per-process memory limit.
7. E8 P3 is a constructed arithmetic family; the LP-bound check covers all Phase 2 solves.

---

## 8. Conclusion

This paper set out a decision support artifact for a cryptographic-asset manager who must
decide when, and through which route, each asset of an institution moves to post-quantum
cryptography under budget, staffing, change-window, regulatory-deadline, RTO and
audit-evidence constraints. The artifact combines a decision model —
an evidence-gated, RTO-constrained, time-indexed mixed-integer portfolio planner — with a
machine-readable audit-evidence pack (EV-01–EV-12; AEC and CRS), a reproducible
four-archetype synthetic CBOM benchmark, and an evaluation on 80 main cells plus a one-shot
holdout. The planner beats the strongest of five prioritization baselines in every cell
(median −16.8% residual HNDL exposure-years; holdout −12.1% to −24.2% by archetype median) with zero constraint
violations, and the ablations quantify what precedence, RTO caps, staffing, hybrid routing
and audit evidence cost in exposure terms. Workforce is the binding resource at the studied
capacity levels; selective hybrid routing and timing matter more than risk scoring; and the
audit-evidence gate buys verifiable completion claims for about 13% additional exposure.
Future work will relax the synthetic-data limitation with institution-provided CBOMs, add the
two pending ablation arms (static one-period knapsack, budget carry-over), and evaluate the
planner–execution-engine workflow end to end.

---

## Declarations

### Data availability

All data are synthetic and generated deterministically by the released generator (generator
version 0.1.0). The generator, seeds, manifests and SHA-256 hashes are in a public
repository; the repository URL and branch commit are withheld to preserve anonymity and are
given on the separate title page. Data and documentation are released under CC-BY-4.0 and
code under MIT. A Zenodo archive DOI is pending: [ZENODO DOI — to be minted at camera-ready].
No real-institution or personal data were used.

### Code availability

The code, experiment runners, analysis scripts and tests are in the same public repository
(MIT licence). Reproduction: `pip install -e .`, `python scripts/run_phase2.py`,
`python scripts/make_phase2_analysis.py`.

### Declaration of generative AI and AI-assisted technologies in the manuscript preparation process

During the preparation of this work the author used Anthropic Claude, an AI coding and writing
assistant, to draft and copy-edit text and to generate analysis code. After using this tool,
the author reviewed and edited the content as needed and takes full responsibility for the
content of the publication.

---

## References

Sources were compiled and checked against primary records on 2026-12-26; the journal
records cited in Section 2.3 were checked against Crossref on 2026-12-30.

Abreu, L. R., & Prata, B. A. (2026). A comparative computational study for single-machine problems with controllable processing times and limited resource consumption. *Annals of Operations Research, 357*(2–3), 803–835. https://doi.org/10.1007/s10479-025-07010-y

Baradziej, S. (2026). The cost of waiting: A decision-theoretic synthesis of early versus late post-quantum migration under uncertainty. *Frontiers in Quantum Science and Technology, 5*. https://doi.org/10.3389/frqst.2026.1918786

Blanco, V., Pozo, M. A., Puerto, J., & Torrejon, A. (2026). Optimization-based computation and integration of ordered measures. *Annals of Operations Research, 364*(3), 2799–2834. https://doi.org/10.1007/s10479-026-07314-7

Chen, J., Ma, W., Sun, M., & Zhao, Z. (2026). Logic-based Benders decomposition for additive manufacturing scheduling on unrelated parallel machines. *Annals of Operations Research, 358*(3), 1169–1198. https://doi.org/10.1007/s10479-026-07087-z

EU NIS Cooperation Group. (2025). *Coordinated implementation roadmap for the transition to post-quantum cryptography*. https://digital-strategy.ec.europa.eu/en/library/coordinated-implementation-roadmap-transition-post-quantum-cryptography

Figueira, L. O., Duarte, L. O., & Silva, R. L. (2026). Prioritizing post-quantum migration in synthetic cryptographic inventories with machine learning and QUBO optimization. *Anais Estendidos do XXVI SBSeg*, 843–849. https://doi.org/10.5753/sbseg_estendido.2026.30625

Grigaliūnas, Š., & Brūzgienė, R. (2025). Towards a unified quantum risk assessment (Quantum-Adjusted Risk Score, QARS). *Electronics, 14*(17), 3338. https://doi.org/10.3390/electronics14173338

Gyawali, S. (2026). *Ordering the migration: Precedence-aware scheduling of post-quantum cryptography under harvest-now-decrypt-later exposure* (Preprint). Zenodo. https://doi.org/10.5281/zenodo.23852052

Hasan, K. F., Simpson, L., Baee, M. A. R., Islam, C., Rahman, Z., Armstrong, W., Gauravaram, P., & McKague, M. (2024). A framework for migrating to post-quantum cryptography: Security dependency analysis and case studies. *arXiv*. https://arxiv.org/abs/2307.06520

Ikwuogu et al. (2026). *A CBOM pipeline for a pipeline control room* (Preprint). Zenodo. https://doi.org/10.5281/zenodo.23201048

Loebenberger, D., Gazdag, S.-L., Herzinger, D., Hirsch, E., Näther, C., & Steghöfer, J.-P. (2025). On the formalization of cryptographic migration. *arXiv*. https://arxiv.org/abs/2408.05997

Malikova, F., Lakhno, V., Alimseitova, Z., Lakhno, M., Togzhanova, K., & Beketova, G. (2026). Antagonistic differential game of critical infrastructure migration management to post-quantum cryptography under HNDL conditions. *Information, 17*(5), 485. https://doi.org/10.3390/info17050485

Ministry of Science and ICT (MSIT) & Korea Internet & Security Agency (KISA). (2026). *Private-sector PQC transition guide* (draft, non-binding). https://seed.kisa.or.kr/kisa/Board/230/detailView.do

Mishra. (2026). *QuantumShield-Finance* (Preprint). Zenodo. https://doi.org/10.5281/zenodo.24858825

Mosca, M. (2018). Cybersecurity in an era with quantum computers: Will we be ready? *IEEE Security & Privacy, 16*(5), 38–41. https://doi.org/10.1109/MSP.2018.3761723

National Cyber Security Centre (NCSC). (2025). *PQC migration timelines*. https://www.ncsc.gov.uk/guidance/pqc-migration-timelines

National Cybersecurity Center of Excellence (NCCoE). (2026). *Migration to post-quantum cryptography; NIST CSWP 39upd1 (2026-06-29; supersedes CSWP 39, withdrawn 2026-06-29), Considerations for achieving crypto agility: Strategies and practices; NIST CSWP 48 (Initial Public Draft, 2025-09-18), Mappings of Migration to PQC Project Capabilities to Risk Framework Documents*. https://www.nccoe.nist.gov/applied-cryptography/migration-to-pqc

National Institute of Standards and Technology (NIST). (2026). *Transition to post-quantum cryptography standards* (NIST IR 8547, final). https://csrc.nist.gov/pubs/ir/8547/final

National Intelligence Service (NIS) & National Security Research Institute (NSRI). (2026). *Cryptographic safety criteria and PQC transition guidebook* (draft; press release; draft text not independently read). https://nis.go.kr/CM/1_4/view.do?seq=433

OWASP Foundation. (2024–2025). *CycloneDX 1.6 (2024-04-09) and 1.7 (2025-10-21); CycloneDX authoritative guide to CBOM* (2nd ed., 2025-10-21). https://cyclonedx.org/news/cyclonedx-v1.7-released/; https://cyclonedx.org/guides/OWASP_CycloneDX-Authoritative-Guide-to-CBOM-en.pdf

Phuong, T. V. X., Solaiman, I., & Huff, P. (2026). AdaptivePQC: Human-centered adaptive cryptographic discovery for trustworthy post-quantum readiness assessment in cyber-physical systems. *arXiv*. https://arxiv.org/abs/2612.09245

Quantum-Readiness Working Group (QRWG) of the Canadian Forum for Digital Infrastructure Resilience (CFDIR). (2026a). *Framework for estimating the costs of migrating to PQC* (Version 01). Canadian National Quantum-Readiness / ISED. https://www.ised-isde.canada.ca/site/spectrum-management-telecommunications/sites/default/files/documents/Framework%20for%20Estimating%20the%20Costs%20of%20Migrating%20to%20PQC%20-%20v01%20-%2020260629.pdf

Quantum-Readiness Working Group (QRWG) of the Canadian Forum for Digital Infrastructure Resilience (CFDIR). (2026b). *Cryptographic-agility evaluation framework with CBOM support* (Version 01). Canadian National Quantum-Readiness / ISED. https://ised-isde.canada.ca/site/spectrum-management-telecommunications/sites/default/files/documents/Cryptographic-Agility%20Evaluation%20Framework%20with%20CBOM%20Support%20-%20v.01.pdf

Republic of Korea. (2026). *Act on Fostering Quantum Science and Technology and the Quantum Industry, Article 18-2* (inserted by Act No. 21649, 19 May 2026, in force 20 Nov 2026; consolidated Act No. 21757, 9 Jun 2026). https://www.law.go.kr/lsInfoP.do?efYd=20261120&lsiSeq=286075

Roy, H. (2026). *Post-quantum cryptographic agility for critical internet infrastructure: Architecture, metrics, and migration strategies* (SSRN 7444059). https://doi.org/10.2139/ssrn.7444059

Shaw, A. (2026). Cost of delay for post-quantum migration: Putting classical and harvest-now-decrypt-later risk on one ordered list. *arXiv*. https://arxiv.org/abs/2610.09029

von Nethen, N., Wiesmaier, A., Alnahawi, N., & Henrich, J. (2024). PMMP-PQC migration management process. *European Interdisciplinary Cybersecurity Conference (EICC 2024)*, 144–154. https://doi.org/10.1145/3655693.3655719

Wanko Naa, F., Boulahia-Cuppens, N., & Cuppens, F. (2026). A capability-driven framework for prioritizing post-quantum cryptography migration in enterprise architectures. *SECRYPT 2026*. https://doi.org/10.5220/0015138600004103
