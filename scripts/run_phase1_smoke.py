#!/usr/bin/env python3
"""Run the Phase 1 small-scale smoke & ablation benchmark (SYNTHETIC ONLY).

Writes to ``results/phase1_smoke/``:

    phase1_smoke_summary.csv            5 baselines + MILP-Full per archetype
    phase1_ablation.csv                 MILP-Full + 5 constraint ablations
    phase1_capacity_sensitivity.csv     MILP-Full at K_q x {1.0, 1.5, 2.0}
    phase1_meta.json                    solver info, gaps, runtimes, SHA-256s
    _progress.json                      resumable per-solve record store

The runner is resumable: finished solves are stored in ``_progress.json`` and
skipped on the next call.  ``--max-seconds`` stops launching new solves after
the given wall time, so a long run can be split into several invocations:

    python scripts/run_phase1_smoke.py --max-seconds 240     # repeat until complete

Usage:
    python scripts/run_phase1_smoke.py
    python scripts/run_phase1_smoke.py --archetypes fintech --max-seconds 120
    python scripts/run_phase1_smoke.py --force --time-limit 60 --ablation-time-limit 30
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from pqc_planner.archetypes import ARCHETYPES, ARCHETYPE_NAME_ORDER  # noqa: E402
from pqc_planner.phase1 import (  # noqa: E402
    DEFAULT_ABLATION_TIME_LIMIT_S,
    DEFAULT_LNS_FREE_FRACTION,
    DEFAULT_LNS_ROUNDS,
    DEFAULT_LNS_SEED,
    DEFAULT_LNS_TARGET_GAP,
    DEFAULT_LNS_TIME_LIMIT_S,
    DEFAULT_N_ASSETS,
    DEFAULT_SENSITIVITY_TIME_LIMIT_S,
    DEFAULT_SEED,
    DEFAULT_TIME_LIMIT_S,
    STAFFING_MULTIPLIERS,
    run_phase1_smoke,
)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Phase 1 small-scale smoke & ablation benchmark (synthetic only)")
    p.add_argument("--out", default=str(ROOT / "results" / "phase1_smoke"), help="output directory")
    p.add_argument("--archetypes", default=",".join(ARCHETYPE_NAME_ORDER), help="comma-separated archetypes")
    p.add_argument("--n-assets", type=int, default=DEFAULT_N_ASSETS, help="scaled asset count per archetype")
    p.add_argument("--seed", type=int, default=DEFAULT_SEED, help="smoke seed (default 1000)")
    p.add_argument("--time-limit", type=float, default=DEFAULT_TIME_LIMIT_S, help="MILP-Full time limit (s)")
    p.add_argument("--ablation-time-limit", type=float, default=DEFAULT_ABLATION_TIME_LIMIT_S,
                   help="time limit per ablation solve (s)")
    p.add_argument("--sensitivity-time-limit", type=float, default=DEFAULT_SENSITIVITY_TIME_LIMIT_S,
                   help="time limit per capacity-sensitivity solve (s)")
    p.add_argument("--staffing-multipliers", default=",".join(f"{x:g}" for x in STAFFING_MULTIPLIERS),
                   help="comma-separated K_q multipliers (default 1.0,1.5,2.0)")
    p.add_argument("--lns-rounds", type=int, default=DEFAULT_LNS_ROUNDS,
                   help="large-neighborhood polish rounds after the HiGHS time limit (0 = off)")
    p.add_argument("--lns-time-limit", type=float, default=DEFAULT_LNS_TIME_LIMIT_S,
                   help="time limit per LNS polish round (s)")
    p.add_argument("--lns-free-fraction", type=float, default=DEFAULT_LNS_FREE_FRACTION,
                   help="fraction of assets freed in each LNS round")
    p.add_argument("--lns-seed", type=int, default=DEFAULT_LNS_SEED, help="LNS neighbourhood RNG seed")
    p.add_argument("--lns-target-gap", type=float, default=DEFAULT_LNS_TARGET_GAP,
                   help="stop LNS rounds when the gap to the dual bound reaches this value")
    p.add_argument("--max-seconds", type=float, default=None,
                   help="stop launching new solves after this wall time (resume later)")
    p.add_argument("--force", action="store_true", help="ignore existing _progress.json and start over")
    p.add_argument("--no-lp", action="store_true", help="skip the LP relaxation bound solves")
    p.add_argument("--quiet", action="store_true")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    archetypes = [a.strip() for a in args.archetypes.split(",") if a.strip()]
    for a in archetypes:
        if a not in ARCHETYPES:
            print(f"unknown archetype: {a}", file=sys.stderr)
            return 2
    mults = [float(x) for x in args.staffing_multipliers.split(",") if x.strip()]
    res = run_phase1_smoke(
        out_dir=args.out,
        archetypes=archetypes,
        n_assets=args.n_assets,
        seed=args.seed,
        time_limit=args.time_limit,
        ablation_time_limit=args.ablation_time_limit,
        sensitivity_time_limit=args.sensitivity_time_limit,
        staffing_multipliers=mults,
        max_seconds=args.max_seconds,
        force=args.force,
        lp_relaxation=not args.no_lp,
        lns_rounds=args.lns_rounds,
        lns_time_limit=args.lns_time_limit,
        lns_free_fraction=args.lns_free_fraction,
        lns_seed=args.lns_seed,
        lns_target_gap=args.lns_target_gap,
        verbose=not args.quiet,
    )
    print(
        f"tasks done: {res['n_done']}/{res['n_tasks']} "
        f"(newly run {res['newly_run']}, elapsed {res['elapsed_s']:.1f}s, complete={res['complete']})"
    )
    if res["complete"]:
        for k, p in res["paths"].items():
            print(f"wrote {p}")
        print(f"wrote {res['meta_path']}")
    else:
        print("not complete yet — run again to resume; progress saved to", res["progress_path"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
