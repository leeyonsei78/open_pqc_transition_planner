"""Baseline transition policies sharing one constraint-enforcing simulator (Phase 0).

Policies (fixed names, ``docs/PREREGISTRATION.md`` §5):
    deadline_first        earliest tier deadline first (tie: tier, criticality)
    mosca_only            smallest Mosca margin X + Y - Z first
    criticality_first     business criticality (1..5) first
    greedy_rhey_per_cost  static no-action HNDL exposure per direct-route NCU, descending
    hybrid_first_all      deadline-first order, but route fixed to hybrid-first (H)
                          wherever feasible; direct (D) only as fallback

All policies share the list-scheduling simulator below.  Hard constraints are
enforced identically for every policy:

    * quarterly budget        B_q = budget_total_ncu / T
    * quarterly workforce     K_q = workforce_fte_quarters * 12 person-weeks
    * quarterly change window R_q = change_window_minutes (downtime minutes)
    * precedence              child start quarter >= max parent milestone quarter;
                              a child of an unscheduled parent is unscheduled
                              (``precedence_blocked``)
    * per-asset RTO cap       route feasible only if route downtime <= rto_cap_minutes
    * horizon                 milestone <= T-1; hybrid final quarter
                              (milestone + vendor_readiness_lag_q) <= T-1

Deadlines are *measured*, not enforced (soft): a late asset is still scheduled
and counted as a deadline miss.

Route preference of the four ordering baselines is ``["D", "H"]``: direct
transition is preferred and hybrid-first is used only when the direct route
is infeasible (RTO cap violated or not schedulable within the horizon).
``hybrid_first_all`` uses ``["H", "D"]``.

Every policy schedules each asset at the *earliest feasible quarter* given the
resources still available.
"""

from __future__ import annotations

import heapq
from collections import defaultdict
from typing import Any

import numpy as np

from .metrics import CAPACITY_EPS, default_params, quantum_curve, route_quarter_loads

POLICY_NAMES = [
    "deadline_first",
    "mosca_only",
    "criticality_first",
    "greedy_rhey_per_cost",
    "hybrid_first_all",
]

POLICY_ROUTE_PREFERENCE = {
    "deadline_first": ["D", "H"],
    "mosca_only": ["D", "H"],
    "criticality_first": ["D", "H"],
    "greedy_rhey_per_cost": ["D", "H"],
    "hybrid_first_all": ["H", "D"],
}

TIER_RANK = {"T1": 0, "T2": 1, "T3": 2}


def build_orders(cbom: list[dict[str, Any]], params: dict[str, Any] | None = None) -> dict[str, list[str]]:
    """Return the priority order (list of asset_ids) for each baseline policy."""
    p = default_params()
    if params:
        p.update(params)
    F = quantum_curve(p)
    sum_exposure = float(np.sum(F)) * float(p["delta_years"])
    z_years = float(p["quantum_z"])
    tr = [a for a in cbom if a["transition_required"]]

    def deadline_first(a: dict[str, Any]):
        return (int(a["deadline_quarter"]), TIER_RANK[a["tier"]], -int(a["business_criticality"]), a["asset_id"])

    def mosca_only(a: dict[str, Any]):
        margin = float(a["confidentiality_shelf_life_years"]) + 0.25 * int(a["duration_direct_q"]) - z_years
        return (margin, int(a["deadline_quarter"]), a["asset_id"])

    def criticality_first(a: dict[str, Any]):
        return (
            -int(a["business_criticality"]),
            TIER_RANK[a["tier"]],
            int(a["deadline_quarter"]),
            -(float(a["w_conf"]) + float(a["w_sig"])),
            a["asset_id"],
        )

    def greedy_rhey_per_cost(a: dict[str, Any]):
        risk_value = sum_exposure * (float(a["w_conf"]) + float(a["w_sig"]))
        ratio = risk_value / max(float(a["cost_direct_ncu"]), 1e-9)
        return (-ratio, a["asset_id"])

    orders = {
        "deadline_first": sorted(tr, key=deadline_first),
        "mosca_only": sorted(tr, key=mosca_only),
        "criticality_first": sorted(tr, key=criticality_first),
        "greedy_rhey_per_cost": sorted(tr, key=greedy_rhey_per_cost),
        "hybrid_first_all": sorted(tr, key=deadline_first),
    }
    return {name: [a["asset_id"] for a in seq] for name, seq in orders.items()}


