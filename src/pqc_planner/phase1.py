"""Phase 1 small-scale E1/E2 smoke & ablation benchmark (SYNTHETIC ONLY).

What this module runs
---------------------
For each archetype in ``archetypes`` and the smoke seed (default 1000) a
**scaled** synthetic instance of ``n_assets`` assets (default 150) is drawn
from the deterministic Phase 0 generator
(``generate_cbom(archetype, seed, n_assets=n)``) and its quarterly capacity
caps are scaled by ``alpha = n_assets / archetype_n_assets`` so that the
per-asset capacity regime of the full archetype is preserved:

    budget_total_ncu   * alpha      B_q = budget / T
    workforce_fte_quarters * alpha   K_q = workforce * 12 person-weeks
    change_window_minutes * alpha    R_q = change window minutes

On every scaled instance the runner computes

1. **Main comparison (E1 smoke)** -- the five Phase 0 baselines
   (``deadline_first``, ``mosca_only``, ``criticality_first``,
   ``greedy_rhey_per_cost``, ``hybrid_first_all``) versus ``MILP-Full``;
2. **Constraint ablations (E2 smoke)** -- the six-ablation interface of
   ``model_milp``: ``MILP-Full``, ``no_precedence``, ``no_rto``,
   ``no_hybrid``, ``no_staffing``, ``no_evidence`` (shadow-price / delta
   analysis: ``delta_rhey_vs_full = RHEY(ablation) - RHEY(MILP-Full)``);
3. **Capacity-regime sensitivity** -- ``MILP-Full`` with the quarterly
   staffing cap multiplied by ``K_q x {1.0, 1.5, 2.0}`` (1.0 is the main
   ``MILP-Full`` run), addressing the Phase 0 finding that quarterly
   workforce was the binding bottleneck (utilisation ~99%, budget unspent).

Everything is labelled ``run_label = phase1_smoke`` and
``data_label = synthetic``.  These rows are **smoke evidence only** -- they are
NOT the full E1-E8 main-run evidence (Phase 2: 4 archetypes x 20 main seeds,
Monte Carlo 1,000 draws, holdout seeds 2000-2004).

Resumability
------------
A time-limited HiGHS solve takes up to ``time_limit`` seconds, so the runner
writes every finished solve to ``<out>/_progress.json`` (keyed by task) and
skips keys that are already present when called again (``force=True`` starts
over).  ``max_seconds`` stops launching new solves after the given wall time
so that the run can be split across several invocations.  When every task for
the requested archetypes is present, the CSVs and ``phase1_meta.json`` are
written (``complete=True``).
"""

from __future__ import annotations

import copy
import hashlib
import json
import platform
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np
import pandas as pd

from . import GENERATOR_VERSION, __version__
from .archetypes import (
    ARCHETYPES,
    ARCHETYPE_NAME_ORDER,
    DEFAULT_JURISDICTION,
    DELTA_YEARS,
    HORIZON_QUARTERS,
    START_YEAR,
)
from .baselines import POLICY_NAMES, simulate, unscheduled_breakdown
from .generator import generate_cbom
from .metrics import evaluate_plan
from .model_milp import (
    ABLATION_NAMES,
    RELAXING_ABLATIONS,
    RESTRICTING_ABLATIONS,
    evaluate_milp_plan,
    solve_milp,
)

SMOKE_RUN_LABEL = "phase1_smoke"
DATA_LABEL = "synthetic"
DEFAULT_N_ASSETS = 150
DEFAULT_SEED = 1000
STAFFING_MULTIPLIERS: tuple[float, ...] = (1.0, 1.5, 2.0)
DEFAULT_TIME_LIMIT_S = 60.0
DEFAULT_ABLATION_TIME_LIMIT_S = 30.0
DEFAULT_SENSITIVITY_TIME_LIMIT_S = 30.0
DEFAULT_LNS_ROUNDS = 3
DEFAULT_LNS_TIME_LIMIT_S = 8.0
DEFAULT_LNS_FREE_FRACTION = 0.4
DEFAULT_LNS_SEED = 12345
DEFAULT_LNS_TARGET_GAP = 0.02

PROGRESS_FILE = "_progress.json"

