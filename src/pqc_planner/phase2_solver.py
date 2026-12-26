"""Phase 2 solver layer: LP-guided restricted-option MIP matheuristic + LNS.

The Phase 1 MILP (`model_milp.build_milp_problem`) enumerates, for every
transition-required asset, all feasible (route, milestone) options over the
36-quarter horizon.  At full archetype scale (bank 2,000 assets) that model
has ~89,000 binary option variables and ~55,000 rows (after dropping the
auxiliary evidence variables, which carry no decision).  The exact HiGHS MIP
was tractable in this container only up to ~800 assets at a 30 s limit (see
`docs/DEVIATIONS.md`, Phase 2), so the full-scale Phase 2 runs use an honest,
reproducible **LP-guided restricted-option matheuristic**:

1. **LP relaxation** of the full model (`integrality = 0`, bounds [0,1]) with
   HiGHS (`scipy.optimize.linprog`).  Its objective defines the valid lower
   bound ``RHEY_LP`` (the same bound reported in Phase 1).
2. **Candidate pool per asset**: all options with LP value ``x* > 1e-7`` plus
   the ``K`` options with the smallest LP reduced cost ``c_j - y^T A_j``
   (near-tie options).  The LP is typically near-integral (most assets have a
   single ``x* = 1`` option), so the pool is small (3-5 options per asset).
3. **Restricted MIP**: the same rows/constraints, restricted to the candidate
   columns, solved with HiGHS (`scipy.optimize.milp`, time limit).
4. **Fix-and-optimize LNS**: repeatedly free a deterministic random subset of
   assets (default 10 %), fix the rest to the incumbent, re-solve the
   restricted MIP with a short time limit, accept strict improvements, stop
   after ``lns_patience`` non-improving rounds.

Every returned plan is feasible for the *full* model: the restricted model is
a column sub-set of the full model with identical rows, and the plan is
re-checked with the frozen Phase 0 `metrics.py` checkers (budget, workforce,
change window, RTO, precedence = 0 violations; deadlines enforced hard by
option generation).

Recording conventions (transparency)
------------------------------------
* ``solver_mode = "matheuristic"`` for the LP-guided restricted-option + LNS
  runs; ``"exact_milp"`` for full-option HiGHS runs (`solve_exact_milp`).
* ``rhey_lower_bound`` is the LP relaxation bound ``RHEY_LP`` (valid for the
  full model).  ``rhey_gap_vs_bound = (RHEY - RHEY_LP) / RHEY``.
* ``rmip_gap`` is the MIP gap reported by HiGHS **for the restricted
  sub-problem** -- it is NOT a bound on the full model; it is recorded for
  completeness only.

All instances are synthetic (``synthetic: true``); no real-institution or
personal data is used.
"""

from __future__ import annotations

import gc
import time
from dataclasses import dataclass, replace
from typing import Any

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp

from .baselines import simulate
from .metrics import default_params, evaluate_plan, quantum_curve
from .model_milp import (
    STATUS_NAMES,
    build_milp_problem,
    evaluate_milp_plan,
    schedule_from_solution,
    solve_milp,
)

SOLVER_MODE_MATHEURISTIC = "matheuristic"
SOLVER_MODE_EXACT = "exact_milp"
SOLVER_MODE_BASELINE = "baseline_simulator"


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class SolverSettings:
    """Deterministic settings of the LP-guided matheuristic."""

    K: int = 3                    # extra candidate options beyond LP support
    lp_tl: float = 150.0
    rmip_tl: float = 12.0
    rmip_gap: float = 0.01
    lns_max_rounds: int = 20
    lns_tl: float = 3.0
    lns_gap: float = 0.002
    lns_frac: float = 0.10
    lns_patience: int = 6
    lns_seed: int = 12345

    def as_dict(self) -> dict[str, Any]:
        return {f: getattr(self, f) for f in self.__dataclass_fields__}


