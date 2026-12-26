"""Audit-evidence catalog and schema helpers (EV-01 .. EV-12).

The control -> evidence mapping is *provisional*: jurisdiction references are
drafted from public guidance as summarised on 2026-12-26 and must be verified
against primary sources before any claim is made in a manuscript
(see ``docs/PREREGISTRATION.md`` §6 and ``docs/evidence-mapping.md``).

Definitions
-----------
AEC_i (Audit-Evidence Completeness of asset ``i``)
    mean over required evidence items ``k`` of ``m_{i,k}`` with
    ``m in {0, 0.5, 1}`` (missing / partial / valid).
CRS (Compliance Readiness Score)
    tier-weighted mean of ``AEC_i`` over the inventory with tier weights
    T1 = 3, T2 = 2, T3 = 1.
Evidence gate
    an asset counts as *compliant* only when every required evidence item is
    ``valid`` (AEC_i == 1.0); otherwise it stays in ``evidence-gap`` state.
"""

from __future__ import annotations

import hashlib
from typing import Any

from . import GENERATOR_VERSION, __version__

EVIDENCE_IDS = [f"EV-{i:02d}" for i in range(1, 13)]

STATUS_SCORE = {"valid": 1.0, "partial": 0.5, "missing": 0.0}

TIER_WEIGHTS = {"T1": 3.0, "T2": 2.0, "T3": 1.0}

JURISDICTIONS = ["KR-NIS", "KR-KISA", "KR-FSS", "EU-NIS2", "US-NIST", "UK-NCSC"]

REGIME_TO_JURISDICTION_LABEL = {
    "KR-NIS": "KR (national / NIS)",
    "KR-KISA": "KR (KISA)",
    "KR-FSS": "KR (financial / FSS)",
    "EU-NIS2": "EU",
    "US-NIST": "US",
    "UK-NCSC": "UK",
}

# Catalog metadata for each evidence item.  ``positions`` are the source
# anchors noted in the design blueprint (provisional, pending verification).
EVIDENCE_CATALOG: list[dict[str, str]] = [
    {
        "evidence_id": "EV-01",
        "control_area": "cryptographic_asset_inventory",
        "artifact_type": "cbom_snapshot",
        "description": "CycloneDX CBOM 1.6/1.7 snapshot with scan timestamp, SHA-256 and coverage denominator.",
        "source_ref": "OMB M-23-02; KISA private-sector PQC guide draft (2026-12-09); NIST CSWP 48",
    },
    {
        "evidence_id": "EV-02",
        "control_area": "discovery_evidence_grade",
        "artifact_type": "discovery_evidence_grade",
        "description": "Evidence grade E1 runtime observation .. E5 estimate (strength of the discovery basis).",
        "source_ref": "NIST CSWP 48; industry discovery frameworks (2026)",
    },
    {
        "evidence_id": "EV-03",
        "control_area": "quantum_risk_assessment",
        "artifact_type": "risk_assessment_record",
        "description": "X/Y/Z parameters and risk weights with basis (shelf life, sensitivity, exposure).",
        "source_ref": "Mosca 2018; NIST IR 8547 final (2026-10-27); QARS 2025",
    },
    {
        "evidence_id": "EV-04",
        "control_area": "prioritization_decision_record",
        "artifact_type": "prioritization_record",
        "description": "Scoring formula, weight version, approver and tier rationale.",
        "source_ref": "KISA guide draft (2026-12-09); NIS transition guidebook draft (2026-11-16)",
    },
    {
        "evidence_id": "EV-05",
        "control_area": "management_approval_and_budget",
        "artifact_type": "approval_record",
        "description": "Board / management committee approval and budget / workforce report.",
        "source_ref": "KISA guide draft; EU NIS CG roadmap (2025-06-23)",
    },
    {
        "evidence_id": "EV-06",
        "control_area": "transition_plan",
        "artifact_type": "migration_plan",
        "description": "Milestones, roadmap and RACI for the transition.",
        "source_ref": "EU NIS CG roadmap; UK NCSC PQC timelines (2025-03-20)",
    },
    {
        "evidence_id": "EV-07",
        "control_area": "change_and_test_evidence",
        "artifact_type": "test_report",
        "description": "Test results, zero-downtime / rollback rehearsal, performance and interoperability tests.",
        "source_ref": "UK NCSC; companion Q-Migrate rollback work (calibration only)",
    },
    {
        "evidence_id": "EV-08",
        "control_area": "key_management_and_ceremonies",
        "artifact_type": "key_lifecycle_record",
        "description": "Key generation / re-wrapping / destruction records and HSM/KMS audit logs.",
        "source_ref": "NIS key-management guideline (announced); KISA guide draft",
    },
    {
        "evidence_id": "EV-09",
        "control_area": "post_migration_verification",
        "artifact_type": "verification_scan",
        "description": "Post-transition cipher-suite confirmation scan and downgrade/fallback blocking check.",
        "source_ref": "UK NCSC (fallback checks); NIST CSWP 39 (crypto agility)",
    },
    {
        "evidence_id": "EV-10",
        "control_area": "vendor_and_third_party",
        "artifact_type": "vendor_evidence",
        "description": "Supplier CBOM, PQC roadmap, contract and warranty evidence.",
        "source_ref": "EU NIS CG roadmap (supply chain); KISA guide draft",
    },
    {
        "evidence_id": "EV-11",
        "control_area": "exception_and_deferral_register",
        "artifact_type": "exception_register",
        "description": "Register of assets not transitioned: reason, expiry, compensating control, approval.",
        "source_ref": "EU roadmap FAQ; NIST (provisional)",
    },
    {
        "evidence_id": "EV-12",
        "control_area": "regulatory_reporting",
        "artifact_type": "regulatory_report",
        "description": "KISA / NIS / FSS report and annual KRI submission.",
        "source_ref": "KISA / NIS / FSS (provisional)",
    },
]