_METRIC_COLUMNS = [
    "n_assets",
    "n_transition_required",
    "n_transitioned",
    "n_unscheduled",
    "transition_rate",
    "rhey_weighted",
    "rhey_unweighted",
    "rhey_no_action",
    "rhey_normalized",
    "rhey_reduction_vs_no_action",
    "crs",
    "aec_mean",
    "aec_mean_transition_required",
    "evidence_gate_pass_rate",
    "evidence_debt_assets",
    "budget_total_ncu",
    "budget_used_ncu",
    "budget_utilization",
    "max_quarter_budget_utilization",
    "workforce_capacity_pw",
    "workforce_used_pw",
    "workforce_utilization",
    "max_quarter_workforce_utilization",
    "max_quarter_change_window_utilization",
    "budget_violations",
    "workforce_violations",
    "change_window_violations",
    "rto_violations",
    "rto_violation_minutes",
    "rto_blocked_assets",
    "precedence_violations",
    "hybrid_adopted",
    "hybrid_share",
    "deadline_met",
    "deadline_missed",
    "deadline_compliance_rate",
    "tier1_met",
    "tier1_total",
    "tier1_compliance_rate",
    "tier2_compliance_rate",
    "tier3_compliance_rate",
]


# ---------------------------------------------------------------------------
# Scaled synthetic instance
# ---------------------------------------------------------------------------
def make_scaled_instance(
    archetype: str,
    seed: int = DEFAULT_SEED,
    n_assets: int = DEFAULT_N_ASSETS,
    profile: str = DEFAULT_JURISDICTION,
) -> tuple[list[dict[str, Any]], dict[str, Any], float]:
    """Deterministic scaled synthetic instance ``(cbom, cfg, alpha)``.

    The CBOM is the first ``n_assets`` records of the seeded generator stream
    for ``archetype`` (``generate_cbom(..., n_assets=n_assets)``).  The
    quarterly caps of the archetype config are multiplied by
    ``alpha = n_assets / archetype_n_assets`` (budget total, workforce
    FTE-quarters and change-window minutes) so the per-asset capacity regime
    is unchanged.  Every record keeps ``synthetic: true``.
    """
    if archetype not in ARCHETYPES:
        raise ValueError(f"unknown archetype: {archetype!r}")
    from .archetypes import validate_archetype_config  # local import (cheap)

    validate_archetype_config()
    n_full = int(ARCHETYPES[archetype]["n_assets"])
    n = int(n_assets)
    if n <= 0 or n > n_full:
        raise ValueError(f"n_assets must be in 1..{n_full} for archetype {archetype!r}, got {n}")
    cbom = generate_cbom(archetype, int(seed), n_assets=n, profile=profile)
    cfg = copy.deepcopy(ARCHETYPES[archetype])
    alpha = n / n_full
    cfg["budget_total_ncu"] = float(cfg["budget_total_ncu"]) * alpha
    cfg["workforce_fte_quarters"] = float(cfg["workforce_fte_quarters"]) * alpha
    cfg["change_window_minutes"] = float(cfg["change_window_minutes"]) * alpha
    cfg["scale_alpha"] = alpha
    cfg["scale_n_assets"] = n
    return cbom, cfg, alpha


def _instance_fingerprint(cbom: list[dict[str, Any]], cfg: dict[str, Any]) -> str:
    h = hashlib.sha256()
    for rec in cbom:
        h.update(json.dumps(rec, sort_keys=True, ensure_ascii=False).encode("utf-8"))
        h.update(b"\n")
    caps = {k: round(float(cfg[k]), 9) for k in ("budget_total_ncu", "workforce_fte_quarters", "change_window_minutes")}
    h.update(json.dumps(caps, sort_keys=True).encode("utf-8"))
    return h.hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Task keys
# ---------------------------------------------------------------------------
def _key(arch: str, stage: str, name: str) -> str:
    return f"{arch}|{stage}|{name}"


def _task_list(archetypes: Sequence[str], staffing_multipliers: Sequence[float]) -> list[dict[str, Any]]:
    """Ordered list of all smoke tasks for the requested archetypes."""
    tasks: list[dict[str, Any]] = []
    for arch in archetypes:
        for pol in POLICY_NAMES:
            tasks.append({"key": _key(arch, "baseline", pol), "stage": "baseline", "archetype": arch, "name": pol})
        tasks.append({"key": _key(arch, "full", "MILP-Full"), "stage": "full", "archetype": arch, "name": "MILP-Full"})
        for abl in ABLATION_NAMES:
            if abl == "MILP-Full":
                continue
            tasks.append({"key": _key(arch, "ablation", abl), "stage": "ablation", "archetype": arch, "name": abl})
        for mult in staffing_multipliers:
            if abs(float(mult) - 1.0) < 1e-12:
                continue  # K_q x 1.0 is the main MILP-Full run
            tasks.append({
                "key": _key(arch, "sensitivity", f"K{float(mult):g}"),
                "stage": "sensitivity", "archetype": arch, "name": f"{float(mult):g}",
            })
    return tasks


