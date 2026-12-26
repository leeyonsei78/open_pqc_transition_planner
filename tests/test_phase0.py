"""Phase 0 unit tests for open_pqc_transition_planner.

Covers: generator determinism, synthetic: true invariant, DAG acyclicity, metric bounds,
baseline feasibility under the shared constraint-enforcing simulator, JSON Schema validation
(CBOM asset record + evidence pack), smoke-runner determinism and environment checks.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from pqc_planner.archetypes import (  # noqa: E402
    ARCHETYPES,
    ARCHETYPE_NAME_ORDER,
    HORIZON_QUARTERS,
    validate_archetype_config,
)
from pqc_planner.baselines import (  # noqa: E402
    POLICY_NAMES,
    build_orders,
    simulate,
    unscheduled_breakdown,
)
from pqc_planner.cli import detect_solvers, run_smoke  # noqa: E402
from pqc_planner.evidence import (  # noqa: E402
    EVIDENCE_CATALOG,
    EVIDENCE_IDS,
    JURISDICTIONS,
    REGIME_MAPPING,
    build_evidence_pack,
    catalog_with_jurisdictions,
    required_evidence_ids,
)
from pqc_planner.generator import dataset_summary, generate_cbom  # noqa: E402
from pqc_planner.metrics import (  # noqa: E402
    asset_aec,
    check_budget,
    check_change_window,
    check_deadlines,
    check_precedence,
    check_rto,
    check_workforce,
    compute_evidence_metrics,
    compute_rhey,
    evaluate_plan,
    quantum_curve,
    route_quarter_loads,
)
from pqc_planner.schema import (  # noqa: E402
    load_schema,
    validate_cbom_record,
    validate_cbom_records,
    validate_evidence_pack,
)

EXPECTED_POLICIES = {
    "deadline_first",
    "mosca_only",
    "criticality_first",
    "greedy_rhey_per_cost",
    "hybrid_first_all",
}


# ---------------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def fintech_1000() -> list[dict]:
    return generate_cbom("fintech", 1000)


@pytest.fixture(scope="module")
def bank_1000() -> list[dict]:
    return generate_cbom("bank", 1000)


@pytest.fixture(scope="module")
def generated_by_archetype() -> dict[str, list[dict]]:
    return {arch: generate_cbom(arch, 1000) for arch in ARCHETYPE_NAME_ORDER}


@pytest.fixture(scope="module")
def fintech_schedules(fintech_1000) -> dict[str, dict]:
    cfg = ARCHETYPES["fintech"]
    return {pol: simulate(fintech_1000, cfg, pol) for pol in POLICY_NAMES}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _topo_order(cbom: list[dict]) -> list[str]:
    ids = [a["asset_id"] for a in cbom]
    id_set = set(ids)
    indeg = {aid: 0 for aid in ids}
    children: dict[str, list[str]] = defaultdict(list)
    for a in cbom:
        for p in a["dependency_parents"]:
            assert p in id_set, f"unknown parent {p} of {a['asset_id']}"
            indeg[a["asset_id"]] += 1
            children[p].append(a["asset_id"])
    queue = [i for i in ids if indeg[i] == 0]
    order: list[str] = []
    while queue:
        node = queue.pop()
        order.append(node)
        for ch in children[node]:
            indeg[ch] -= 1
            if indeg[ch] == 0:
                queue.append(ch)
    return order


# ---------------------------------------------------------------------------
# 1. archetype configuration
# ---------------------------------------------------------------------------
def test_archetype_config_is_well_formed():
    validate_archetype_config()  # raises if any probability table does not sum to 1
    assert set(ARCHETYPES) == set(ARCHETYPE_NAME_ORDER) == {"bank", "insurer", "public_agency", "fintech"}
    assert {k: ARCHETYPES[k]["n_assets"] for k in ARCHETYPES} == {
        "bank": 2000,
        "insurer": 1200,
        "public_agency": 800,
        "fintech": 500,
    }
    for cfg in ARCHETYPES.values():
        assert cfg["budget_total_ncu"] > 0
        assert cfg["workforce_fte_quarters"] > 0
        assert cfg["change_window_minutes"] > 0


# ---------------------------------------------------------------------------
# 2. generator: counts, determinism, synthetic invariant
# ---------------------------------------------------------------------------
def test_generator_counts_and_identifiers(generated_by_archetype):
    for arch, cbom in generated_by_archetype.items():
        cfg = ARCHETYPES[arch]
        assert len(cbom) == cfg["n_assets"]
        ids = [a["asset_id"] for a in cbom]
        assert len(set(ids)) == len(ids)
        assert all(aid.startswith(cfg["prefix"] + "-") for aid in ids)
        assert all(a["archetype"] == arch for a in cbom)
        assert all(a["seed"] == 1000 for a in cbom)


def test_generator_is_deterministic_and_seed_sensitive():
    a = generate_cbom("fintech", 1000)
    b = generate_cbom("fintech", 1000)
    assert a == b
    c = generate_cbom("fintech", 1001)
    assert c != a
    # n_assets override keeps deterministic behaviour
    d1 = generate_cbom("fintech", 1000, n_assets=50)
    d2 = generate_cbom("fintech", 1000, n_assets=50)
    assert d1 == d2
    assert len(d1) == 50
    assert dataset_summary(d1)["n_assets"] == 50


def test_synthetic_invariant_holds_for_all_archetypes(generated_by_archetype):
    for cbom in generated_by_archetype.values():
        for a in cbom:
            assert a["synthetic"] is True
            assert a["provenance"] == "generated"
            assert a["generator_version"] == "0.1.0"
            assert isinstance(a["seed"], int)


def test_synthetic_false_record_is_rejected_by_schema(fintech_1000):
    rec = copy.deepcopy(fintech_1000[0])
    assert validate_cbom_record(rec) == []
    rec["synthetic"] = False
    errs = validate_cbom_record(rec)
    assert errs and any("synthetic" in e for e in errs)


# ---------------------------------------------------------------------------
# 3. DAG acyclicity and structure
# ---------------------------------------------------------------------------
def test_dag_is_acyclic_and_layered(generated_by_archetype):
    for arch, cbom in generated_by_archetype.items():
        order = _topo_order(cbom)
        assert len(order) == len(cbom), f"{arch}: cycle detected in dependency DAG"
        by_id = {a["asset_id"]: a for a in cbom}
        for a in cbom:
            assert a["asset_id"] not in a["dependency_parents"]
            assert len(a["dependency_parents"]) == len(set(a["dependency_parents"]))
            assert a["dag_layer"] in (0, 1, 2)
            for p in a["dependency_parents"]:
                assert by_id[p]["dag_layer"] < a["dag_layer"]
            if a["dag_layer"] == 0:
                assert a["dependency_parents"] == []
        edges = sum(len(a["dependency_parents"]) for a in cbom)
        n = len(cbom)
        assert 0.8 * n <= edges <= 1.25 * n, f"{arch}: edge ratio {edges / n:.3f}"
        parent_nodes = {p for a in cbom for p in a["dependency_parents"]}
        mean_outdeg = edges / len(parent_nodes)
        assert 1.5 <= mean_outdeg <= 2.8, f"{arch}: mean out-degree {mean_outdeg:.2f}"


# ---------------------------------------------------------------------------
# 4. JSON schema validation
# ---------------------------------------------------------------------------
def test_schema_validation_all_archetypes(generated_by_archetype):
    for arch, cbom in generated_by_archetype.items():
        errs = validate_cbom_records(cbom)
        assert errs == [], f"{arch}: first schema error: {errs[0] if errs else ''}"
    schema = load_schema("cbom_asset.schema.json")
    assert schema["properties"]["synthetic"]["const"] is True
    assert schema["additionalProperties"] is False


def test_corrupted_records_fail_validation(fintech_1000):
    base = copy.deepcopy(fintech_1000[0])
    assert validate_cbom_record(base) == []

    bad_cap = copy.deepcopy(base)
    bad_cap["rto_cap_minutes"] = 7
    assert validate_cbom_record(bad_cap)

    extra = copy.deepcopy(base)
    extra["unexpected_field"] = "x"
    assert validate_cbom_record(extra)

    bad_weight = copy.deepcopy(base)
    bad_weight["w_conf"] = 1.5
    assert validate_cbom_record(bad_weight)

    missing = copy.deepcopy(base)
    del missing["asset_id"]
    assert validate_cbom_record(missing)

    bad_ev = copy.deepcopy(base)
    bad_ev["required_evidence"][0]["evidence_id"] = "EV-99"
    assert validate_cbom_record(bad_ev)


# ---------------------------------------------------------------------------
# 5. evidence catalog, required-evidence rules, evidence pack schema
# ---------------------------------------------------------------------------
def test_required_evidence_rules_and_catalog():
    assert EVIDENCE_IDS == [f"EV-{i:02d}" for i in range(1, 13)]
    assert len(EVIDENCE_CATALOG) == 12
    assert [e["evidence_id"] for e in EVIDENCE_CATALOG] == EVIDENCE_IDS
    assert set(REGIME_MAPPING) == set(JURISDICTIONS) == {
        "KR-NIS", "KR-KISA", "KR-FSS", "EU-NIS2", "US-NIST", "UK-NCSC",
    }
    cat = catalog_with_jurisdictions()
    for entry in cat:
        eid = entry["evidence_id"]
        assert entry["jurisdictions"] == [j for j in JURISDICTIONS if eid in REGIME_MAPPING[j]]
        assert len(entry["jurisdictions"]) >= 1
    # every regime covers KR/US/EU/UK labels
    prefixes = {j.split("-")[0] for j in REGIME_MAPPING}
    assert prefixes == {"KR", "EU", "US", "UK"}

    base = required_evidence_ids(
        transition_required=True, asset_type="service", exposure_class="internal",
        migration_path="software", vendor_lag_q=0,
    )
    assert base == ["EV-01", "EV-02", "EV-03", "EV-04", "EV-06", "EV-07", "EV-09"]
    hw = required_evidence_ids(
        transition_required=True, asset_type="hardware", exposure_class="internal",
        migration_path="hardware", vendor_lag_q=0,
    )
    assert "EV-08" in hw and "EV-10" in hw
    third = required_evidence_ids(
        transition_required=True, asset_type="service", exposure_class="third_party",
        migration_path="software", vendor_lag_q=0,
    )
    assert "EV-10" in third and "EV-08" not in third
    non_tr = required_evidence_ids(
        transition_required=False, asset_type="crypto_library", exposure_class="internal",
        migration_path="config", vendor_lag_q=0,
    )
    assert non_tr == ["EV-01", "EV-02", "EV-03"]


def test_evidence_pack_schema_valid(fintech_1000, fintech_schedules):
    subset = fintech_1000[:80]
    result = fintech_schedules["deadline_first"]
    pack = build_evidence_pack(subset, "fintech", 1000, schedule=result["schedule"])
    errs = validate_evidence_pack(pack)
    assert errs == [], f"first evidence pack schema error: {errs[0] if errs else ''}"
    assert pack["synthetic"] is True
    assert len(pack["catalog"]) == 12
    assert set(pack["regime_mapping"]) == set(JURISDICTIONS)
    assert 0.0 <= pack["summary"]["crs"] <= 1.0
    assert 0.0 <= pack["summary"]["aec_mean"] <= 1.0


def test_evidence_pack_rejects_bad_sha_and_non_synthetic(fintech_1000):
    pack = build_evidence_pack(fintech_1000[:40], "fintech", 1000, schedule=None)
    assert validate_evidence_pack(pack) == []
    bad = copy.deepcopy(pack)
    rec = bad["assets"][0]["required_items"][0]
    rec["status"] = "valid"
    rec["sha256"] = "not-a-sha"
    rec["issued_at"] = "2026-12-01T00:00:00Z"
    rec["expires_at"] = "2027-12-01T00:00:00Z"
    rec["reviewer_independent"] = True
    assert validate_evidence_pack(bad)
    non_syn = copy.deepcopy(pack)
    non_syn["synthetic"] = False
    assert validate_evidence_pack(non_syn)


# ---------------------------------------------------------------------------
# 6. metric bounds and definitions
# ---------------------------------------------------------------------------
def test_quantum_curve_bounds_and_monotonic():
    F = quantum_curve()
    assert F.shape == (HORIZON_QUARTERS,)
    assert (F > 0).all() and (F < 1).all()
    assert (F[1:] > F[:-1]).all()
    # quarter index 31 ends at year 2035.0 => F = 0.5 for Z = 2035
    assert abs(float(F[31]) - 0.5) < 1e-9


def test_route_loads_conservation(fintech_1000):
    for a in fintech_1000:
        if not a["transition_required"]:
            continue
        # direct route at a valid milestone
        m = int(a["duration_direct_q"]) - 1 + 3
        loads = route_quarter_loads(a, "D", m)
        assert sum(x["cost"] for x in loads) == pytest.approx(a["cost_direct_ncu"], rel=1e-9)
        assert sum(x["work"] for x in loads) == pytest.approx(a["cost_direct_ncu"] + a["evidence_work_pw"], rel=1e-9)
        assert sum(x["window"] for x in loads) == pytest.approx(a["rto_minutes"], rel=1e-9)
        assert all(0 <= x["quarter"] <= HORIZON_QUARTERS - 1 for x in loads)
        # hybrid route
        mh = int(a["duration_hybrid_q"]) - 1 + 2
        if mh + int(a["vendor_readiness_lag_q"]) <= HORIZON_QUARTERS - 1:
            loads_h = route_quarter_loads(a, "H", mh)
            assert sum(x["cost"] for x in loads_h) == pytest.approx(a["cost_hybrid_ncu"], rel=1e-9)
            assert sum(x["work"] for x in loads_h) == pytest.approx(
                a["cost_hybrid_ncu"] + a["evidence_work_pw"], rel=1e-9
            )
            assert sum(x["window"] for x in loads_h) == pytest.approx(a["rto_hybrid_minutes"], rel=1e-9)
            assert max(x["quarter"] for x in loads_h) == mh + int(a["vendor_readiness_lag_q"])
        # route loads before quarter 0 must raise
        with pytest.raises(ValueError):
            route_quarter_loads(a, "D", -1)


def test_rhey_bounds_and_no_action_baseline(fintech_1000):
    empty = compute_rhey(fintech_1000, {})
    assert empty["rhey_normalized"] == pytest.approx(1.0)
    assert empty["rhey_weighted"] == pytest.approx(empty["rhey_no_action"])
    assert empty["rhey_no_action"] > 0

    # transition every transition-required asset directly at m=0 -> smallest RHEY reachable
    sched0 = {
        a["asset_id"]: {"route": "D", "start": 0, "milestone": 0, "final": 0}
        for a in fintech_1000
        if a["transition_required"]
    }
    r0 = compute_rhey(fintech_1000, sched0)
    assert r0["rhey_weighted"] <= empty["rhey_weighted"] + 1e-9
    assert r0["rhey_normalized"] < 1.0
    assert r0["rhey_unweighted"] == pytest.approx(0.0)
    # z starts at quarter 0: no exposure for t >= 0 -> RHEY == 0
    assert r0["rhey_weighted"] == pytest.approx(0.0, abs=1e-9)

    # later milestones monotonically increase RHEY
    def direct_at(m):
        return {
            a["asset_id"]: {"route": "D", "start": m, "milestone": m, "final": m}
            for a in fintech_1000
            if a["transition_required"]
        }

    r5 = compute_rhey(fintech_1000, direct_at(5))
    r20 = compute_rhey(fintech_1000, direct_at(20))
    assert 0 < r5["rhey_weighted"] < r20["rhey_weighted"] < empty["rhey_weighted"]

    # hybrid-first: signature exposure persists to the final quarter
    a = next(a for a in fintech_1000 if a["transition_required"] and a["w_sig"] > 0 and a["vendor_readiness_lag_q"] > 0)
    only = {a["asset_id"]: {"route": "H", "start": 0, "milestone": 0, "final": int(a["vendor_readiness_lag_q"])}}
    rh = compute_rhey([a], only)["rhey_weighted"]
    rd = compute_rhey([a], {a["asset_id"]: {"route": "D", "start": 0, "milestone": 0, "final": 0}})["rhey_weighted"]
    assert rd == pytest.approx(0.0, abs=1e-9)
    assert rh > 0.0


def test_metric_bounds_all_policies(fintech_1000, bank_1000, fintech_schedules):
    for cbom, arch in ((fintech_1000, "fintech"), (bank_1000, "bank")):
        cfg = ARCHETYPES[arch]
        for pol in POLICY_NAMES:
            res = fintech_schedules[pol] if arch == "fintech" else simulate(cbom, cfg, pol)
            row = evaluate_plan(cbom, res["schedule"], cfg)
            assert 0.0 <= row["rhey_normalized"] <= 1.0
            assert row["rhey_weighted"] <= row["rhey_no_action"] + 1e-6
            assert 0.0 <= row["rhey_unweighted"] <= row["n_transition_required"] * HORIZON_QUARTERS * 0.25
            assert 0.0 <= row["crs"] <= 1.0
            assert 0.0 <= row["aec_mean"] <= 1.0
            assert 0.0 <= row["aec_mean_transition_required"] <= 1.0
            assert 0.0 <= row["evidence_gate_pass_rate"] <= 1.0
            assert 0.0 <= row["budget_utilization"] <= 1.0 + 1e-6
            assert 0.0 <= row["workforce_utilization"] <= 1.0 + 1e-6
            assert 0.0 <= row["deadline_compliance_rate"] <= 1.0
            assert 0.0 <= row["hybrid_share"] <= 1.0
            assert row["deadline_met"] + row["deadline_missed"] == row["n_transition_required"]
            assert row["n_transitioned"] + row["n_unscheduled"] == row["n_transition_required"]
            assert row["transition_rate"] == pytest.approx(
                row["n_transitioned"] / row["n_transition_required"], abs=1e-6
            )


def test_evidence_metrics_gate_and_crs(fintech_1000):
    empty = compute_evidence_metrics(fintech_1000, {})
    assert empty["evidence_gate_pass_rate"] == 0.0
    assert 0.0 < empty["crs"] < 1.0
    # every transition-required asset starts without post-transition evidence
    for a in fintech_1000:
        if a["transition_required"]:
            assert a["initial_aec"] < 1.0
            assert asset_aec(a, {}) == a["initial_aec"]

    full = {
        a["asset_id"]: {"route": "D", "start": 0, "milestone": 0, "final": 0}
        for a in fintech_1000
        if a["transition_required"]
    }
    got = compute_evidence_metrics(fintech_1000, full)
    assert got["evidence_gate_pass_rate"] == pytest.approx(1.0)
    assert got["aec_mean_transition_required"] == pytest.approx(1.0)
    # CRS must rise when transitioned assets' evidence becomes valid
    assert got["crs"] > empty["crs"]
    assert got["crs"] <= 1.0


# ---------------------------------------------------------------------------
# 7. baseline simulator: feasibility, schedule well-formedness, determinism
# ---------------------------------------------------------------------------
def test_policy_names_fixed():
    assert set(POLICY_NAMES) == EXPECTED_POLICIES
    assert len(POLICY_NAMES) == 5


@pytest.mark.parametrize("archetype", ["fintech", "bank"])
def test_baseline_feasibility_and_schedule_wellformed(archetype, request):
    cbom = request.getfixturevalue("fintech_1000" if archetype == "fintech" else "bank_1000")
    cfg = ARCHETYPES[archetype]
    tr_ids = {a["asset_id"] for a in cbom if a["transition_required"]}
    by_id = {a["asset_id"]: a for a in cbom}

    for pol in POLICY_NAMES:
        res = simulate(cbom, cfg, pol)
        schedule = res["schedule"]
        unscheduled = res["unscheduled"]

        # every constraint checker passes
        assert check_budget(cbom, schedule, cfg)["quarterly_violation_count"] == 0
        assert check_workforce(cbom, schedule, cfg)["quarterly_violation_count"] == 0
        assert check_change_window(cbom, schedule, cfg)["quarterly_violation_count"] == 0
        assert check_rto(cbom, schedule)["violations"] == []
        assert check_precedence(cbom, schedule)["violation_count"] == 0

        # plan covers exactly the transition-required assets (scheduled or unscheduled)
        assert set(schedule) | set(unscheduled) == tr_ids
        assert not (set(schedule) & set(unscheduled))
        assert set(unscheduled.values()) <= {"rto_cap", "precedence_blocked", "capacity_or_horizon"}
        assert sum(unscheduled_breakdown(res).values()) == len(unscheduled)

        # schedule entries well-formed
        for aid, entry in schedule.items():
            a = by_id[aid]
            assert entry["route"] in ("D", "H")
            L = a["duration_direct_q"] if entry["route"] == "D" else a["duration_hybrid_q"]
            assert entry["start"] == entry["milestone"] - L + 1
            assert 0 <= entry["start"] <= entry["milestone"] <= HORIZON_QUARTERS - 1
            if entry["route"] == "D":
                assert entry["final"] == entry["milestone"]
                rto = a["rto_minutes"]
            else:
                assert entry["final"] == entry["milestone"] + a["vendor_readiness_lag_q"]
                assert entry["final"] <= HORIZON_QUARTERS - 1
                rto = a["rto_hybrid_minutes"]
            assert rto <= a["rto_cap_minutes"]
            # rule: non-transition-required assets never scheduled
            assert a["transition_required"]

        # precedence: scheduled child starts at/after every transition-required parent's milestone
        for a in cbom:
            entry = schedule.get(a["asset_id"])
            if not entry:
                continue
            for pid in a["dependency_parents"]:
                if pid not in tr_ids:
                    continue
                assert pid in schedule, f"{pol}: child {a['asset_id']} scheduled while parent {pid} is not"
                assert entry["start"] >= schedule[pid]["milestone"]

        # every RTO-blocked asset (no route satisfies the cap) is not scheduled
        blocked = set(check_rto(cbom, schedule)["rto_blocked_ids"])
        assert blocked.isdisjoint(schedule)


def test_simulator_determinism(fintech_1000):
    cfg = ARCHETYPES["fintech"]
    for pol in POLICY_NAMES:
        r1 = simulate(fintech_1000, cfg, pol)
        r2 = simulate(fintech_1000, cfg, pol)
        assert r1 == r2


def test_build_orders_covers_transition_required(fintech_1000):
    orders = build_orders(fintech_1000)
    assert set(orders) == EXPECTED_POLICIES
    tr_ids = {a["asset_id"] for a in fintech_1000 if a["transition_required"]}
    for pol, seq in orders.items():
        assert set(seq) == tr_ids
        assert len(seq) == len(tr_ids)
    # deadline_first is non-decreasing in deadline quarter
    by_id = {a["asset_id"]: a for a in fintech_1000}
    deadlines = [by_id[a]["deadline_quarter"] for a in orders["deadline_first"]]
    assert deadlines == sorted(deadlines)


def test_deadline_checker_consistency(fintech_1000, fintech_schedules):
    res = fintech_schedules["deadline_first"]
    dl = check_deadlines(fintech_1000, res["schedule"])
    assert dl["deadline_met"] + dl["deadline_missed"] == sum(1 for a in fintech_1000 if a["transition_required"])
    assert 0 <= dl["tier1_met"] <= dl["tier1_total"]


# ---------------------------------------------------------------------------
# 8. smoke runner: outputs, determinism, labels
# ---------------------------------------------------------------------------
def test_smoke_runner_outputs_and_determinism(tmp_path):
    a = run_smoke(tmp_path / "a", seeds=[1000], archetypes=["fintech"])
    b = run_smoke(tmp_path / "b", seeds=[1000], archetypes=["fintech"])

    csv_a = Path(a["csv_path"])
    csv_b = Path(b["csv_path"])
    assert csv_a.is_file() and Path(a["meta_path"]).is_file()
    assert csv_a.read_bytes() == csv_b.read_bytes()

    df = a["summary"]
    assert len(df) == len(POLICY_NAMES)
    assert set(df["policy"]) == EXPECTED_POLICIES
    assert (df["run_label"] == "smoke").all()
    assert (df["data_label"] == "synthetic").all()
    for col in ("rhey_normalized", "crs", "aec_mean", "budget_utilization", "rto_violations"):
        assert col in df.columns
    for col in (
        "budget_violations", "workforce_violations", "change_window_violations",
        "rto_violations", "precedence_violations",
    ):
        assert int(df[col].sum()) == 0

    meta = a["meta"]
    assert meta["run_label"] == "smoke"
    assert meta["data_label"] == "synthetic"
    assert meta["seeds"] == [1000]
    sha = hashlib.sha256(csv_a.read_bytes()).hexdigest()
    assert meta["files"]["smoke_summary.csv"]["sha256"] == sha
    assert meta["files"]["smoke_summary.csv"]["rows"] == len(POLICY_NAMES)
    prereg = ROOT / "docs" / "PREREGISTRATION.md"
    assert meta["preregistration_sha256"] == hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert meta["solver_availability"]["scipy_optimize_milp"] is True


# ---------------------------------------------------------------------------
# 9. environment: solver availability for Phase 1
# ---------------------------------------------------------------------------
def test_solver_detection_reports_highs():
    info = detect_solvers()
    assert info["scipy_optimize_milp"] is True
    assert "HiGHS" in info["milp_solver"]
    assert info["recommended_phase1_solver"] == "HiGHS via scipy.optimize.milp"


# ---------------------------------------------------------------------------
# 10. document guards: author metadata / no affiliation / preregistration content
# ---------------------------------------------------------------------------
def test_no_affiliation_or_real_institution_leak():
    forbidden = ["Yonsei", "연세대", "LINA", "라이나"]
    files = [ROOT / "README.md", ROOT / "CITATION.cff"]
    files += sorted((ROOT / "docs").glob("*.md"))
    files += sorted((ROOT / "src" / "pqc_planner").glob("*.py"))
    files += sorted((ROOT / "schemas").glob("*.json"))
    for path in files:
        text = path.read_text(encoding="utf-8")
        for token in forbidden:
            assert token not in text, f"forbidden token {token!r} found in {path}"


def test_preregistration_contains_frozen_design():
    text = (ROOT / "docs" / "PREREGISTRATION.md").read_text(encoding="utf-8")
    for token in (
        "H1", "H2", "H3", "H4", "H5", "H6",
        "1000–1019", "2000–2004",
        "2,000", "1,200", "800", "500",
        "2026-12-23", "18-2", "IJCIP",
        "Jongjae Lee", "Independent Researcher", "0009-0001-2693-1482",
        "RHEY", "CRS", "AEC",
    ):
        assert token in text, f"missing token {token!r} in PREREGISTRATION.md"
