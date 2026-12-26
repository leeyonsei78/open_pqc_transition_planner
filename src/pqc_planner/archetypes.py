"""Archetype, horizon and (provisional) jurisdiction configuration.

Everything in this module is a *modelling assumption* (see
``docs/PREREGISTRATION.md`` §3-§4). Prices, costs, RTO values and deadline
mappings are not measured from real institutions.

Horizon
-------
``T = 36`` quarters from 2027Q1 (index 0) to 2035Q4 (index 35), with
``delta = 0.25`` years per quarter.  Quarter ``q`` ends at calendar year
``START_YEAR + DELTA_YEARS * (q + 1)``.

Regulatory deadline quarters are quoted as quarter indices (0-based):
2031Q4 -> 19, 2035Q4 -> 35.
"""

from __future__ import annotations

import math

HORIZON_QUARTERS = 36  # 2027Q1 .. 2035Q4
START_YEAR = 2027.0
DELTA_YEARS = 0.25
BASE_YEAR = 2027

# Baseline quantum-arrival prior (assumption; E3/Phase 2 varies Z in [2032, 2045]).
QUANTUM_Z_YEARS = 2035.0
QUANTUM_K = 1.0  # logistic slope of F(t) = 1 / (1 + exp(-k (year - Z)))


def quarter_index(year: int, quarter: int) -> int:
    """0-based quarter index for ``year`` + ``quarter`` (1..4), 2027Q1 == 0."""
    return (year - BASE_YEAR) * 4 + (quarter - 1)


DEADLINE_2031Q4 = quarter_index(2031, 4)  # 19
DEADLINE_2035Q4 = quarter_index(2035, 4)  # 35

# ---------------------------------------------------------------------------
# Jurisdiction profiles — PROVISIONAL deadline mappings (primary-source
# verification pending; see docs/PREREGISTRATION.md §6 "Pending verification").
# Only the KR draft profile is used by the Phase 0 generator by default.
# ---------------------------------------------------------------------------
JURISDICTION_PROFILES = {
    "kr_2026_draft": {
        "display_name": "KR — NIS guide draft 2026-11-16 / KISA guide draft 2026-12-09 / "
        "Quantum Technology Industry Act Art. 18-2 (provisional)",
        "tier_deadlines": {"T1": (2031, 4), "T3": (2035, 4)},  # T2 via archetype rule
        "verification_status": "provisional — draft guides; Article 18-2 text and the "
        "2026-12-23 FSC meeting outcome were not verified against primary sources as of 2026-12-26",
    },
    "eu_2025": {
        "display_name": "EU — NIS Cooperation Group PQC roadmap (2025-06-23)",
        "tier_deadlines": {"T1": (2030, 4), "T2": (2030, 4), "T3": (2035, 4)},
        "verification_status": "provisional — roadmap dates as summarised 2026-12-26",
    },
    "us_nist_8547": {
        "display_name": "US — NIST IR 8547 final (2026-10-27), OMB M-26-15, EO 14412",
        "tier_deadlines": {"T1": (2031, 4), "T2": (2031, 4), "T3": (2035, 4)},
        "verification_status": "provisional — HVA key exchange 2030-12-31 / signature 2031-12-31; "
        "mapped to tier deadlines in Phase 1 (E6)",
    },
    "uk_ncsc_2025": {
        "display_name": "UK — NCSC PQC migration timelines (2025-03-20)",
        "tier_deadlines": {"T1": (2031, 4), "T2": (2031, 4), "T3": (2035, 4)},
        "verification_status": "provisional — 2028 discovery / 2031 high-priority / 2035 full",
    },
}

DEFAULT_JURISDICTION = "kr_2026_draft"

# ---------------------------------------------------------------------------
# Four synthetic archetypes (asset counts fixed by the design brief).
# ---------------------------------------------------------------------------
ARCHETYPE_NAME_ORDER = ["bank", "insurer", "public_agency", "fintech"]

_COMMON_EXPOSURE = {
    "internet": 0.15,
    "partner": 0.20,
    "internal": 0.40,
    "airgapped": 0.15,
    "third_party": 0.10,
}