# ---------------------------------------------------------------------------
# Task execution
# ---------------------------------------------------------------------------
def _run_baseline(arch: str, seed: int, n_assets: int, policy: str, profile: str) -> dict[str, Any]:
    cbom, cfg, alpha = make_scaled_instance(arch, seed, n_assets, profile)
    res = simulate(cbom, cfg, policy)
    row = evaluate_plan(cbom, res["schedule"], cfg)
    br = unscheduled_breakdown(res)
    metrics = {k: row.get(k) for k in _METRIC_COLUMNS}
    metrics["evidence_debt_assets"] = 0
    metrics["unsched_rto_cap"] = br["rto_cap"]
    metrics["unsched_precedence_blocked"] = br["precedence_blocked"]
    metrics["unsched_capacity_or_horizon"] = br["capacity_or_horizon"]
    return {
        "stage": "baseline",
        "archetype": arch,
        "seed": int(seed),
        "n_assets": int(n_assets),
        "scale_alpha": round(float(alpha), 9),
        "policy": policy,
        "ablation": None,
        "staffing_mult": 1.0,
        "solver": None,
        "metrics": metrics,
    }


def _run_milp_task(
    arch: str,
    seed: int,
    n_assets: int,
    profile: str,
    stage: str,
    ablation: str,
    staffing_mult: float,
    time_limit: float,
    lp_relaxation: bool,
    lns_rounds: int = 0,
    lns_time_limit: float = DEFAULT_LNS_TIME_LIMIT_S,
    lns_free_fraction: float = DEFAULT_LNS_FREE_FRACTION,
    lns_seed: int = DEFAULT_LNS_SEED,
    lns_target_gap: float = DEFAULT_LNS_TARGET_GAP,
) -> dict[str, Any]:
    cbom, cfg, alpha = make_scaled_instance(arch, seed, n_assets, profile)
    res = solve_milp(
        cbom, cfg, ablation=ablation, time_limit=time_limit,
        staffing_multiplier=float(staffing_mult), lp_relaxation=lp_relaxation,
        lns_rounds=int(lns_rounds), lns_time_limit=float(lns_time_limit),
        lns_free_fraction=float(lns_free_fraction), lns_seed=int(lns_seed),
        lns_target_gap=float(lns_target_gap) if lns_target_gap is not None else None,
    )
    schedule = res["schedule"]
    # evaluate the plan against the capacity regime it was solved in (K_q x mult)
    cfg_eval = cfg
    if abs(float(staffing_mult) - 1.0) > 1e-12:
        cfg_eval = copy.deepcopy(cfg)
        cfg_eval["workforce_fte_quarters"] = float(cfg["workforce_fte_quarters"]) * float(staffing_mult)
    row = evaluate_milp_plan(cbom, schedule, cfg_eval)
    metrics = {k: row.get(k) for k in _METRIC_COLUMNS}
    metrics["unsched_rto_cap"] = None
    metrics["unsched_precedence_blocked"] = None
    metrics["unsched_capacity_or_horizon"] = None
    solver = {
        "ablation": res["ablation"],
        "status": res["status"],
        "status_name": res["status_name"],
        "message": res["message"],
        "feasible": res["feasible"],
        "objective_min": res["objective_min"],
        "benefit": res["benefit"],
        "rhey_weighted_from_objective": res["rhey_weighted"],
        "mip_gap": res["mip_gap"],
        "mip_gap_highs": res["mip_gap_highs"],
        "lns_rounds": res["lns_rounds"],
        "lns_improvements": res["lns_improvements"],
        "lns_runtime_s": res["lns_runtime_s"],
        "mip_dual_bound": res["mip_dual_bound"],
        "rhey_dual_lower_bound": res["rhey_dual_lower_bound"],
        "rhey_lower_bound": res["rhey_lower_bound"],
        "rhey_gap_vs_bound": res["rhey_gap_vs_bound"],
        "lp_status": res["lp_status"],
        "lp_objective": res["lp_objective"],
        "lp_bound_rhey": res["lp_bound_rhey"],
        "lp_runtime_s": res["lp_runtime_s"],
        "lp_bound_rhey_normalized": (
            res["lp_bound_rhey"] / res["rhey_no_action"] if res["lp_bound_rhey"] is not None and res["rhey_no_action"] > 0 else None
        ),
        "runtime_s": res["runtime_s"],
        "time_limit_s": res["time_limit_s"],
        "n_vars": res["n_vars"],
        "n_x_vars": res["n_x_vars"],
        "n_evidence_vars": res["n_evidence_vars"],
        "n_constraints": res["n_constraints"],
        "n_nonzeros": res["n_nonzeros"],
        "node_count": res["node_count"],
        "staffing_multiplier": res["staffing_multiplier"],
        "deadline_mode": res["deadline_mode"],
        "flags": res["flags"],
    }
    return {
        "stage": stage,
        "archetype": arch,
        "seed": int(seed),
        "n_assets": int(n_assets),
        "scale_alpha": round(float(alpha), 9),
        "policy": "MILP-Full" if (stage == "full" or ablation == "MILP-Full") else ablation,
        "ablation": ablation,
        "staffing_mult": float(staffing_mult),
        "solver": solver,
        "metrics": metrics,
    }


