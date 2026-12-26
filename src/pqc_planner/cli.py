"""Command-line interface for the Phase 0 PQC transition planner scaffold.

Commands
--------
    pqc-planner smoke --out results/smoke [--seeds 1000,1001] [--archetypes bank,insurer,public_agency,fintech]
        Run the fast deterministic smoke benchmark (smaller seed set across all four
        archetypes) and write ``smoke_summary.csv`` + ``smoke_meta.json``.
    pqc-planner synth --archetype bank --seed 1000 [--out path.jsonl]
        Write one synthetic CBOM (JSON lines) for inspection.
    pqc-planner check-env
        Report available MILP solvers (e.g. HiGHS via ``scipy.optimize.milp``).
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd

from . import GENERATOR_VERSION, __version__
from .archetypes import (
    ARCHETYPES,
    ARCHETYPE_NAME_ORDER,
    DEFAULT_JURISDICTION,
    DELTA_YEARS,
    DEADLINE_2031Q4,
    DEADLINE_2035Q4,
    HORIZON_QUARTERS,
    JURISDICTION_PROFILES,
    QUANTUM_K,
    QUANTUM_Z_YEARS,
    START_YEAR,
    validate_archetype_config,
)
from .baselines import POLICY_NAMES, simulate, unscheduled_breakdown
from .generator import dataset_summary, generate_cbom
from .metrics import default_params, evaluate_plan
from .schema import repo_root, validate_cbom_records

SMOKE_RUN_LABEL = "smoke"
DATA_LABEL = "synthetic"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def detect_solvers() -> dict[str, Any]:
    """Report which MILP solver stacks are importable in this environment."""
    info: dict[str, Any] = {}

    try:
        import scipy  # noqa: F401
        from scipy.optimize import milp  # noqa: F401

        info["scipy"] = scipy.__version__
        info["scipy_optimize_milp"] = True
        info["milp_solver"] = "HiGHS (scipy.optimize.milp)"
    except Exception as exc:  # pragma: no cover - environment dependent
        info["scipy_optimize_milp"] = False
        info["scipy_optimize_milp_error"] = repr(exc)

    for module_name, label in (("pulp", "pulp"), ("ortools", "ortools"), ("highspy", "highspy")):
        try:
            mod = importlib.import_module(module_name)
            info[label] = getattr(mod, "__version__", "installed")
        except Exception:
            info[label] = None

    info["recommended_phase1_solver"] = "HiGHS via scipy.optimize.milp" if info.get("scipy_optimize_milp") else None
    return info


def run_smoke(
    out_dir: str | Path = "results/smoke",
    seeds: Iterable[int] = (1000, 1001),
    archetypes: Iterable[str] = tuple(ARCHETYPE_NAME_ORDER),
    profile: str = DEFAULT_JURISDICTION,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run the deterministic Phase 0 smoke benchmark and write CSV + meta JSON."""
    validate_archetype_config()
    seeds = [int(s) for s in seeds]
    archetypes = list(archetypes)
    for arch in archetypes:
        if arch not in ARCHETYPES:
            raise ValueError(f"unknown archetype: {arch!r}")
    if profile not in JURISDICTION_PROFILES:
        raise ValueError(f"unknown jurisdiction profile: {profile!r}")

    t0 = time.perf_counter()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    arch_order = {a: i for i, a in enumerate(ARCHETYPE_NAME_ORDER)}
    pol_order = {p: i for i, p in enumerate(POLICY_NAMES)}

    rows: list[dict[str, Any]] = []
    for arch in archetypes:
        cfg = ARCHETYPES[arch]
        for seed in seeds:
            cbom = generate_cbom(arch, seed, profile=profile)
            for policy in POLICY_NAMES:
                result = simulate(cbom, cfg, policy, params)
                row = evaluate_plan(cbom, result["schedule"], cfg, params)
                br = unscheduled_breakdown(result)
                rows.append({
                    "run_label": SMOKE_RUN_LABEL,
                    "data_label": DATA_LABEL,
                    "archetype": arch,
                    "seed": seed,
                    "policy": policy,
                    **row,
                    "unsched_rto_cap": br["rto_cap"],
                    "unsched_precedence_blocked": br["precedence_blocked"],
                    "unsched_capacity_or_horizon": br["capacity_or_horizon"],
                })

    df = pd.DataFrame(rows)
    df["_arch_order"] = df["archetype"].map(arch_order)
    df["_pol_order"] = df["policy"].map(pol_order)
    df = (
        df.sort_values(["_arch_order", "seed", "_pol_order"])
        .drop(columns=["_arch_order", "_pol_order"])
        .reset_index(drop=True)
    )

    csv_path = out / "smoke_summary.csv"
    df.to_csv(csv_path, index=False, float_format="%.6g")
    elapsed = time.perf_counter() - t0

    prereg = repo_root() / "docs" / "PREREGISTRATION.md"
    p = default_params()
    if params:
        p.update(params)
    meta: dict[str, Any] = {
        "run_label": SMOKE_RUN_LABEL,
        "data_label": DATA_LABEL,
        "note": (
            "Phase 0 deterministic smoke benchmark (smaller seed set) — NOT the main experiment. "
            "All records are synthetic (synthetic=true); no real-institution or personal data. "
            "Values are modelled/assumed, not measured."
        ),
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "elapsed_seconds": round(elapsed, 3),
        "seeds": seeds,
        "seed_role": "smoke subset of the main seed range 1000-1019 (holdout 2000-2004 not used here)",
        "archetypes": {a: {"n_assets": ARCHETYPES[a]["n_assets"], "display_name": ARCHETYPES[a]["display_name"]} for a in archetypes},
        "policies": list(POLICY_NAMES),
        "jurisdiction_profile": profile,
        "horizon": {
            "quarters": HORIZON_QUARTERS,
            "start": "2027Q1",
            "end": "2035Q4",
            "start_year": START_YEAR,
            "delta_years": DELTA_YEARS,
            "deadline_quarter_2031Q4": DEADLINE_2031Q4,
            "deadline_quarter_2035Q4": DEADLINE_2035Q4,
        },
        "priors": {
            "quantum_z_years": float(p["quantum_z"]),
            "quantum_k": float(p["quantum_k"]),
            "hybrid_stage1_cost_share": float(p["hybrid_stage1_cost_share"]),
        },
        "solver_availability": detect_solvers(),
        "versions": {
            "python": platform.python_version(),
            "pqc_planner": __version__,
            "generator_version": GENERATOR_VERSION,
            "numpy": np.__version__,
            "pandas": pd.__version__,
        },
        "preregistration_sha256": _sha256_file(prereg) if prereg.is_file() else None,
        "files": {
            "smoke_summary.csv": {"sha256": _sha256_file(csv_path), "rows": int(len(df)), "columns": list(df.columns)},
        },
        "deterministic_csv": True,
    }
    meta_path = out / "smoke_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return {"summary": df, "meta": meta, "csv_path": str(csv_path), "meta_path": str(meta_path)}