ARCHETYPES = {
    # A1 — Tier-1 bank, 2,000 assets
    "bank": {
        "prefix": "BNK",
        "display_name": "A1 Tier-1 bank",
        "description": "Internet-facing payments, core banking, open-banking APIs, ATMs, HSMs, PKI, "
        "TLS endpoints, code signing, database TDE; many low-RTO assets; large 2031 high-risk share.",
        "n_assets": 2000,
        "budget_total_ncu": 12000.0,
        "workforce_fte_quarters": 24.0,  # per quarter
        "change_window_minutes": 2500.0,  # aggregate downtime allowance per quarter
        "tier_probs": {"T1": 0.30, "T2": 0.35, "T3": 0.35},
        "t2_deadline_rule": "split_harvestable_long",
        "algorithm_family_probs": {
            "RSA": 0.42, "ECDSA": 0.17, "ECDH": 0.16, "DH": 0.08,
            "symmetric": 0.06, "hash": 0.05, "PQC": 0.015, "unknown": 0.045,
        },
        "path_probs": {"config": 0.15, "software": 0.45, "firmware": 0.25, "hardware": 0.15},
        "shelf_life_buckets": [  # (prob, lo_years, hi_years)
            (0.20, 1, 3), (0.25, 5, 5), (0.25, 10, 10), (0.20, 20, 30), (0.10, 50, 60),
        ],
        "exposure_probs": dict(_COMMON_EXPOSURE),
        "sensitivity_probs": {"L1": 0.15, "L2": 0.30, "L3": 0.35, "L4": 0.20},
        "criticality_probs": {1: 0.08, 2: 0.17, 3: 0.30, 4: 0.30, 5: 0.15},
        "rto_cap_probs": {0: 0.03, 5: 0.07, 60: 0.60, 480: 0.30},
        "lag_probs": {0: 0.24, 1: 0.24, 2: 0.20, 3: 0.13, 4: 0.09, 6: 0.06, 8: 0.04},
        "evidence_maturity_beta": (2.0, 2.2),
    },
    # A2 — Life insurer, 1,200 assets
    "insurer": {
        "prefix": "INS",
        "display_name": "A2 Life insurer",
        "description": "Long-lived policy/claim/underwriting records (30-50 yr shelf life), legacy "
        "COBOL/mainframe and HSM estates, mostly internal and air-gapped cryptography.",
        "n_assets": 1200,
        "budget_total_ncu": 7000.0,
        "workforce_fte_quarters": 12.0,
        "change_window_minutes": 1500.0,
        "tier_probs": {"T1": 0.35, "T2": 0.35, "T3": 0.30},
        "t2_deadline_rule": "early",
        "algorithm_family_probs": {
            "RSA": 0.41, "ECDSA": 0.16, "ECDH": 0.15, "DH": 0.09,
            "symmetric": 0.06, "hash": 0.05, "PQC": 0.01, "unknown": 0.07,
        },
        "path_probs": {"config": 0.10, "software": 0.35, "firmware": 0.30, "hardware": 0.25},
        "shelf_life_buckets": [
            (0.08, 1, 3), (0.14, 5, 5), (0.18, 10, 10), (0.32, 20, 30), (0.28, 50, 60),
        ],
        "exposure_probs": {
            "internet": 0.08, "partner": 0.15, "internal": 0.45, "airgapped": 0.22,
            "third_party": 0.10,
        },
        "sensitivity_probs": {"L1": 0.05, "L2": 0.20, "L3": 0.45, "L4": 0.30},
        "criticality_probs": {1: 0.05, 2: 0.15, 3: 0.30, 4: 0.30, 5: 0.20},
        "rto_cap_probs": {0: 0.04, 5: 0.08, 60: 0.58, 480: 0.30},
        "lag_probs": {0: 0.20, 1: 0.24, 2: 0.20, 3: 0.14, 4: 0.10, 6: 0.07, 8: 0.05},
        "evidence_maturity_beta": (2.0, 2.2),
    },
    # A3 — Regional public agency, 800 assets
    "public_agency": {
        "prefix": "PUB",
        "display_name": "A3 Regional public agency",
        "description": "Resident/tax/licence portals and legacy public systems; large firmware and "
        "hardware replacement share; thin budget and workforce; in scope of the Quantum Technology "
        "Industry Act (provisional).",
        "n_assets": 800,
        "budget_total_ncu": 4000.0,
        "workforce_fte_quarters": 8.0,
        "change_window_minutes": 1200.0,
        "tier_probs": {"T1": 0.25, "T2": 0.35, "T3": 0.40},
        "t2_deadline_rule": "early",
        "algorithm_family_probs": {
            "RSA": 0.43, "ECDSA": 0.15, "ECDH": 0.14, "DH": 0.09,
            "symmetric": 0.06, "hash": 0.06, "PQC": 0.01, "unknown": 0.06,
        },
        "path_probs": {"config": 0.15, "software": 0.30, "firmware": 0.30, "hardware": 0.25},
        "shelf_life_buckets": [
            (0.18, 1, 3), (0.24, 5, 5), (0.24, 10, 10), (0.22, 20, 30), (0.12, 50, 60),
        ],
        "exposure_probs": {
            "internet": 0.12, "partner": 0.13, "internal": 0.40, "airgapped": 0.20,
            "third_party": 0.15,
        },
        "sensitivity_probs": {"L1": 0.15, "L2": 0.35, "L3": 0.35, "L4": 0.15},
        "criticality_probs": {1: 0.08, 2: 0.17, 3: 0.30, 4: 0.30, 5: 0.15},
        "rto_cap_probs": {0: 0.04, 5: 0.08, 60: 0.58, 480: 0.30},
        "lag_probs": {0: 0.18, 1: 0.22, 2: 0.22, 3: 0.15, 4: 0.10, 6: 0.08, 8: 0.05},
        "evidence_maturity_beta": (1.8, 2.4),
    },
    # A4 — Mid-size fintech, 500 assets
    "fintech": {
        "prefix": "FIN",
        "display_name": "A4 Mid-size fintech",
        "description": "Cloud-native, API-heavy estate; fast DevOps but small team and heavy supplier "
        "dependence; many zero-downtime (RTO 0) assets.",
        "n_assets": 500,
        "budget_total_ncu": 2500.0,
        "workforce_fte_quarters": 4.0,
        "change_window_minutes": 600.0,
        "tier_probs": {"T1": 0.25, "T2": 0.40, "T3": 0.35},
        "t2_deadline_rule": "late",
        "algorithm_family_probs": {
            "RSA": 0.34, "ECDSA": 0.22, "ECDH": 0.20, "DH": 0.07,
            "symmetric": 0.06, "hash": 0.05, "PQC": 0.02, "unknown": 0.04,
        },
        "path_probs": {"config": 0.25, "software": 0.55, "firmware": 0.15, "hardware": 0.05},
        "shelf_life_buckets": [
            (0.30, 1, 3), (0.30, 5, 5), (0.22, 10, 10), (0.13, 20, 30), (0.05, 50, 60),
        ],
        "exposure_probs": {
            "internet": 0.28, "partner": 0.25, "internal": 0.35, "airgapped": 0.04,
            "third_party": 0.08,
        },
        "sensitivity_probs": {"L1": 0.15, "L2": 0.35, "L3": 0.35, "L4": 0.15},
        "criticality_probs": {1: 0.08, 2: 0.17, 3: 0.30, 4: 0.30, 5: 0.15},
        "rto_cap_probs": {0: 0.10, 5: 0.15, 60: 0.45, 480: 0.30},
        "lag_probs": {0: 0.30, 1: 0.25, 2: 0.20, 3: 0.12, 4: 0.08, 6: 0.04, 8: 0.01},
        "evidence_maturity_beta": (2.4, 2.0),
    },
}


def validate_archetype_config() -> None:
    """Sanity-check that every probability table sums to 1 (within float error)."""
    def _check(name: str, probs: dict) -> None:
        total = math.fsum(float(v) for v in probs.values())
        if not math.isclose(total, 1.0, abs_tol=1e-9):
            raise ValueError(f"{name} probabilities sum to {total:.6f}, expected 1.0")

    for key, cfg in ARCHETYPES.items():
        for field in (
            "algorithm_family_probs", "path_probs", "exposure_probs",
            "rto_cap_probs", "lag_probs", "criticality_probs", "tier_probs",
            "sensitivity_probs",
        ):
            _check(f"{key}.{field}", cfg[field])
        _check(
            f"{key}.shelf_life_buckets",
            {i: b[0] for i, b in enumerate(cfg["shelf_life_buckets"])},
        )
