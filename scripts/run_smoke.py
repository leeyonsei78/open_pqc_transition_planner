#!/usr/bin/env python3
"""Run the Phase 0 deterministic smoke benchmark.

Writes ``results/smoke/smoke_summary.csv`` and ``results/smoke/smoke_meta.json``
(smaller seed set across all four archetypes; synthetic data only).

Usage:
    python scripts/run_smoke.py
    python scripts/run_smoke.py --seeds 1000,1001 --out results/smoke
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from pqc_planner.cli import main  # noqa: E402

if __name__ == "__main__":
    argv = sys.argv[1:]
    if "--out" not in argv:
        argv = ["--out", str(ROOT / "results" / "smoke")] + argv
    raise SystemExit(main(["smoke"] + argv))