# ---------------------------------------------------------------------------
# Finalise: CSVs + meta
# ---------------------------------------------------------------------------
def _records_to_frames(records: dict[str, dict[str, Any]]) -> dict[str, pd.DataFrame]:
    base_cols = [
        "run_label", "data_label", "instance_label", "archetype", "seed", "n_assets", "scale_alpha",
        "policy", "ablation", "staffing_mult", "solver_status", "mip_gap", "runtime_s",
        "rhey_lower_bound_normalized", "lp_bound_rhey_normalized", "rhey_gap_vs_bound",
    ]

    def _flatten(rec: dict[str, Any]) -> dict[str, Any]:
        m = dict(rec.get("metrics") or {})
        s = rec.get("solver") or {}
        out: dict[str, Any] = {
            "run_label": SMOKE_RUN_LABEL,
            "data_label": DATA_LABEL,
            "instance_label": f"scaled_{rec['n_assets']}",
            "archetype": rec["archetype"],
            "seed": rec["seed"],
            "n_assets": rec["n_assets"],
            "scale_alpha": rec["scale_alpha"],
            "policy": rec["policy"],
            "ablation": rec["ablation"],
            "staffing_mult": rec["staffing_mult"],
            "solver_status": s.get("status_name", "heuristic" if rec["stage"] == "baseline" else None),
            "mip_gap": s.get("mip_gap"),
            "runtime_s": s.get("runtime_s"),
            "rhey_lower_bound": s.get("rhey_lower_bound"),
            "rhey_lower_bound_normalized": (
                s["rhey_lower_bound"] / rec["metrics"]["rhey_no_action"]
                if s.get("rhey_lower_bound") is not None and rec["metrics"].get("rhey_no_action") else None
            ),
            "lp_bound_rhey_normalized": s.get("lp_bound_rhey_normalized"),
            "rhey_gap_vs_bound": s.get("rhey_gap_vs_bound"),
            "lp_runtime_s": s.get("lp_runtime_s"),
            "n_vars": s.get("n_vars"),
            "n_x_vars": s.get("n_x_vars"),
            "n_evidence_vars": s.get("n_evidence_vars"),
            "n_constraints": s.get("n_constraints"),
            "time_limit_s": s.get("time_limit_s"),
        }
        for k, v in m.items():
            out[k] = v
        return out

    rows = [_flatten(rec) for rec in records.values()]
    for r in rows:
        # fill missing keys so DataFrame columns are complete
        for c in base_cols:
            r.setdefault(c, None)

    arch_order = {a: i for i, a in enumerate(ARCHETYPE_NAME_ORDER)}
    pol_order = {p: i for i, p in enumerate(list(POLICY_NAMES) + ["MILP-Full"])}
    abl_order = {a: i for i, a in enumerate(ABLATION_NAMES)}

    def _sort(df: pd.DataFrame, extra: list[str]) -> pd.DataFrame:
        df = df.copy()
        df["_a"] = df["archetype"].map(lambda x: arch_order.get(x, 99))
        df["_p"] = df["policy"].map(lambda x: pol_order.get(x, 99))
        df["_b"] = df["ablation"].map(lambda x: abl_order.get(x, 99) if x is not None else 99)
        df = df.sort_values(["_a", "_p", "_b"] + extra).drop(columns=["_a", "_p", "_b"])
        return df.reset_index(drop=True)

    # 1) main comparison: 5 baselines + MILP-Full (staffing_mult 1.0)
    summary_rows = [r for r in rows if r["ablation"] is None or r["ablation"] == "MILP-Full"]
    summary_rows = [r for r in summary_rows if abs(float(r["staffing_mult"] or 1.0) - 1.0) < 1e-12]
    summary_cols = base_cols + [c for c in _METRIC_COLUMNS if c not in base_cols] + [
        "unsched_rto_cap", "unsched_precedence_blocked", "unsched_capacity_or_horizon",
    ]
    df_summary = _sort(pd.DataFrame(summary_rows), ["seed"]) if summary_rows else pd.DataFrame(columns=summary_cols)
    df_summary = df_summary[[c for c in summary_cols if c in df_summary.columns]]

    # 2) ablations: MILP-Full + 5 ablations
    abl_rows = [r for r in rows if r["ablation"] in ABLATION_NAMES and abs(float(r["staffing_mult"] or 1.0) - 1.0) < 1e-12]
    df_abl = pd.DataFrame(abl_rows)
    if len(df_abl):
        df_abl = _sort(df_abl, ["seed"])
        full_rhey = {
            r["archetype"]: r["rhey_normalized"]
            for r in abl_rows if r["ablation"] == "MILP-Full"
        }
        df_abl["rhey_full"] = df_abl["archetype"].map(full_rhey)
        df_abl["delta_rhey_vs_full"] = df_abl["rhey_normalized"] - df_abl["rhey_full"]
        df_abl["delta_rhey_pct_vs_full"] = np.where(
            df_abl["rhey_full"].astype(float) > 0,
            100.0 * df_abl["delta_rhey_vs_full"] / df_abl["rhey_full"].astype(float), np.nan,
        )
        df_abl["constraint_rhey_penalty"] = -df_abl["delta_rhey_vs_full"]
        abl_cols = [
            "run_label", "data_label", "instance_label", "archetype", "seed", "n_assets",
            "ablation", "solver_status", "mip_gap", "runtime_s",
            "rhey_normalized", "rhey_full", "delta_rhey_vs_full", "delta_rhey_pct_vs_full",
            "constraint_rhey_penalty", "rhey_lower_bound_normalized", "lp_bound_rhey_normalized",
            "rhey_gap_vs_bound", "n_transitioned", "hybrid_share", "hybrid_adopted",
            "budget_utilization", "workforce_utilization", "max_quarter_workforce_utilization",
            "deadline_compliance_rate", "tier1_compliance_rate", "crs",
            "evidence_gate_pass_rate", "evidence_debt_assets",
            "budget_violations", "workforce_violations", "change_window_violations",
            "rto_violations", "precedence_violations",
            "n_vars", "n_x_vars", "n_evidence_vars", "n_constraints",
        ]
        df_abl = df_abl[[c for c in abl_cols if c in df_abl.columns]]
        # numeric hygiene: JSON records may carry numpy types
        for c in df_abl.columns:
            if df_abl[c].dtype == object:
                try:
                    df_abl[c] = pd.to_numeric(df_abl[c])
                except (ValueError, TypeError):
                    pass

    # 3) capacity sensitivity: MILP-Full at K_q x mult
    sens_rows = [r for r in rows if r["ablation"] == "MILP-Full"]
    df_sens = pd.DataFrame(sens_rows)
    if len(df_sens):
        df_sens["staffing_mult"] = df_sens["staffing_mult"].astype(float)
        df_sens = df_sens.sort_values(
            by=["archetype", "staffing_mult"],
            key=lambda col: col.map(arch_order) if col.name == "archetype" else col,
        ).reset_index(drop=True)
        sens_cols = [
            "run_label", "data_label", "instance_label", "archetype", "seed", "n_assets",
            "staffing_mult", "solver_status", "mip_gap", "runtime_s",
            "rhey_normalized", "rhey_lower_bound_normalized", "lp_bound_rhey_normalized", "rhey_gap_vs_bound",
            "n_transitioned", "transition_rate", "hybrid_share",
            "budget_utilization", "max_quarter_budget_utilization",
            "workforce_utilization", "max_quarter_workforce_utilization",
            "max_quarter_change_window_utilization",
            "deadline_compliance_rate", "tier1_compliance_rate", "crs",
            "budget_violations", "workforce_violations", "change_window_violations",
            "rto_violations", "precedence_violations",
        ]
        df_sens = df_sens[[c for c in sens_cols if c in df_sens.columns]]
        for c in df_sens.columns:
            if df_sens[c].dtype == object:
                try:
                    df_sens[c] = pd.to_numeric(df_sens[c])
                except (ValueError, TypeError):
                    pass

    return {"summary": df_summary, "ablation": df_abl, "sensitivity": df_sens}


