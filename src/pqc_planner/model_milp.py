"""Time-indexed MILP model for PQC transition portfolio planning (Phase 1).

Solver: HiGHS via ``scipy.optimize.milp`` (time limit 60 s per instance by
default).  Every record handled here is synthetic (``synthetic: true``); no
real-institution or personal data is used.

Model (see ``docs/PREREGISTRATION.md`` §2 C1 and ``docs/DEVIATIONS.md`` for
the Phase 1 modelling notes; ``docs/PROPOSITIONS.md`` P1-P4):

Sets
----
``A``      transition-required assets (``transition_required == True``)
``T``      quarters 0..T-1 (T = 36; 2027Q1 .. 2035Q4), ``delta = 0.25`` yr
``M^D_i``  feasible direct-route milestone quarters of asset ``i``
``M^H_i``  feasible hybrid-first milestone quarters of asset ``i``
``E_i``    required audit-evidence items of asset ``i`` (EV-01..EV-12 subset)
``E``      precedence edges (parent -> child) among transition-required assets

Parameters (identical semantics to ``metrics.py``)
--------------------------------------------------
For asset ``i`` with route ``r`` and milestone quarter ``m`` the per-quarter
loads ``(cost, work, window)`` in quarter ``q`` are exactly those produced by
``metrics.route_quarter_loads(asset, route, m)``:

* direct ``D``: ``cost_direct_ncu / L^D`` and ``(cost_direct_ncu + ev_i) / L^D``
  person-weeks and ``rto_minutes / L^D`` minutes over the window
  ``q = m - L^D + 1 .. m``;
* hybrid ``H``: stage 1 spreads ``0.6 * cost_hybrid_ncu`` (plus all evidence
  work ``ev_i``) and ``rto_hybrid_minutes`` over
  ``q = m - L^H + 1 .. m``; stage 2 books ``0.4 * cost_hybrid_ncu`` (cost and
  work, no window) in ``q_final = m + lag_i`` where ``lag_i`` is the vendor
  readiness lag.

Exposure clearing credit (``metrics.compute_rhey``)
---------------------------------------------------
``A(m) = sum_{t >= m} delta * F(t)`` with ``F(t) = 1 / (1 + exp(-k (year_t - Z)))``.
A direct transition at ``m`` clears confidentiality and signature exposure from
``m`` on (credit ``(w_conf + w_sig) A(m)``); a hybrid-first transition clears
confidentiality at ``m`` and signature trust only at ``m + lag_i`` (credit
``w_conf A(m) + w_sig A(m + lag_i)``).  Hence

    RHEY(plan) = RHEY_no_action - sum_i credit_i(route_i, m_i),

    RHEY_no_action = sum_i (w_conf_i + w_sig_i) * A(0),

which equals ``metrics.compute_rhey(cbom, schedule)["rhey_weighted"]`` up to
floating-point rounding.

Decision variables
------------------
``x^D_{i,m} in {0,1}``  direct transition of asset ``i`` ending (quantum-safe
                        milestone) in quarter ``m``
``x^H_{i,m} in {0,1}``  hybrid-first transition of asset ``i`` with hybrid
                        (confidentiality) milestone ``m``
``e_{i,k,t} in {0,1}``  audit-evidence variable: required evidence item
                        ``k in E_i`` of asset ``i`` is *valid at the end of
                        quarter t* (cumulative in t).  For items whose initial
                        status is already ``valid`` the variable is fixed to 1;
                        items that are ``missing`` / ``partial`` need
                        remediation work ``0.25`` / ``0.125`` person-weeks
                        (``evidence_work_pw``).  Under the evidence gate
                        ``e_{i,k,t} = C_i(t)`` where
                        ``C_i(t) = sum_{r, m <= t} x_{i,r,m}`` is the
                        "completed by t" indicator: completion may be claimed
                        only when the evidence bundle verifies.  ``e`` is
                        declared continuous in [0,1] because the equalities
                        pin it to the binary-valued ``C_i(t)`` (no redundant
                        branching); at integer solutions ``e in {0,1}``.

Constraints
-----------
(C1) assignment   ``sum_{r,m} x_{i,r,m} <= 1`` for every asset ``i``
(C2) budget       ``sum_{i,r,m} beta_{i,r,m,q} x <= B_q``  for all q
(C3) staffing     ``sum_{i,r,m} kappa_{i,r,m,q} x <= K_q * mult`` for all q
(C4) window       ``sum_{i,r,m} omega_{i,r,m,q} x <= R_q`` for all q
(C5) precedence   ``S_i(t) <= C_p(t)`` for every edge p -> i and every t, with
                  ``S_i(t) = sum_{r, m : m - L^r_i + 1 <= t} x_{i,r,m}`` the
                  "started by t" indicator.  This is exactly the Phase 0
                  checker: a scheduled child cannot start before its parent's
                  milestone, and a scheduled child requires a scheduled parent.
(C6) RTO cap      ``x_{i,r,m} = 0`` whenever route downtime exceeds the
                  per-asset ``rto_cap_minutes`` (options are not generated)
(C7) deadlines    ``x_{i,r,m} = 0`` whenever ``m > deadline_quarter_i``
                  (``deadline_mode="hard"``, default)
(C8) evidence gate ``e_{i,k,t} - C_i(t) = 0`` for every remediable item k and
                  every candidate quarter t (completion claim requires a
                  verified evidence bundle; evidence work is booked with the
                  transition as in ``metrics.route_quarter_loads``)

Objective
---------
min  ``- sum_{i,m} [ (w_c + w_s) A(m) x^D_{i,m}
                    + (w_c A(m) + w_s A(m + lag_i)) x^H_{i,m} ]``
so the optimum is the maximum exposure credit; ``RHEY = RHEY_no_action - credit``.

Constraint ablation interface (``ablation`` argument)
-----------------------------------------------------
``MILP-Full``       all constraints (C1)-(C8)
``no_precedence``   (C5) removed
``no_rto``          (C6) removed (routes with downtime above the RTO cap are
                    generated; ``metrics.check_rto`` then reports violations)
``no_hybrid``       hybrid options (``x^H``) removed -- direct route only
``no_staffing``     (C3) removed (budget and change window stay)
``no_evidence``     evidence layer (C8, ``e`` variables and the evidence work
                    ``ev_i`` in the workload coefficients) removed: a
                    transition may be claimed without a verified evidence
                    bundle ("evidence debt", schedule entries carry
                    ``evidence_complete=False``).

Exactly which constraints are relaxed/removed is recorded in
``MilpProblem.flags`` and re-used by ``evaluate_milp_plan``.

LP relaxation and bounds
------------------------
``lp_relaxation=True`` additionally solves the LP relaxation (``integrality=0``
for every variable, bounds ``0 <= x, e <= 1``).  Because every integer plan is
LP-feasible, the LP objective gives a valid lower bound on RHEY:

    RHEY_LB = RHEY_no_action + lp_objective  <=  RHEY*  <=  RHEY(incumbent)

HiGHS also returns a dual bound after cuts/branching; ``rhey_lower_bound`` uses
``max(RHEY_LP, RHEY_dual_bound)`` and ``mip_gap`` is the objective-scaled gap
reported by HiGHS.  Nothing is heuristically rounded or repaired inside the
solver: the MILP solution is converted to a schedule by thresholding
``x > 0.5`` and is re-checked with the Phase 0 ``metrics`` checkers.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csc_matrix

from .metrics import (
    CAPACITY_EPS,
    default_params,
    evaluate_plan,
    quantum_curve,
    route_quarter_loads,
)
from .evidence import TIER_WEIGHTS

# ---------------------------------------------------------------------------
# Ablation interface (fixed names)
# ---------------------------------------------------------------------------
ABLATION_NAMES: tuple[str, ...] = (
    "MILP-Full",
    "no_precedence",
    "no_rto",
    "no_hybrid",
    "no_staffing",
    "no_evidence",
)
# Ablations that *relax* the Full model (feasible set grows -> optimal RHEY can
# only decrease) and the one that *restricts* it (removes hybrid options).
RELAXING_ABLATIONS: tuple[str, ...] = ("no_precedence", "no_rto", "no_staffing", "no_evidence")
RESTRICTING_ABLATIONS: tuple[str, ...] = ("no_hybrid",)

STATUS_NAMES = {
    0: "optimal",
    1: "time_limit",
    2: "infeasible",
    3: "unbounded",
    4: "other",
}

DEFAULT_TIME_LIMIT_S = 60.0


# ---------------------------------------------------------------------------
# Problem container
# ---------------------------------------------------------------------------
@dataclass
class MilpProblem:
    """Sparse linear representation of one time-indexed MILP instance."""

    ablation: str
    deadline_mode: str
    staffing_multiplier: float
    T: int
    delta: float
    credit: np.ndarray
    rhey_no_action: float

    c: np.ndarray
    integrality: np.ndarray
    A: csc_matrix
    lo: np.ndarray
    hi: np.ndarray

    # variable registry (one entry per column)
    var_kind: list[str] = field(default_factory=list)          # "x" | "e"
    var_asset: list[str] = field(default_factory=list)
    var_route: list[str | None] = field(default_factory=list)
    var_milestone: list[int | None] = field(default_factory=list)
    var_evidence: list[str | None] = field(default_factory=list)
    var_t: list[int | None] = field(default_factory=list)

    # lookup tables
    opt_index: dict[tuple[str, str, int], int] = field(default_factory=dict)
    e_index: dict[tuple[str, str, int], int] = field(default_factory=dict)

    # row registry
    row_kind: list[str] = field(default_factory=list)
    row_quarter: list[int | None] = field(default_factory=list)

    flags: dict[str, bool] = field(default_factory=dict)

    @property
    def n_vars(self) -> int:
        return int(self.c.shape[0])

    @property
    def n_x(self) -> int:
        return sum(1 for k in self.var_kind if k == "x")

    @property
    def n_e(self) -> int:
        return sum(1 for k in self.var_kind if k == "e")

    @property
    def n_constraints(self) -> int:
        return int(self.lo.shape[0])

    @property
    def n_nonzeros(self) -> int:
        return int(self.A.nnz)


# ---------------------------------------------------------------------------
# Problem builder
# ---------------------------------------------------------------------------
def clearing_credit(T: int, params: dict[str, Any] | None = None) -> tuple[np.ndarray, np.ndarray, float]:
    """Return ``(F, A, delta)`` with ``A(m) = sum_{t >= m} delta * F(t)``."""
    p = default_params()
    if params:
        p.update(params)
    T_eff = int(p["horizon_quarters"])
    delta = float(p["delta_years"])
    F = quantum_curve(p)
    if T_eff != T:
        raise ValueError(f"horizon mismatch: T={T} vs params horizon {T_eff}")
    A = np.array([float(F[m:].sum()) * delta for m in range(T)], dtype=float)
    return F, A, delta


def build_milp_problem(
    cbom: list[dict[str, Any]],
    cfg: dict[str, Any],
    ablation: str = "MILP-Full",
    deadline_mode: str = "hard",
    staffing_multiplier: float = 1.0,
    params: dict[str, Any] | None = None,
    evidence_vars: bool = True,
    option_filter: Any = None,
) -> MilpProblem:
    """Build the sparse time-indexed MILP for one (synthetic) instance.

    ``cfg`` must contain ``budget_total_ncu``, ``workforce_fte_quarters`` and
    ``change_window_minutes`` (the Phase 0 archetype config, possibly scaled).

    ``evidence_vars`` (Phase 2, default True = Phase 1 behaviour): when False the
    auxiliary evidence variables ``e_{i,k,t}`` and their equality rows are not
    generated.  The ``e`` variables have zero objective and appear only in the
    equalities ``e = C_i(t)`` (they are pinned, carrying no decision), so
    dropping them does not change the feasible set or the optimum of the
    ``x`` variables; the evidence-gate scoring is applied in the evaluator
    (``evaluate_milp_plan`` / ``compute_gated_evidence_metrics``).  Used for the
    Phase 2 full-scale instances (bank 2,000 assets: 257k -> 0 auxiliary cols).

    ``option_filter`` (Phase 2, default None): optional callable
    ``option_filter(asset_id, route, milestone) -> bool`` restricting the
    route/milestone options generated (used by the restricted-option MIP
    heuristic; None = all feasible options).
    """
    if not isinstance(evidence_vars, bool):  # pragma: no cover - defensive
        raise TypeError("evidence_vars must be a bool")
    if ablation not in ABLATION_NAMES:
        raise ValueError(f"unknown ablation: {ablation!r}; expected one of {ABLATION_NAMES}")
    if deadline_mode not in ("hard", "soft"):
        raise ValueError(f"unknown deadline_mode: {deadline_mode!r}")

    p = default_params()
    if params:
        p.update(params)
    T = int(p["horizon_quarters"])
    _F, credit, delta = clearing_credit(T, p)

    flags = {
        "precedence": ablation != "no_precedence",
        "rto": ablation != "no_rto",
        "hybrid": ablation != "no_hybrid",
        "staffing": ablation != "no_staffing",
        "evidence": ablation != "no_evidence",
    }
    hard_deadline = deadline_mode == "hard"

    tr = [a for a in cbom if a["transition_required"]]
    tr_ids = {a["asset_id"] for a in tr}
    by_id = {a["asset_id"]: a for a in tr}

    B_q = float(cfg["budget_total_ncu"]) / T
    K_q = float(cfg["workforce_fte_quarters"]) * 12.0 * float(staffing_multiplier)
    R_q = float(cfg["change_window_minutes"])

    # ---- columns: route/milestone options -------------------------------
    c_list: list[float] = []
    var_kind: list[str] = []
    var_asset: list[str] = []
    var_route: list[str | None] = []
    var_milestone: list[int | None] = []
    var_evidence: list[str | None] = []
    var_t: list[int | None] = []
    opt_index: dict[tuple[str, str, int], int] = {}

    # per-asset option lists for later constraint assembly
    asset_opts: dict[str, list[tuple[int, str, int, int]]] = {a["asset_id"]: [] for a in tr}
    #   ^ list of (col, route, milestone, start_quarter)
    option_loads: dict[int, list[dict[str, float]]] = {}

    def _add_option(a: dict[str, Any], route: str, m: int) -> None:
        aid = a["asset_id"]
        if option_filter is not None and not option_filter(aid, route, m):
            return
        w_c = float(a["w_conf"])
        w_s = float(a["w_sig"])
        lag = int(a["vendor_readiness_lag_q"])
        if route == "D":
            coeff = -(w_c + w_s) * float(credit[m])
            L = int(a["duration_direct_q"])
        else:
            coeff = -(w_c * float(credit[m]) + w_s * float(credit[m + lag]))
            L = int(a["duration_hybrid_q"])
        col = len(c_list)
        c_list.append(coeff)
        var_kind.append("x")
        var_asset.append(aid)
        var_route.append(route)
        var_milestone.append(m)
        var_evidence.append(None)
        var_t.append(None)
        opt_index[(aid, route, m)] = col
        asset_opts[aid].append((col, route, m, m - L + 1))
        if flags["evidence"]:
            loads = route_quarter_loads(a, route, m)
        else:
            a2 = dict(a)
            a2["evidence_work_pw"] = 0.0
            loads = route_quarter_loads(a2, route, m)
        option_loads[col] = loads

    for a in tr:
        ld = int(a["duration_direct_q"])
        lh = int(a["duration_hybrid_q"])
        lag = int(a["vendor_readiness_lag_q"])
        d_i = int(a["deadline_quarter"]) if hard_deadline else T - 1
        d_i = min(d_i, T - 1)
        cap = float(a["rto_cap_minutes"])
        # (C6) per-asset RTO cap: route admitted only if downtime <= cap
        if (not flags["rto"]) or float(a["rto_minutes"]) <= cap + CAPACITY_EPS:
            for m in range(ld - 1, d_i + 1):
                _add_option(a, "D", m)
        if flags["hybrid"] and ((not flags["rto"]) or float(a["rto_hybrid_minutes"]) <= cap + CAPACITY_EPS):
            last_m = min(d_i, T - 1 - lag)
            for m in range(lh - 1, last_m + 1):
                _add_option(a, "H", m)

    n_x = len(c_list)

    # ---- helper: C_i(t) = "asset i completed by quarter t" ---------------
    def completed_by(aid: str, t: int) -> list[int]:
        return [col for (col, _r, m, _s) in asset_opts[aid] if m <= t]

    # ---- rows ------------------------------------------------------------
    rows: list[int] = []
    cols: list[int] = []
    vals: list[float] = []
    lo: list[float] = []
    hi: list[float] = []
    row_kind: list[str] = []
    row_quarter: list[int | None] = []

    def add_row(entries: dict[int, float], lb: float, ub: float, kind: str, quarter: int | None = None) -> None:
        r = len(lo)
        for col, v in entries.items():
            if v != 0.0:
                rows.append(r)
                cols.append(col)
                vals.append(float(v))
        lo.append(float(lb))
        hi.append(float(ub))
        row_kind.append(kind)
        row_quarter.append(None if quarter is None else int(quarter))

    # (C1) assignment: at most one option per asset
    for a in tr:
        aid = a["asset_id"]
        if asset_opts[aid]:
            add_row({col: 1.0 for (col, _r, _m, _s) in asset_opts[aid]}, -np.inf, 1.0, "assignment")

    # (C2)-(C4) quarterly capacity rows
    budget_rows: dict[int, dict[int, float]] = {q: {} for q in range(T)}
    work_rows: dict[int, dict[int, float]] = {q: {} for q in range(T)}
    window_rows: dict[int, dict[int, float]] = {q: {} for q in range(T)}
    for col, loads in option_loads.items():
        for ld in loads:
            q = int(ld["quarter"])
            if ld["cost"]:
                budget_rows[q][col] = budget_rows[q].get(col, 0.0) + float(ld["cost"])
            if ld["work"]:
                work_rows[q][col] = work_rows[q].get(col, 0.0) + float(ld["work"])
            if ld["window"]:
                window_rows[q][col] = window_rows[q].get(col, 0.0) + float(ld["window"])
    for q in range(T):
        if budget_rows[q]:
            add_row(budget_rows[q], -np.inf, B_q, "budget", q)
        if flags["staffing"] and work_rows[q]:
            add_row(work_rows[q], -np.inf, K_q, "staffing", q)
        if window_rows[q]:
            add_row(window_rows[q], -np.inf, R_q, "window", q)

    # (C5) precedence: S_i(t) - C_p(t) <= 0 for every edge p -> i and every
    # quarter t = 0..T-1 (S_i(t) = sum of child options with start <= t,
    # C_p(t) = sum of parent options with milestone <= t).
    if flags["precedence"]:
        for a in tr:
            aid = a["asset_id"]
            child = asset_opts[aid]
            if not child:
                continue  # child has no feasible option -> never scheduled
            for pid in a["dependency_parents"]:
                if pid not in tr_ids:
                    continue
                parent = asset_opts[pid]
                for t in range(T):
                    ent: dict[int, float] = {}
                    for (col, _r, _m, s) in child:
                        if s <= t:
                            ent[col] = ent.get(col, 0.0) + 1.0
                    for (col, _r, m, _s) in parent:
                        if m <= t:
                            ent[col] = ent.get(col, 0.0) - 1.0
                    if ent:
                        add_row(ent, -np.inf, 0.0, "precedence")

    # (C8) evidence gate variables e_{i,k,t} and equalities e = C_i(t)
    e_index: dict[tuple[str, str, int], int] = {}
    if flags["evidence"] and evidence_vars:
        for a in tr:
            aid = a["asset_id"]
            if not asset_opts[aid]:
                continue
            cand_t = sorted({m for (_c, _r, m, _s) in asset_opts[aid]})
            remediable = [it["evidence_id"] for it in a["required_evidence"] if it["status"] != "valid"]
            for k in remediable:
                for t in cand_t:
                    col = len(c_list)
                    c_list.append(0.0)
                    var_kind.append("e")
                    var_asset.append(aid)
                    var_route.append(None)
                    var_milestone.append(None)
                    var_evidence.append(k)
                    var_t.append(int(t))
                    e_index[(aid, k, int(t))] = col
                    ent = {col: 1.0}
                    for xcol in completed_by(aid, t):
                        ent[xcol] = ent.get(xcol, 0.0) - 1.0
                    add_row(ent, 0.0, 0.0, "evidence")

    n_vars = len(c_list)
    c_arr = np.array(c_list, dtype=float)
    integrality = np.ones(n_vars, dtype=int)
    for j, kind in enumerate(var_kind):
        if kind == "e":
            integrality[j] = 0  # pinned to binary C_i(t) by the equalities

    if rows:
        A = csc_matrix((np.array(vals, dtype=float), (np.array(rows), np.array(cols))), shape=(len(lo), n_vars))
    else:  # pragma: no cover - empty model
        A = csc_matrix((len(lo), n_vars))

    rhey_no_action = float(sum((float(a["w_conf"]) + float(a["w_sig"])) * float(credit[0]) for a in tr))

    return MilpProblem(
        ablation=ablation,
        deadline_mode=deadline_mode,
        staffing_multiplier=float(staffing_multiplier),
        T=T,
        delta=delta,
        credit=credit,
        rhey_no_action=rhey_no_action,
        c=c_arr,
        integrality=integrality,
        A=A,
        lo=np.array(lo, dtype=float),
        hi=np.array(hi, dtype=float),
        var_kind=var_kind,
        var_asset=var_asset,
        var_route=var_route,
        var_milestone=var_milestone,
        var_evidence=var_evidence,
        var_t=var_t,
        opt_index=opt_index,
        e_index=e_index,
        row_kind=row_kind,
        row_quarter=row_quarter,
        flags=flags,
    )


# ---------------------------------------------------------------------------
# Solving
# ---------------------------------------------------------------------------
def _solve_lp(prob: MilpProblem, time_limit: float) -> dict[str, Any]:
    """Solve the LP relaxation (all variables continuous in [0, 1])."""
    n = prob.n_vars
    t0 = time.perf_counter()
    res = milp(
        c=prob.c,
        integrality=np.zeros(n, dtype=int),
        bounds=Bounds(np.zeros(n), np.ones(n)),
        constraints=LinearConstraint(prob.A, prob.lo, prob.hi),
        options={"time_limit": float(time_limit), "presolve": True},
    )
    rt = time.perf_counter() - t0
    ok = res.x is not None and int(res.status) == 0
    lp_obj = float(res.fun) if ok else None
    return {
        "lp_status": STATUS_NAMES.get(int(res.status), "unknown"),
        "lp_objective": lp_obj,
        "lp_bound_rhey": (prob.rhey_no_action + lp_obj) if lp_obj is not None else None,
        "lp_runtime_s": rt,
    }


def schedule_from_solution(prob: MilpProblem, cbom: list[dict[str, Any]], x: np.ndarray) -> dict[str, dict[str, Any]]:
    """Convert the binary option vector into the Phase 0 ``schedule`` dict."""
    by_id = {a["asset_id"]: a for a in cbom if a["transition_required"]}
    sched: dict[str, dict[str, Any]] = {}
    evidence_complete = bool(prob.flags["evidence"])
    for j in range(prob.n_vars):
        if prob.var_kind[j] != "x":
            continue
        if float(x[j]) < 0.5:
            continue
        aid = prob.var_asset[j]
        route = prob.var_route[j]
        m = int(prob.var_milestone[j])
        a = by_id[aid]
        L = int(a["duration_direct_q"]) if route == "D" else int(a["duration_hybrid_q"])
        lag = int(a["vendor_readiness_lag_q"])
        final_q = m if route == "D" else m + lag
        if aid in sched:
            raise RuntimeError(f"asset {aid} selected more than once in MILP solution")
        sched[aid] = {
            "route": route,
            "start": m - L + 1,
            "milestone": m,
            "final": final_q,
            "cost_total": float(a["cost_direct_ncu"] if route == "D" else a["cost_hybrid_ncu"]),
            "evidence_work_pw": float(a["evidence_work_pw"]) if evidence_complete else 0.0,
            "evidence_complete": evidence_complete,
        }
    return sched


def _lns_polish(
    prob: MilpProblem,
    x_bin: np.ndarray,
    best_obj: float,
    dual_bound: float | None,
    rounds: int,
    round_time_limit: float,
    free_fraction: float,
    seed: int,
    target_gap: float | None = 0.02,
) -> tuple[np.ndarray, float, int, int, float]:
    """Deterministic large-neighborhood polish of a MILP incumbent.

    Each round frees a random subset (``free_fraction``) of assets -- their
    route/milestone option variables range over [0,1] again -- and fixes all
    other option variables to the incumbent values, then re-solves the same
    constraint system with HiGHS for ``round_time_limit`` seconds.  Evidence
    variables stay continuous and are pinned by the equality rows.  A round is
    accepted only if it strictly lowers the objective.  The procedure is
    deterministic given ``seed`` and only ever returns feasible solutions of
    the same model (so the LP / dual bounds stay valid).
    """
    n_x = prob.n_x
    tr_ids = sorted({prob.var_asset[j] for j in range(n_x)})
    rng = np.random.default_rng(int(seed))
    x_best = x_bin.copy()
    improvements = 0
    rounds_run = 0
    t_lns = time.perf_counter()
    for _ in range(int(rounds)):
        if not tr_ids or free_fraction <= 0:
            break
        if target_gap is not None and dual_bound is not None and abs(best_obj) > 1e-12:
            if abs(best_obj - dual_bound) / abs(best_obj) <= float(target_gap):
                break  # close enough to the dual bound
        mask = rng.random(len(tr_ids)) < float(free_fraction)
        free = set(np.asarray(tr_ids, dtype=object)[mask].tolist())
        if not free:
            continue
        lb = np.zeros(prob.n_vars)
        ub = np.ones(prob.n_vars)
        for j in range(n_x):
            if prob.var_asset[j] not in free:
                lb[j] = x_best[j]
                ub[j] = x_best[j]
        r = milp(
            c=prob.c,
            integrality=prob.integrality,
            bounds=Bounds(lb, ub),
            constraints=LinearConstraint(prob.A, prob.lo, prob.hi),
            options={"time_limit": float(round_time_limit), "presolve": True},
        )
        rounds_run += 1
        if r.x is None or r.fun is None:
            continue
        if float(r.fun) < best_obj - 1e-9:
            cand = np.where(np.asarray(r.x) > 0.5, 1.0, 0.0)
            best_obj = float(r.fun)
            x_best = cand
            improvements += 1
    return x_best, best_obj, improvements, rounds_run, time.perf_counter() - t_lns


def solve_milp(
    cbom: list[dict[str, Any]],
    cfg: dict[str, Any],
    ablation: str = "MILP-Full",
    time_limit: float = DEFAULT_TIME_LIMIT_S,
    deadline_mode: str = "hard",
    staffing_multiplier: float = 1.0,
    params: dict[str, Any] | None = None,
    lp_relaxation: bool = True,
    lp_time_limit: float = 120.0,
    mip_rel_gap: float | None = None,
    problem: MilpProblem | None = None,
    lns_rounds: int = 0,
    lns_time_limit: float = 8.0,
    lns_free_fraction: float = 0.4,
    lns_seed: int = 12345,
    lns_target_gap: float | None = 0.02,
) -> dict[str, Any]:
    """Solve one time-indexed MILP instance with HiGHS (``scipy.optimize.milp``).

    Returns a JSON-serialisable result dictionary with the solver status, MIP
    gap, dual bound, LP relaxation bound, runtime, counts and the schedule.
    ``lns_rounds > 0`` applies the deterministic large-neighborhood polish
    (``_lns_polish``) to the incumbent after the HiGHS time limit; the dual
    bound is unchanged and the gap is recomputed against the polished
    incumbent.
    """
    prob = problem if problem is not None else build_milp_problem(
        cbom, cfg, ablation=ablation, deadline_mode=deadline_mode,
        staffing_multiplier=staffing_multiplier, params=params,
    )

    opts: dict[str, Any] = {"time_limit": float(time_limit), "presolve": True}
    if mip_rel_gap is not None:
        opts["mip_rel_gap"] = float(mip_rel_gap)

    t0 = time.perf_counter()
    res = milp(
        c=prob.c,
        integrality=prob.integrality,
        bounds=Bounds(np.zeros(prob.n_vars), np.ones(prob.n_vars)),
        constraints=LinearConstraint(prob.A, prob.lo, prob.hi),
        options=opts,
    )
    runtime = time.perf_counter() - t0

    status = int(res.status)
    status_name = STATUS_NAMES.get(status, "unknown")
    feasible = res.x is not None
    out: dict[str, Any] = {
        "ablation": prob.ablation,
        "deadline_mode": prob.deadline_mode,
        "staffing_multiplier": float(prob.staffing_multiplier),
        "time_limit_s": float(time_limit),
        "status": status,
        "status_name": status_name,
        "message": str(res.message),
        "feasible": bool(feasible),
        "runtime_s": float(runtime),
        "n_vars": int(prob.n_vars),
        "n_x_vars": int(prob.n_x),
        "n_evidence_vars": int(prob.n_e),
        "n_constraints": int(prob.n_constraints),
        "n_nonzeros": int(prob.n_nonzeros),
        "flags": dict(prob.flags),
        "node_count": int(res.mip_node_count) if getattr(res, "mip_node_count", None) is not None else None,
    }

    dual_bound = float(res.mip_dual_bound) if getattr(res, "mip_dual_bound", None) is not None else None
    highs_gap = float(res.mip_gap) if getattr(res, "mip_gap", None) is not None else None

    lns_meta = {"lns_rounds": 0, "lns_improvements": 0, "lns_runtime_s": 0.0}
    if feasible:
        x = np.asarray(res.x, dtype=float)
        x_bin = np.where(x > 0.5, 1.0, 0.0)
        x_bin[prob.n_x:] = 0.0  # evidence vars are pinned by the equality rows
        best_obj = float(res.fun)
        if int(lns_rounds) > 0 and status not in (0, 2):
            x_pol, obj_pol, n_imp, n_run, t_lns = _lns_polish(
                prob, x_bin, best_obj, dual_bound, int(lns_rounds), float(lns_time_limit),
                float(lns_free_fraction), int(lns_seed), lns_target_gap,
            )
            lns_meta = {"lns_rounds": int(n_run), "lns_improvements": int(n_imp), "lns_runtime_s": float(t_lns)}
            if obj_pol < best_obj - 1e-9:
                best_obj = obj_pol
                x_bin = x_pol
        sched = schedule_from_solution(prob, cbom, x_bin)
        benefit = -best_obj
        rhey = float(prob.rhey_no_action - benefit)
    else:  # pragma: no cover - the all-zero assignment is always feasible
        sched = {}
        best_obj = None
        benefit = 0.0
        rhey = float(prob.rhey_no_action)

    out.update({
        "objective_min": best_obj,
        "mip_gap_highs": highs_gap,
        "benefit": float(benefit),
        "rhey_no_action": float(prob.rhey_no_action),
        "rhey_weighted": float(rhey),
        "rhey_normalized": float(rhey / prob.rhey_no_action) if prob.rhey_no_action > 0 else 0.0,
        "mip_dual_bound": dual_bound,
        "schedule": sched,
        **lns_meta,
    })

    # gap recomputed against the (possibly polished) incumbent and the same dual bound
    if dual_bound is not None and feasible and best_obj is not None and abs(best_obj) > 1e-12:
        out["mip_gap"] = float(abs(best_obj - dual_bound) / abs(best_obj))
    else:
        out["mip_gap"] = highs_gap

    # lower bounds on RHEY
    if dual_bound is not None and feasible:
        rhey_dual_lb = float(prob.rhey_no_action + dual_bound)
    else:
        rhey_dual_lb = None
    out["rhey_dual_lower_bound"] = rhey_dual_lb

    lp: dict[str, Any] = {"lp_status": None, "lp_objective": None, "lp_bound_rhey": None, "lp_runtime_s": None}
    if lp_relaxation:
        lp = _solve_lp(prob, lp_time_limit)
    out.update(lp)

    lbs = [v for v in (out.get("lp_bound_rhey"), rhey_dual_lb) if v is not None]
    out["rhey_lower_bound"] = float(max(lbs)) if lbs else None
    if out["rhey_lower_bound"] is not None and out["rhey_lower_bound"] > out["rhey_weighted"] + 1e-6:
        # numerical guard: a "bound" above the incumbent means solver tolerance
        out["rhey_lower_bound"] = float(min(out["rhey_lower_bound"], out["rhey_weighted"]))
    if out.get("rhey_lower_bound") is not None and feasible and out["rhey_weighted"] > 1e-12:
        out["rhey_gap_vs_bound"] = float(
            (out["rhey_weighted"] - out["rhey_lower_bound"]) / out["rhey_weighted"]
        )
    else:
        out["rhey_gap_vs_bound"] = None
    return out


# ---------------------------------------------------------------------------
# Evidence-aware evaluation
# ---------------------------------------------------------------------------
def compute_gated_evidence_metrics(
    cbom: list[dict[str, Any]], schedule: dict[str, dict[str, Any] | None]
) -> dict[str, Any]:
    """AEC / CRS / evidence-gate pass rate honouring ``entry["evidence_complete"]``.

    Phase 0 ``metrics.compute_evidence_metrics`` assumes every transitioned
    asset has a verified evidence bundle (AEC_i = 1).  The MILP evidence
    ablation (``no_evidence``) produces transitions without a verified bundle
    (``evidence_complete=False``); those assets keep their initial AEC, so the
    evidence-gate pass rate and CRS reflect the evidence debt.
    """
    total_w = 0.0
    wsum = 0.0
    aecs: list[float] = []
    tr_aecs: list[float] = []
    gate_pass = 0
    n_tr = 0
    debt = 0
    schedule = schedule or {}
    for a in cbom:
        entry = schedule.get(a["asset_id"])
        complete = bool(entry is not None and entry.get("evidence_complete", True))
        if a["transition_required"] and entry is not None and complete:
            aec = 1.0
        else:
            aec = float(a["initial_aec"])
        if a["transition_required"] and entry is not None and not complete:
            debt += 1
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
        "evidence_debt_assets": int(debt),
    }


def evaluate_milp_plan(
    cbom: list[dict[str, Any]],
    schedule: dict[str, dict[str, Any] | None],
    cfg: dict[str, Any],
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Full metric row for a MILP schedule (Phase 0 ``evaluate_plan`` + evidence gate).

    * An asset whose schedule entry has ``evidence_complete=False`` booked no
      evidence work, so its ``evidence_work_pw`` is zeroed in the copy used by
      the Phase 0 resource checkers (otherwise the checkers would assume
      evidence work that the ablated model never performed).
    * Evidence metrics are recomputed with ``compute_gated_evidence_metrics``.
    For ``MILP-Full`` every entry has ``evidence_complete=True`` and this
    function returns exactly ``metrics.evaluate_plan(cbom, schedule, cfg)``.
    """
    schedule = schedule or {}
    adj: list[dict[str, Any]] = []
    for a in cbom:
        entry = schedule.get(a["asset_id"])
        if a["transition_required"] and entry is not None and not entry.get("evidence_complete", True):
            a2 = dict(a)
            a2["evidence_work_pw"] = 0.0
            adj.append(a2)
        else:
            adj.append(a)
    row = evaluate_plan(adj, schedule, cfg, params)
    row.update(compute_gated_evidence_metrics(cbom, schedule))
    return row