# Regime -> evidence IDs.  PROVISIONAL mapping; see docs/evidence-mapping.md.
REGIME_MAPPING: dict[str, list[str]] = {
    "KR-NIS": ["EV-01", "EV-03", "EV-04", "EV-06", "EV-08", "EV-12"],
    "KR-KISA": ["EV-01", "EV-04", "EV-05", "EV-08", "EV-10", "EV-12"],
    "KR-FSS": ["EV-07", "EV-12"],
    "EU-NIS2": ["EV-05", "EV-06", "EV-10", "EV-11"],
    "US-NIST": ["EV-01", "EV-02", "EV-03", "EV-09", "EV-11"],
    "UK-NCSC": ["EV-06", "EV-07", "EV-09"],
}


def catalog_with_jurisdictions() -> list[dict[str, Any]]:
    """Return the EV-01..EV-12 catalog with jurisdiction references inverted from REGIME_MAPPING."""
    entries = []
    for entry in EVIDENCE_CATALOG:
        eid = entry["evidence_id"]
        juris = [j for j in JURISDICTIONS if eid in REGIME_MAPPING[j]]
        entries.append({**entry, "jurisdictions": juris})
    return entries


def required_evidence_ids(
    *,
    transition_required: bool,
    asset_type: str,
    exposure_class: str,
    migration_path: str,
    vendor_lag_q: int,
) -> list[str]:
    """Per-asset required evidence items (EV-05/EV-11/EV-12 are institution-level)."""
    ids = ["EV-01", "EV-02", "EV-03"]
    if transition_required:
        ids += ["EV-04", "EV-06", "EV-07", "EV-09"]
        if asset_type in ("key", "certificate", "hardware"):
            ids.append("EV-08")
        if exposure_class == "third_party" or migration_path in ("firmware", "hardware") or vendor_lag_q >= 2:
            ids.append("EV-10")
    elif asset_type in ("key", "certificate", "hardware"):
        ids.append("EV-08")
    return sorted(ids, key=EVIDENCE_IDS.index)


def aec_from_statuses(statuses: list[str]) -> float:
    """AEC = mean status score over required evidence items."""
    if not statuses:
        return 1.0
    return round(sum(STATUS_SCORE[s] for s in statuses) / len(statuses), 6)


def _sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_evidence_pack(
    cbom: list[dict[str, Any]],
    archetype: str,
    seed: int,
    schedule: dict[str, dict[str, Any]] | None = None,
    pack_id: str | None = None,
) -> dict[str, Any]:
    """Build a schema-valid audit evidence pack (EV-01..EV-12) from a CBOM and a plan.

    ``schedule`` maps asset_id -> plan entry (asset counts as transitioned when
    its id is present and the value is not ``None``).  Transitioned assets have
    every required evidence item ``valid``; the other assets keep their initial
    (pre-transition) statuses.
    """
    schedule = schedule or {}
    assets_block: list[dict[str, Any]] = []
    total_weight = 0.0
    weighted_sum = 0.0
    aecs: list[float] = []
    n_items = 0
    gate_pass = 0
    n_transition_required = 0

    for a in cbom:
        aid = a["asset_id"]
        transitioned = bool(a["transition_required"] and schedule.get(aid) is not None)
        records = []
        statuses = []
        for item in a["required_evidence"]:
            eid = item["evidence_id"]
            status = "valid" if transitioned else item["status"]
            statuses.append(status)
            valid = status == "valid"
            record = {
                "evidence_id": eid,
                "status": status,
                "issued_at": "2026-12-01T00:00:00Z" if valid else None,
                "expires_at": "2027-12-01T00:00:00Z" if valid else None,
                "sha256": _sha256_hex(f"{aid}:{eid}:{seed}") if valid else None,
                "owner_role": "synthetic_owner",
                "reviewer_independent": bool(valid),
                "jurisdiction_refs": [j for j in JURISDICTIONS if eid in REGIME_MAPPING[j]],
            }
            records.append(record)
        aec = aec_from_statuses(statuses)
        n_items += len(records)
        aecs.append(aec)
        w = TIER_WEIGHTS[a["tier"]]
        total_weight += w
        weighted_sum += w * aec
        if a["transition_required"]:
            n_transition_required += 1
            if aec >= 1.0 - 1e-9:
                gate_pass += 1
        assets_block.append({
            "asset_id": aid,
            "tier": a["tier"],
            "transition_required": bool(a["transition_required"]),
            "transitioned": transitioned,
            "required_items": records,
            "aec": aec,
        })

    summary = {
        "n_assets": len(cbom),
        "n_required_items": n_items,
        "n_transition_required": n_transition_required,
        "aec_mean": round(sum(aecs) / len(aecs), 6) if aecs else 0.0,
        "crs": round(weighted_sum / total_weight, 6) if total_weight else 0.0,
        "evidence_gate_pass_rate": round(gate_pass / n_transition_required, 6) if n_transition_required else 0.0,
    }

    return {
        "pack_id": pack_id or f"synthetic-{archetype}-{seed}",
        "pack_version": __version__,
        "generator_version": GENERATOR_VERSION,
        "synthetic": True,
        "archetype": archetype,
        "seed": seed,
        "generated_by": "pqc_planner.evidence.build_evidence_pack",
        "mapping_status": "provisional — regime mapping pending primary-source verification",
        "regime_mapping": {k: list(v) for k, v in REGIME_MAPPING.items()},
        "catalog": catalog_with_jurisdictions(),
        "assets": assets_block,
        "summary": summary,
    }
