"""Deterministic seeded synthetic CBOM generator (Phase 0, generator v0.1.0).

EVERY record produced here is synthetic: ``synthetic: true`` and
``provenance: "generated"``.  No real-institution or personal data is used.
Distributions and cost/RTO parameters are modelling *assumptions*
(``docs/PREREGISTRATION.md`` §3-§4).

Four archetypes (fixed asset counts):
    bank (2,000) · insurer (1,200) · public_agency (800) · fintech (500)

Seed split (frozen in PREREGISTRATION): main seeds 1000-1019, holdout seeds
2000-2004; the Phase 0 smoke benchmark only uses seeds 1000-1001.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from . import GENERATOR_VERSION
from .archetypes import (
    ARCHETYPES,
    ARCHETYPE_NAME_ORDER,
    DEFAULT_JURISDICTION,
    JURISDICTION_PROFILES,
    DEADLINE_2031Q4,
    DEADLINE_2035Q4,
    quarter_index,
)
from .evidence import aec_from_statuses, required_evidence_ids

# ---------------------------------------------------------------------------
# Fixed design tables (assumptions — see PREREGISTRATION.md §3)
# ---------------------------------------------------------------------------
DIRECT_DURATION_Q = {"config": 1, "software": 2, "firmware": 3, "hardware": 4}
HYBRID_DURATION_Q = {"config": 1, "software": 1, "firmware": 2, "hardware": 3}
DIRECT_RTO_MIN = {"config": 5, "software": 20, "firmware": 60, "hardware": 240}
HYBRID_RTO_MIN = {"config": 0, "software": 0, "firmware": 20, "hardware": 60}
COST_MEDIAN_PW = {"config": 1.5, "software": 4.0, "firmware": 12.0, "hardware": 24.0}
COST_SIGMA = 0.6
HYBRID_OVERHEAD_TRIANGULAR = (0.15, 0.30, 0.60)

TRANSITION_REQUIRED_FAMILIES = {"RSA", "ECDSA", "ECDH", "DH", "unknown"}
NON_TRANSITION_FAMILIES = {"symmetric", "hash", "PQC"}

EXPOSURE_TIER_RISK = {
    "internet": 1.00, "partner": 0.85, "third_party": 0.70, "internal": 0.40, "airgapped": 0.20,
}
EXPOSURE_WEIGHT_MULT = {
    "internet": 1.00, "partner": 0.85, "internal": 0.65, "airgapped": 0.45, "third_party": 0.60,
}
SENSITIVITY_N = {"L1": 1, "L2": 2, "L3": 3, "L4": 4}

HARVESTABLE_PROB = {
    "internet": 0.85, "partner": 0.65, "internal": 0.35, "airgapped": 0.10, "third_party": 0.50,
}
SIGNATURE_ROLE_PROB = {
    "RSA": 0.35, "ECDSA": 0.65, "ECDH": 0.02, "DH": 0.02,
    "symmetric": 0.0, "hash": 0.0, "PQC": 0.30, "unknown": 0.25,
}
DISCOVERY_GRADE_PROBS = {"E1": 0.25, "E2": 0.35, "E3": 0.20, "E4": 0.10, "E5": 0.10}
STREAM_VOLUME_LABELS = [1, 2, 3, 4, 5]
STREAM_VOLUME_PROBS = [0.20, 0.30, 0.25, 0.15, 0.10]

# (parameter_set, key_bits, probability); key_bits is None where not meaningful.
PARAMETER_SETS: dict[str, list[tuple[str, int | None, float]]] = {
    "RSA": [("RSA-2048", 2048, 0.70), ("RSA-3072", 3072, 0.20), ("RSA-4096", 4096, 0.10)],
    "ECDSA": [("P-256", 256, 0.70), ("P-384", 384, 0.25), ("secp256k1", 256, 0.05)],
    "ECDH": [("X25519", 255, 0.50), ("P-256", 256, 0.40), ("P-384", 384, 0.10)],
    "DH": [("MODP-2048", 2048, 0.60), ("MODP-3072", 3072, 0.40)],
    "symmetric": [("AES-128-GCM", 128, 0.30), ("AES-256-GCM", 256, 0.70)],
    "hash": [("SHA-256", 256, 0.85), ("SHA-384", 384, 0.10), ("SHA-512", 512, 0.05)],
    "PQC": [("ML-KEM-768", None, 0.50), ("ML-DSA-65", None, 0.30), ("X25519MLKEM768", None, 0.20)],
    "unknown": [("unknown", None, 1.0)],
}

PROTOCOLS: dict[str, list[tuple[str, float]]] = {
    "RSA": [
        ("TLS1.2", 0.25), ("TLS1.3", 0.15), ("S/MIME", 0.10),
        ("code-signing", 0.15), ("database TDE", 0.20), ("JWT/RS256", 0.15),
    ],
    "ECDSA": [
        ("TLS1.3", 0.35), ("code-signing", 0.20), ("SSH", 0.15),
        ("JWT/ES256", 0.15), ("X.509", 0.15),
    ],
    "ECDH": [("TLS1.3", 0.45), ("TLS1.2", 0.30), ("QUIC", 0.15), ("SSH", 0.10)],
    "DH": [("TLS1.2", 0.35), ("IPsec/IKEv2", 0.45), ("SSH", 0.20)],
    "symmetric": [("none", 1.0)],
    "hash": [("none", 1.0)],
    "PQC": [("TLS1.3", 0.70), ("ML-KEM-hybrid", 0.30)],
    "unknown": [("unknown", 1.0)],
}


# ---------------------------------------------------------------------------
# small sampling helpers
# ---------------------------------------------------------------------------
def _cat(rng: np.random.Generator, probs: dict, n: int) -> list:
    labels = list(probs.keys())
    p = np.array([float(probs[k]) for k in labels], dtype=float)
    p = p / p.sum()
    idx = rng.choice(len(labels), size=n, p=p)
    return [labels[int(i)] for i in idx]


def _pick(rng: np.random.Generator, options: list[tuple]) -> tuple:
    """options: list of tuples whose first element is the value and last is the probability."""
    labels = [o[0] for o in options]
    p = np.array([float(o[-1]) for o in options], dtype=float)
    p = p / p.sum()
    i = int(rng.choice(len(labels), p=p))
    return options[i]


def _asset_type(family: str, path: str, rng: np.random.Generator) -> str:
    if family in NON_TRANSITION_FAMILIES:
        return "crypto_library"
    if path in ("hardware", "firmware"):
        return "hardware"
    if path == "config":
        if family in ("DH", "ECDH"):
            return "protocol"
        if family in ("RSA", "ECDSA"):
            return "certificate" if rng.random() < 0.5 else "protocol"
        return "protocol"
    # software
    if family in ("ECDH", "DH"):
        return "protocol" if rng.random() < 0.7 else "service"
    if family in ("RSA", "ECDSA"):
        u = rng.random()
        if u < 0.45:
            return "service"
        if u < 0.70:
            return "certificate"
        if u < 0.90:
            return "key"
        return "protocol"
    return "service" if rng.random() < 0.5 else "protocol"


def _evidence_statuses(
    rng: np.random.Generator,
    required: list[str],
    transition_required: bool,
    grade: str,
    maturity: float,
) -> list[str]:
    statuses: list[str] = []
    for ev in required:
        if transition_required and ev in ("EV-07", "EV-09"):
            statuses.append("missing")  # post-transition evidence cannot exist before transition
        elif ev == "EV-02":
            if grade in ("E1", "E2"):
                statuses.append("valid")
            elif grade == "E3":
                statuses.append("partial")
            elif grade == "E4":
                statuses.append("partial" if rng.random() < 0.5 else "missing")
            else:
                statuses.append("missing")
        else:
            u = rng.random()
            if u < maturity:
                statuses.append("valid")
            elif u < maturity + 0.4 * (1.0 - maturity):
                statuses.append("partial")
            else:
                statuses.append("missing")
    return statuses


def _assign_dag(asset_ids: list[str], rng: np.random.Generator) -> tuple[dict[str, int], dict[str, list[str]]]:
    """3-layer DAG: layer0 infrastructure -> layer1 platform -> layer2 application.

    Layer sizes 15% / 35% / 50%; every parent lies in a strictly lower layer so
    cycles are impossible by construction.
    """
    n = len(asset_ids)
    perm = rng.permutation(n)
    n0 = int(round(0.15 * n))
    n1 = int(round(0.35 * n))
    layer_of: dict[str, int] = {}
    layers: dict[int, list[str]] = {0: [], 1: [], 2: []}
    for pos in range(n):
        aid = asset_ids[int(perm[pos])]
        layer = 0 if pos < n0 else (1 if pos < n0 + n1 else 2)
        layer_of[aid] = layer
        layers[layer].append(aid)

    parents: dict[str, list[str]] = {}
    for layer in (0, 1, 2):
        for aid in layers[layer]:
            if layer == 0:
                parents[aid] = []
                continue
            k = 2 if rng.random() > (0.70 if layer == 1 else 0.90) else 1  # mean 1.3 / 1.1
            chosen: set[str] = set()
            if layer == 1:
                cand = layers[0]
                k_eff = min(k, len(cand))
                idxs = rng.choice(len(cand), size=k_eff, replace=False)
                chosen = {cand[int(j)] for j in idxs}
            else:
                for _ in range(k):
                    pool = layers[1] if (rng.random() < 0.75 and layers[1]) else layers[0]
                    for _try in range(20):
                        cand = pool[int(rng.integers(0, len(pool)))]
                        if cand not in chosen:
                            chosen.add(cand)
                            break
            parents[aid] = sorted(chosen)
    return layer_of, parents


def _deadline_for(tier: str, cfg: dict[str, Any], harvestable: bool, shelf: int,
                  profile: str) -> int:
    if tier == "T2":
        rule = cfg["t2_deadline_rule"]
        if rule == "split_harvestable_long":
            return DEADLINE_2031Q4 if (harvestable and shelf >= 10) else DEADLINE_2035Q4
        if rule == "early":
            return DEADLINE_2031Q4
        if rule == "late":
            return DEADLINE_2035Q4
        raise ValueError(f"unknown t2_deadline_rule: {rule}")
    year, quarter = JURISDICTION_PROFILES[profile]["tier_deadlines"][tier]
    return quarter_index(year, quarter)


# ---------------------------------------------------------------------------
# public API
# ---------------------------------------------------------------------------
def generate_cbom(
    archetype: str,
    seed: int,
    n_assets: int | None = None,
    profile: str = DEFAULT_JURISDICTION,
) -> list[dict[str, Any]]:
    """Generate a deterministic synthetic CBOM (list of asset records) for one archetype/seed."""
    if archetype not in ARCHETYPES:
        raise ValueError(f"unknown archetype: {archetype!r}")
    if profile not in JURISDICTION_PROFILES:
        raise ValueError(f"unknown jurisdiction profile: {profile!r}")
    cfg = ARCHETYPES[archetype]
    n = int(cfg["n_assets"] if n_assets is None else n_assets)
    if n <= 0:
        raise ValueError("n_assets must be positive")

    # Deterministic stream keyed on (seed, archetype) — independent of n for the first n draws.
    rng = np.random.default_rng(seed * 1000 + ARCHETYPE_NAME_ORDER.index(archetype))

    ids = [f"{cfg['prefix']}-{i + 1:04d}" for i in range(n)]

    families = _cat(rng, cfg["algorithm_family_probs"], n)
    paths = _cat(rng, cfg["path_probs"], n)
    exposures = _cat(rng, cfg["exposure_probs"], n)
    sensitivities = _cat(rng, cfg["sensitivity_probs"], n)

    buckets = cfg["shelf_life_buckets"]
    bucket_idx = rng.choice(len(buckets), size=n, p=[b[0] for b in buckets])
    shelves = [int(rng.integers(buckets[int(b)][1], buckets[int(b)][2] + 1)) for b in bucket_idx]

    caps = _cat(rng, cfg["rto_cap_probs"], n)
    crits = _cat(rng, cfg["criticality_probs"], n)
    streams = _cat(rng, {k: p for k, p in zip(STREAM_VOLUME_LABELS, STREAM_VOLUME_PROBS)}, n)
    harvest_p = np.array([HARVESTABLE_PROB[e] for e in exposures])
    harvestable = [bool(x) for x in (rng.random(n) < harvest_p)]
    lags = _cat(rng, cfg["lag_probs"], n)
    maturities = [round(float(x), 4) for x in np.clip(rng.beta(*cfg["evidence_maturity_beta"], size=n), 0.02, 0.98)]

    medians = np.array([COST_MEDIAN_PW[p] for p in paths], dtype=float)
    efforts = rng.lognormal(mean=np.log(medians), sigma=COST_SIGMA)
    overheads = rng.triangular(*HYBRID_OVERHEAD_TRIANGULAR, size=n)
    jitter = rng.uniform(-0.03, 0.03, size=n)

    records: list[dict[str, Any]] = []
    for i in range(n):
        family = families[i]
        path = paths[i]
        transition_required = family in TRANSITION_REQUIRED_FAMILIES
        sig_role = bool(rng.random() < SIGNATURE_ROLE_PROB[family])
        param_set, key_bits, _ = _pick(rng, PARAMETER_SETS[family])
        protocol, _ = _pick(rng, PROTOCOLS[family])
        asset_type = _asset_type(family, path, rng)
        records.append({
            "asset_id": ids[i],
            "bom_ref": f"urn:cdx:synthetic:{archetype}:{seed}:{i + 1:05d}",
            "component_ref": f"urn:synthetic:component:{archetype}:{i + 1:05d}",
            "archetype": archetype,
            "asset_type": asset_type,
            "algorithm_family": family,
            "parameter_set": param_set,
            "key_bits": key_bits,
            "protocol": protocol,
            "exposure_class": exposures[i],
            "data_sensitivity": sensitivities[i],
            "confidentiality_shelf_life_years": shelves[i],
            "harvestable": harvestable[i],
            "stream_volume": int(streams[i]),
            "business_criticality": int(crits[i]),
            "signature_role": sig_role,
            "discovery_evidence_grade": None,  # assigned below
            "dependency_parents": [],
            "dag_layer": None,
            "migration_path": path,
            "vendor_readiness_lag_q": int(lags[i]),
            "cost_effort_pw": round(float(efforts[i]), 2),
            "rto_minutes": DIRECT_RTO_MIN[path],
            "rto_hybrid_minutes": HYBRID_RTO_MIN[path],
            "rto_cap_minutes": int(caps[i]),
            "evidence_maturity": maturities[i],
            "transition_required": bool(transition_required),
            "tier": None,
            "deadline_quarter": None,
            "w_conf": 0.0,
            "w_sig": 0.0,
            "duration_direct_q": DIRECT_DURATION_Q[path],
            "duration_hybrid_q": HYBRID_DURATION_Q[path],
            "cost_direct_ncu": None,
            "cost_hybrid_ncu": None,
            "hybrid_overhead": round(float(overheads[i]), 4),
            "required_evidence": [],
            "initial_aec": None,
            "evidence_work_pw": 0.0,
            "synthetic": True,
            "provenance": "generated",
            "generator_version": GENERATOR_VERSION,
            "seed": int(seed),
        })

    # discovery evidence grade ("unknown" family leans on weak evidence grades)
    grades = _cat(rng, DISCOVERY_GRADE_PROBS, n)
    for i in range(n):
        if families[i] == "unknown":
            grades[i] = "E4" if rng.random() < 0.5 else "E5"
        records[i]["discovery_evidence_grade"] = grades[i]

    # DAG (parents in strictly lower layer => acyclic)
    layer_of, parents = _assign_dag(ids, rng)
    for rec in records:
        rec["dag_layer"] = layer_of[rec["asset_id"]]
        rec["dependency_parents"] = parents[rec["asset_id"]]

    # Tier assignment by score (deterministic ranking + small jitter)
    scores = []
    for i, rec in enumerate(records):
        s = (
            0.35 * (rec["business_criticality"] / 5.0)
            + 0.25 * (SENSITIVITY_N[rec["data_sensitivity"]] / 4.0)
            + 0.20 * EXPOSURE_TIER_RISK[rec["exposure_class"]]
            + 0.20 * (min(rec["confidentiality_shelf_life_years"], 30) / 30.0)
            + float(jitter[i])
        )
        scores.append(s)
    order = sorted(range(n), key=lambda i: (-scores[i], records[i]["asset_id"]))
    tp = cfg["tier_probs"]
    n_t1 = int(round(tp["T1"] * n))
    n_t2 = n_t1 + int(round(tp["T2"] * n))
    for pos, i in enumerate(order):
        records[i]["tier"] = "T1" if pos < n_t1 else ("T2" if pos < n_t2 else "T3")

    # Per-asset derived fields: deadline, weights, cost, required evidence
    for rec in records:
        tier = rec["tier"]
        shelf = rec["confidentiality_shelf_life_years"]
        rec["deadline_quarter"] = _deadline_for(tier, cfg, rec["harvestable"], shelf, profile)

        if rec["transition_required"]:
            em = EXPOSURE_WEIGHT_MULT[rec["exposure_class"]]
            hf = 1.0 if rec["harvestable"] else 0.25
            vf = 0.60 + 0.10 * rec["stream_volume"]  # 0.70 .. 1.10
            w_conf = min(1.0, em * hf * (SENSITIVITY_N[rec["data_sensitivity"]] / 4.0) * vf)
            if rec["signature_role"]:
                w_sig = min(1.0, em * (rec["business_criticality"] / 5.0) * (0.80 + 0.05 * rec["stream_volume"]))
            else:
                w_sig = 0.0
            rec["w_conf"] = round(float(w_conf), 4)
            rec["w_sig"] = round(float(w_sig), 4)
        else:
            rec["w_conf"] = 0.0
            rec["w_sig"] = 0.0

        rec["cost_direct_ncu"] = rec["cost_effort_pw"]
        rec["cost_hybrid_ncu"] = round(rec["cost_effort_pw"] * (1.0 + rec["hybrid_overhead"]), 2)

        req = required_evidence_ids(
            transition_required=rec["transition_required"],
            asset_type=rec["asset_type"],
            exposure_class=rec["exposure_class"],
            migration_path=rec["migration_path"],
            vendor_lag_q=rec["vendor_readiness_lag_q"],
        )
        statuses = _evidence_statuses(
            rng, req, rec["transition_required"], rec["discovery_evidence_grade"], rec["evidence_maturity"],
        )
        rec["required_evidence"] = [
            {"evidence_id": ev, "status": st} for ev, st in zip(req, statuses)
        ]
        rec["initial_aec"] = aec_from_statuses(statuses)
        if rec["transition_required"]:
            n_missing = sum(1 for s in statuses if s == "missing")
            n_partial = sum(1 for s in statuses if s == "partial")
            rec["evidence_work_pw"] = round(0.25 * n_missing + 0.125 * n_partial, 3)
        else:
            rec["evidence_work_pw"] = 0.0

    return records


def dataset_summary(cbom: list[dict[str, Any]]) -> dict[str, Any]:
    """Small deterministic summary table of a generated CBOM."""
    from collections import Counter

    n = len(cbom)
    family = Counter(a["algorithm_family"] for a in cbom)
    path = Counter(a["migration_path"] for a in cbom)
    exposure = Counter(a["exposure_class"] for a in cbom)
    tier = Counter(a["tier"] for a in cbom)
    tr = sum(1 for a in cbom if a["transition_required"])
    edges = sum(len(a["dependency_parents"]) for a in cbom)
    return {
        "n_assets": n,
        "n_transition_required": tr,
        "n_edges": edges,
        "algorithm_family": {k: family.get(k, 0) for k in sorted(PARAMETER_SETS)},
        "migration_path": {k: path.get(k, 0) for k in sorted(DIRECT_DURATION_Q)},
        "exposure_class": {k: exposure.get(k, 0) for k in sorted(EXPOSURE_TIER_RISK)},
        "tier": {k: tier.get(k, 0) for k in ("T1", "T2", "T3")},
    }