# Per-archetype defaults (larger archetypes get slightly longer RMIP limits).
DEFAULT_SETTINGS: dict[str, SolverSettings] = {
    "fintech": SolverSettings(K=3, rmip_tl=8.0, lns_max_rounds=20, lns_tl=2.0, lns_frac=0.12, lns_patience=6),
    "public_agency": SolverSettings(K=3, rmip_tl=10.0, lns_max_rounds=20, lns_tl=2.0, lns_frac=0.12, lns_patience=6),
    "insurer": SolverSettings(K=3, rmip_tl=12.0, lns_max_rounds=20, lns_tl=3.0, lns_frac=0.10, lns_patience=6),
    "bank": SolverSettings(K=3, rmip_tl=15.0, lns_max_rounds=25, lns_tl=3.0, lns_frac=0.10, lns_patience=6),
    "combined": SolverSettings(K=3, rmip_tl=20.0, lns_max_rounds=15, lns_tl=5.0, lns_frac=0.05, lns_patience=5),
}

# A shorter configuration used for the large auxiliary sweeps (E2 ablations,
# E6 profiles, E7 evidence, E3 oracle/threshold sweeps): shorter RMIP time
# and fewer LNS rounds.  Recorded in the meta as "fast".
FAST_SETTINGS: dict[str, SolverSettings] = {
    "fintech": SolverSettings(K=3, rmip_tl=5.0, lns_max_rounds=12, lns_tl=1.5, lns_frac=0.12, lns_patience=4),
    "public_agency": SolverSettings(K=3, rmip_tl=6.0, lns_max_rounds=12, lns_tl=1.5, lns_frac=0.12, lns_patience=4),
    "insurer": SolverSettings(K=3, rmip_tl=8.0, lns_max_rounds=12, lns_tl=2.0, lns_frac=0.10, lns_patience=4),
    "bank": SolverSettings(K=3, rmip_tl=10.0, lns_max_rounds=15, lns_tl=2.0, lns_frac=0.10, lns_patience=4),
    "combined": SolverSettings(K=3, rmip_tl=15.0, lns_max_rounds=10, lns_tl=4.0, lns_frac=0.05, lns_patience=3),
}


def settings_for(archetype: str, fast: bool = False, **overrides: Any) -> SolverSettings:
    table = FAST_SETTINGS if fast else DEFAULT_SETTINGS
    base = table.get(archetype, SolverSettings())
    if overrides:
        allowed = set(SolverSettings.__dataclass_fields__)
        bad = set(overrides) - allowed
        if bad:
            raise KeyError(f"unknown SolverSettings fields: {sorted(bad)}")
        base = replace(base, **overrides)
    return base


# ---------------------------------------------------------------------------
# LP relaxation + reduced costs
# ---------------------------------------------------------------------------
def lp_reduced_costs(prob, marginals: np.ndarray) -> np.ndarray:
    """Reduced costs ``rc_j = c_j - y^T A_j`` for the option columns (x)."""
    n_x = prob.n_x
    rc = prob.c[:n_x] - prob.A[:, :n_x].T.dot(marginals)
    return np.asarray(rc, dtype=float).ravel()


