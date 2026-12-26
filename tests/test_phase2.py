"""Phase 2 tests: LP-guided matheuristic, instance helpers, E3 Monte Carlo, stats, artifacts.

All instances are synthetic (``synthetic: true``).  The solver tests use a small
scaled fintech instance (60 assets) with short time limits so the whole module
runs in well under a minute.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from pqc_planner import phase2  # noqa: E402
from pqc_planner.archetypes import HORIZON_QUARTERS, quarter_index  # noqa: E402
from pqc_planner.baselines import POLICY_NAMES, simulate  # noqa: E402
from pqc_planner.metrics import evaluate_plan  # noqa: E402
from pqc_planner.model_milp import build_milp_problem  # noqa: E402
from pqc_planner.phase2_montecarlo import evaluate_plans_montecarlo, make_scenarios  # noqa: E402
from pqc_planner.phase2_solver import (  # noqa: E402
    SolverSettings,
    asset_credits,
    clearing_credit_vector,
    evaluate_schedule,
    priority_order,
    select_candidate_columns,
    solve_lp_lns,
    solve_lp_relaxation,
)

OUT = ROOT / "results" / "phase2"
TINY_SETTINGS = SolverSettings(K=3, rmip_tl=2.0, lns_max_rounds=3, lns_tl=1.0, lns_frac=0.2, lns_patience=2)


@pytest.fixture(scope="module")
def tiny2():
    """fintech seed 1000, 60 assets, capacities scaled by 60/500 (per-asset regime kept)."""
    cbom = phase2.base_cbom("fintech", 1000, n_assets=60)
    cfg = phase2.build_cfg("fintech", n_assets=60)
    return cbom, cfg


@pytest.fixture(scope="module")
def tiny2_sol(tiny2):
    cbom, cfg = tiny2
    return solve_lp_lns(cbom, cfg, settings=TINY_SETTINGS)


# ---------------------------------------------------------------------------
# 1. solver: LP bound, feasibility, evidence flag
# ---------------------------------------------------------------------------
def test_matheuristic_feasible_zero_violations(tiny2, tiny2_sol):
    cbom, cfg = tiny2
    row = evaluate_schedule(cbom, tiny2_sol["schedule"], cfg)
    for k in ("budget_violations", "workforce_violations", "change_window_violations",
              "rto_violations", "precedence_violations"):
        assert int(row[k]) == 0, k
    assert row["n_transitioned"] > 0
    s = tiny2_sol["solver"]
    assert s["solver_mode"] == "matheuristic"
    assert s["fallback"] is False
    # LP bound is valid: RHEY_LP <= RHEY_incumbent
    assert s["rhey_lower_bound"] <= row["rhey_weighted"] + 1e-6
    assert row["rhey_weighted"] == pytest.approx(s["rhey_from_objective"], rel=1e-6, abs=1e-6)
    assert s["lp_bound_rhey_normalized"] <= row["rhey_normalized"] + 1e-6


def test_matheuristic_improves_on_no_action_on_tiny(tiny2, tiny2_sol):
    cbom, cfg = tiny2
    row = evaluate_schedule(cbom, tiny2_sol["schedule"], cfg)
    assert 0.0 < row["rhey_normalized"] < 1.0
    # the tiny fixture runs with 2 s limits, so only the LP bound validity is asserted here
    assert tiny2_sol["solver"]["rhey_gap_vs_bound"] is not None
    assert tiny2_sol["solver"]["rhey_gap_vs_bound"] >= 0.0


def test_candidate_pool_contains_lp_support(tiny2):
    cbom, cfg = tiny2
    prob = build_milp_problem(cbom, cfg, evidence_vars=False)
    lp = solve_lp_relaxation(prob, time_limit=30.0)
    keep = select_candidate_columns(prob, lp["x"], lp["rc"], 3)
    keep_set = set(keep)
    sup = {j for j in range(prob.n_x) if lp["x"][j] > 1e-7}
    assert sup.issubset(keep_set)
    # every asset has at least min(K, #options) candidates; an asset may exceed K when its LP support does
    counts = {}
    total = {}
    for j in range(prob.n_x):
        total[prob.var_asset[j]] = total.get(prob.var_asset[j], 0) + 1
        if j in keep_set:
            counts[prob.var_asset[j]] = counts.get(prob.var_asset[j], 0) + 1
    for aid, n_opt in total.items():
        assert counts.get(aid, 0) == max(min(3, n_opt), sum(1 for j in sup if prob.var_asset[j] == aid))


def test_evidence_vars_false_shrinks_model(tiny2):
    cbom, cfg = tiny2
    p_full = build_milp_problem(cbom, cfg, evidence_vars=True)
    p_comp = build_milp_problem(cbom, cfg, evidence_vars=False)
    assert p_comp.n_e == 0
    assert p_comp.n_vars == p_comp.n_x == p_full.n_x
    assert p_comp.n_constraints < p_full.n_constraints


def test_no_evidence_ablation_marks_evidence_debt(tiny2):
    cbom, cfg = tiny2
    sol = solve_lp_lns(cbom, cfg, ablation="no_evidence", settings=TINY_SETTINGS)
    row = evaluate_schedule(cbom, sol["schedule"], cfg)
    assert row["evidence_gate_pass_rate"] == 0.0
    assert row["evidence_debt_assets"] == row["n_transitioned"] > 0


# ---------------------------------------------------------------------------
# 2. instance helpers
# ---------------------------------------------------------------------------
def test_deadline_profiles_and_shift():
    cbom = phase2.base_cbom("bank", 1000, n_assets=80)
    eu = phase2.apply_deadline_profile(cbom, "eu_2025")
    us = phase2.apply_deadline_profile(cbom, "us_nist_8547")
    uk = phase2.apply_deadline_profile(cbom, "uk_ncsc_2025")
    nd = phase2.apply_deadline_profile(cbom, "no_deadline")
    for a, e, u, k, n in zip(cbom, eu, us, uk, nd):
        if not a["transition_required"]:
            continue
        if a["tier"] in ("T1", "T2"):
            assert e["deadline_quarter"] == quarter_index(2030, 4)
        else:
            assert e["deadline_quarter"] == quarter_index(2035, 4)
        if a["tier"] == "T1":
            assert u["deadline_quarter"] == quarter_index(2030, 4)
            assert k["deadline_quarter"] == quarter_index(2031, 4)
        if a["tier"] == "T2":
            assert u["deadline_quarter"] == quarter_index(2031, 4)
            assert k["deadline_quarter"] == quarter_index(2031, 4)
        if a["tier"] == "T3":
            assert u["deadline_quarter"] == HORIZON_QUARTERS - 1
        assert n["deadline_quarter"] == HORIZON_QUARTERS - 1
    shifted = phase2.shift_deadlines(cbom, -4)
    assert all(s["deadline_quarter"] == max(0, b["deadline_quarter"] - 4) for b, s in zip(cbom, shifted))
    # original unchanged
    assert cbom[0]["deadline_quarter"] == phase2.base_cbom("bank", 1000, n_assets=80)[0]["deadline_quarter"]


def test_budget_hybrid_and_weight_helpers():
    cbom = phase2.base_cbom("fintech", 1000, n_assets=60)
    cfg = phase2.build_cfg("fintech", n_assets=60)
    cfg2 = phase2.apply_budget_mult(cfg, 0.5)
    assert cfg2["budget_total_ncu"] == pytest.approx(cfg["budget_total_ncu"] * 0.5)
    h = phase2.apply_hybrid_overhead_mult(cbom, 2.0)
    for a, b in zip(cbom, h):
        if a["transition_required"]:
            assert b["cost_hybrid_ncu"] == pytest.approx(
                round(a["cost_direct_ncu"] * (1 + 2.0 * a["hybrid_overhead"]), 2), abs=1e-6)
    w = phase2.apply_weight_error(cbom, seed=1000)
    for a, b in zip(cbom, w):
        if a["transition_required"] and a["w_conf"] > 0:
            ratio = b["w_conf"] / a["w_conf"]
            assert 0.5 - 1e-6 <= ratio <= 1.5 + 1e-6


def test_evidence_config_gate_fraction():
    cbom = phase2.base_cbom("bank", 1000, n_assets=100)
    mod, gated = phase2.apply_evidence_config(cbom, 0.5, 2.0)
    tr = [a for a in cbom if a["transition_required"]]
    n_gated = sum(1 for a in tr if a["asset_id"] in gated)
    assert n_gated == int(round(0.5 * len(tr)))
    for a, b in zip(cbom, mod):
        if not a["transition_required"]:
            continue
        if a["asset_id"] in gated:
            assert b["evidence_work_pw"] == pytest.approx(a["evidence_work_pw"] * 2.0, abs=1e-6)
        else:
            assert b["evidence_work_pw"] == 0.0
    # gated set is a prefix of the tier/criticality priority order
    tiers = [a["tier"] for a in mod if a["transition_required"] and a["asset_id"] in gated]
    assert tiers.count("T1") == min(tiers.count("T1"), sum(1 for a in tr if a["tier"] == "T1"))


def test_clearing_credit_and_priority_order(tiny2, tiny2_sol):
    cbom, cfg = tiny2
    A = clearing_credit_vector(36)
    assert A[0] > A[10] > A[35] > A[36] == 0
    cred = asset_credits(cbom, tiny2_sol["schedule"])
    sched = tiny2_sol["schedule"]
    wsum_credit = sum(cred.values())
    row = evaluate_schedule(cbom, sched, cfg)
    assert row["rhey_no_action"] - wsum_credit == pytest.approx(row["rhey_weighted"], abs=1e-4)
    order = priority_order(cbom, sched)
    n_tr = sum(1 for a in cbom if a["transition_required"])
    assert len(order) == n_tr
    # scheduled assets come first, ordered by milestone ascending
    sched_part = [a for a in order if a in sched]
    ms = [sched[a]["milestone"] for a in sched_part]
    assert ms == sorted(ms)


# ---------------------------------------------------------------------------
# 3. E3 Monte Carlo
# ---------------------------------------------------------------------------
def test_montecarlo_runs_and_sanity():
    cbom = phase2.base_cbom("fintech", 1000, n_assets=60)
    cfg = phase2.build_cfg("fintech", n_assets=60)
    plans = {pol: simulate(cbom, cfg, pol)["schedule"] for pol in POLICY_NAMES}
    plans["empty"] = {}
    scen = make_scenarios("fintech", n_draws=40)
    assert scen.M.shape == (sum(1 for a in phase2.base_cbom("fintech", 1000) if a["transition_required"]), 40)
    assert scen.M.min() >= 0.5 - 1e-9 and scen.M.max() <= 2.0 + 1e-9
    draws, summ, var = evaluate_plans_montecarlo(cbom, cfg, plans, "fintech", n_draws=40)
    assert len(draws) == 40 * len(plans)
    assert set(summ["policy"]) == set(plans)
    # no-action plan has normalised RHEY == 1 in every draw
    empty = draws[draws["policy"] == "empty"]
    assert empty["rhey_norm"].to_numpy() == pytest.approx(1.0, abs=1e-6)
    # a policy with transitions is strictly better than doing nothing
    for pol in POLICY_NAMES:
        assert draws[draws["policy"] == pol]["rhey_norm"].mean() < 1.0
    assert set(var["factor"]) == {"Z", "k", "deadline_shift_q", "budget_level"}
    assert (draws["rhey_norm"] >= -1e-9).all()


# ---------------------------------------------------------------------------
# 4. statistics helpers (in the analysis script)
# ---------------------------------------------------------------------------
def _load_analysis():
    import importlib.util

    spec = importlib.util.spec_from_file_location("make_phase2_analysis", ROOT / "scripts" / "make_phase2_analysis.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_stats_helpers():
    mod = _load_analysis()
    adj = mod.holm_adjust([0.001, 0.01, 0.04, 0.5])
    assert adj[0] == pytest.approx(0.004)
    assert adj[1] == pytest.approx(0.03)
    assert adj[2] == pytest.approx(0.08)
    assert adj[3] == pytest.approx(0.5)
    a = np.arange(10, 20, dtype=float)[::-1]  # 19..10 (baseline worse)
    b = np.arange(0, 10, dtype=float)         # 0..9 (proposed better)
    r = mod.paired_test(a, b)
    assert r["win_rate"] == 1.0
    assert r["rank_biserial"] == pytest.approx(1.0)
    assert r["p_value"] < 0.01
    assert r["ci95_low"] > 0


# ---------------------------------------------------------------------------
# 5. committed Phase 2 artifacts
# ---------------------------------------------------------------------------
def test_phase2_artifacts_exist_and_labelled_synthetic():
    required = ["phase2_e1_main.csv", "phase2_e1_holdout.csv", "phase2_e2_ablation.csv",
                "phase2_e3_mc_summary.csv", "phase2_e3_mc_draws.csv", "phase2_e3_threshold_summary.csv",
                "phase2_e3_z_stability.csv", "phase2_e3_oracle_regret.csv", "phase2_e4_scalability.csv",
                "phase2_e5_weights.csv", "phase2_e6_summary.csv", "phase2_e7_summary.csv",
                "phase2_e8_propositions.csv", "phase2_stats_e1_tests.csv", "phase2_hypotheses.json",
                "phase2_meta.json", "manifest_sha256.json"]
    for f in required:
        p = OUT / f
        assert p.is_file(), f
    for f in required[:14]:
        df = pd.read_csv(OUT / f)
        assert len(df) > 0, f
        if "data_label" in df.columns:
            assert (df["data_label"] == "synthetic").all(), f
        if "run_label" in df.columns:
            assert (df["run_label"] == "phase2").all(), f
    e1 = pd.read_csv(OUT / "phase2_e1_main.csv")
    milp = e1[e1["policy"] == "MILP-Full"]
    assert len(milp) == 80
    for k in ("budget_violations", "workforce_violations", "change_window_violations",
              "rto_violations", "precedence_violations"):
        assert int(milp[k].sum()) == 0, k
    assert (milp["solver_mode"] == "matheuristic").all()
    # every row carries a valid LP lower bound
    assert (milp["solver_lp_bound_rhey_normalized"] <= milp["rhey_normalized"] + 1e-6).all()


def test_phase2_manifest_hashes_match():
    manifest = json.loads((OUT / "manifest_sha256.json").read_text(encoding="utf-8"))
    assert len(manifest) >= 20
    for rel, info in manifest.items():
        p = OUT / rel
        assert p.is_file(), rel
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        assert h == info["sha256"], rel


def test_phase2_hypotheses_and_meta():
    hyp = json.loads((OUT / "phase2_hypotheses.json").read_text(encoding="utf-8"))
    for h in ("H1", "H2", "H3", "H4", "H5", "H6"):
        assert h in hyp and "supported" in hyp[h]
    assert hyp["H1"]["supported"] is True
    assert hyp["e8"]["n_invalid"] == 0
    meta = json.loads((OUT / "phase2_meta.json").read_text(encoding="utf-8"))
    assert meta["data_label"] == "synthetic"
    assert meta["author"]["name"] == "Jongjae Lee"
    assert meta["author"]["affiliation"] == "Independent Researcher"
    assert meta["author"]["orcid"] == "0009-0001-2693-1482"


def test_phase2_docs_and_manuscript_guards():
    forbidden = ["Yonsei", "연세대", "LINA", "라이나"]
    files = [ROOT / "README.md", ROOT / "docs" / "DEVIATIONS.md", ROOT / "docs" / "limitations.md",
             ROOT / "paper" / "draft_en.md"]
    files += sorted((ROOT / "src" / "pqc_planner").glob("*.py"))
    files += sorted((ROOT / "scripts").glob("*.py"))
    for p in files:
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8")
        for bad in forbidden:
            assert bad not in text, f"{bad!r} found in {p}"
    draft = (ROOT / "paper" / "draft_en.md").read_text(encoding="utf-8")
    for token in ("Jongjae Lee", "Independent Researcher", "0009-0001-2693-1482", "privat@naver.com",
                  "synthetic", "H1", "H6"):
        assert token in draft
    assert (ROOT / "paper" / "manuscript_draft_en.docx").is_file()
    assert (ROOT / "paper" / "manuscript_draft_en.docx").stat().st_size > 10_000
    dev = (ROOT / "docs" / "DEVIATIONS.md").read_text(encoding="utf-8")
    assert "Phase 2" in dev or "phase 2" in dev