def simulate(
    cbom: list[dict[str, Any]],
    cfg: dict[str, Any],
    policy: str,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run one baseline policy under the common constraint-enforcing simulator.

    Returns ``{"policy", "schedule", "unscheduled", "order"}`` where
    ``schedule[asset_id] = {route, start, milestone, final, ...}`` and
    ``unscheduled[asset_id] = reason`` in
    ``{"rto_cap", "precedence_blocked", "capacity_or_horizon"}``.
    """
    if policy not in POLICY_NAMES:
        raise ValueError(f"unknown policy: {policy!r}")
    p = default_params()
    if params:
        p.update(params)
    T = int(p["horizon_quarters"])

    tr_assets = [a for a in cbom if a["transition_required"]]
    by_id = {a["asset_id"]: a for a in tr_assets}
    tr_ids = set(by_id)
    parents = {
        a["asset_id"]: [pid for pid in a["dependency_parents"] if pid in tr_ids]
        for a in tr_assets
    }
    children: dict[str, list[str]] = defaultdict(list)
    for aid, plist in parents.items():
        for pid in plist:
            children[pid].append(aid)

    order = build_orders(cbom, p)[policy]
    rank = {aid: i for i, aid in enumerate(order)}
    route_pref = POLICY_ROUTE_PREFERENCE[policy]

    caps = {
        "budget": [float(cfg["budget_total_ncu"]) / T] * T,
        "workforce": [float(cfg["workforce_fte_quarters"]) * 12.0] * T,
        "window": [float(cfg["change_window_minutes"])] * T,
    }
    used = {"budget": [0.0] * T, "workforce": [0.0] * T, "window": [0.0] * T}

    def find_candidate(asset: dict[str, Any], route: str, s_min: int):
        rto = float(asset["rto_minutes"]) if route == "D" else float(asset["rto_hybrid_minutes"])
        if rto > float(asset["rto_cap_minutes"]) + CAPACITY_EPS:
            return None, "rto_cap"
        L = int(asset["duration_direct_q"]) if route == "D" else int(asset["duration_hybrid_q"])
        lag = int(asset["vendor_readiness_lag_q"]) if route == "H" else 0
        m_first = int(s_min) + L - 1
        m_last = T - 1 - lag
        if m_first > m_last:
            return None, "capacity_or_horizon"
        for m in range(m_first, m_last + 1):
            loads = route_quarter_loads(asset, route, m)
            ok = True
            for load in loads:
                q = load["quarter"]
                if used["budget"][q] + load["cost"] > caps["budget"][q] + CAPACITY_EPS:
                    ok = False
                    break
                if used["workforce"][q] + load["work"] > caps["workforce"][q] + CAPACITY_EPS:
                    ok = False
                    break
                if used["window"][q] + load["window"] > caps["window"][q] + CAPACITY_EPS:
                    ok = False
                    break
            if ok:
                return (m, loads), None
        return None, "capacity_or_horizon"

    indeg = {aid: len(parents[aid]) for aid in tr_ids}
    heap: list[tuple[int, str]] = [(rank[aid], aid) for aid in tr_ids if indeg[aid] == 0]
    heapq.heapify(heap)

    schedule: dict[str, dict[str, Any]] = {}
    unscheduled: dict[str, str] = {}

    while heap:
        _, aid = heapq.heappop(heap)
        asset = by_id[aid]

        if any(pid in unscheduled for pid in parents[aid]):
            unscheduled[aid] = "precedence_blocked"
        else:
            s_min = max([int(schedule[pid]["milestone"]) for pid in parents[aid]] or [0])
            chosen = None
            reasons: dict[str, str] = {}
            for route in route_pref:
                cand, reason = find_candidate(asset, route, s_min)
                if cand is not None:
                    chosen = (route, cand[0], cand[1])
                    break
                reasons[route] = reason
            if chosen is None:
                if reasons and all(r == "rto_cap" for r in reasons.values()):
                    unscheduled[aid] = "rto_cap"
                else:
                    unscheduled[aid] = "capacity_or_horizon"
            else:
                route, milestone, loads = chosen
                for load in loads:
                    q = load["quarter"]
                    used["budget"][q] += load["cost"]
                    used["workforce"][q] += load["work"]
                    used["window"][q] += load["window"]
                L = int(asset["duration_direct_q"]) if route == "D" else int(asset["duration_hybrid_q"])
                final_q = milestone if route == "D" else milestone + int(asset["vendor_readiness_lag_q"])
                schedule[aid] = {
                    "route": route,
                    "start": milestone - L + 1,
                    "milestone": milestone,
                    "final": final_q,
                    "cost_total": float(asset["cost_direct_ncu"] if route == "D" else asset["cost_hybrid_ncu"]),
                    "evidence_work_pw": float(asset["evidence_work_pw"]),
                }

        for ch in children.get(aid, []):
            indeg[ch] -= 1
            if indeg[ch] == 0:
                heapq.heappush(heap, (rank[ch], ch))

    return {
        "policy": policy,
        "schedule": schedule,
        "unscheduled": unscheduled,
        "order": order,
    }


def unscheduled_breakdown(result: dict[str, Any]) -> dict[str, int]:
    """Counts of unscheduled reasons: rto_cap / precedence_blocked / capacity_or_horizon."""
    out = {"rto_cap": 0, "precedence_blocked": 0, "capacity_or_horizon": 0}
    for reason in result.get("unscheduled", {}).values():
        out[reason] = out.get(reason, 0) + 1
    return out
