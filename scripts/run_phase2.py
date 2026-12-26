#!/usr/bin/env python
"""Run Phase 2 experiments (resumable, shard-based) and finalise the CSVs.

Examples
--------
    # one worker slice of E1 (main + holdout), up to 280 s
    python scripts/run_phase2.py --exp E1 --worker 0 --nworkers 3 --max-seconds 280

    # merge all shards into results/phase2/*.csv
    python scripts/run_phase2.py --finalize-all

Experiments: E1, E2, E3_sweeps, E3_z, E3_oracle, E4_exact, E5, E6, E7, E8.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from pqc_planner import phase2  # noqa: E402

ALL_EXPS = ["E1", "E2", "E3_sweeps", "E3_z", "E3_oracle", "E4_exact", "E5", "E6", "E7", "E8"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", default=None, help="experiment name (E1, E2, E3_sweeps, E3_z, E3_oracle, E4_exact, E5, E6, E7, E8)")
    ap.add_argument("--worker", type=int, default=0)
    ap.add_argument("--nworkers", type=int, default=1)
    ap.add_argument("--max-seconds", type=float, default=None)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--out", default=str(ROOT / "results" / "phase2"))
    ap.add_argument("--finalize-all", action="store_true")
    ap.add_argument("--status", action="store_true", help="print pending counts for all experiments")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    if args.finalize_all:
        res = phase2.finalize(Path(args.out))
        print(json.dumps({"files": res["files"]}, indent=2))
        return 0

    if args.status:
        out = Path(args.out)
        status = {}
        for exp in ALL_EXPS:
            tasks = phase2.task_list(exp)
            done: set[str] = set()
            d = out / "_records"
            if d.is_dir():
                for w in range(8):
                    p = d / f"{exp}.w{w}.jsonl"
                    if p.is_file():
                        for line in p.read_text(encoding="utf-8").splitlines():
                            if line.strip():
                                try:
                                    rec = json.loads(line)
                                    if not rec.get("failed"):
                                        done.add(rec["key"])
                                except Exception:
                                    continue
            status[exp] = {"total": len(tasks), "done": len(done & {t["key"] for t in tasks}),
                           "remaining": len([t for t in tasks if t["key"] not in done])}
        print(json.dumps(status, indent=2))
        return 0

    if args.exp is None:
        ap.error("--exp or --finalize-all or --status required")
    res = phase2.run_tasks(
        args.exp, args.out, worker=args.worker, n_workers=args.nworkers,
        max_seconds=args.max_seconds, verbose=not args.quiet, limit=args.limit,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
