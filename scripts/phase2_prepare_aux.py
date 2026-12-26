#!/usr/bin/env python
"""Phase 2 auxiliary reference plans (deterministic re-solves) for analysis.

Parts
-----
A  seed-1000 reference plans (6 policies x 4 archetypes) -> _aux/plans_seed1000.json
   (needed for E3 Monte Carlo out-of-sample evaluation and top-10% agreement)
B  E3 quantum-timeline plans Z in {2032, 2035, 2040, 2045} (fast settings)
   -> _aux/plans_e3_z.json (priority-rank stability tau)
C  H3 hybrid decomposition: MILP-Full vs no_hybrid pairs (2 seeds) ->
   phase2_h3_hybrid_decomposition.csv
D  E6 plan shift: seed-1000 KR base + 4 profiles -> phase2_e6_plan_shift.csv

All instances are synthetic (synthetic: true); settings are identical to the
recorded Phase 2 runs.  Re-solves are deterministic on the same machine; any
difference from the recorded E1/E2/E3/E6 metrics is reported in the log.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from pqc_planner import phase2  # noqa: E402
from pqc_planner.baselines import POLICY_NAMES, simulate  # noqa: E402
from pqc_planner.metrics import default_params, evaluate_plan  # noqa: E402
from pqc_planner.phase2_solver import (  # noqa: E402
    asset_credits,
    evaluate_schedule,
    priority_order,
    settings_for,
    solve_lp_lns,
)

OUT = ROOT / "results" / "phase2"
AUX = OUT / "_aux"
AUX.mkdir(parents=True, exist_ok=True)


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, set):
        return sorted(o)
    return str(o)


def _clean_sched(sched):
    out = {}
    for aid, e in (sched or {}).items():
        if e is None:
            continue
        out[aid] = {k: (float(v) if isinstance(v, (np.floating, float)) else v) for k, v in e.items()}
    return out


def _load_e1_seed1000():
    recs = phase2.load_records("E1", OUT)
    out = {}
    for r in recs:
        if r.get("split") == "main" and r.get("seed") == 1000:
            out[(r["archetype"], r["policy"])] = r
    return out


def part_A():
    e1 = _load_e1_seed1000()
    plans_all = {}
    checks = []
    for arch in phase2.ARCH_ORDER:
        cbom = phase2.base_cbom(arch, 1000)
        cfg = phase2.build_cfg(arch)
        plans = {}
        for pol in POLICY_NAMES:
            sim = simulate(cbom, cfg, pol)
            plans[pol] = sim["schedule"]
        t0 = time.perf_counter()
        sol = solve_lp_lns(cbom, cfg, settings=settings_for(arch))
        dt = time.perf_counter() - t0
        plans["MILP-Full"] = sol["schedule"]
        for pol in list(POLICY_NAMES) + ["MILP-Full"]:
            row = evaluate_plan(cbom, plans[pol], cfg)
            rec = e1.get((arch, pol))
            rec_rhey = (rec or {}).get("metrics", {}).get("rhey_normalized")
            checks.append({"archetype": arch, "policy": pol, "rhey_resolved": row["rhey_normalized"],
                           "rhey_recorded": rec_rhey,
                           "abs_diff": None if rec_rhey is None else abs(row["rhey_normalized"] - rec_rhey)})
            print(f"[A] {arch:13s} {pol:22s} resolved={row['rhey_normalized']:.6f} recorded={rec_rhey}", flush=True)
        plans_all[arch] = {pol: _clean_sched(s) for pol, s in plans.items()}
    with (AUX / "plans_seed1000.json").open("w", encoding="utf-8") as fh:
        json.dump(plans_all, fh, default=_json_default)
    pd.DataFrame(checks).to_csv(AUX / "plans_seed1000_check.csv", index=False)
    print("part A done", flush=True)


def part_B():
    plans = {}
    checks = []
    recs = {(r["archetype"], r["extra"].get("quantum_z")): r for r in phase2.load_records("E3_z", OUT)}
    for arch in phase2.ARCH_ORDER:
        plans[arch] = {}
        for z in [2032.0, 2035.0, 2040.0, 2045.0]:
            cbom = phase2.base_cbom(arch, 1000)
            cfg = phase2.build_cfg(arch)
            params = {**default_params(), "quantum_z": float(z), "quantum_k": 1.0}
            sol = solve_lp_lns(cbom, cfg, params=params, settings=settings_for(arch, fast=True))
            row = evaluate_schedule(cbom, sol["schedule"], cfg, params)
            rec = recs.get((arch, float(z)))
            rec_rhey = (rec or {}).get("metrics", {}).get("rhey_normalized") if rec else None
            checks.append({"archetype": arch, "Z": z, "rhey_resolved": row["rhey_normalized"],
                           "rhey_recorded": rec_rhey,
                           "abs_diff": None if rec_rhey is None else abs(row["rhey_normalized"] - rec_rhey)})
            print(f"[B] {arch:13s} Z={z:g} rhey={row['rhey_normalized']:.5f} rec={rec_rhey}", flush=True)
            plans[arch][f"{z:g}"] = _clean_sched(sol["schedule"])
    with (AUX / "plans_e3_z.json").open("w", encoding="utf-8") as fh:
        json.dump(plans, fh, default=_json_default)
    pd.DataFrame(checks).to_csv(AUX / "plans_e3_z_check.csv", index=False)
    print("part B done", flush=True)


def part_C():
    rows = []
    recs = {(r["archetype"], r["seed"], r["ablation"]): r for r in phase2.load_records("E2", OUT)}
    for arch in phase2.ARCH_ORDER:
        for seed in [1000, 1001]:
            cbom = phase2.base_cbom(arch, seed)
            cfg = phase2.build_cfg(arch)
            scheds = {}
            for abl in ("MILP-Full", "no_hybrid"):
                sol = solve_lp_lns(cbom, cfg, ablation=abl, settings=settings_for(arch, fast=True))
                scheds[abl] = sol["schedule"]
                row = evaluate_schedule(cbom, sol["schedule"], cfg)
                rec = recs.get((arch, seed, abl))
                print(f"[C] {arch:13s} s{seed} {abl:10s} rhey={row['rhey_normalized']:.5f} "
                      f"rec={(rec or {}).get('metrics', {}).get('rhey_normalized')}", flush=True)
            cf = asset_credits(cbom, scheds["MILP-Full"])
            cn = asset_credits(cbom, scheds["no_hybrid"])
            by_id = {a["asset_id"]: a for a in cbom if a["transition_required"]}
            tot = sum(cf[k] - cn[k] for k in cf)
            sel = [k for k in cf if by_id[k]["confidentiality_shelf_life_years"] >= 10
                   and by_id[k]["vendor_readiness_lag_q"] >= 4]
            part = sum(cf[k] - cn[k] for k in sel)
            hyb_used = [k for k in cf if (scheds["MILP-Full"].get(k) or {}).get("route") == "H"]
            sel_hyb = [k for k in hyb_used if by_id[k]["confidentiality_shelf_life_years"] >= 10
                       and by_id[k]["vendor_readiness_lag_q"] >= 4]
            for k in cf:
                rows.append({
                    "archetype": arch, "seed": seed, "asset_id": k,
                    "X_years": int(by_id[k]["confidentiality_shelf_life_years"]),
                    "vendor_lag_q": int(by_id[k]["vendor_readiness_lag_q"]),
                    "full_route": (scheds["MILP-Full"].get(k) or {}).get("route"),
                    "no_hybrid_route": (scheds["no_hybrid"].get(k) or {}).get("route"),
                    "credit_full": float(cf[k]), "credit_no_hybrid": float(cn[k]),
                    "delta_credit": float(cf[k] - cn[k]),
                    "high_shelf_long_lag": bool(k in sel),
                })
            rows_summary = {
                "archetype": arch, "seed": seed, "total_delta_credit": float(tot),
                "delta_credit_high_shelf_long_lag": float(part),
                "share_high_shelf_long_lag": float(part / tot) if tot != 0 else None,
                "n_hybrid_full": len(hyb_used), "n_hybrid_high_shelf_long_lag": len(sel_hyb),
            }
            rows.append({"archetype": arch, "seed": seed, "summary_row": True, **rows_summary})
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "phase2_h3_hybrid_decomposition.csv", index=False)
    print("part C done", flush=True)


def part_D():
    rows = []
    base_sched = {}
    for arch in phase2.ARCH_ORDER:
        cbom = phase2.base_cbom(arch, 1000)
        cfg = phase2.build_cfg(arch)
        sol = solve_lp_lns(cbom, cfg, settings=settings_for(arch, fast=True))
        base_sched[arch] = sol["schedule"]
        row = evaluate_schedule(cbom, sol["schedule"], cfg)
        rows.append({"archetype": arch, "profile": "kr_2026_draft", "seed": 1000,
                     "rhey_normalized": row["rhey_normalized"],
                     "deadline_compliance_rate": row["deadline_compliance_rate"],
                     "tier1_compliance_rate": row["tier1_compliance_rate"],
                     "n_transitioned": row["n_transitioned"],
                     "share_milestone_changed": 0.0, "mean_abs_milestone_shift": 0.0,
                     "share_newly_unscheduled": 0.0, "share_newly_scheduled": 0.0,
                     "extra_rhey_vs_kr": 0.0})
        print(f"[D] {arch:13s} kr {row['rhey_normalized']:.5f}", flush=True)
    for arch in phase2.ARCH_ORDER:
        cbom0 = phase2.base_cbom(arch, 1000)
        cfg = phase2.build_cfg(arch)
        base = base_sched[arch]
        tr_ids = [a["asset_id"] for a in cbom0 if a["transition_required"]]
        base_rhey = [r for r in rows if r["archetype"] == arch and r["profile"] == "kr_2026_draft"][0]["rhey_normalized"]
        for prof in phase2.E6_PROFILES:
            cbom = phase2.apply_deadline_profile(cbom0, prof)
            sol = solve_lp_lns(cbom, cfg, settings=settings_for(arch, fast=True))
            row = evaluate_schedule(cbom, sol["schedule"], cfg)
            sched = sol["schedule"]
            changed, shifts, newly_unsched, newly_sched = 0, [], 0, 0
            for aid in tr_ids:
                b = base.get(aid)
                n = sched.get(aid)
                if b is None and n is None:
                    continue
                if b is None and n is not None:
                    newly_sched += 1
                    continue
                if b is not None and n is None:
                    newly_unsched += 1
                    changed += 1
                    continue
                bm, nm = int(b["milestone"]), int(n["milestone"])
                if bm != nm or b["route"] != n["route"]:
                    changed += 1
                    shifts.append(abs(nm - bm))
            rows.append({
                "archetype": arch, "profile": prof, "seed": 1000,
                "rhey_normalized": row["rhey_normalized"],
                "deadline_compliance_rate": row["deadline_compliance_rate"],
                "tier1_compliance_rate": row["tier1_compliance_rate"],
                "n_transitioned": row["n_transitioned"],
                "share_milestone_changed": changed / len(tr_ids) if tr_ids else None,
                "mean_abs_milestone_shift": float(np.mean(shifts)) if shifts else 0.0,
                "share_newly_unscheduled": newly_unsched / len(tr_ids) if tr_ids else None,
                "share_newly_scheduled": newly_sched / len(tr_ids) if tr_ids else None,
                "extra_rhey_vs_kr": float(row["rhey_normalized"] - base_rhey),
            })
            print(f"[D] {arch:13s} {prof:15s} rhey={row['rhey_normalized']:.5f} changed={changed/len(tr_ids):.3f}", flush=True)
    pd.DataFrame(rows).to_csv(OUT / "phase2_e6_plan_shift.csv", index=False)
    print("part D done", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", required=True, choices=["A", "B", "C", "D"])
    args = ap.parse_args()
    {"A": part_A, "B": part_B, "C": part_C, "D": part_D}[args.part]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
