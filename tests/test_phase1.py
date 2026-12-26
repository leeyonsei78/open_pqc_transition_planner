"""Phase 1 tests: time-indexed MILP, constraint ablations, evidence gate, LP bound, smoke runner.

All instances are synthetic (``synthetic: true``).  Tests use small scaled
instances (first n draws of the seeded generator stream, capacity caps scaled
by n / archetype n_assets) so that HiGHS solves the MILP within a few seconds.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from pqc_planner.archetypes import ARCHETYPES, ARCHETYPE_NAME_ORDER, HORIZON_QUARTERS  # noqa: E402
from pqc_planner.baselines import POLICY_NAMES, simulate  # noqa: E402
from pqc_planner.metrics import (  # noqa: E402
    check_budget,
    check_change_window,
    check_precedence,
    check_rto,
    check_workforce,
    compute_rhey,
    evaluate_plan,
    hybrid_final_quarter,
    quantum_curve,
    route_quarter_loads,
)
from pqc_planner.model_milp import (  # noqa: E402
    ABLATION_NAMES,
    RELAXING_ABLATIONS,
    RESTRICTING_ABLATIONS,
    build_milp_problem,
    compute_gated_evidence_metrics,
    evaluate_milp_plan,
    schedule_from_solution,
    solve_milp,
)
from pqc_planner.phase1 import make_scaled_instance, run_phase1_smoke  # noqa: E402
from pqc_planner.schema import validate_cbom_records  # noqa: E402

HARD_CAP_EPS = 1e-6


# ---------------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def tiny() -> tuple[list[dict], dict]:
    """fintech, seed 1000, 30 assets; all three capacity caps x2 (tractable)."""
    cbom, cfg0, _alpha = make_scaled_instance("fintech", 1000, 30)
    cfg = copy.deepcopy(cfg0)
    for k in ("budget_total_ncu", "workforce_fte_quarters", "change_window_minutes"):
        cfg[k] = float(cfg[k]) * 2.0
    return cbom, cfg


@pytest.fixture(scope="module")
def tiny_results(tiny) -> dict[str, dict]:
    """Solve MILP-Full and the five ablations once (module scope)."""
    cbom, cfg = tiny
    out: dict[str, dict] = {}
    for abl in ABLATION_NAMES:
        tl = 15.0 if abl == "MILP-Full" else 10.0
        out[abl] = solve_milp(cbom, cfg, ablation=abl, time_limit=tl, lp_relaxation=True)
    return out


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _best_baseline_rhey(cbom: list[dict], cfg: dict) -> tuple[float, str]:
    best, name = np.inf, None
    for pol in POLICY_NAMES:
        res = simulate(cbom, cfg, pol)
        row = evaluate_plan(cbom, res["schedule"], cfg)
        if row["rhey_normalized"] < best:
            best, name = row["rhey_normalized"], pol
    return float(best), name


def _assert_schedule_wellformed(cbom: list[dict], cfg: dict, sched: dict, hard_deadline: bool = True) -> None:
    by_id = {a["asset_id"]: a for a in cbom}
    tr_ids = {a["asset_id"] for a in cbom if a["transition_required"]}
    for aid, entry in sched.items():
        a = by_id[aid]
        assert a["transition_required"] is True
        assert entry["route"] in ("D", "H")
        L = a["duration_direct_q"] if entry["route"] == "D" else a["duration_hybrid_q"]
        m = int(entry["milestone"])
        assert entry["start"] == m - L + 1
        assert 0 <= entry["start"] <= m <= HORIZON_QUARTERS - 1
        if entry["route"] == "D":
            assert entry["final"] == m
            assert a["rto_minutes"] <= a["rto_cap_minutes"] + HARD_CAP_EPS
        else:
            assert entry["final"] == hybrid_final_quarter(a, m)
            assert entry["final"] <= HORIZON_QUARTERS - 1
            assert a["rto_hybrid_minutes"] <= a["rto_cap_minutes"] + HARD_CAP_EPS
        if hard_deadline:
            assert m <= a["deadline_quarter"], f"{aid}: milestone {m} past deadline {a['deadline_quarter']}"
        # precedence
        for pid in a["dependency_parents"]:
            if pid not in tr_ids:
                continue
            assert pid in sched, f"{aid} scheduled while parent {pid} is not"
            assert entry["start"] >= int(sched[pid]["milestone"])


# ---------------------------------------------------------------------------
# 1. scaled instance
# ---------------------------------------------------------------------------
def test_scaled_instance_is_deterministic_synthetic_and_proportional():
    a_cbom, a_cfg, alpha = make_scaled_instance("fintech", 1000, 30)
    b_cbom, b_cfg, alpha2 = make_scaled_instance("fintech", 1000, 30)
    assert a_cbom == b_cbom
    assert alpha == alpha2 == pytest.approx(30 / 500)
    assert len(a_cbom) == 30
    assert all(r["synthetic"] is True and r["provenance"] == "generated" for r in a_cbom)
    assert validate_cbom_records(a_cbom) == []
    full = ARCHETYPES["fintech"]
    assert a_cfg["budget_total_ncu"] == pytest.approx(full["budget_total_ncu"] * alpha)
    assert a_cfg["workforce_fte_quarters"] == pytest.approx(full["workforce_fte_quarters"] * alpha)
    assert a_cfg["change_window_minutes"] == pytest.approx(full["change_window_minutes"] * alpha)
    assert b_cfg["budget_total_ncu"] == a_cfg["budget_total_ncu"]
    # a larger n is rejected for the archetype size
    with pytest.raises(ValueError):
        make_scaled_instance("fintech", 1000, 501)


# ---------------------------------------------------------------------------
# 2. MILP load coefficients equal metrics.route_quarter_loads semantics
# ---------------------------------------------------------------------------
def test_milp_load_coefficients_match_metrics_route_loads(tiny):
    cbom, cfg = tiny
    prob = build_milp_problem(cbom, cfg)
    by_id = {a["asset_id"]: a for a in cbom}
    T = prob.T
    B_q = float(cfg["budget_total_ncu"]) / T
    K_q = float(cfg["workforce_fte_quarters"]) * 12.0
    R_q = float(cfg["change_window_minutes"])

    # caps on the capacity rows
    for r, kind in enumerate(prob.row_kind):
        if kind == "budget":
            assert prob.hi[r] == pytest.approx(B_q)
        elif kind == "staffing":
            assert prob.hi[r] == pytest.approx(K_q)
        elif kind == "window":
            assert prob.hi[r] == pytest.approx(R_q)
    assert prob.row_kind.count("budget") == T
    assert prob.row_kind.count("staffing") == T
    assert prob.row_kind.count("window") == T

    checked = 0
    for (aid, route, m), j in prob.opt_index.items():
        if checked >= 25:
            break
        loads = route_quarter_loads(by_id[aid], route, m)
        col = prob.A[:, j].toarray().ravel()
        got = {}
        for r, kind in enumerate(prob.row_kind):
            if kind in ("budget", "staffing", "window") and abs(col[r]) > 0:
                got[(kind, prob.row_quarter[r])] = float(col[r])
        want = {}
        for ld in loads:
            q = int(ld["quarter"])
            if ld["cost"]:
                want[("budget", q)] = float(ld["cost"])
            if ld["work"]:
                want[("staffing", q)] = float(ld["work"])
            if ld["window"]:
                want[("window", q)] = float(ld["window"])
        assert set(got) == set(want), f"{aid} {route} {m}"
        for k, v in want.items():
            assert got[k] == pytest.approx(v, rel=1e-12, abs=1e-12), f"{aid} {route} {m} {k}"
        checked += 1
    assert checked > 0


def test_milp_option_admission_matches_rto_deadline_rules(tiny):
    cbom, cfg = tiny
    prob = build_milp_problem(cbom, cfg)
    by_id = {a["asset_id"]: a for a in cbom}
    T = prob.T
    for (aid, route, m) in prob.opt_index:
        a = by_id[aid]
        assert m <= a["deadline_quarter"]
        assert m <= T - 1
        if route == "D":
            assert a["rto_minutes"] <= a["rto_cap_minutes"] + HARD_CAP_EPS
            assert m >= a["duration_direct_q"] - 1
        else:
            assert a["rto_hybrid_minutes"] <= a["rto_cap_minutes"] + HARD_CAP_EPS
            assert m >= a["duration_hybrid_q"] - 1
            assert m + a["vendor_readiness_lag_q"] <= T - 1
    # RTO-blocked assets (no feasible route) have no options in MILP-Full
    blocked = [
        a["asset_id"] for a in cbom
        if a["transition_required"]
        and min(a["rto_minutes"], a["rto_hybrid_minutes"]) > a["rto_cap_minutes"] + HARD_CAP_EPS
    ]
    # no_rto admits those assets (relaxation)
    prob_norto = build_milp_problem(cbom, cfg, ablation="no_rto")
    assert any(aid in {k[0] for k in prob_norto.opt_index} for aid in blocked) or not blocked
    for aid in blocked:
        assert not any(k[0] == aid for k in prob.opt_index)
    # no_hybrid has direct options only
    prob_noh = build_milp_problem(cbom, cfg, ablation="no_hybrid")
    assert all(k[1] == "D" for k in prob_noh.opt_index)


# ---------------------------------------------------------------------------
# 3. MILP-Full feasibility: zero violations under all Phase 0 checkers
# ---------------------------------------------------------------------------
def test_milp_full_has_zero_phase0_violations(tiny, tiny_results):
    cbom, cfg = tiny
    res = tiny_results["MILP-Full"]
    sched = res["schedule"]
    assert res["feasible"] is True
    assert len(sched) > 0

    assert check_budget(cbom, sched, cfg)["quarterly_violation_count"] == 0
    assert check_workforce(cbom, sched, cfg)["quarterly_violation_count"] == 0
    assert check_change_window(cbom, sched, cfg)["quarterly_violation_count"] == 0
    assert check_rto(cbom, sched)["violations"] == []
    assert check_precedence(cbom, sched)["violation_count"] == 0
    _assert_schedule_wellformed(cbom, cfg, sched)

    row = evaluate_milp_plan(cbom, sched, cfg)
    for key in (
        "budget_violations", "workforce_violations", "change_window_violations",
        "rto_violations", "precedence_violations",
    ):
        assert row[key] == 0, key
    assert row["evidence_debt_assets"] == 0
    # Full model: every transitioned asset has a verified evidence bundle
    assert row["evidence_gate_pass_rate"] == pytest.approx(row["transition_rate"], abs=1e-6)
    # evaluate_milp_plan equals the Phase 0 evaluate_plan for MILP-Full
    base = evaluate_plan(cbom, sched, cfg)
    for key in ("rhey_weighted", "rhey_normalized", "crs", "evidence_gate_pass_rate"):
        assert row[key] == pytest.approx(base[key], abs=1e-9)


def test_milp_objective_matches_metrics_rhey_identity(tiny, tiny_results):
    cbom, cfg = tiny
    res = tiny_results["MILP-Full"]
    sched = res["schedule"]
    m = compute_rhey(cbom, sched)
    assert res["rhey_no_action"] == pytest.approx(m["rhey_no_action"], rel=1e-9, abs=1e-6)
    assert res["rhey_weighted"] == pytest.approx(m["rhey_weighted"], rel=1e-9, abs=1e-5)
    assert res["rhey_normalized"] == pytest.approx(m["rhey_normalized"], rel=1e-9, abs=1e-6)
    # objective = -benefit, RHEY = RHEY_no_action - benefit
    assert res["benefit"] == pytest.approx(-res["objective_min"], rel=1e-12)
    assert res["rhey_weighted"] == pytest.approx(res["rhey_no_action"] - res["benefit"], rel=1e-9)


def test_milp_solution_is_optimal_on_tiny_instance(tiny, tiny_results):
    res = tiny_results["MILP-Full"]
    assert res["status_name"] == "optimal"
    assert res["mip_gap"] is not None and res["mip_gap"] <= 1e-4
    assert res["rhey_lower_bound"] == pytest.approx(res["rhey_weighted"], abs=1e-4)


def test_schedule_from_solution_rejects_duplicate_asset_selection(tiny):
    cbom, cfg = tiny
    prob = build_milp_problem(cbom, cfg)
    aid = next(iter(prob.opt_index))[0]
    cols = [j for (i, _r, _m), j in prob.opt_index.items() if i == aid][:2]
    assert len(cols) == 2
    x = np.zeros(prob.n_vars)
    x[cols] = 1.0
    with pytest.raises(RuntimeError):
        schedule_from_solution(prob, cbom, x)


# ---------------------------------------------------------------------------
# 4. MILP <= best baseline RHEY on small instances
# ---------------------------------------------------------------------------
def test_milp_beats_best_baseline_on_small_instance():
    """public_agency n=30, caps x4: HiGHS MILP (15 s) vs the 5 Phase 0 baselines."""
    cbom, cfg0, _alpha = make_scaled_instance("public_agency", 1000, 30)
    cfg = copy.deepcopy(cfg0)
    for k in ("budget_total_ncu", "workforce_fte_quarters", "change_window_minutes"):
        cfg[k] = float(cfg[k]) * 4.0
    best_base, best_name = _best_baseline_rhey(cbom, cfg)
    res = solve_milp(cbom, cfg, ablation="MILP-Full", time_limit=15.0, lp_relaxation=True)
    assert res["feasible"] is True
    assert res["rhey_normalized"] <= best_base + 1e-9, (
        f"MILP {res['rhey_normalized']:.4f} vs best baseline {best_name} {best_base:.4f}"
    )
    assert res["rhey_normalized"] < 0.9 * best_base  # clear margin on this instance
    assert res["mip_gap"] is None or res["mip_gap"] <= 0.05
    assert res["rhey_lower_bound"] <= res["rhey_weighted"] + 1e-6
    assert res["lp_bound_rhey"] <= res["rhey_weighted"] + 1e-6


def test_milp_at_least_as_good_as_baselines_on_tiny_optimal(tiny, tiny_results):
    cbom, cfg = tiny
    best_base, _ = _best_baseline_rhey(cbom, cfg)
    res = tiny_results["MILP-Full"]
    assert res["status_name"] == "optimal"
    assert res["rhey_normalized"] <= best_base + 1e-9


# ---------------------------------------------------------------------------
# 5. ablation interface: monotonicity, violations, evidence gate
# ---------------------------------------------------------------------------
def test_ablation_names_and_partition():
    assert set(ABLATION_NAMES) == {
        "MILP-Full", "no_precedence", "no_rto", "no_hybrid", "no_staffing", "no_evidence",
    }
    assert set(RELAXING_ABLATIONS) | set(RESTRICTING_ABLATIONS) == set(ABLATION_NAMES) - {"MILP-Full"}
    assert not (set(RELAXING_ABLATIONS) & set(RESTRICTING_ABLATIONS))


def test_ablation_incumbent_monotonicity(tiny, tiny_results):
    """Relaxing a constraint cannot worsen the optimal RHEY (tested on incumbents,
    tiny instance solved to tight gaps); removing hybrid is a restriction."""
    cbom, cfg = tiny
    full = tiny_results["MILP-Full"]["rhey_weighted"]
    for abl in RELAXING_ABLATIONS:
        r = tiny_results[abl]
        assert r["feasible"] is True
        assert r["rhey_weighted"] <= full + 1e-4, f"{abl}: {r['rhey_weighted']} > Full {full}"
    for abl in RESTRICTING_ABLATIONS:
        r = tiny_results[abl]
        assert r["rhey_weighted"] >= full - 1e-6, f"{abl}: {r['rhey_weighted']} < Full {full}"


def test_ablation_lp_bound_monotonicity(tiny, tiny_results):
    """LP relaxation lower bounds obey exact monotonicity (no time-limit noise)."""
    cbom, cfg = tiny
    full_lp = tiny_results["MILP-Full"]["lp_bound_rhey"]
    assert full_lp is not None
    for abl in RELAXING_ABLATIONS:
        lb = tiny_results[abl]["lp_bound_rhey"]
        assert lb is not None
        assert lb <= full_lp + 1e-6, f"{abl}: LP bound {lb} > Full LP bound {full_lp}"
    for abl in RESTRICTING_ABLATIONS:
        lb = tiny_results[abl]["lp_bound_rhey"]
        assert lb is not None
        assert lb >= full_lp - 1e-6, f"{abl}: LP bound {lb} < Full LP bound {full_lp}"


def test_lp_bound_valid_against_incumbent(tiny, tiny_results):
    for abl, r in tiny_results.items():
        assert r["lp_bound_rhey"] is not None
        assert r["lp_bound_rhey"] <= r["rhey_weighted"] + 1e-6, abl
        if r["rhey_dual_lower_bound"] is not None:
            assert r["rhey_dual_lower_bound"] <= r["rhey_weighted"] + 1e-6, abl
        assert r["rhey_lower_bound"] <= r["rhey_weighted"] + 1e-6, abl
        assert r["rhey_lower_bound"] >= r["lp_bound_rhey"] - 1e-6, abl


def test_ablation_constraint_violations(tiny, tiny_results):
    cbom, cfg = tiny
    rows = {abl: evaluate_milp_plan(cbom, r["schedule"], cfg) for abl, r in tiny_results.items()}

    # Full: all clean
    for k in ("budget_violations", "workforce_violations", "change_window_violations",
              "rto_violations", "precedence_violations"):
        assert rows["MILP-Full"][k] == 0

    # no_precedence: violates precedence
    assert rows["no_precedence"]["precedence_violations"] > 0
    assert rows["no_precedence"]["rto_violations"] == 0

    # no_rto: uses routes above the RTO cap
    assert rows["no_rto"]["rto_violations"] > 0
    assert rows["no_rto"]["precedence_violations"] == 0

    # no_staffing: exceeds the quarterly workforce cap
    assert rows["no_staffing"]["workforce_violations"] > 0
    assert rows["no_staffing"]["rto_violations"] == 0

    # no_hybrid: no hybrid asset at all
    assert rows["no_hybrid"]["hybrid_adopted"] == 0
    assert rows["no_hybrid"]["hybrid_share"] == 0.0

    # no_evidence: zero evidence-gate pass rate, positive evidence debt, no resource violation
    ne = rows["no_evidence"]
    assert ne["evidence_gate_pass_rate"] == 0.0
    assert ne["evidence_debt_assets"] == ne["n_transitioned"] > 0
    assert ne["workforce_violations"] == 0
    assert ne["budget_violations"] == 0
    assert ne["rto_violations"] == 0
    assert ne["precedence_violations"] == 0
    # evidence debt lowers CRS below the Full model's CRS
    assert ne["crs"] < rows["MILP-Full"]["crs"]


def test_no_evidence_excludes_evidence_work_from_workload(tiny):
    """In the no_evidence ablation the workload coefficients drop evidence_work_pw."""
    cbom, cfg = tiny
    by_id = {a["asset_id"]: a for a in cbom}
    prob_full = build_milp_problem(cbom, cfg, ablation="MILP-Full")
    prob_ne = build_milp_problem(cbom, cfg, ablation="no_evidence")
    assert prob_full.n_e > 0
    assert prob_ne.n_e == 0
    assert prob_ne.n_vars == prob_ne.n_x
    # pick an option whose asset has positive evidence work
    key = next(
        k for k in prob_ne.opt_index
        if by_id[k[0]]["evidence_work_pw"] > 0
    )
    j_full = prob_full.opt_index[key]
    j_ne = prob_ne.opt_index[key]
    a = by_id[key[0]]
    loads = route_quarter_loads(a, key[1], key[2])
    a2 = dict(a)
    a2["evidence_work_pw"] = 0.0
    loads_noev = route_quarter_loads(a2, key[1], key[2])

    def _work_total(prob, j):
        col = prob.A[:, j].toarray().ravel()
        tot = 0.0
        for r, kind in enumerate(prob.row_kind):
            if kind == "staffing":
                tot += float(col[r])
        return tot

    assert _work_total(prob_full, j_full) == pytest.approx(sum(x["work"] for x in loads), rel=1e-12)
    assert _work_total(prob_ne, j_ne) == pytest.approx(sum(x["work"] for x in loads_noev), rel=1e-12)
    assert _work_total(prob_ne, j_ne) < _work_total(prob_full, j_full)


def test_evidence_gate_variable_consistency(tiny, tiny_results):
    """e_{i,k,t} exists for every remediable item and candidate quarter, is pinned to
    C_i(t) by the equality row, and its workload implication equals evidence_work_pw."""
    cbom, cfg = tiny
    prob = build_milp_problem(cbom, cfg, ablation="MILP-Full")
    by_id = {a["asset_id"]: a for a in cbom}
    res = tiny_results["MILP-Full"]

    # reconstruct the binary option vector from the schedule
    x = np.zeros(prob.n_vars)
    for aid, entry in res["schedule"].items():
        x[prob.opt_index[(aid, entry["route"], int(entry["milestone"]))]] = 1.0

    # map each evidence variable to its equality row and the option columns in that row
    e_row: dict[int, int] = {}
    row_opt_cols: dict[int, list[int]] = {}
    for r in range(prob.n_constraints):
        if prob.row_kind[r] != "evidence":
            continue
        row = prob.A[r].tocoo()
        e_cols = [int(c) for c in row.col if prob.var_kind[int(c)] == "e"]
        x_cols = [int(c) for c in row.col if prob.var_kind[int(c)] == "x"]
        assert len(e_cols) == 1
        e_row[e_cols[0]] = r
        row_opt_cols[r] = x_cols
    assert len(e_row) == prob.n_e > 0

    # every required evidence item is represented at every candidate quarter
    for a in cbom:
        if not a["transition_required"]:
            continue
        cand_t = sorted({m for (i, _r, m) in prob.opt_index if i == a["asset_id"]})
        rem = [it["evidence_id"] for it in a["required_evidence"] if it["status"] != "valid"]
        for k in rem:
            for t in cand_t:
                assert (a["asset_id"], k, t) in prob.e_index
                j = prob.e_index[(a["asset_id"], k, t)]
                assert j in e_row
                r = e_row[j]
                # equality row: +1 * e - sum_{options m<=t} x = 0
                coef = prob.A[r].tocoo()
                jcoef = {int(c): float(v) for c, v in zip(coef.col, coef.data)}
                assert jcoef[j] == pytest.approx(1.0)
                assert all(v == pytest.approx(-1.0) for c, v in jcoef.items() if c != j)
                assert all(prob.var_kind[c] == "x" and prob.var_milestone[c] <= t for c in jcoef if c != j)
                c_val = float(sum(x[c] for c in row_opt_cols[r]))  # C_i(t) in the solution
                assert c_val in (0.0, 1.0)
                # consistency: the evidence variable equals C_i(t) (gate + no evidence debt)
                assert c_val == pytest.approx(1.0 if (a["asset_id"] in res["schedule"]
                                                      and res["schedule"][a["asset_id"]]["milestone"] <= t) else 0.0)

    # evidence work implied by e equals evidence_work_pw for every scheduled asset
    status_w = {"missing": 0.25, "partial": 0.125, "valid": 0.0}
    for a in cbom:
        if not a["transition_required"]:
            continue
        aid = a["asset_id"]
        cand_t = sorted({m for (i, _r, m) in prob.opt_index if i == aid})
        if not cand_t:
            continue
        t_last = cand_t[-1]
        total_w = 0.0
        for it in a["required_evidence"]:
            if it["status"] == "valid":
                continue
            j = prob.e_index[(aid, it["evidence_id"], t_last)]
            r = e_row[j]
            total_w += status_w[it["status"]] * float(sum(x[c] for c in row_opt_cols[r]))
        y = 1.0 if aid in res["schedule"] else 0.0
        assert total_w == pytest.approx(float(a["evidence_work_pw"]) * y, abs=1e-9)
        assert float(a["evidence_work_pw"]) == pytest.approx(
            0.25 * sum(1 for it in a["required_evidence"] if it["status"] == "missing")
            + 0.125 * sum(1 for it in a["required_evidence"] if it["status"] == "partial")
        )


def test_gated_evidence_metrics_matches_phase0_when_all_complete(tiny, tiny_results):
    cbom, cfg = tiny
    sched = tiny_results["MILP-Full"]["schedule"]
    gated = compute_gated_evidence_metrics(cbom, sched)
    # with evidence_complete=True everywhere it equals metrics.compute_evidence_metrics
    from pqc_planner.metrics import compute_evidence_metrics

    base = compute_evidence_metrics(cbom, sched)
    for k in ("crs", "aec_mean", "aec_mean_transition_required", "evidence_gate_pass_rate"):
        assert gated[k] == pytest.approx(base[k], abs=1e-9)
    assert gated["evidence_debt_assets"] == 0
    # marking one asset as evidence debt lowers the gated metrics only
    sched2 = copy.deepcopy(sched)
    aid = next(iter(sched2))
    sched2[aid]["evidence_complete"] = False
    g2 = compute_gated_evidence_metrics(cbom, sched2)
    assert g2["evidence_debt_assets"] == 1
    assert g2["crs"] <= gated["crs"]
    assert g2["evidence_gate_pass_rate"] < gated["evidence_gate_pass_rate"]


def test_evidence_work_removed_by_evaluate_milp_plan(tiny, tiny_results):
    """evaluate_milp_plan zeroes the evidence work of evidence-debt assets so the
    Phase 0 resource checkers see the workload the ablated model actually booked."""
    cbom, cfg = tiny
    sched = copy.deepcopy(tiny_results["MILP-Full"]["schedule"])
    aid = next(iter(sched))
    sched[aid]["evidence_complete"] = False
    row = evaluate_milp_plan(cbom, sched, cfg)
    # evidence work of that asset was dropped from the workforce accounting
    base = evaluate_milp_plan(cbom, {**sched, aid: {**sched[aid], "evidence_complete": True}}, cfg)
    assert row["workforce_used_pw"] == pytest.approx(base["workforce_used_pw"] - cbom_by_id(cbom)[aid]["evidence_work_pw"], abs=1e-6)


def cbom_by_id(cbom: list[dict]) -> dict:
    return {a["asset_id"]: a for a in cbom}


# ---------------------------------------------------------------------------
# 6. propositions: numerical checks (P2 dominance boundary, P3 static ranking)
# ---------------------------------------------------------------------------
def _credit_array(T: int = HORIZON_QUARTERS) -> np.ndarray:
    F = quantum_curve()
    return np.array([float(F[m:].sum()) * 0.25 for m in range(T)])


def test_proposition_p2_hybrid_dominance_boundary():
    """B_H(m_H) - B_D(m_H + (L_D - L_H)) = w_c*G1 - w_s*G2 with
    G1 = sum_{t=m_H}^{m_D-1} dF, G2 = sum_{t=m_D}^{m_H+lag-1} dF."""
    A = _credit_array()
    T = HORIZON_QUARTERS
    F = quantum_curve()
    dF = 0.25 * F
    checked = 0
    for a in make_scaled_instance("fintech", 1000, 60)[0]:
        if not a["transition_required"] or a["w_sig"] <= 0:
            continue
        Ld, Lh, lag = a["duration_direct_q"], a["duration_hybrid_q"], a["vendor_readiness_lag_q"]
        if Ld == Lh or lag == 0:
            continue
        wc, ws = float(a["w_conf"]), float(a["w_sig"])
        mH = 24
        mD = mH + (Ld - Lh)
        if mH + lag > T - 1 or mD > T - 1:
            continue
        B_H = wc * A[mH] + ws * A[mH + lag]
        B_D = (wc + ws) * A[mD]
        G1 = float(dF[mH:mD].sum())
        G2 = float(dF[mD:min(mH + lag, T)].sum())
        assert B_H - B_D == pytest.approx(wc * G1 - ws * G2, abs=1e-12)
        # sign condition: hybrid better iff w_s/w_c < G1/G2 (when G2 > 0)
        if G2 > 0:
            assert (B_H > B_D) == (ws / wc < G1 / G2)
        checked += 1
        if checked >= 10:
            break
    assert checked > 0


def test_proposition_p3_static_ranking_blocking_example():
    """Density-greedy (skip) on a 1-period knapsack can capture an arbitrarily
    small share of the optimal credit: capacity W, big asset (cost W, value aW),
    one small asset (cost 1, value 1, density 1 > a) is ranked first and blocks it."""
    W = 100
    alpha = 0.5
    big = (W, alpha * W)        # (cost, benefit)
    small = (1, 1)
    items = [big, small]
    order = sorted(range(len(items)), key=lambda i: -(items[i][1] / items[i][0]))
    rem, greedy_val = W, 0.0
    for i in order:
        c, v = items[i]
        if c <= rem:
            rem -= c
            greedy_val += v
    opt_val = max(v for c, v in items if c <= W)
    assert greedy_val == 1.0 and opt_val == alpha * W
    assert greedy_val / opt_val < 0.03  # 1/50 -> can be made arbitrary small by growing W


def test_proposition_p1_single_period_knapsack_reduction_arithmetic():
    """The T=1, direct-only, no-precedence, no-RTO-cap instance is a 0-1 knapsack:
    optimal benefit = max over subsets with cost <= B of sum of credits."""
    W = 7
    items = [(3, 4.0), (2, 2.5), (4, 4.5), (1, 1.0), (3, 3.5)]  # (cost, benefit)
    best = 0.0
    for mask in range(1 << len(items)):
        cost = sum(items[i][0] for i in range(len(items)) if mask >> i & 1)
        val = sum(items[i][1] for i in range(len(items)) if mask >> i & 1)
        if cost <= W:
            best = max(best, val)
    # greedy density order (items sorted by benefit/cost)
    order = sorted(range(len(items)), key=lambda i: -(items[i][1] / items[i][0]))
    rem, gv = W, 0.0
    for i in order:
        if items[i][0] <= rem:
            rem -= items[i][0]
            gv += items[i][1]
    assert best >= gv - 1e-12
    assert best == pytest.approx(8.5, abs=1e-9)  # items 0+2: cost 3+4=7, benefit 4.0+4.5=8.5


# ---------------------------------------------------------------------------
# 7. smoke runner (tiny configuration) and output labels
# ---------------------------------------------------------------------------
def test_phase1_smoke_runner_small_config(tmp_path):
    kwargs = dict(
        archetypes=["fintech"], n_assets=30, seed=1000,
        time_limit=2.0, ablation_time_limit=1.0, sensitivity_time_limit=1.0,
        staffing_multipliers=(1.0, 1.5), lp_relaxation=False, lns_rounds=0, verbose=False,
    )
    a = run_phase1_smoke(out_dir=tmp_path / "a", **kwargs)
    b = run_phase1_smoke(out_dir=tmp_path / "b", **kwargs)
    assert a["complete"] is True and b["complete"] is True

    import pandas as pd

    summary_a = pd.read_csv(a["paths"]["summary"])
    summary_b = pd.read_csv(b["paths"]["summary"])
    abl = pd.read_csv(a["paths"]["ablation"])
    sens = pd.read_csv(a["paths"]["sensitivity"])
    assert len(summary_a) == 1 + len(POLICY_NAMES)  # 5 baselines + MILP-Full
    assert set(summary_a["policy"]) == set(POLICY_NAMES) | {"MILP-Full"}
    assert len(abl) == len(ABLATION_NAMES)
    assert set(abl["ablation"]) == set(ABLATION_NAMES)
    assert len(sens) == 2  # K_q x 1.0 and 1.5
    assert (summary_a["run_label"] == "phase1_smoke").all()
    assert (summary_a["data_label"] == "synthetic").all()
    assert (abl["run_label"] == "phase1_smoke").all() and (abl["data_label"] == "synthetic").all()

    # hard feasibility of MILP-Full rows
    full = summary_a[summary_a["policy"] == "MILP-Full"].iloc[0]
    for k in ("budget_violations", "workforce_violations", "change_window_violations",
              "rto_violations", "precedence_violations"):
        assert int(full[k]) == 0, k

    # determinism of baseline rows (the LP relaxation / baselines do not depend on time limits)
    base_a = summary_a[summary_a["policy"] != "MILP-Full"].reset_index(drop=True)
    base_b = summary_b[summary_b["policy"] != "MILP-Full"].reset_index(drop=True)
    pd.testing.assert_frame_equal(base_a, base_b)

    meta = json.loads(Path(a["meta_path"]).read_text(encoding="utf-8"))
    assert meta["run_label"] == "phase1_smoke"
    assert meta["data_label"] == "synthetic"
    assert "NOT the full E1" in meta["note"]
    for fname, info in meta["files"].items():
        p = Path(a["paths"]["summary"]).parent / fname
        assert info["sha256"] == hashlib.sha256(p.read_bytes()).hexdigest()
    assert "instance" in meta["inputs_sha256"]


# ---------------------------------------------------------------------------
# 8. author metadata / synthetic invariants of the Phase 1 artifacts
# ---------------------------------------------------------------------------
def test_phase1_author_metadata_and_no_affiliation():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    props = ROOT / "docs" / "PROPOSITIONS.md"
    assert props.is_file()
    props_text = props.read_text(encoding="utf-8")
    for token in ("Jongjae Lee", "Independent Researcher", "0009-0001-2693-1482"):
        assert token in readme
        assert token in props_text
    for path in [ROOT / "README.md", props, ROOT / "docs" / "DEVIATIONS.md"] + sorted(
        (ROOT / "src" / "pqc_planner").glob("*.py")
    ):
        text = path.read_text(encoding="utf-8")
        for bad in ("Yonsei", "연세대", "LINA", "라이나"):
            assert bad not in text, f"{bad!r} found in {path}"


def test_phase1_committed_smoke_outputs_are_labelled_synthetic():
    out = ROOT / "results" / "phase1_smoke"
    meta_path = out / "phase1_meta.json"
    assert meta_path.is_file()
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    assert meta["run_label"] == "phase1_smoke"
    assert meta["data_label"] == "synthetic"
    assert "NOT the full E1" in meta["note"]
    assert meta["seed_role"].startswith("smoke seed")
    import pandas as pd

    for fname in ("phase1_smoke_summary.csv", "phase1_ablation.csv", "phase1_capacity_sensitivity.csv"):
        p = out / fname
        assert p.is_file()
        df = pd.read_csv(p)
        assert (df["run_label"] == "phase1_smoke").all()
        assert (df["data_label"] == "synthetic").all()
        assert meta["files"][fname]["sha256"] == hashlib.sha256(p.read_bytes()).hexdigest()
    ab = pd.read_csv(out / "phase1_ablation.csv")
    full = ab[ab["ablation"] == "MILP-Full"].set_index("archetype")["rhey_normalized"]
    rel = ab[ab["ablation"].isin(RELAXING_ABLATIONS)].dropna(subset=["rhey_normalized"])
    for _, r in rel.iterrows():
        assert r["rhey_normalized"] <= full[r["archetype"]] + 1e-6
    nh = ab[ab["ablation"] == "no_hybrid"]
    for _, r in nh.iterrows():
        assert r["rhey_normalized"] >= full[r["archetype"]] - 1e-6
    # zero hard-constraint violations for every MILP-Full solution in the smoke summary
    sm = pd.read_csv(out / "phase1_smoke_summary.csv")
    mf = sm[sm["policy"] == "MILP-Full"]
    for k in ("budget_violations", "workforce_violations", "change_window_violations",
              "rto_violations", "precedence_violations"):
        assert int(mf[k].sum()) == 0, k