def solve_lp_relaxation(prob, time_limit: float = 150.0) -> dict[str, Any]:
    """Solve the LP relaxation of a compact (evidence-vars-free) problem.

    The objective vector is divided by ``obj_scale = max|c|`` before the solve
    and the objective value is rescaled afterwards; this is a pure numerical
    scaling (needed for extreme quantum-timeline scenarios where every credit
    coefficient is ~1e-9) and leaves the optimum unchanged.
    """
    if np.isfinite(prob.lo).any():  # pragma: no cover - compact models have only <= rows
        raise ValueError("LP relaxation expects only upper-bounded rows (lo = -inf)")
    obj_scale = float(np.max(np.abs(prob.c))) if prob.c.size else 1.0
    if not np.isfinite(obj_scale) or obj_scale <= 1e-12:
        obj_scale = 1.0
    c_s = prob.c / obj_scale
    t0 = time.perf_counter()
    res = linprog(
        c_s,
        A_ub=prob.A,
        b_ub=prob.hi,
        bounds=(0.0, 1.0),
        method="highs",
        options={"time_limit": float(time_limit)},
    )
    rt = time.perf_counter() - t0
    if int(res.status) != 0 or res.x is None:  # pragma: no cover
        raise RuntimeError(f"LP relaxation failed: status={res.status} msg={res.message}")
    x = np.asarray(res.x, dtype=float)
    marginals = np.asarray(res.ineqlin.marginals, dtype=float)
    rc_scaled = np.asarray(prob.c[:prob.n_x] / obj_scale - prob.A[:, :prob.n_x].T.dot(marginals), dtype=float).ravel()
    lp_obj = float(res.fun) * obj_scale
    lp_rhey = float(prob.rhey_no_action + lp_obj)
    return {
        "lp_status": "optimal",
        "lp_objective": lp_obj,
        "lp_bound_rhey": lp_rhey,
        "lp_bound_rhey_normalized": lp_rhey / prob.rhey_no_action if prob.rhey_no_action > 0 else 0.0,
        "lp_runtime_s": float(rt),
        "obj_scale": obj_scale,
        "x": x,
        "rc": rc_scaled,
    }


def select_candidate_columns(prob, x_lp: np.ndarray, rc: np.ndarray, k_candidates: int,
                             lp_support_tol: float = 1e-7) -> list[int]:
    """Per-asset candidate columns: LP support + smallest reduced cost options."""
    by_asset: dict[str, list[int]] = {}
    for j in range(prob.n_x):
        by_asset.setdefault(prob.var_asset[j], []).append(j)
    keep: list[int] = []
    for aid in sorted(by_asset):
        cols = by_asset[aid]
        sup = [j for j in cols if x_lp[j] > lp_support_tol]
        rest = [j for j in cols if x_lp[j] <= lp_support_tol]
        rest.sort(key=lambda j: (float(rc[j]), int(j)))
        need = max(0, int(k_candidates) - len(sup))
        keep.extend(sup + rest[:need])
    keep.sort()
    return keep