def _write_outputs(
    out: Path,
    records: dict[str, dict[str, Any]],
    archetypes: Sequence[str],
    n_assets: int,
    seed: int,
    profile: str,
    time_limit: float,
    ablation_time_limit: float,
    sensitivity_time_limit: float,
    staffing_multipliers: Sequence[float],
    lns_rounds: int = DEFAULT_LNS_ROUNDS,
    lns_time_limit: float = DEFAULT_LNS_TIME_LIMIT_S,
    lns_free_fraction: float = DEFAULT_LNS_FREE_FRACTION,
    lns_seed: int = DEFAULT_LNS_SEED,
    lns_target_gap: float = DEFAULT_LNS_TARGET_GAP,
) -> dict[str, Any]:
    frames = _records_to_frames(records)
    paths: dict[str, Path] = {}
    file_meta: dict[str, Any] = {}
    for name, fname in (
        ("summary", "phase1_smoke_summary.csv"),
        ("ablation", "phase1_ablation.csv"),
        ("sensitivity", "phase1_capacity_sensitivity.csv"),
    ):
        df = frames[name]
        p = out / fname
        df.to_csv(p, index=False, float_format="%.6g")
        paths[name] = p
        file_meta[fname] = {
            "sha256": _sha256_file(p),
            "rows": int(len(df)),
            "columns": list(df.columns),
        }

    # per-solve solver summary
    solver_summary: dict[str, Any] = {}
    for key, rec in sorted(records.items()):
        s = rec.get("solver")
        if s is None:
            continue
        solver_summary[key] = {
            "status": s.get("status_name"),
            "mip_gap": s.get("mip_gap"),
            "mip_gap_highs_solve": s.get("mip_gap_highs"),
            "runtime_s": round(float(s.get("runtime_s") or 0.0), 3),
            "lns_rounds_run": s.get("lns_rounds"),
            "lns_improvements": s.get("lns_improvements"),
            "lns_runtime_s": None if s.get("lns_runtime_s") is None else round(float(s["lns_runtime_s"]), 3),
            "lp_runtime_s": None if s.get("lp_runtime_s") is None else round(float(s["lp_runtime_s"]), 3),
            "rhey_normalized": rec["metrics"].get("rhey_normalized"),
            "rhey_lower_bound_normalized": (
                s["rhey_lower_bound"] / rec["metrics"]["rhey_no_action"]
                if s.get("rhey_lower_bound") is not None and rec["metrics"].get("rhey_no_action") else None
            ),
            "lp_bound_rhey_normalized": s.get("lp_bound_rhey_normalized"),
            "n_vars": s.get("n_vars"),
            "n_constraints": s.get("n_constraints"),
            "n_evidence_vars": s.get("n_evidence_vars"),
            "staffing_mult": s.get("staffing_multiplier"),
            "time_limit_s": s.get("time_limit_s"),
        }

    # input fingerprints
    instance_sha: dict[str, str] = {}
    for arch in archetypes:
        cbom, cfg, _alpha = make_scaled_instance(arch, seed, n_assets, profile)
        instance_sha[arch] = _instance_fingerprint(cbom, cfg)

    from .schema import repo_root

    root = repo_root()
    prereg = root / "docs" / "PREREGISTRATION.md"
    src_files = ["model_milp.py", "phase1.py"]
    model_sha = {}
    for fn in src_files:
        p = root / "src" / "pqc_planner" / fn
        model_sha[fn] = _sha256_file(p) if p.is_file() else None

    import scipy

    meta: dict[str, Any] = {
        "run_label": SMOKE_RUN_LABEL,
        "data_label": DATA_LABEL,
        "phase": "Phase 1 small-scale smoke & ablation benchmark (MILP-Full vs 5 baselines, 6 ablations, staffing sensitivity)",
        "note": (
            "Phase 1 small-scale smoke benchmark — NOT the full E1–E8 main-run evidence. "
            "All records are synthetic (synthetic=true); no real-institution or personal data. "
            "Values are modelled/assumed, not measured. Time-limited HiGHS runs are not "
            "byte-deterministic across machines (runtime/gap/incumbent can differ); the LP "
            "relaxation bound and baseline rows are deterministic."
        ),
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scale": {
            "n_assets": int(n_assets),
            "scale_rule": (
                "cbom = generate_cbom(archetype, seed, n_assets=n_assets) (first n draws of the "
                "deterministic stream); capacity caps scaled by alpha = n_assets / archetype n_assets: "
                "budget_total_ncu, workforce_fte_quarters, change_window_minutes."
            ),
            "alpha": {a: round(n_assets / int(ARCHETYPES[a]["n_assets"]), 6) for a in archetypes},
            "capacity_note": "per-asset capacity regime identical to the full archetype",
        },
        "seeds": [int(seed)],
        "seed_role": "smoke seed (subset of the main seed range 1000-1019; holdout 2000-2004 not used)",
        "archetypes": list(archetypes),
        "policies": list(POLICY_NAMES) + ["MILP-Full"],
        "ablations": list(ABLATION_NAMES),
        "relaxing_ablations": list(RELAXING_ABLATIONS),
        "restricting_ablations": list(RESTRICTING_ABLATIONS),
        "staffing_multipliers": [float(x) for x in staffing_multipliers],
        "time_limits_s": {
            "MILP-Full": float(time_limit),
            "ablation": float(ablation_time_limit),
            "sensitivity": float(sensitivity_time_limit),
            "lp_relaxation": 120.0,
        },
        "lns_polish": {
            "default": {
                "rounds": int(lns_rounds),
                "round_time_limit_s": float(lns_time_limit),
                "free_fraction": float(lns_free_fraction),
                "seed": int(lns_seed),
                "target_gap": float(lns_target_gap),
            },
            "note": (
                "deterministic large-neighborhood polish after the HiGHS time limit; dual bound "
                "unchanged; gap recomputed against the polished incumbent; stops early when the gap "
                "to the dual bound reaches target_gap. Per-solve rounds actually run: see "
                "solver_summary[key]['lns_rounds_run'] (a solve that reached optimality or the gap "
                "target runs 0 rounds)."
            ),
        },
        "deadline_mode": "hard (MILP); baselines treat deadlines as measured-not-enforced (Phase 0 frozen design)",
        "jurisdiction_profile": profile,
        "horizon": {
            "quarters": HORIZON_QUARTERS,
            "start": "2027Q1",
            "end": "2035Q4",
            "start_year": START_YEAR,
            "delta_years": DELTA_YEARS,
        },
        "solver": {
            "scipy": scipy.__version__,
            "milp": "HiGHS via scipy.optimize.milp (scipy.optimize.milp)",
        },
        "versions": {
            "python": platform.python_version(),
            "pqc_planner": __version__,
            "generator_version": GENERATOR_VERSION,
            "numpy": np.__version__,
            "pandas": pd.__version__,
        },
        "inputs_sha256": {
            "PREREGISTRATION.md": _sha256_file(prereg) if prereg.is_file() else None,
            "instance": instance_sha,
            "source": model_sha,
        },
        "files": file_meta,
        "solver_summary": solver_summary,
        "n_records": len(records),
        "column_notes": {
            "rhey_normalized": "RHEY / RHEY_no_action (lower is better)",
            "mip_gap": "HiGHS MIP gap (objective-scaled: (primal - dual)/|primal|)",
            "rhey_gap_vs_bound": "(rhey_incumbent - rhey_lower_bound) / rhey_incumbent",
            "rhey_lower_bound_normalized": "max(LP-relaxation RHEY bound, HiGHS dual RHEY bound) / RHEY_no_action",
            "lp_bound_rhey_normalized": "LP relaxation (all variables continuous, 0<=x<=1) RHEY lower bound / RHEY_no_action",
            "delta_rhey_vs_full": "RHEY(ablation) - RHEY(MILP-Full) on the same instance (negative = ablation lowers RHEY)",
            "constraint_rhey_penalty": "RHEY(MILP-Full) - RHEY(ablation): shadow-price analogue of the removed constraint",
            "evidence_debt_assets": "scheduled assets without a verified evidence bundle (no_evidence ablation only)",
        },
        "labels": {
            "run_label": SMOKE_RUN_LABEL,
            "data_label": DATA_LABEL,
            "evidence_scope": "smoke only — not H1-H6 main-run evidence",
        },
    }
    meta_path = out / "phase1_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {
        "frames": frames,
        "paths": {k: str(v) for k, v in paths.items()},
        "meta_path": str(meta_path),
        "meta": meta,
    }


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------
def run_phase1_smoke(
    out_dir: str | Path = "results/phase1_smoke",
    archetypes: Iterable[str] | None = None,
    n_assets: int = DEFAULT_N_ASSETS,
    seed: int = DEFAULT_SEED,
    time_limit: float = DEFAULT_TIME_LIMIT_S,
    ablation_time_limit: float = DEFAULT_ABLATION_TIME_LIMIT_S,
    sensitivity_time_limit: float = DEFAULT_SENSITIVITY_TIME_LIMIT_S,
    staffing_multipliers: Sequence[float] = STAFFING_MULTIPLIERS,
    profile: str = DEFAULT_JURISDICTION,
    max_seconds: float | None = None,
    force: bool = False,
    lp_relaxation: bool = True,
    lns_rounds: int = DEFAULT_LNS_ROUNDS,
    lns_time_limit: float = DEFAULT_LNS_TIME_LIMIT_S,
    lns_free_fraction: float = DEFAULT_LNS_FREE_FRACTION,
    lns_seed: int = DEFAULT_LNS_SEED,
    lns_target_gap: float = DEFAULT_LNS_TARGET_GAP,
    verbose: bool = True,
) -> dict[str, Any]:
    """Run (or resume) the Phase 1 small-scale smoke benchmark."""
    archetypes = list(ARCHETYPE_NAME_ORDER if archetypes is None else archetypes)
    for arch in archetypes:
        if arch not in ARCHETYPES:
            raise ValueError(f"unknown archetype: {arch!r}")
    staffing_multipliers = [float(x) for x in staffing_multipliers]

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    progress_path = out / PROGRESS_FILE
    records: dict[str, dict[str, Any]] = {}
    if progress_path.is_file() and not force:
        try:
            records = json.loads(progress_path.read_text(encoding="utf-8")).get("records", {})
        except Exception:
            records = {}

    tasks = _task_list(archetypes, staffing_multipliers)
    pending = [t for t in tasks if t["key"] not in records]
    t_start = time.perf_counter()
    newly_run = 0
    stopped_early = False

    for task in pending:
        if max_seconds is not None and (time.perf_counter() - t_start) > float(max_seconds):
            stopped_early = True
            break
        st = task["stage"]
        arch = task["archetype"]
        if st == "baseline":
            rec = _run_baseline(arch, seed, n_assets, task["name"], profile)
            if verbose:
                m = rec["metrics"]
                print(
                    f"[baseline] {arch:13s} {task['name']:22s} rhey_norm={m['rhey_normalized']:.4f} "
                    f"trans={m['n_transitioned']}/{m['n_transition_required']} dl={m['deadline_compliance_rate']:.3f}",
                    flush=True,
                )
        elif st == "full":
            rec = _run_milp_task(
                arch, seed, n_assets, profile, "full", "MILP-Full", 1.0, time_limit, lp_relaxation,
                lns_rounds, lns_time_limit, lns_free_fraction, lns_seed, lns_target_gap,
            )
            if verbose:
                s = rec["solver"]
                print(
                    f"[MILP-Full] {arch:13s} status={s['status_name']} gap={s['mip_gap']} "
                    f"rhey_norm={rec['metrics']['rhey_normalized']:.4f} lp_lb={rec['metrics']['rhey_normalized'] and s['lp_bound_rhey_normalized']} "
                    f"rt={s['runtime_s']:.1f}s",
                    flush=True,
                )
        elif st == "ablation":
            rec = _run_milp_task(
                arch, seed, n_assets, profile, "ablation", task["name"], 1.0, ablation_time_limit, lp_relaxation,
                lns_rounds, lns_time_limit, lns_free_fraction, lns_seed, lns_target_gap,
            )
            if verbose:
                s = rec["solver"]
                print(
                    f"[ablation] {arch:13s} {task['name']:15s} status={s['status_name']} gap={s['mip_gap']} "
                    f"rhey_norm={rec['metrics']['rhey_normalized']:.4f} rt={s['runtime_s']:.1f}s",
                    flush=True,
                )
        elif st == "sensitivity":
            mult = float(task["name"])
            rec = _run_milp_task(
                arch, seed, n_assets, profile, "sensitivity", "MILP-Full", mult, sensitivity_time_limit, lp_relaxation,
                lns_rounds, lns_time_limit, lns_free_fraction, lns_seed, lns_target_gap,
            )
            if verbose:
                s = rec["solver"]
                print(
                    f"[sensitivity] {arch:13s} K_q x {mult:g} status={s['status_name']} gap={s['mip_gap']} "
                    f"rhey_norm={rec['metrics']['rhey_normalized']:.4f} rt={s['runtime_s']:.1f}s",
                    flush=True,
                )
        else:  # pragma: no cover
            raise ValueError(st)
        records[task["key"]] = rec
        newly_run += 1
        progress_path.write_text(json.dumps({"records": records}, indent=2) + "\n", encoding="utf-8")

    complete = all(t["key"] in records for t in tasks)
    result: dict[str, Any] = {
        "complete": complete,
        "records": records,
        "n_tasks": len(tasks),
        "n_done": sum(1 for t in tasks if t["key"] in records),
        "newly_run": newly_run,
        "stopped_early": stopped_early,
        "elapsed_s": time.perf_counter() - t_start,
        "progress_path": str(progress_path),
    }
    if complete:
        final = _write_outputs(
            out, records, archetypes, n_assets, seed, profile,
            time_limit, ablation_time_limit, sensitivity_time_limit, staffing_multipliers,
            lns_rounds, lns_time_limit, lns_free_fraction, lns_seed, lns_target_gap,
        )
        result.update(final)
    return result
