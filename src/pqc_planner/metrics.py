"""Evaluation metrics and constraint checkers (Phase 0).

Metrics (all machine-computed; no human annotators):
    RHEY   Residual HNDL Exposure-Years (weighted) and unweighted asset-years
    CRS    Compliance Readiness Score (tier-weighted mean AEC, tier weights 3/2/1)
    AEC    Audit-Evidence Completeness per asset
    Budget / workforce / change-window utilisation and violations
    RTO violations (scheduled route downtime above ``rto_cap_minutes``)
    Deadline compliance (quantum-safe milestone <= tier deadline)
    Precedence violations (child starts before its parent's milestone)

RHEY definition (blueprint §3.3, §3.6):
    RHEY = sum_i sum_t delta * [ w_conf_i * F(t) * (1 - z_conf_{i,t})
                                + w_sig_i  * G(t) * (1 - z_sig_{i,t}) ]
with F(t) = G(t) = 1 / (1 + exp(-k (year(t) - Z))).
    * direct route: confidentiality and signature trust clear at the milestone
      quarter (z_conf = z_sig = 1 from t >= milestone).
    * hybrid-first route: confidentiality clears at the hybrid milestone;
      signature trust clears only at the final pure-PQC quarter
      (``milestone + vendor_readiness_lag_q``).
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .archetypes import (
    DELTA_YEARS,
    HORIZON_QUARTERS,
    QUANTUM_K,
    QUANTUM_Z_YEARS,
    START_YEAR,
)
from .evidence import STATUS_SCORE, TIER_WEIGHTS

HYBRID_STAGE1_COST_SHARE = 0.6
CAPACITY_EPS = 1e-6


def default_params() -> dict[str, Any]:
    return {
        "horizon_quarters": HORIZON_QUARTERS,
        "start_year": START_YEAR,
        "delta_years": DELTA_YEARS,
        "quantum_z": QUANTUM_Z_YEARS,
        "quantum_k": QUANTUM_K,
        "hybrid_stage1_cost_share": HYBRID_STAGE1_COST_SHARE,
    }


# ---------------------------------------------------------------------------
# Quantum arrival curve and per-asset quarter loads
# ---------------------------------------------------------------------------
def quarter_years(params: dict[str, Any] | None = None) -> np.ndarray:
    """Calendar year at the end of each quarter t = 0..T-1."""
    p = default_params()
    if params:
        p.update(params)
    return p["start_year"] + p["delta_years"] * np.arange(1, p["horizon_quarters"] + 1)


def quantum_curve(params: dict[str, Any] | None = None) -> np.ndarray:
    """F(t) array (length T): cumulative probability CRQC has arrived by end of quarter t."""
    p = default_params()
    if params:
        p.update(params)
    years = p["start_year"] + p["delta_years"] * np.arange(1, p["horizon_quarters"] + 1)
    return 1.0 / (1.0 + np.exp(-p["quantum_k"] * (years - p["quantum_z"])))


def hybrid_final_quarter(asset: dict[str, Any], milestone: int) -> int:
    return int(milestone) + int(asset["vendor_readiness_lag_q"])


def route_start_quarter(asset: dict[str, Any], route: str, milestone: int) -> int:
    if route == "D":
        return int(milestone) - int(asset["duration_direct_q"]) + 1
    if route == "H":
        return int(milestone) - int(asset["duration_hybrid_q"]) + 1
    raise ValueError(f"unknown route: {route!r}")


def route_quarter_loads(asset: dict[str, Any], route: str, milestone: int) -> list[dict[str, float]]:
    """Quarterly resource loads of one transition ending (quantum-safe) at ``milestone``.

    Returns a list of ``{"quarter", "cost", "work", "window"}`` entries (one per
    affected quarter).  ``cost`` is NCU budget, ``work`` is person-weeks of
    workforce (transition + evidence work), ``window`` is downtime minutes drawn
    from the quarterly change window.

    Direct route D: full cost spread over ``duration_direct_q`` quarters ending
    at ``milestone``.
    Hybrid-first route H: stage 1 (hybrid) spreads 60% of ``cost_hybrid_ncu``
    over ``duration_hybrid_q`` quarters ending at ``milestone``; stage 2 (pure
    PQC) books the remaining 40% at quarter ``milestone + vendor_readiness_lag_q``.
    """
    loads: dict[int, dict[str, float]] = {}

    def _add(q: int, cost: float, work: float, window: float) -> None:
        slot = loads.setdefault(int(q), {"quarter": int(q), "cost": 0.0, "work": 0.0, "window": 0.0})
        slot["cost"] += cost
        slot["work"] += work
        slot["window"] += window

    if route == "D":
        L = int(asset["duration_direct_q"])
        start = int(milestone) - L + 1
        if start < 0:
            raise ValueError(f"milestone {milestone} precedes start for asset {asset['asset_id']}")
        c = float(asset["cost_direct_ncu"])
        ev = float(asset["evidence_work_pw"])
        rto = float(asset["rto_minutes"])
        for q in range(start, int(milestone) + 1):
            _add(q, c / L, (c + ev) / L, rto / L)
    elif route == "H":
        L = int(asset["duration_hybrid_q"])
        start = int(milestone) - L + 1
        if start < 0:
            raise ValueError(f"milestone {milestone} precedes start for asset {asset['asset_id']}")
        c_total = float(asset["cost_hybrid_ncu"])
        c1 = HYBRID_STAGE1_COST_SHARE * c_total
        c2 = c_total - c1
        ev = float(asset["evidence_work_pw"])
        rto = float(asset["rto_hybrid_minutes"])
        for q in range(start, int(milestone) + 1):
            _add(q, c1 / L, (c1 + ev) / L, rto / L)
        final_q = hybrid_final_quarter(asset, milestone)
        _add(final_q, c2, c2, 0.0)
    else:
        raise ValueError(f"unknown route: {route!r}")

    return [loads[q] for q in sorted(loads)]


# ---------------------------------------------------------------------------
# Resource usage & constraint checkers
# ---------------------------------------------------------------------------
def _quarterly_caps(cfg: dict[str, Any], T: int = HORIZON_QUARTERS) -> dict[str, list[float]]:
    return {
        "budget": [float(cfg["budget_total_ncu"]) / T] * T,
        "workforce": [float(cfg["workforce_fte_quarters"]) * 12.0] * T,  # 1 FTE-quarter = 12 pw
        "window": [float(cfg["change_window_minutes"])] * T,
    }


def plan_resource_usage(
    cbom: list[dict[str, Any]],
    schedule: dict[str, dict[str, Any] | None],
    T: int = HORIZON_QUARTERS,
) -> dict[str, list[float]]:
    """Recompute quarterly budget / workforce / change-window usage from a plan."""
    budget = [0.0] * T
    work = [0.0] * T
    window = [0.0] * T
    by_id = {a["asset_id"]: a for a in cbom}
    for aid, entry in (schedule or {}).items():
        if not entry:
            continue
        asset = by_id[aid]
        for load in route_quarter_loads(asset, entry["route"], int(entry["milestone"])):
            q = int(load["quarter"])
            if q < 0 or q >= T:
                raise ValueError(f"quarter {q} out of horizon for asset {aid}")
            budget[q] += load["cost"]
            work[q] += load["work"]
            window[q] += load["window"]
    return {"budget": budget, "workforce": work, "window": window}


def check_budget(
    cbom: list[dict[str, Any]],
    schedule: dict[str, dict[str, Any] | None],
    cfg: dict[str, Any],
    T: int = HORIZON_QUARTERS,
) -> dict[str, Any]:
    usage = plan_resource_usage(cbom, schedule, T)["budget"]
    caps = _quarterly_caps(cfg, T)["budget"]
    violations = [
        {"quarter": q, "used": usage[q], "capacity": caps[q]}
        for q in range(T)
        if usage[q] > caps[q] + CAPACITY_EPS
    ]
    total = float(sum(usage))
    return {
        "violations": violations,
        "budget_total_ncu": float(cfg["budget_total_ncu"]),
        "budget_used_ncu": round(total, 6),
        "budget_utilization": round(total / float(cfg["budget_total_ncu"]), 6),
        "max_quarter_budget_utilization": round(max(usage) / caps[0], 6) if caps[0] > 0 else 0.0,
        "quarterly_violation_count": len(violations),
    }


def check_workforce(
    cbom: list[dict[str, Any]],
    schedule: dict[str, dict[str, Any] | None],
    cfg: dict[str, Any],
    T: int = HORIZON_QUARTERS,
) -> dict[str, Any]:
    usage = plan_resource_usage(cbom, schedule, T)["workforce"]
    caps = _quarterly_caps(cfg, T)["workforce"]
    violations = [
        {"quarter": q, "used": usage[q], "capacity": caps[q]}
        for q in range(T)
        if usage[q] > caps[q] + CAPACITY_EPS
    ]
    total = float(sum(usage))
    capacity = float(sum(caps))
    return {
        "violations": violations,
        "workforce_capacity_pw": round(capacity, 6),
        "workforce_used_pw": round(total, 6),
        "workforce_utilization": round(total / capacity, 6) if capacity > 0 else 0.0,
        "max_quarter_workforce_utilization": round(max(usage) / caps[0], 6) if caps[0] > 0 else 0.0,
        "quarterly_violation_count": len(violations),
    }


def check_change_window(
    cbom: list[dict[str, Any]],
    schedule: dict[str, dict[str, Any] | None],
    cfg: dict[str, Any],
    T: int = HORIZON_QUARTERS,
) -> dict[str, Any]:
    usage = plan_resource_usage(cbom, schedule, T)["window"]
    caps = _quarterly_caps(cfg, T)["window"]
    violations = [
        {"quarter": q, "used": usage[q], "capacity": caps[q]}
        for q in range(T)
        if usage[q] > caps[q] + CAPACITY_EPS
    ]
    return {
        "violations": violations,
        "change_window_capacity_minutes": round(float(sum(caps)), 6),
        "change_window_used_minutes": round(float(sum(usage)), 6),
        "max_quarter_change_window_utilization": round(max(usage) / caps[0], 6) if caps[0] > 0 else 0.0,
        "quarterly_violation_count": len(violations),
    }


def check_rto(
    cbom: list[dict[str, Any]],
    schedule: dict[str, dict[str, Any] | None],
) -> dict[str, Any]:
    """Per-asset RTO cap checker.

    * ``violations``: scheduled assets whose chosen route downtime exceeds cap.
    * ``rto_violation_minutes``: total excess minutes above cap.
    * ``rto_blocked_assets``: transition-required assets for which NO route
      satisfies the cap (structural, independent of the schedule).
    """
    by_id = {a["asset_id"]: a for a in cbom}
    violations: list[str] = []
    excess = 0.0
    for aid, entry in (schedule or {}).items():
        if not entry:
            continue
        asset = by_id[aid]
        rto = float(asset["rto_minutes"]) if entry["route"] == "D" else float(asset["rto_hybrid_minutes"])
        cap = float(asset["rto_cap_minutes"])
        if rto > cap + CAPACITY_EPS:
            violations.append(aid)
            excess += rto - cap
    blocked = [
        a["asset_id"]
        for a in cbom
        if a["transition_required"] and min(float(a["rto_minutes"]), float(a["rto_hybrid_minutes"])) > float(a["rto_cap_minutes"]) + CAPACITY_EPS
    ]
    return {
        "violations": violations,
        "rto_violation_minutes": round(excess, 6),
        "rto_blocked_assets": len(blocked),
        "rto_blocked_ids": blocked,
    }


def check_precedence(
    cbom: list[dict[str, Any]],
    schedule: dict[str, dict[str, Any] | None],
) -> dict[str, Any]:
    """Precedence checker: a scheduled child must start at/after every scheduled parent's milestone.

    Edges whose parent does not require a transition are treated as already satisfied.
    """
    by_id = {a["asset_id"]: a for a in cbom}
    tr_ids = {a["asset_id"] for a in cbom if a["transition_required"]}
    violations: list[dict[str, Any]] = []
    for a in cbom:
        aid = a["asset_id"]
        entry = (schedule or {}).get(aid)
        if not entry:
            continue
        start = route_start_quarter(a, entry["route"], int(entry["milestone"]))
        for pid in a["dependency_parents"]:
            if pid not in tr_ids:
                continue
            p_entry = (schedule or {}).get(pid)
            if not p_entry:
                violations.append({"asset_id": aid, "parent_id": pid, "reason": "parent_unscheduled"})
                continue
            if start < int(p_entry["milestone"]):
                violations.append({
                    "asset_id": aid, "parent_id": pid, "reason": "child_starts_before_parent_milestone",
                    "child_start": start, "parent_milestone": int(p_entry["milestone"]),
                })
    return {"violations": violations, "violation_count": len(violations)}


def check_deadlines(
    cbom: list[dict[str, Any]],
    schedule: dict[str, dict[str, Any] | None],
) -> dict[str, Any]:
    """Tier deadline compliance measured on the quantum-safe milestone quarter."""
    met = 0
    missed = 0
    tier1_total = 0
    tier1_met = 0
    per_tier: dict[str, dict[str, int]] = {t: {"total": 0, "met": 0} for t in ("T1", "T2", "T3")}
    for a in cbom:
        if not a["transition_required"]:
            continue
        aid = a["asset_id"]
        per_tier[a["tier"]]["total"] += 1
        if a["tier"] == "T1":
            tier1_total += 1
        entry = (schedule or {}).get(aid)
        ok = bool(entry) and int(entry["milestone"]) <= int(a["deadline_quarter"])
        if ok:
            met += 1
            per_tier[a["tier"]]["met"] += 1
            if a["tier"] == "T1":
                tier1_met += 1
        else:
            missed += 1
    total = met + missed
    return {
        "deadline_met": met,
        "deadline_missed": missed,
        "deadline_compliance_rate": round(met / total, 6) if total else 0.0,
        "tier1_met": tier1_met,
        "tier1_total": tier1_total,
        "tier1_compliance_rate": round(tier1_met / tier1_total, 6) if tier1_total else 0.0,
        "per_tier_compliance": {
            t: round(v["met"] / v["total"], 6) if v["total"] else 0.0 for t, v in per_tier.items()
        },
    }


# ---------------------------------------------------------------------------
# Risk and evidence metrics
# ---------------------------------------------------------------------------
def compute_rhey(
    cbom: list[dict[str, Any]],
    schedule: dict[str, dict[str, Any] | None],
    params: dict[str, Any] | None = None,
) -> dict[str, float]:
    """Residual HNDL Exposure-Years (weighted) + unweighted asset-years + normaliser."""
    p = default_params()
    if params:
        p.update(params)
    T = int(p["horizon_quarters"])
    delta = float(p["delta_years"])
    F = quantum_curve(p)

    rhey_w = 0.0
    rhey_unweighted = 0.0
    rhey_no_action = 0.0
    schedule = schedule or {}

    for a in cbom:
        if not a["transition_required"]:
            continue
        aid = a["asset_id"]
        entry = schedule.get(aid)
        w_c = float(a["w_conf"])
        w_s = float(a["w_sig"])
        if entry is None:
            zc = np.zeros(T, dtype=float)
            zs = np.zeros(T, dtype=float)
            m = None
        else:
            m = int(entry["milestone"])
            f = int(entry["final"]) if entry.get("final") is not None else (
                m if entry["route"] == "D" else hybrid_final_quarter(a, m)
            )
            zc = (np.arange(T) >= m).astype(float)
            zs = (np.arange(T) >= f).astype(float)
        cur = F * (1.0 - zc) * w_c + F * (1.0 - zs) * w_s
        no_action = F * (w_c + w_s)
        rhey_w += float(np.sum(cur)) * delta
        rhey_no_action += float(np.sum(no_action)) * delta
        if m is None:
            rhey_unweighted += float(T) * delta
        else:
            rhey_unweighted += float(np.sum(np.arange(T) < m)) * delta

    rhey_w = round(rhey_w, 6)
    rhey_no_action = round(rhey_no_action, 6)
    rhey_unweighted = round(rhey_unweighted, 6)
    return {
        "rhey_weighted": rhey_w,
        "rhey_unweighted": rhey_unweighted,
        "rhey_no_action": rhey_no_action,
        "rhey_normalized": round(rhey_w / rhey_no_action, 6) if rhey_no_action > 0 else 0.0,
    }


def asset_aec(asset: dict[str, Any], schedule: dict[str, dict[str, Any] | None]) -> float:
    """AEC_i: 1.0 once transitioned (all required evidence valid), else initial AEC."""
    if asset["transition_required"] and (schedule or {}).get(asset["asset_id"]) is not None:
        return 1.0
    return float(asset["initial_aec"])


def compute_evidence_metrics(
    cbom: list[dict[str, Any]],
    schedule: dict[str, dict[str, Any] | None],
) -> dict[str, Any]:
    """AEC mean, tier-weighted CRS and evidence-gate pass rate."""
    total_w = 0.0
    wsum = 0.0
    aecs: list[float] = []
    tr_aecs: list[float] = []
    gate_pass = 0
    n_tr = 0
    for a in cbom:
        aec = asset_aec(a, schedule)
        aecs.append(aec)
        w = TIER_WEIGHTS[a["tier"]]
        total_w += w
        wsum += w * aec
        if a["transition_required"]:
            n_tr += 1
            tr_aecs.append(aec)
            if aec >= 1.0 - 1e-9:
                gate_pass += 1
    return {
        "crs": round(wsum / total_w, 6) if total_w else 0.0,
        "aec_mean": round(sum(aecs) / len(aecs), 6) if aecs else 0.0,
        "aec_mean_transition_required": round(sum(tr_aecs) / len(tr_aecs), 6) if tr_aecs else 0.0,
        "evidence_gate_pass_rate": round(gate_pass / n_tr, 6) if n_tr else 0.0,
    }


# ---------------------------------------------------------------------------
# Full plan evaluation
# ---------------------------------------------------------------------------
def evaluate_plan(
    cbom: list[dict[str, Any]],
    schedule: dict[str, dict[str, Any] | None],
    cfg: dict[str, Any],
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute the complete metric row for one (archetype, seed, policy) plan."""
    schedule = schedule or {}
    tr = [a for a in cbom if a["transition_required"]]
    n_tr = len(tr)
    n_trans = sum(1 for a in tr if schedule.get(a["asset_id"]) is not None)
    hybrid = sum(1 for a in tr if (schedule.get(a["asset_id"]) or {}).get("route") == "H")

    rhey = compute_rhey(cbom, schedule, params)
    ev = compute_evidence_metrics(cbom, schedule)
    bud = check_budget(cbom, schedule, cfg)
    wf = check_workforce(cbom, schedule, cfg)
    win = check_change_window(cbom, schedule, cfg)
    rto = check_rto(cbom, schedule)
    prec = check_precedence(cbom, schedule)
    dl = check_deadlines(cbom, schedule)

    row: dict[str, Any] = {
        "n_assets": len(cbom),
        "n_transition_required": n_tr,
        "n_transitioned": n_trans,
        "n_unscheduled": n_tr - n_trans,
        "transition_rate": round(n_trans / n_tr, 6) if n_tr else 0.0,
        **rhey,
        "rhey_reduction_vs_no_action": round(1.0 - rhey["rhey_normalized"], 6),
        **ev,
        "budget_total_ncu": bud["budget_total_ncu"],
        "budget_used_ncu": bud["budget_used_ncu"],
        "budget_utilization": bud["budget_utilization"],
        "max_quarter_budget_utilization": bud["max_quarter_budget_utilization"],
        "workforce_capacity_pw": wf["workforce_capacity_pw"],
        "workforce_used_pw": wf["workforce_used_pw"],
        "workforce_utilization": wf["workforce_utilization"],
        "max_quarter_workforce_utilization": wf["max_quarter_workforce_utilization"],
        "max_quarter_change_window_utilization": win["max_quarter_change_window_utilization"],
        "budget_violations": bud["quarterly_violation_count"],
        "workforce_violations": wf["quarterly_violation_count"],
        "change_window_violations": win["quarterly_violation_count"],
        "rto_violations": len(rto["violations"]),
        "rto_violation_minutes": rto["rto_violation_minutes"],
        "rto_blocked_assets": rto["rto_blocked_assets"],
        "precedence_violations": prec["violation_count"],
        "hybrid_adopted": hybrid,
        "hybrid_share": round(hybrid / n_trans, 6) if n_trans else 0.0,
        "deadline_met": dl["deadline_met"],
        "deadline_missed": dl["deadline_missed"],
        "deadline_compliance_rate": dl["deadline_compliance_rate"],
        "tier1_met": dl["tier1_met"],
        "tier1_total": dl["tier1_total"],
        "tier1_compliance_rate": dl["tier1_compliance_rate"],
        "tier2_compliance_rate": dl["per_tier_compliance"]["T2"],
        "tier3_compliance_rate": dl["per_tier_compliance"]["T3"],
    }
    return row
