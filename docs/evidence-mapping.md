# Audit-evidence mapping — EV-01 .. EV-12 ↔ KR / US / EU / UK regimes

> **Status: PROVISIONAL (draft mapping).** Jurisdiction references are drafted from public guidance
> as summarised on 2026-12-26 and must be verified against primary sources before any claim is
> made in a manuscript. `mapping_status` in every evidence pack says so.
>
> Machine-readable form: `schemas/evidence_pack.schema.json` (`regime_mapping`, `catalog`) and
> `src/pqc_planner/evidence.py` (`EVIDENCE_CATALOG`, `REGIME_MAPPING`).

## Catalog (12 control areas)

| ID | Control area | Artifact type | Source anchor (provisional) | Regimes (provisional) |
|---|---|---|---|---|
| EV-01 | cryptographic asset inventory | CycloneDX CBOM 1.6/1.7 snapshot + scan timestamp, SHA-256, coverage denominator | OMB M-23-02; KISA guide draft (2026-12-09); NIST CSWP 48 | KR-NIS, KR-KISA, US-NIST |
| EV-02 | discovery evidence grade | E1 runtime observation .. E5 estimate | NIST CSWP 48; discovery frameworks (2026) | US-NIST |
| EV-03 | quantum risk assessment | X/Y/Z parameters, risk weights and their basis | Mosca 2018; NIST IR 8547 final (2026-10-27); QARS 2025 | KR-NIS, US-NIST |
| EV-04 | prioritization decision record | scoring formula, weight version, approver, tier rationale | KISA guide draft; NIS transition guidebook draft (2026-11-16) | KR-NIS, KR-KISA |
| EV-05 | management approval & budget | board / management committee approval, budget & workforce report | KISA guide draft; EU NIS CG roadmap (2025-06-23) | KR-KISA, EU-NIS2 |
| EV-06 | transition plan | milestones, roadmap, RACI | EU NIS CG roadmap; UK NCSC timelines (2025-03-20) | KR-NIS, EU-NIS2, UK-NCSC |
| EV-07 | change & test evidence | test results, zero-downtime / rollback rehearsal, interoperability tests | UK NCSC; companion Q-Migrate rollback work (calibration only) | KR-FSS, UK-NCSC |
| EV-08 | key management & ceremonies | key generation / re-wrapping / destruction records, HSM/KMS audit logs | NIS key-management guideline (announced); KISA guide draft | KR-NIS, KR-KISA |
| EV-09 | post-migration verification | post-transition cipher-suite confirmation scan, downgrade/fallback blocking | UK NCSC (fallback checks); NIST CSWP 39 | US-NIST, UK-NCSC |
| EV-10 | vendor & third party | supplier CBOM, PQC roadmap, contract / warranty evidence | EU NIS CG roadmap (supply chain); KISA guide draft | KR-KISA, EU-NIS2 |
| EV-11 | exception & deferral register | reason, expiry, compensating control, approval for non-transitioned assets | EU roadmap FAQ; NIST (provisional) | EU-NIS2, US-NIST |
| EV-12 | regulatory reporting | KISA / NIS / FSS report, annual KRI | KISA / NIS / FSS (provisional) | KR-NIS, KR-KISA, KR-FSS |

## Regime → evidence IDs (provisional)

| Regime (jurisdiction) | Evidence IDs |
|---|---|
| `KR-NIS` (KR national / NIS) | EV-01, EV-03, EV-04, EV-06, EV-08, EV-12 |
| `KR-KISA` (KR KISA) | EV-01, EV-04, EV-05, EV-08, EV-10, EV-12 |
| `KR-FSS` (KR financial / FSS) | EV-07, EV-12 |
| `EU-NIS2` (EU) | EV-05, EV-06, EV-10, EV-11 |
| `US-NIST` (US) | EV-01, EV-02, EV-03, EV-09, EV-11 |
| `UK-NCSC` (UK) | EV-06, EV-07, EV-09 |

Regime labels used in the schema: `KR-NIS`, `KR-KISA`, `KR-FSS`, `EU-NIS2`, `US-NIST`, `UK-NCSC`.
Jurisdiction-level labels: KR (NIS, KISA, FSS), EU (NIS2), US (NIST), UK (NCSC).

## Per-asset required evidence (Phase 0 rule)

Institution-level items **EV-05, EV-11, EV-12** are listed in the regime mapping and pack summary
but are not required per asset in Phase 0.

| Condition | Required per-asset items |
|---|---|
| All assets | EV-01, EV-02, EV-03 |
| Transition-required assets | + EV-04, EV-06, EV-07, EV-09 |
| `asset_type ∈ {key, certificate, hardware}` | + EV-08 |
| `exposure_class = third_party` or `migration_path ∈ {firmware, hardware}` or `vendor_readiness_lag_q ≥ 2` | + EV-10 |

Initial (pre-transition) statuses: EV-07 and EV-09 are always `missing` for transition-required
assets; EV-02 follows the discovery grade (E1/E2 valid, E3 partial, E4 partial/missing, E5
missing); other items follow `evidence_maturity` (valid with prob `m`, partial with prob
`0.4·(1−m)`, else missing). After the asset transitions, all required items are `valid`.

## Metrics

- `AEC_i = mean(m_{i,k})`, `m ∈ {0, 0.5, 1}` (missing / partial / valid).
- `CRS = Σ_i tier_weight_i · AEC_i / Σ_i tier_weight_i`, tier weights T1 = 3, T2 = 2, T3 = 1.
- Evidence gate: an asset counts as compliant only when all required items are `valid`
  (`AEC_i = 1`); the evidence-gate pass rate is computed over transition-required assets.
- Evidence work: `evidence_work_pw = 0.25·#missing + 0.125·#partial` person-weeks, executed
  alongside the transition and charged to quarterly workforce.

## Pending primary-source verification

- 2026-12-23 FSC quantum-security meeting / financial-sector PQC transition plan (official press
  release not confirmed as of 2026-12-26).
- Quantum Technology Industry Act Article 18-2 text and scope (news summaries only).
- NIS (2026-11-16) and KISA (2026-12-09) guides are drafts; wording may change in H1 2027.
- All regime → EV mappings above are a draft for Phase 1 review.