# ---------------------------------------------------------------------------
# Evaluation helpers
# ---------------------------------------------------------------------------
def evaluate_schedule(
    cbom: list[dict[str, Any]],
    schedule: dict[str, dict[str, Any]],
    cfg: dict[str, Any],
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Frozen-metric evaluation of a schedule (``evaluate_milp_plan``)."""
    return evaluate_milp_plan(cbom, schedule, cfg, params)


def _solver_record_from_mat(res: dict[str, Any]) -> dict[str, Any]:
    out = {
        "solver_mode": SOLVER_MODE_MATHEURISTIC,
        "algorithm": "LP-guided restricted-option MIP + fix-and-optimize LNS (HiGHS)",
        "fallback": bool(res.get("fallback", False)),
        "status_name": res.get("status_name"),
        "mip_gap": res.get("rmip_gap"),          # restricted-subproblem gap (not a full-model bound)
        "rmip_gap": res.get("rmip_gap"),
        "mip_gap_highs": res.get("rmip_gap"),
        "runtime_s": res.get("runtime_s"),
        "lp_runtime_s": res.get("lp_runtime_s"),
        "rmip_runtime_s": res.get("rmip_runtime_s"),
        "lns_runtime_s": res.get("lns_runtime_s"),
        "lns_rounds_run": res.get("lns_rounds_run"),
        "lns_improvements": res.get("lns_improvements"),
        "n_vars": res.get("n_x_full"),
        "n_x_vars": res.get("n_x_full"),
        "n_evidence_vars": 0,
        "n_constraints": res.get("n_cons_full"),
        "n_nonzeros": res.get("n_nonzeros_full"),
        "n_candidates": res.get("n_candidates"),
        "rhey_lower_bound": res.get("rhey_lower_bound"),
        "rhey_dual_lower_bound": None,
        "lp_bound_rhey": res.get("lp_bound_rhey"),
        "lp_bound_rhey_normalized": res.get("lp_bound_rhey_normalized"),
        "rhey_gap_vs_bound": res.get("rhey_gap_vs_bound"),
        "time_limit_s": res.get("rmip_tl"),
        "rmip_status": res.get("rmip_status"),
        "rmip_status_name": res.get("rmip_status_name"),
        "rmip_objective": res.get("rmip_objective"),
        "rmip_dual_bound_restricted": res.get("rmip_dual_bound"),
        "final_objective": res.get("final_objective"),
        "objective_min": res.get("final_objective"),
        "lns_max_rounds": res.get("lns_max_rounds"),
        "staffing_multiplier": res.get("staffing_multiplier"),
        "deadline_mode": res.get("deadline_mode"),
        "flags": res.get("flags"),
    }
    return out


# ---------------------------------------------------------------------------
# Matheuristic solve
# ---------------------------------------------------------------------------
def solve_lp_lns(
    cbom: list[dict[str, Any]],
    cfg: dict[str, Any],
    *,
    ablation: str = "MILP-Full",
    deadline_mode: str = "hard",
    staffing_multiplier: float = 1.0,
    params: dict[str, Any] | None = None,
    settings: SolverSettings | None = None,
    evidence_gated: set[str] | None = None,
    rng_offset: int = 0,
) -> dict[str, Any]:
    """Solve one instance with the LP-guided restricted-option matheuristic.

    Returns ``{"schedule", "solver", "settings"}``.  The caller evaluates the
    schedule with ``evaluate_schedule`` (``evaluate_milp_plan``) and, if
    required, with the Phase 0 ``metrics.evaluate_plan`` (identical for
    MILP-Full).

    ``evidence_gated`` (E7): optional set of asset_ids whose evidence bundle is
    verified on completion; assets outside the set are booked with
    ``evidence_complete = False`` (evidence debt) after the solve.  The caller
    is expected to have zeroed ``evidence_work_pw`` on non-gated assets and
    scaled the evidence work of gated assets in ``cbom`` beforehand.
    """
    st = settings or SolverSettings()
    t_start = time.perf_counter()

    # ---- compact model (no auxiliary evidence variables) -----------------
    t0 = time.perf_counter()
    prob = build_milp_problem(
        cbom, cfg, ablation=ablation, deadline_mode=deadline_mode,
        staffing_multiplier=float(staffing_multiplier), params=params,
        evidence_vars=False,
    )
    t_build = time.perf_counter() - t0
    n_x_full = int(prob.n_x)
    n_cons_full = int(prob.n_constraints)
    n_nonzeros_full = int(prob.n_nonzeros)
    rhey_no_action = float(prob.rhey_no_action)

    # ---- LP relaxation ----------------------------------------------------
    lp = solve_lp_relaxation(prob, time_limit=st.lp_tl)
    x_lp = lp["x"]
    rc = lp["rc"]
    keep = select_candidate_columns(prob, x_lp, rc, st.K)
    del x_lp, rc
    gc.collect()

    lp_bound = float(lp["lp_bound_rhey"])
    lp_bound_norm = float(lp["lp_bound_rhey_normalized"])
    lp_rt = float(lp["lp_runtime_s"])
    n_candidates = len(keep)

    # ---- restricted MIP ---------------------------------------------------
    A_r = prob.A[:, keep].tocsc()
    obj_scale = float(lp.get("obj_scale", 1.0)) or 1.0
    c_r = prob.c[keep] / obj_scale
    n_r = len(keep)
    t0 = time.perf_counter()
    res = milp(
        c=c_r,
        integrality=np.ones(n_r, dtype=int),
        bounds=Bounds(np.zeros(n_r), np.ones(n_r)),
        constraints=LinearConstraint(A_r, prob.lo, prob.hi),
        options={"time_limit": float(st.rmip_tl), "presolve": True, "mip_rel_gap": float(st.rmip_gap)},
    )
    rmip_rt = time.perf_counter() - t0
    rmip_status = int(res.status)
    rmip_status_name = STATUS_NAMES.get(rmip_status, "unknown")

    fallback = False
    if res.x is None:  # pragma: no cover - defensive fallback
        # feasible list-scheduling fallback (always feasible)
        sim = simulate(cbom, cfg, "greedy_rhey_per_cost", params)
        sched = sim["schedule"]
        for entry in sched.values():
            entry["evidence_complete"] = bool(prob.flags["evidence"])
        fallback = True
        final_obj = float("nan")
        rmip_obj = float("nan")
        rmip_dual = None
        rmip_gap = None
        lns_rounds = 0
        lns_improvements = 0
        lns_rt = 0.0
    else:
        cur_x = np.zeros(n_r, dtype=float)
        cur_x[np.asarray(res.x) > 0.5] = 1.0
        rmip_obj = float(res.fun) * obj_scale
        cur_obj = float(res.fun)  # scaled units during LNS
        rmip_dual = float(res.mip_dual_bound) * obj_scale if getattr(res, "mip_dual_bound", None) is not None else None
        rmip_gap = float(res.mip_gap) if getattr(res, "mip_gap", None) is not None else None

        # ---- fix-and-optimize LNS ---------------------------------------
        asset_pos: dict[str, list[int]] = {}
        for pos, j in enumerate(keep):
            asset_pos.setdefault(prob.var_asset[j], []).append(pos)
        assets = sorted(asset_pos)
        rng = np.random.default_rng(int(st.lns_seed) + int(rng_offset))
        lns_rounds = 0
        lns_improvements = 0
        no_improve = 0
        t_lns = time.perf_counter()
        for _r in range(int(st.lns_max_rounds)):
            if no_improve >= int(st.lns_patience):
                break
            mask = rng.random(len(assets)) < float(st.lns_frac)
            free_assets = [a for a, m in zip(assets, mask) if m]
            if not free_assets:  # pragma: no cover - tiny instances
                no_improve += 1
                continue
            lb = cur_x.copy()
            ub = cur_x.copy()
            for a in free_assets:
                for pos in asset_pos[a]:
                    lb[pos] = 0.0
                    ub[pos] = 1.0
            rr = milp(
                c=c_r,
                integrality=np.ones(n_r, dtype=int),
                bounds=Bounds(lb, ub),
                constraints=LinearConstraint(A_r, prob.lo, prob.hi),
                options={"time_limit": float(st.lns_tl), "presolve": True, "mip_rel_gap": float(st.lns_gap)},
            )
            lns_rounds += 1
            if rr.x is not None and rr.fun is not None and float(rr.fun) < cur_obj - 1e-9:
                cur_obj = float(rr.fun)
                cur_x = np.where(np.asarray(rr.x) > 0.5, 1.0, 0.0)
                lns_improvements += 1
                no_improve = 0
            else:
                no_improve += 1
        lns_rt = time.perf_counter() - t_lns
        final_obj = float(cur_obj) * obj_scale

        x_full = np.zeros(prob.n_vars, dtype=float)
        for pos, j in enumerate(keep):
            if cur_x[pos] > 0.5:
                x_full[j] = 1.0
        sched = schedule_from_solution(prob, cbom, x_full)
        for aid, entry in sched.items():
            if evidence_gated is not None:
                entry["evidence_complete"] = bool(aid in evidence_gated)
            else:
                entry["evidence_complete"] = bool(prob.flags["evidence"])

    runtime = time.perf_counter() - t_start
    # RHEY identity check: RHEY = RHEY_no_action + objective (when feasible)
    rhey_from_obj = rhey_no_action + final_obj if np.isfinite(final_obj) else float("nan")
    if np.isfinite(rhey_from_obj) and rhey_no_action > 0:
        gap_vs_bound = max(0.0, (rhey_from_obj - lp_bound) / rhey_from_obj) if rhey_from_obj > 0 else None
    else:
        gap_vs_bound = None

    solver = _solver_record_from_mat({
        "fallback": fallback,
        "status_name": "matheuristic" if not fallback else "fallback_greedy",
        "rmip_status": rmip_status,
        "rmip_status_name": rmip_status_name,
        "rmip_objective": rmip_obj,
        "rmip_dual_bound": rmip_dual,
        "rmip_gap": rmip_gap,
        "rmip_runtime_s": rmip_rt,
        "lns_runtime_s": lns_rt,
        "lns_rounds_run": lns_rounds,
        "lns_improvements": lns_improvements,
        "lns_max_rounds": int(st.lns_max_rounds),
        "n_x_full": n_x_full,
        "n_cons_full": n_cons_full,
        "n_nonzeros_full": n_nonzeros_full,
        "n_candidates": n_candidates,
        "rhey_lower_bound": lp_bound,
        "lp_bound_rhey": lp_bound,
        "lp_bound_rhey_normalized": lp_bound_norm,
        "lp_runtime_s": lp_rt,
        "rmip_tl": float(st.rmip_tl),
        "rhey_gap_vs_bound": gap_vs_bound,
        "final_objective": final_obj,
        "staffing_multiplier": float(staffing_multiplier),
        "deadline_mode": deadline_mode,
        "flags": dict(prob.flags),
        "runtime_s": float(runtime),
        "build_runtime_s": float(t_build),
    })
    solver["settings"] = st.as_dict()
    solver["rhey_from_objective"] = float(rhey_from_obj) if np.isfinite(rhey_from_obj) else None
    solver["rhey_no_action"] = rhey_no_action
    return {"schedule": sched, "solver": solver, "settings": st.as_dict()}


# ---------------------------------------------------------------------------
# Exact full-option MILP (for the E4 scalability comparison)
# ---------------------------------------------------------------------------
def solve_exact_milp(
    cbom: list[dict[str, Any]],
    cfg: dict[str, Any],
    *,
    ablation: str = "MILP-Full",
    deadline_mode: str = "hard",
    staffing_multiplier: float = 1.0,
    params: dict[str, Any] | None = None,
    time_limit: float = 60.0,
    lp_relaxation: bool = False,
) -> dict[str, Any]:
    """Exact HiGHS MIP on the full option set (compact, no evidence vars).

    Used in E4 to compare exact vs matheuristic at scales where the exact
    model fits the environment (500-1,200 assets).  Raises MemoryError if the
    solver cannot allocate (recorded by the caller as a scalability result).
    """
    t0 = time.perf_counter()
    prob = build_milp_problem(
        cbom, cfg, ablation=ablation, deadline_mode=deadline_mode,
        staffing_multiplier=float(staffing_multiplier), params=params,
        evidence_vars=False,
    )
    t_build = time.perf_counter() - t0
    res = solve_milp(
        cbom, cfg, ablation=ablation, deadline_mode=deadline_mode,
        staffing_multiplier=float(staffing_multiplier), params=params,
        time_limit=float(time_limit), lp_relaxation=bool(lp_relaxation),
        problem=prob,
    )
    sched = res["schedule"]
    for aid, entry in sched.items():
        entry["evidence_complete"] = bool(prob.flags["evidence"])
    solver = {
        "solver_mode": SOLVER_MODE_EXACT,
        "algorithm": "full-option time-indexed MILP (HiGHS, scipy.optimize.milp)",
        "status_name": res.get("status_name"),
        "mip_gap": res.get("mip_gap"),
        "mip_gap_highs": res.get("mip_gap_highs"),
        "runtime_s": float(res.get("runtime_s", 0.0)) + t_build,
        "build_runtime_s": float(t_build),
        "lp_runtime_s": res.get("lp_runtime_s"),
        "lns_runtime_s": None,
        "lns_rounds_run": res.get("lns_rounds", 0),
        "lns_improvements": res.get("lns_improvements", 0),
        "n_vars": res.get("n_vars"),
        "n_x_vars": res.get("n_x_vars"),
        "n_evidence_vars": res.get("n_evidence_vars", 0),
        "n_constraints": res.get("n_constraints"),
        "n_nonzeros": res.get("n_nonzeros"),
        "n_candidates": res.get("n_x_vars"),
        "rhey_lower_bound": res.get("rhey_lower_bound"),
        "rhey_dual_lower_bound": res.get("rhey_dual_lower_bound"),
        "lp_bound_rhey": res.get("lp_bound_rhey"),
        "lp_bound_rhey_normalized": res.get("lp_bound_rhey_normalized"),
        "rhey_gap_vs_bound": res.get("rhey_gap_vs_bound"),
        "time_limit_s": float(time_limit),
        "objective_min": res.get("objective_min"),
        "final_objective": res.get("objective_min"),
        "mip_dual_bound": res.get("mip_dual_bound"),
        "staffing_multiplier": float(staffing_multiplier),
        "deadline_mode": deadline_mode,
        "flags": res.get("flags"),
        "feasible": bool(res.get("feasible")),
        "node_count": res.get("node_count"),
    }
    return {"schedule": sched, "solver": solver}


# ---------------------------------------------------------------------------
# Per-asset exposure credit and priority ranking (for H3 / E3 / E5)
# ---------------------------------------------------------------------------
def clearing_credit_vector(T: int = 36, params: dict[str, Any] | None = None) -> np.ndarray:
    """``A(m) = sum_{t >= m} delta * F(t)`` for m = 0..T (``A(T) = 0``)."""
    p = default_params()
    if params:
        p.update(params)
    delta = float(p["delta_years"])
    F = quantum_curve(p)
    A = np.zeros(int(T) + 1, dtype=float)
    for m in range(int(T)):
        A[m] = float(F[m:].sum()) * delta
    return A


def asset_credits(
    cbom: list[dict[str, Any]],
    schedule: dict[str, dict[str, Any] | None],
    params: dict[str, Any] | None = None,
    T: int = 36,
) -> dict[str, float]:
    """Exposure credit cleared by each transition-required asset in a plan."""
    A = clearing_credit_vector(T, params)
    out: dict[str, float] = {}
    for a in cbom:
        if not a["transition_required"]:
            continue
        aid = a["asset_id"]
        entry = (schedule or {}).get(aid)
        if entry is None:
            out[aid] = 0.0
            continue
        m = int(entry["milestone"])
        w_c = float(a["w_conf"])
        w_s = float(a["w_sig"])
        if entry["route"] == "D":
            out[aid] = (w_c + w_s) * float(A[min(m, T)])
        else:
            f = int(entry.get("final", m + int(a["vendor_readiness_lag_q"])))
            out[aid] = w_c * float(A[min(m, T)]) + w_s * float(A[min(f, T)])
    return out


def priority_order(
    cbom: list[dict[str, Any]],
    schedule: dict[str, dict[str, Any] | None],
    params: dict[str, Any] | None = None,
    T: int = 36,
) -> list[str]:
    """Priority ranking of transition-required assets from a plan.

    Operationalisation (documented in the manuscript, H5): scheduled assets
    come first ordered by milestone quarter ascending (earlier completion =
    higher priority), ties broken by cleared exposure credit descending and
    asset_id; unscheduled assets follow ordered by their potential credit
    (transition at the earliest feasible direct milestone) descending.
    """
    credits = asset_credits(cbom, schedule, params, T)
    A = clearing_credit_vector(T, params)
    rows = []
    for a in cbom:
        if not a["transition_required"]:
            continue
        aid = a["asset_id"]
        entry = (schedule or {}).get(aid)
        if entry is not None:
            rows.append((0, int(entry["milestone"]), -credits[aid], aid))
        else:
            ld = int(a["duration_direct_q"])
            pot = (float(a["w_conf"]) + float(a["w_sig"])) * float(A[min(ld - 1, T)])
            rows.append((1, 0, -pot, aid))
    rows.sort()
    return [r[3] for r in rows]