def _print_smoke_highlights(df: pd.DataFrame) -> None:
    cols = [
        "archetype", "seed", "policy", "n_transitioned", "rhey_normalized",
        "crs", "budget_utilization", "precedence_violations", "rto_violations",
        "deadline_compliance_rate", "hybrid_share",
    ]
    print("Smoke benchmark (synthetic data; smoke seed set) — per-row highlights:")
    with pd.option_context("display.max_rows", 200, "display.width", 220):
        print(df[cols].to_string(index=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pqc-planner",
        description="Phase 0 scaffold: synthetic CBOM generator, metrics and baseline policies "
        "for PQC transition portfolio planning (synthetic data only).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_smoke = sub.add_parser("smoke", help="run the deterministic Phase 0 smoke benchmark")
    p_smoke.add_argument("--out", default="results/smoke", help="output directory (default: results/smoke)")
    p_smoke.add_argument("--seeds", default="1000,1001", help="comma-separated seeds (default: 1000,1001)")
    p_smoke.add_argument(
        "--archetypes",
        default="bank,insurer,public_agency,fintech",
        help="comma-separated archetypes (default: all four)",
    )
    p_smoke.add_argument("--profile", default=DEFAULT_JURISDICTION, help="jurisdiction profile (default: kr_2026_draft)")

    p_synth = sub.add_parser("synth", help="generate one synthetic CBOM (JSON lines)")
    p_synth.add_argument("--archetype", required=True, choices=ARCHETYPE_NAME_ORDER)
    p_synth.add_argument("--seed", type=int, required=True)
    p_synth.add_argument("--out", default=None, help="output JSONL path (default: data/synthetic/<archetype>_seed<seed>.jsonl)")
    p_synth.add_argument("--profile", default=DEFAULT_JURISDICTION)
    p_synth.add_argument("--validate", action="store_true", help="validate generated records against the JSON schema")

    sub.add_parser("check-env", help="report available MILP solvers")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "smoke":
        seeds = [int(x) for x in args.seeds.split(",") if x.strip()]
        archetypes = [x.strip() for x in args.archetypes.split(",") if x.strip()]
        res = run_smoke(args.out, seeds=seeds, archetypes=archetypes, profile=args.profile)
        df = res["summary"]
        print(f"Wrote {res['csv_path']} ({len(df)} rows) and {res['meta_path']}")
        _print_smoke_highlights(df)
        return 0

    if args.command == "synth":
        cbom = generate_cbom(args.archetype, args.seed, profile=args.profile)
        if args.validate:
            errs = validate_cbom_records(cbom)
            if errs:
                print(f"schema validation failed: {len(errs)} error(s); first: {errs[0]}", file=sys.stderr)
                return 1
        out = Path(args.out) if args.out else Path("data") / "synthetic" / f"{args.archetype}_seed{args.seed}.jsonl"
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", encoding="utf-8") as fh:
            for rec in cbom:
                fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
        summary = dataset_summary(cbom)
        print(f"Wrote {out} ({len(cbom)} synthetic records, synthetic=true)")
        print(json.dumps(summary, indent=2))
        return 0

    if args.command == "check-env":
        print(json.dumps(detect_solvers(), indent=2))
        return 0

    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
