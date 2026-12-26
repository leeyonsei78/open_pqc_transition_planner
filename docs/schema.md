# Schemas — CBOM asset record & audit evidence pack (Phase 0)

Two Draft 2020-12 JSON Schemas live in `schemas/` and are validated with `jsonschema`
(`src/pqc_planner/schema.py`, `validate_cbom_record`, `validate_cbom_records`,
`validate_evidence_pack`).

## 1. `schemas/cbom_asset.schema.json`

One record per cryptographic asset. CycloneDX CBOM 1.6/1.7-inspired fields (`bom_ref`,
`component_ref`, `asset_type`, `algorithm_family`, `parameter_set`, `key_bits`, `protocol`) plus
planner-extension fields (exposure, shelf life, tier/deadline, weights, costs, durations, RTO,
evidence status). **`additionalProperties: false`** and **`synthetic: {"const": true}`** are
enforced, so a real-institution record cannot silently pass validation.

Key field groups:

| Group | Fields |
|---|---|
| Identity | `asset_id` (`BNK-0001` …), `bom_ref`, `component_ref`, `archetype` |
| Crypto | `asset_type`, `algorithm_family`, `parameter_set`, `key_bits`, `protocol` |
| HNDL exposure | `exposure_class`, `data_sensitivity`, `confidentiality_shelf_life_years` (X), `harvestable`, `stream_volume`, `business_criticality`, `signature_role` |
| Discovery / evidence | `discovery_evidence_grade` (E1–E5), `required_evidence[]` (`{evidence_id (EV-01..EV-12), status}`), `initial_aec`, `evidence_maturity`, `evidence_work_pw` |
| Dependency | `dependency_parents[]`, `dag_layer` (0..2; parents strictly lower layer → acyclic) |
| Migration | `migration_path` (config/software/firmware/hardware), `vendor_readiness_lag_q`, `duration_direct_q`, `duration_hybrid_q`, `cost_effort_pw`, `cost_direct_ncu`, `cost_hybrid_ncu`, `hybrid_overhead`, `rto_minutes`, `rto_hybrid_minutes`, `rto_cap_minutes`, `transition_required` |
| Governance | `tier` (T1–T3), `deadline_quarter` (0..35), `w_conf`, `w_sig` |
| Provenance | `synthetic: true`, `provenance: "generated"`, `generator_version`, `seed` |

## 2. `schemas/evidence_pack.schema.json`

Machine-readable audit evidence pack for one (archetype, seed, plan):

- `regime_mapping` — six jurisdictions (`KR-NIS`, `KR-KISA`, `KR-FSS`, `EU-NIS2`, `US-NIST`,
  `UK-NCSC`) → evidence ID lists (provisional; see `docs/evidence-mapping.md`);
- `catalog` — exactly 12 entries, EV-01 … EV-12 (`evidence_id`, `control_area`, `artifact_type`,
  `description`, `source_ref`, `jurisdictions`);
- `assets[]` — per asset: `asset_id`, `tier`, `transition_required`, `transitioned`,
  `required_items[]` and `aec`;
- `required_items[]` (`evidence_record`) — `evidence_id`, `status` (valid/partial/missing),
  `issued_at`, `expires_at`, `sha256`, `owner_role`, `reviewer_independent`, `jurisdiction_refs`.
  Conditional rule: `status = valid` requires non-null `issued_at`/`expires_at`, a 64-hex
  `sha256` and `reviewer_independent = true`;
- `summary` — `n_assets`, `n_required_items`, `n_transition_required`, `aec_mean`, `crs`,
  `evidence_gate_pass_rate`;
- top-level `synthetic: {"const": true}`, `mapping_status` (states the provisional status).

Pack builder: `pqc_planner.evidence.build_evidence_pack(cbom, archetype, seed, schedule)`.

## Validation

```python
from pqc_planner.generator import generate_cbom
from pqc_planner.schema import validate_cbom_records
assert validate_cbom_records(generate_cbom("fintech", 1000)) == []
```

`tests/test_phase0.py` validates generated records for every archetype and a built evidence pack,
and checks that corruptions (e.g. `synthetic: false`, `rto_cap_minutes: 7`, invalid `sha256`)
are rejected.
