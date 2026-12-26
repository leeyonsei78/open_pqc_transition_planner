# Model card — synthetic PQC transition benchmark & baseline simulator (Phase 0–2, v0.1.0)

**One-page model card.** This card covers the synthetic CBOM generator, the evidence/metric
definitions, the baseline simulator and the Phase 1–2 optimization model (MILP + LP-guided
restricted-option matheuristic). See `docs/DEVIATIONS.md` for the Phase 2 solver protocol.

## Overview

| Item | Description |
|---|---|
| Intended use | Research benchmark for institution-wide PQC transition planning (time, route, budget, RTO, deadlines, audit evidence); reproducibility artifact for a journal manuscript |
| Out of scope | Operational planning for a real institution; cryptography primitives; predictions of CRQC arrival; human-subject decisions |
| Data | **100% synthetic** (`synthetic: true` in every record). Four archetypes: bank 2,000 / insurer 1,200 / public agency 800 / fintech 500 assets |
| Generator | `src/pqc_planner/generator.py` (deterministic, NumPy PCG64, seeded per (archetype, seed)); version `0.1.0` |
| Seeds | main 1000–1019 · holdout 2000–2004 (unused in Phase 0) · smoke 1000–1001 |
| Horizon | 36 quarters, 2027Q1–2035Q4, Δ = 0.25 yr |
| Metrics | RHEY (weighted / unweighted / normalised), CRS, AEC, evidence-gate pass rate, budget & workforce utilisation, RTO violations, deadline compliance, precedence/change-window violations |
| Framework | Python ≥ 3.11, numpy, scipy (HiGHS via `scipy.optimize.milp` for Phase 1), pandas, jsonschema |
| License | Code MIT; synthetic outputs & docs CC-BY-4.0 |
| Author | Jongjae Lee — Independent Researcher — ORCID 0009-0001-2693-1482 |

## What is measured vs. modelled vs. assumed

| Label | Meaning | Where |
|---|---|---|
| `measured` | Instrumented from companion work (not re-measured here) | none in Phase 0 (cited only in future manuscript) |
| `modeled` | Derived by formula from generator fields | w_conf / w_sig, RHEY, AEC/CRS, durations, costs, loads |
| `assumed` | Distribution, parameter or mapping chosen by the authors | every archetype probability table, cost median, RTO table, deadline profile, EV regime mapping |

## Inputs → outputs

- **Inputs:** archetype name, seed (and optional `n_assets`, jurisdiction profile).
- **Outputs:**
  - CBOM records validated against `schemas/cbom_asset.schema.json`;
  - optional evidence pack validated against `schemas/evidence_pack.schema.json`;
  - a plan = `{asset_id: {route, start, milestone, final}}` per policy;
  - metric rows (`metrics.evaluate_plan`), written by the smoke benchmark to
    `results/smoke/smoke_summary.csv`.

## Key assumptions (non-exhaustive; full list in `docs/PREREGISTRATION.md` §3–§5)

1. Quantum arrival curve `F(t) = 1 / (1 + exp(-k (year(t) - Z)))` with base `Z = 2035`, `k = 1.0`.
2. Direct route: confidentiality and signature trust clear at the milestone quarter. Hybrid-first:
   confidentiality clears at the hybrid milestone; signature trust clears at stage 2
   (`milestone + vendor_readiness_lag_q`).
3. Route feasibility: downtime ≤ `rto_cap_minutes` (0 / 5 / 60 / 480). A route with higher
   downtime is not allowed for that asset.
4. Precedence: a child asset cannot start before every transition-required parent reaches its
   quantum-safe milestone. If a parent is never transitioned (e.g. RTO-blocked), descendants are
   `precedence_blocked`.
5. Quarterly resources are uniform: `B_q = budget / 36`, `K_q = FTE-quarter × 12` person-weeks,
   `R_q = change_window_minutes` downtime minutes.
6. 1 NCU = 1 FTE-week; transition cost equals labour effort (`cost_direct_ncu = cost_effort_pw`).
   Evidence work counts against workforce but not against the NCU budget (blueprint §3.3).
7. Planner observes `w_conf`, `w_sig` directly (risk-assessment output EV-03); estimation-error
   sensitivity is deferred to E5.
8. Evidence work is executed together with the transition; after transition all required evidence
   items are `valid` → `AEC_i = 1`, otherwise initial statuses remain.
9. `unknown` algorithm family = not-yet-discovered asset; treated as requiring transition with
   weak discovery grade (E4/E5).
10. Deadline compliance is measured on the quantum-safe milestone against the tier deadline
    (2031Q4 = quarter 19, 2035Q4 = quarter 35 under `kr_2026_draft`).

## Limitations

See `docs/limitations.md`. Main points: synthetic only; tight capacity makes workforce the binding
resource under the blueprint's figures; provisional regulatory parameters (FSC 2026-12-23 outcome,
Article 18-2 text, draft guides) and provisional EV regime mapping.

## Phase 2 additions (2026-12-26)

- **Solver:** full-scale runs use the LP-guided restricted-option matheuristic + LNS
  (`phase2_solver.py`; `solver_mode = matheuristic`), with the LP relaxation bound as the valid
  lower bound; exact full-option HiGHS is reported for 500–1,200 assets (E4) and raises
  MemoryError at 2,000 assets in the 2 GB/process container.
- **Evidence gate:** a completion claim requires a verified evidence bundle (`evidence_complete`);
  otherwise the asset is evidence debt (initial AEC) and `verified completion rate < 1`.
- **Results:** `results/phase2/` (E1–E8 CSVs, 1,000-draw Monte Carlo, thresholds, `phase2_hypotheses.json`,
  `manifest_sha256.json`, 9 figures); manuscript draft `paper/draft_en.md`.
- **Hypotheses:** H1 supported, H5 supported; H2, H4, H6 rejected on their frozen thresholds; H3
  partially supported — see `results/phase2/phase2_hypotheses.json`.
- **Not for operational use:** all parameters are assumptions; nothing here is measured from a
  real institution.
