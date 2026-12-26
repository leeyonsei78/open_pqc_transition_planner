#!/usr/bin/env python
"""Phase 2 analysis: statistics, hypothesis verdicts, Monte Carlo, figures.

Inputs (results/phase2/): the finalised CSVs written by
`scripts/run_phase2.py --finalize-all` plus the auxiliary reference-plan
outputs of `scripts/phase2_prepare_aux.py`.

Outputs (results/phase2/):
    phase2_stats_e1_summary.csv, phase2_stats_e1_tests.csv,
    phase2_e1_priority_agreement.csv,
    phase2_e3_mc_draws.csv, phase2_e3_mc_summary.csv, phase2_e3_mc_variance.csv,
    phase2_e3_oracle_regret.csv, phase2_e3_z_stability.csv,
    phase2_e3_threshold_summary.csv,
    phase2_e4_scalability.csv, phase2_e5_weights.csv, phase2_e5_plan_regret.csv,
    phase2_e6_summary.csv, phase2_e7_summary.csv, phase2_e8_lp_bound_check.csv,
    phase2_hypotheses.json, phase2_tables.md, phase2_meta.json,
    manifest_sha256.json, figures/*.png|pdf

All numbers come from the synthetic Phase 2 records; no real-institution data.
"""

from __future__ import annotations

import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
import sys

if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from pqc_planner import phase2  # noqa: E402
from pqc_planner.archetypes import ARCHETYPES  # noqa: E402
from pqc_planner.baselines import POLICY_NAMES  # noqa: E402
from pqc_planner.metrics import evaluate_plan  # noqa: E402
from pqc_planner.phase2_montecarlo import evaluate_plans_montecarlo  # noqa: E402
from pqc_planner.phase2_solver import priority_order  # noqa: E402

OUT = ROOT / "results" / "phase2"
AUX = OUT / "_aux"
FIG = OUT / "figures"
FIG.mkdir(parents=True, exist_ok=True)

ARCH_ORDER = ["bank", "insurer", "public_agency", "fintech"]
ARCH_LABEL = {"bank": "Tier-1 bank (2,000)", "insurer": "Life insurer (1,200)",
              "public_agency": "Public agency (800)", "fintech": "Fintech (500)"}
SHORT = {"bank": "Bank", "insurer": "Insurer", "public_agency": "Public", "fintech": "Fintech"}
POLICY_ORDER = list(POLICY_NAMES) + ["MILP-Full"]
POLICY_LABEL = {
    "deadline_first": "Deadline-first", "mosca_only": "Mosca-only",
    "criticality_first": "Criticality-first", "greedy_rhey_per_cost": "Risk/cost greedy",
    "hybrid_first_all": "Hybrid-first-all", "MILP-Full": "MILP-Full (proposed)",
}


# ---------------------------------------------------------------------------
# Statistics helpers
# ---------------------------------------------------------------------------
def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def mean_ci(x: np.ndarray, alpha: float = 0.05) -> tuple[float, float, float]:
    x = np.asarray(x, dtype=float)
    n = len(x)
    m = float(np.mean(x))
    if n < 2:
        return m, float("nan"), float("nan")
    se = float(np.std(x, ddof=1) / np.sqrt(n))
    tcrit = float(stats.t.ppf(1 - alpha / 2, n - 1))
    return m, m - tcrit * se, m + tcrit * se


def paired_test(a: np.ndarray, b: np.ndarray) -> dict[str, float]:
    """Paired comparison of two policies (a = baseline, b = proposed).

    diff = a - b (positive = the proposed policy is better, i.e. lower RHEY).
    Relative reduction uses each pair's baseline value: (a - b) / a.
    """
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    d = a - b
    n = len(d)
    rel = d / a
    m, lo, hi = mean_ci(d)
    res: dict[str, float] = {
        "n_pairs": int(n),
        "mean_diff": float(np.mean(d)),
        "sd_diff": float(np.std(d, ddof=1)) if n > 1 else float("nan"),
        "ci95_low": lo, "ci95_high": hi,
        "mean_rel_reduction": float(np.mean(rel)),
        "median_rel_reduction": float(np.median(rel)),
        "win_rate": float(np.mean(d > 0)),
    }
    if n >= 3 and np.any(d != 0):
        try:
            w = stats.wilcoxon(d, alternative="two-sided", zero_method="wilcox")
            res["wilcoxon_stat"] = float(w.statistic)
            res["p_value"] = float(w.pvalue)
        except Exception:
            res["wilcoxon_stat"] = float("nan")
            res["p_value"] = float("nan")
        # matched-pairs rank-biserial correlation: (W+ - W-) / (W+ + W-)
        nz = d[d != 0]
        ranks = stats.rankdata(np.abs(nz))
        wp = float(ranks[nz > 0].sum())
        wm = float(ranks[nz < 0].sum())
        res["rank_biserial"] = (wp - wm) / (wp + wm) if (wp + wm) > 0 else 0.0
        res["cohens_dz"] = float(np.mean(d) / np.std(d, ddof=1)) if np.std(d, ddof=1) > 0 else float("nan")
    else:
        res["wilcoxon_stat"] = float("nan")
        res["p_value"] = float("nan")
        res["rank_biserial"] = float("nan")
        res["cohens_dz"] = float("nan")
    return res


def holm_adjust(pvals: list[float]) -> list[float]:
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    order = np.argsort(p)
    adj = np.empty(n)
    running = 0.0
    for i, idx in enumerate(order):
        val = (n - i) * p[idx]
        running = max(running, val)
        adj[idx] = min(1.0, running)
    return adj.tolist()


# ---------------------------------------------------------------------------
# E1
# ---------------------------------------------------------------------------
def analyse_e1() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    e1 = pd.read_csv(OUT / "phase2_e1_main.csv")
    hold = pd.read_csv(OUT / "phase2_e1_holdout.csv")

    # summary table
    rows = []
    for arch in ARCH_ORDER:
        for pol in POLICY_ORDER:
            g = e1[(e1["archetype"] == arch) & (e1["policy"] == pol)]
            for col in ["rhey_normalized", "rhey_unweighted", "deadline_compliance_rate",
                        "tier1_compliance_rate", "hybrid_share", "budget_utilization",
                        "workforce_utilization", "crs"]:
                m, lo, hi = mean_ci(g[col].to_numpy(dtype=float))
                rows.append({"archetype": arch, "policy": pol, "metric": col, "n": int(len(g)),
                             "mean": m, "sd": float(g[col].std(ddof=1)) if len(g) > 1 else float("nan"),
                             "ci95_low": lo, "ci95_high": hi,
                             "median": float(g[col].median())})
    summ = pd.DataFrame(rows)

    # pairwise tests: MILP-Full vs each baseline (per archetype + pooled)
    milp = e1[e1["policy"] == "MILP-Full"].set_index(["archetype", "seed"])
    test_rows = []
    for arch in ARCH_ORDER:
        a_m = milp.loc[arch]["rhey_normalized"]
        for base in POLICY_NAMES:
            b = e1[(e1["archetype"] == arch) & (e1["policy"] == base)].set_index("seed")["rhey_normalized"]
            b = b.reindex(a_m.index)
            r = paired_test(b.to_numpy(), a_m.to_numpy())
            test_rows.append({"group": arch, "baseline": base, **r})
    # pooled (80 cells)
    for base in POLICY_NAMES:
        a_all, b_all = [], []
        for arch in ARCH_ORDER:
            a_m = milp.loc[arch]["rhey_normalized"]
            b = e1[(e1["archetype"] == arch) & (e1["policy"] == base)].set_index("seed")["rhey_normalized"]
            b = b.reindex(a_m.index)
            a_all.append(b.to_numpy())
            b_all.append(a_m.to_numpy())
        r = paired_test(np.concatenate(a_all), np.concatenate(b_all))
        test_rows.append({"group": "pooled", "baseline": base, **r})

    # strongest-baseline per cell comparison
    base_df = e1[e1["policy"] != "MILP-Full"]
    best = base_df.groupby(["archetype", "seed"])["rhey_normalized"].min().rename("best_base")
    best_pol = base_df.loc[base_df.groupby(["archetype", "seed"])["rhey_normalized"].idxmin()][
        ["archetype", "seed", "policy"]].set_index(["archetype", "seed"]).rename(columns={"policy": "best_base_policy"})
    j = milp.join(best).join(best_pol)
    j["rel_reduction_vs_best"] = (j["best_base"] - j["rhey_normalized"]) / j["best_base"]
    j["beats_best"] = j["rhey_normalized"] < j["best_base"]
    best_rows = []
    for arch in ARCH_ORDER + ["pooled"]:
        sub = j if arch == "pooled" else j.loc[arch]
        r = paired_test(sub["best_base"].to_numpy(), sub["rhey_normalized"].to_numpy())
        best_rows.append({"group": arch, "baseline": "best_baseline_per_cell",
                          "best_baseline_counts": sub["best_base_policy"].value_counts().to_dict(), **r})
    tests = pd.DataFrame(test_rows + best_rows)
    # Holm correction over the 25 baseline tests (4 archetypes + pooled) x 5 baselines
    mask = tests["baseline"].isin(POLICY_NAMES)
    p = tests.loc[mask, "p_value"].to_numpy()
    tests.loc[mask, "p_holm"] = holm_adjust(list(p))
    tests.loc[~mask, "p_holm"] = np.nan

    # holdout summary
    hold_rows = []
    for arch in ARCH_ORDER:
        sub = hold[hold["archetype"] == arch]
        piv = sub.pivot_table(index="seed", columns="policy", values="rhey_normalized")
        best = piv.drop(columns=["MILP-Full"]).min(axis=1)
        hold_rows.append({
            "archetype": arch, "n_seeds": int(piv.shape[0]),
            "milp_mean": float(piv["MILP-Full"].mean()),
            "best_base_mean": float(best.mean()),
            "win_rate_vs_best": float((piv["MILP-Full"] < best).mean()),
            "mean_rel_reduction_vs_best": float(((best - piv["MILP-Full"]) / best).mean()),
            "median_rel_reduction_vs_best": float(((best - piv["MILP-Full"]) / best).median()),
            "greedy_mean": float(piv["greedy_rhey_per_cost"].mean()),
        })
    hold_summary = pd.DataFrame(hold_rows)

    # seed-1000 priority agreement (top-10% sets) using re-solved reference plans
    plans = json.loads((AUX / "plans_seed1000.json").read_text(encoding="utf-8"))
    agree_rows = []
    for arch in ARCH_ORDER:
        cbom = phase2.base_cbom(arch, 1000)
        milp_s = plans[arch]["MILP-Full"]
        ord_m = priority_order(cbom, milp_s)
        n_tr = len(ord_m)
        k = max(1, int(round(0.10 * n_tr)))
        top_m = set(ord_m[:k])
        for base in POLICY_NAMES:
            ord_b = priority_order(cbom, plans[arch][base])
            top_b = set(ord_b[:k])
            jac = len(top_m & top_b) / len(top_m | top_b) if (top_m | top_b) else 1.0
            # Kendall tau on the ranking positions of all transition-required assets
            pos_m = {a: i for i, a in enumerate(ord_m)}
            pos_b = {a: i for i, a in enumerate(ord_b)}
            x = [pos_m[a] for a in ord_m]
            y = [pos_b[a] for a in ord_m]
            tau = float(stats.kendalltau(x, y, variant="b").statistic)
            agree_rows.append({"archetype": arch, "baseline": base, "n_tr": n_tr, "top10_n": k,
                               "top10_jaccard": jac, "kendall_tau_b": tau})
    agree = pd.DataFrame(agree_rows)

    # H1 verdict numbers
    h1 = {
        "n_cells": int(len(j)),
        "win_rate_vs_best_baseline": float(j["beats_best"].mean()),
        "median_rel_reduction_vs_best": float(j["rel_reduction_vs_best"].median()),
        "mean_rel_reduction_vs_best": float(j["rel_reduction_vs_best"].mean()),
        "by_archetype": {a: {"median_rel_reduction": float(j.loc[a]["rel_reduction_vs_best"].median()),
                             "mean_rel_reduction": float(j.loc[a]["rel_reduction_vs_best"].mean()),
                             "win_rate": float(j.loc[a]["beats_best"].mean())} for a in ARCH_ORDER},
        "holdout": hold_summary.to_dict(orient="records"),
        "milp_gap_vs_lp_mean_by_arch": e1[e1["policy"] == "MILP-Full"].groupby("archetype")["solver_rhey_gap_vs_bound"].mean().round(4).to_dict(),
        "milp_runtime_mean_by_arch": e1[e1["policy"] == "MILP-Full"].groupby("archetype")["solver_runtime_s"].mean().round(1).to_dict(),
        "violations_total": {k: int(e1[e1["policy"] == "MILP-Full"][k].fillna(0).sum())
                             for k in ["budget_violations", "workforce_violations", "change_window_violations",
                                       "rto_violations", "precedence_violations"]},
    }
    return summ, tests, {"h1": h1, "best_cells": j.reset_index(), "holdout_summary": hold_summary,
                         "agreement": agree}


# ---------------------------------------------------------------------------
# E2
# ---------------------------------------------------------------------------
def analyse_e2() -> tuple[pd.DataFrame, dict[str, Any]]:
    e2 = pd.read_csv(OUT / "phase2_e2_ablation.csv")
    delta = e2.pivot_table(index="ablation", columns="archetype", values="delta_rhey_pct_vs_full", aggfunc="mean").round(2)
    delta = delta.reindex([a for a in ["no_precedence", "no_rto", "no_hybrid", "no_staffing", "no_evidence"] if a in delta.index])
    violation = e2.groupby(["ablation", "archetype"])[
        ["rto_violations", "precedence_violations", "workforce_violations", "budget_violations",
         "change_window_violations"]
    ].mean().round(1)

    full = e2[e2["ablation"] == "MILP-Full"].set_index(["archetype", "seed"])
    nor = e2[e2["ablation"] == "no_rto"].set_index(["archetype", "seed"]).reindex(full.index)
    noh = e2[e2["ablation"] == "no_hybrid"].set_index(["archetype", "seed"]).reindex(full.index)
    nov = e2[e2["ablation"] == "no_evidence"].set_index(["archetype", "seed"]).reindex(full.index)

    rto_share = (nor["rto_violations"] / nor["n_transitioned"].clip(lower=1))
    rto_increase = (full["rhey_normalized"] - nor["rhey_normalized"]) / full["rhey_normalized"]
    hyb_reduction = (noh["rhey_normalized"] - full["rhey_normalized"]) / noh["rhey_normalized"]
    ev_increase = (full["rhey_normalized"] - nov["rhey_normalized"]) / full["rhey_normalized"]

    # H3 decomposition share (from aux part C summary rows)
    h3 = pd.read_csv(OUT / "phase2_h3_hybrid_decomposition.csv")
    h3s = h3[h3.get("summary_row") == True] if "summary_row" in h3.columns else pd.DataFrame()
    share = float(pd.to_numeric(h3s["share_high_shelf_long_lag"], errors="coerce").mean()) if len(h3s) else float("nan")

    res = {
        "delta_pct_table": delta.to_dict(),
        "violation_table": violation.to_dict(),
        "H2": {
            "no_rto_share_violating_transitioned_mean": float(rto_share.mean()),
            "no_rto_share_violating_transitioned_by_arch": rto_share.groupby(level=0).mean().round(4).to_dict(),
            "full_rto_violations_total": int(full["rto_violations"].sum()),
            "rto_rhey_increase_median": float(rto_increase.median()),
            "rto_rhey_increase_mean": float(rto_increase.mean()),
        },
        "H3": {
            "no_hybrid_reduction_mean": float(hyb_reduction.mean()),
            "no_hybrid_reduction_median": float(hyb_reduction.median()),
            "no_hybrid_reduction_by_arch": hyb_reduction.groupby(level=0).mean().round(4).to_dict(),
            "high_shelf_long_lag_share_mean": share,
        },
        "evidence_gate_delta_pct_mean": float((e2[e2["ablation"] == "no_evidence"]["delta_rhey_pct_vs_full"]).mean()),
        "no_evidence_rhey_increase_vs_full": float(ev_increase.mean()),
    }
    return delta, res


# ---------------------------------------------------------------------------
# E3: Monte Carlo, oracle regret, thresholds, Z stability
# ---------------------------------------------------------------------------
def analyse_e3() -> dict[str, Any]:
    plans = json.loads((AUX / "plans_seed1000.json").read_text(encoding="utf-8"))
    draws_all = []
    summ_all = []
    var_all = []
    for arch in ARCH_ORDER:
        cbom = phase2.base_cbom(arch, 1000)
        cfg = phase2.build_cfg(arch)
        arch_plans = {pol: plans[arch][pol] for pol in POLICY_ORDER}
        d, s, v = evaluate_plans_montecarlo(cbom, cfg, arch_plans, arch,
                                             n_draws=phase2.E3_MC_DRAWS_PER_ARCH, seed_offset=0)
        draws_all.append(d)
        summ_all.append(s)
        var_all.append(v)
        print(f"[E3 MC] {arch}: draws={len(d)} summary={len(s)}", flush=True)
    draws = pd.concat(draws_all, ignore_index=True)
    summ = pd.concat(summ_all, ignore_index=True)
    var = pd.concat(var_all, ignore_index=True)
    draws.to_csv(OUT / "phase2_e3_mc_draws.csv", index=False, float_format="%.6g")
    summ.to_csv(OUT / "phase2_e3_mc_summary.csv", index=False, float_format="%.6g")
    var.to_csv(OUT / "phase2_e3_mc_variance.csv", index=False, float_format="%.6g")

    # oracle regret: oracle records vs fixed MILP-Full plan on the same draw
    orc_rows = []
    for rec in phase2.load_records("E3_oracle", OUT):
        s = rec.get("solver") or {}
        m = rec.get("metrics") or {}
        ex = rec.get("extra") or {}
        sc = ex.get("scenario") or {}
        if s.get("rhey_from_objective") is None or not s.get("rhey_no_action"):
            continue
        orc_rows.append({
            "key": rec["key"], "archetype": rec["archetype"], "scenario_id": int(ex.get("scenario_id", -1)),
            "Z": sc.get("Z"), "k": sc.get("k"), "deadline_shift_q": sc.get("deadline_shift_q"),
            "budget_level": sc.get("budget_level"), "hybrid_mult": sc.get("hybrid_mult"),
            "rhey_normalized": m.get("rhey_normalized"),
            "oracle_rhey_norm_precise": float(s["rhey_from_objective"]) / float(s["rhey_no_action"]),
            "deadline_compliance_rate": m.get("deadline_compliance_rate"),
            "lp_bound_rhey_normalized": s.get("lp_bound_rhey_normalized"),
            "rhey_gap_vs_bound": s.get("rhey_gap_vs_bound"),
            "runtime_s": s.get("runtime_s"),
            "rmip_status_name": s.get("rmip_status_name"),
        })
    orc = pd.DataFrame(orc_rows)
    fixed = draws[(draws["policy"] == "MILP-Full")][["archetype", "scenario_id", "rhey_norm", "deadline_compliance", "budget_feasible"]]
    fixed = fixed.rename(columns={"rhey_norm": "fixed_milp_rhey_norm", "deadline_compliance": "fixed_milp_deadline_compliance",
                                  "budget_feasible": "fixed_milp_budget_feasible"})
    orc = orc.merge(fixed, left_on=["archetype", "scenario_id"], right_on=["archetype", "scenario_id"], how="left")
    orc["regret_vs_reoptimised_oracle"] = orc["fixed_milp_rhey_norm"] - orc["oracle_rhey_norm_precise"]
    orc.to_csv(OUT / "phase2_e3_oracle_regret.csv", index=False, float_format="%.6g")
    orc_summary = orc.groupby("archetype")["regret_vs_reoptimised_oracle"].agg(["mean", "median", "max"]).round(4)

    # thresholds: combine sweep records with E1 seed-1000 MILP-Full as the 1.0 point
    e1 = pd.read_csv(OUT / "phase2_e1_main.csv")
    base = e1[(e1["split"] == "main") & (e1["seed"] == 1000) & (e1["policy"] == "MILP-Full")].copy()
    base["sweep"] = "base"
    base["mult"] = 1.0
    th = pd.read_csv(OUT / "phase2_e3_thresholds.csv")
    cols = ["archetype", "sweep", "mult", "rhey_normalized", "rhey_weighted", "rhey_no_action",
            "budget_utilization", "max_quarter_budget_utilization", "workforce_utilization",
            "max_quarter_workforce_utilization", "hybrid_share", "deadline_compliance_rate",
            "tier1_compliance_rate", "n_transitioned", "solver_lp_bound_rhey_normalized",
            "solver_rhey_gap_vs_bound", "solver_runtime_s"]
    th_small = th[[c for c in cols if c in th.columns]].copy()
    base_small = base[[c for c in cols if c in base.columns]].copy()
    sweep_frames = []
    for sweep in ("budget", "hybrid", "staffing"):
        b = base_small.copy(); b["sweep"] = sweep; b["mult"] = 1.0
        sweep_frames.append(b)
    th_all = pd.concat([th_small] + sweep_frames, ignore_index=True)
    th_all["mult"] = th_all["mult"].astype(float)
    th_all = th_all.sort_values(["sweep", "archetype", "mult"]).reset_index(drop=True)
    th_all.to_csv(OUT / "phase2_e3_threshold_summary.csv", index=False, float_format="%.6g")

    # threshold metrics
    thr: dict[str, dict[str, Any]] = {}
    for sweep in ("budget", "staffing", "hybrid"):
        sub = th_all[th_all["sweep"] == sweep]
        for arch in ARCH_ORDER:
            g = sub[sub["archetype"] == arch].sort_values("mult")
            if sweep == "budget":
                bind = g[g["max_quarter_budget_utilization"] >= 0.99]
                thr.setdefault("budget_binding_max_multiplier_B_star", {})[arch] = (
                    float(bind["mult"].max()) if len(bind) else None)
                thr.setdefault("max_quarter_budget_utilization_at_1.0", {})[arch] = float(
                    g.loc[g["mult"] == 1.0, "max_quarter_budget_utilization"].iloc[0])
            elif sweep == "staffing":
                free = g[g["max_quarter_workforce_utilization"] <= 0.99]
                thr.setdefault("staffing_no_longer_binding_min_multiplier_K_star", {})[arch] = (
                    float(free["mult"].min()) if len(free) else None)
                bud = g[g["max_quarter_budget_utilization"] >= 0.99]
                thr.setdefault("budget_becomes_binding_min_staffing_multiplier", {})[arch] = (
                    float(bud["mult"].min()) if len(bud) else None)
            else:
                s05 = float(g.loc[g["mult"] == 0.5, "hybrid_share"].iloc[0])
                s15 = float(g.loc[g["mult"] == 1.5, "hybrid_share"].iloc[0])
                half = g[g["hybrid_share"] <= 0.5 * s05]
                thr.setdefault("hybrid_share_at_mult_0.5", {})[arch] = s05
                thr.setdefault("hybrid_share_at_mult_1.5", {})[arch] = s15
                thr.setdefault("hybrid_share_half_of_0.5_multiplier_h_star", {})[arch] = (
                    float(half["mult"].min()) if len(half) else None)

    # Z stability (priority ranking tau) using aux Z plans
    zplans = json.loads((AUX / "plans_e3_z.json").read_text(encoding="utf-8"))
    zrows = []
    for arch in ARCH_ORDER:
        cbom = phase2.base_cbom(arch, 1000)
        orders = {}
        for zk in ["2032", "2035", "2040", "2045"]:
            orders[zk] = priority_order(cbom, zplans[arch][zk])
        base_ord = orders["2035"]
        n_tr = len(base_ord)
        k = max(1, int(round(0.10 * n_tr)))
        top_base = set(base_ord[:k])
        pos_base = {a: i for i, a in enumerate(base_ord)}
        for zk in ["2032", "2035", "2040", "2045"]:
            ordz = orders[zk]
            top_z = set(ordz[:k])
            jac = len(top_base & top_z) / len(top_base | top_z) if (top_base | top_z) else 1.0
            pos_z = {a: i for i, a in enumerate(ordz)}
            tau = float(stats.kendalltau([pos_base[a] for a in base_ord], [pos_z[a] for a in base_ord], variant="b").statistic)
            # completed-by-2035 milestone share identical?
            zrows.append({"archetype": arch, "Z": float(zk), "n_tr": n_tr, "top10_n": k,
                          "top10_jaccard_vs_base": jac, "kendall_tau_b_vs_base": tau, "same_order": bool(ordz == base_ord)})
    zstab = pd.DataFrame(zrows)
    zstab.to_csv(OUT / "phase2_e3_z_stability.csv", index=False, float_format="%.6g")

    out = {
        "mc_summary": summ,
        "mc_variance": var,
        "oracle_regret_summary": orc_summary,
        "thresholds": thr,
        "z_stability": zstab,
    }
    return out


# ---------------------------------------------------------------------------
# E4 scalability
# ---------------------------------------------------------------------------
def analyse_e4() -> tuple[pd.DataFrame, dict[str, Any]]:
    e1 = pd.read_csv(OUT / "phase2_e1_main.csv")
    sub = e1[(e1["split"] == "main") & (e1["seed"].isin(phase2.E4_SEEDS))]
    rows = []
    size_map = {"fintech": 500, "public_agency": 800, "insurer": 1200, "bank": 2000}
    for arch, n in size_map.items():
        g = sub[(sub["archetype"] == arch) & (sub["policy"] == "MILP-Full")]
        rows.append({
            "instance": f"{arch}_{n}", "archetype": arch, "n_assets": n,
            "solver_mode": "matheuristic", "n_seeds": int(len(g)),
            "runtime_s_mean": float(g["solver_runtime_s"].mean()),
            "runtime_s_sd": float(g["solver_runtime_s"].std(ddof=1)),
            "lp_runtime_s_mean": float(g["solver_lp_runtime_s"].mean()),
            "rmip_runtime_s_mean": float(g["solver_rmip_runtime_s"].mean()),
            "lns_runtime_s_mean": float(g["solver_lns_runtime_s"].mean()),
            "gap_vs_lp_bound_mean": float(g["solver_rhey_gap_vs_bound"].mean()),
            "gap_vs_lp_bound_max": float(g["solver_rhey_gap_vs_bound"].max()),
            "rmip_gap_mean": float(g["solver_rmip_gap"].mean()),
            "n_x_vars": float(g["solver_n_x_vars"].mean()),
            "n_constraints": float(g["solver_n_constraints"].mean()),
            "n_candidates": float(g["solver_n_candidates"].mean()),
            "rhey_normalized_mean": float(g["rhey_normalized"].mean()),
            "note": "LP-guided restricted-option MIP + LNS; gap vs LP relaxation bound (valid full-model bound)",
        })
    # combined 4500 (block-decomposable = sum of the four archetypes per seed)
    for seed in phase2.E4_SEEDS:
        c = sub[(sub["seed"] == seed) & (sub["policy"] == "MILP-Full")]
        if len(c) == 4:
            pass
    # exact rows
    ex = pd.read_csv(OUT / "phase2_e4_exact.csv")
    for _, r in ex.iterrows():
        if r.get("solver_mode") == "exact_milp" and pd.notna(r.get("rhey_normalized")):
            rows.append({
                "instance": f"{r['archetype']}_{int(r['n_assets'])}", "archetype": r["archetype"], "n_assets": int(r["n_assets"]),
                "solver_mode": "exact_milp", "n_seeds": 1, "seed": int(r["seed"]),
                "runtime_s_mean": float(r["solver_runtime_s"]), "runtime_s_sd": None,
                "lp_runtime_s_mean": None, "rmip_runtime_s_mean": None, "lns_runtime_s_mean": None,
                "gap_vs_lp_bound_mean": float(r["solver_rhey_gap_vs_bound"]),
                "gap_vs_lp_bound_max": float(r["solver_rhey_gap_vs_bound"]),
                "rmip_gap_mean": float(r["solver_mip_gap_highs"]) if pd.notna(r.get("solver_mip_gap_highs")) else None,
                "n_x_vars": float(r["solver_n_x_vars"]) if pd.notna(r.get("solver_n_x_vars")) else None,
                "n_constraints": float(r["solver_n_constraints"]) if pd.notna(r.get("solver_n_constraints")) else None,
                "n_candidates": None,
                "rhey_normalized_mean": float(r["rhey_normalized"]),
                "note": f"full-option HiGHS MILP, time limit {phase2.E4_EXACT_TL:.0f}s, status {r.get('solver_status_name')}",
            })
    # combined 4500 derived (exact block decomposition)
    comb_rows = []
    for seed in phase2.E4_SEEDS:
        c = sub[(sub["seed"] == seed) & (sub["policy"] == "MILP-Full")]
        if len(c) == 4:
            comb_rows.append({
                "seed": seed,
                "runtime_s": float(c["solver_runtime_s"].sum()),
                "rhey_weighted": float(c["rhey_weighted"].sum()),
                "rhey_no_action": float(c["rhey_no_action"].sum()),
                "lp_bound": float(c["solver_lp_bound_rhey"].sum()),
                "n_transitioned": int(c["n_transitioned"].sum()),
                "n_transition_required": int(c["n_transition_required"].sum()),
            })
    cb = pd.DataFrame(comb_rows)
    comb = {
        "instance": "combined_4500", "archetype": "combined", "n_assets": 4500, "solver_mode": "block_decomposed_matheuristic",
        "n_seeds": int(len(cb)),
        "runtime_s_mean": float(cb["runtime_s"].mean()) if len(cb) else None,
        "runtime_s_sd": float(cb["runtime_s"].std(ddof=1)) if len(cb) > 1 else None,
        "gap_vs_lp_bound_mean": float(((cb["rhey_weighted"] - cb["lp_bound"]) / cb["rhey_weighted"]).mean()) if len(cb) else None,
        "gap_vs_lp_bound_max": float(((cb["rhey_weighted"] - cb["lp_bound"]) / cb["rhey_weighted"]).max()) if len(cb) else None,
        "rhey_normalized_mean": float((cb["rhey_weighted"] / cb["rhey_no_action"]).mean()) if len(cb) else None,
        "n_x_vars": 182723, "n_constraints": 122289,
        "note": "joint model build measured (182,723 x-vars, 122,289 rows, 8.05M nnz); joint LP exceeds the 2 GB/process "
                "memory limit -> exact block decomposition by archetype (no cross-block constraints; capacities are sums)",
    }
    rows.append(comb)
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "phase2_e4_scalability.csv", index=False, float_format="%.6g")

    h6 = {
        "exact_2000_attempt": "MemoryError (2 GB per-process data limit; 89,359 x-vars, 55,549 rows after dropping evidence vars)",
        "exact_500_gap30s_rmip_mean": float(ex[(ex["archetype"] == "fintech")]["solver_mip_gap_highs"].mean()),
        "exact_800_gap30s_rmip_mean": float(ex[(ex["archetype"] == "public_agency")]["solver_mip_gap_highs"].mean()),
        "exact_1200_gap30s_rmip_mean": float(ex[(ex["archetype"] == "insurer")]["solver_mip_gap_highs"].mean()),
        "matheuristic_2000_runtime_mean": float(df[(df["instance"] == "bank_2000") & (df["solver_mode"] == "matheuristic")]["runtime_s_mean"].iloc[0]),
        "matheuristic_2000_gap_vs_lp_mean": float(df[(df["instance"] == "bank_2000") & (df["solver_mode"] == "matheuristic")]["gap_vs_lp_bound_mean"].iloc[0]),
        "matheuristic_2000_gap_vs_lp_max": float(df[(df["instance"] == "bank_2000") & (df["solver_mode"] == "matheuristic")]["gap_vs_lp_bound_max"].iloc[0]),
        "combined_4500": comb,
    }
    return df, h6


# ---------------------------------------------------------------------------
# E5 weight sensitivity
# ---------------------------------------------------------------------------
def analyse_e5() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    rows = []
    kinds = ["w_conf_x1.5", "w_conf_x0.5", "w_sig_x1.5", "w_sig_x0.5", "asset_lognormal_error"]
    for arch in ARCH_ORDER:
        for seed in phase2.MAIN_SEEDS:
            cbom = phase2.base_cbom(arch, seed)
            tr = [a for a in cbom if a["transition_required"]]
            ids = [a["asset_id"] for a in tr]
            base_score = np.array([(a["w_conf"] + a["w_sig"]) / max(a["cost_direct_ncu"], 1e-9) for a in tr])
            base_rank = stats.rankdata(-base_score, method="average")
            base_top = set(np.argsort(-base_score)[:100])
            rng = np.random.default_rng(987654 + int(seed))
            err = np.clip(np.exp(rng.normal(0.0, 0.25, size=len(tr))), 0.5, 1.5)
            for kind in kinds:
                wc = np.array([a["w_conf"] for a in tr], dtype=float)
                ws = np.array([a["w_sig"] for a in tr], dtype=float)
                cost = np.array([max(a["cost_direct_ncu"], 1e-9) for a in tr])
                if kind == "w_conf_x1.5":
                    wc = wc * 1.5
                elif kind == "w_conf_x0.5":
                    wc = wc * 0.5
                elif kind == "w_sig_x1.5":
                    ws = ws * 1.5
                elif kind == "w_sig_x0.5":
                    ws = ws * 0.5
                elif kind == "asset_lognormal_error":
                    wc = wc * err
                    ws = ws * err
                score = (wc + ws) / cost
                rank = stats.rankdata(-score, method="average")
                top = set(np.argsort(-score)[:100])
                tau = float(stats.kendalltau(base_rank, rank, variant="b").statistic)
                jac = len(base_top & top) / len(base_top | top) if (base_top | top) else 1.0
                rows.append({"archetype": arch, "seed": seed, "perturbation": kind, "n_tr": len(tr),
                             "kendall_tau_b": tau, "top100_jaccard": jac})
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "phase2_e5_weights.csv", index=False, float_format="%.6g")
    summary = df.groupby(["archetype", "perturbation"])[["kendall_tau_b", "top100_jaccard"]].agg(["mean", "std", "min"]).round(4)

    # plan-level: E5 re-optimised under per-asset weight error vs base plan evaluated with the same error
    e5 = pd.read_csv(OUT / "phase2_e5_weight_error_plan.csv")
    plans = json.loads((AUX / "plans_seed1000.json").read_text(encoding="utf-8"))
    prow = []
    for arch in ARCH_ORDER:
        rec = e5[e5["archetype"] == arch]
        if not len(rec):
            continue
        cbom_pert = phase2.apply_weight_error(phase2.base_cbom(arch, 1000), seed=1000)
        cfg = phase2.build_cfg(arch)
        base_plan = plans[arch]["MILP-Full"]
        row_base = evaluate_plan(cbom_pert, base_plan, cfg)
        r_opt = float(rec["rhey_normalized"].iloc[0])
        prow.append({"archetype": arch,
                     "rhey_reoptimised_under_weight_error": r_opt,
                     "rhey_base_plan_under_weight_error": float(row_base["rhey_normalized"]),
                     "value_of_reoptimisation": float(row_base["rhey_normalized"]) - r_opt,
                     "relative": (float(row_base["rhey_normalized"]) - r_opt) / float(row_base["rhey_normalized"])})
    pframe = pd.DataFrame(prow)
    pframe.to_csv(OUT / "phase2_e5_plan_regret.csv", index=False, float_format="%.6g")
    return df, pframe, {"rank_summary": summary.round(4).to_dict()}


# ---------------------------------------------------------------------------
# E6 / E7 / E8
# ---------------------------------------------------------------------------
def analyse_e6() -> pd.DataFrame:
    e6 = pd.read_csv(OUT / "phase2_e6_regulatory.csv")
    e1 = pd.read_csv(OUT / "phase2_e1_main.csv")
    base = e1[(e1["split"] == "main") & (e1["seed"].isin(phase2.E6_SEEDS)) & (e1["policy"] == "MILP-Full")].copy()
    base["profile"] = "kr_2026_draft"
    cols = ["archetype", "seed", "profile", "rhey_normalized", "deadline_compliance_rate",
            "tier1_compliance_rate", "hybrid_share", "n_transitioned", "n_transition_required",
            "budget_utilization", "workforce_utilization", "solver_runtime_s", "solver_rhey_gap_vs_bound"]
    allr = pd.concat([e6[cols], base[cols]], ignore_index=True)
    agg = allr.groupby(["profile", "archetype"])[
        ["rhey_normalized", "deadline_compliance_rate", "tier1_compliance_rate", "hybrid_share"]].mean().round(4)
    shift = pd.read_csv(OUT / "phase2_e6_plan_shift.csv")
    out = agg.reset_index()
    out.to_csv(OUT / "phase2_e6_summary.csv", index=False, float_format="%.6g")
    return out


def analyse_e7() -> pd.DataFrame:
    e7 = pd.read_csv(OUT / "phase2_e7_evidence.csv")
    e1 = pd.read_csv(OUT / "phase2_e1_main.csv")
    e2 = pd.read_csv(OUT / "phase2_e2_ablation.csv")
    # gate 1.0 x workload 1.0 = E1 MILP-Full (seeds 1000-1002)
    g1 = e1[(e1["split"] == "main") & (e1["seed"].isin(phase2.E7_SEEDS)) & (e1["policy"] == "MILP-Full")].copy()
    g1["gate_fraction"] = 1.0
    g1["workload_mult"] = 1.0
    # gate 0 = E2 no_evidence (seeds 1000-1002)
    g0 = e2[(e2["seed"].isin(phase2.E7_SEEDS)) & (e2["ablation"] == "no_evidence")].copy()
    g0["gate_fraction"] = 0.0
    g0["workload_mult"] = 1.0
    cols = ["archetype", "seed", "gate_fraction", "workload_mult", "rhey_normalized", "rhey_weighted",
            "evidence_gate_pass_rate", "crs", "aec_mean_transition_required", "evidence_debt_assets",
            "n_transitioned", "n_transition_required", "deadline_compliance_rate", "hybrid_share",
            "budget_utilization", "workforce_utilization", "solver_runtime_s"]
    frames = [e7[cols].copy(), g1[cols].copy(), g0[cols].copy()]
    allr = pd.concat(frames, ignore_index=True)
    # verified-completion rate = share of transitioned assets with a verified bundle
    allr["verified_completion_rate"] = np.where(
        allr["n_transitioned"] > 0,
        1.0 - allr["evidence_debt_assets"].clip(lower=0) / allr["n_transitioned"].clip(lower=1), 0.0)
    full = allr[(allr["gate_fraction"] == 1.0) & (allr["workload_mult"] == 1.0)].set_index(["archetype", "seed"])["rhey_normalized"]
    allr["rhey_full_same_instance"] = [full.get((a, s)) for a, s in zip(allr["archetype"], allr["seed"])]
    allr["audit_cost_pct"] = 100.0 * (allr["rhey_normalized"] - allr["rhey_full_same_instance"]) / allr["rhey_full_same_instance"]
    allr.to_csv(OUT / "phase2_e7_all.csv", index=False, float_format="%.6g")
    summ = allr.groupby(["gate_fraction", "workload_mult"]).agg(
        n=("rhey_normalized", "size"),
        rhey_mean=("rhey_normalized", "mean"),
        crs_mean=("crs", "mean"),
        gate_pass_mean=("evidence_gate_pass_rate", "mean"),
        verified_completion_mean=("verified_completion_rate", "mean"),
        evidence_debt_mean=("evidence_debt_assets", "mean"),
        audit_cost_pct_mean=("audit_cost_pct", "mean"),
    ).round(4).reset_index()
    summ.to_csv(OUT / "phase2_e7_summary.csv", index=False, float_format="%.6g")
    return summ


def analyse_e8() -> tuple[pd.DataFrame, dict[str, Any]]:
    # LP bound validity across all matheuristic records
    checks = []
    for exp in ["E1", "E2", "E3_sweeps", "E3_z", "E3_oracle", "E5", "E6", "E7"]:
        for rec in phase2.load_records(exp, OUT):
            s = rec.get("solver") or {}
            m = rec.get("metrics") or {}
            if s.get("solver_mode") != "matheuristic":
                continue
            lb = s.get("rhey_lower_bound")
            inc = m.get("rhey_weighted")
            if lb is None or inc is None:
                continue
            checks.append({"exp": exp, "key": rec["key"], "lp_bound": lb, "incumbent": inc,
                           "valid": bool(lb <= inc + 1e-6 * max(1.0, abs(inc))),
                           "gap_vs_bound": s.get("rhey_gap_vs_bound")})
    df = pd.DataFrame(checks)
    df.to_csv(OUT / "phase2_e8_lp_bound_check.csv", index=False, float_format="%.6g")
    summary = {"n_solves": int(len(df)), "n_valid": int(df["valid"].sum()),
               "n_invalid": int((~df["valid"]).sum()),
               "gap_vs_bound_mean": float(df["gap_vs_bound"].mean()),
               "gap_vs_bound_median": float(df["gap_vs_bound"].median()),
               "gap_vs_bound_max": float(df["gap_vs_bound"].max())}
    return df, summary


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------
def make_figures(results: dict[str, Any]) -> list[str]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "figure.dpi": 150})
    paths: list[str] = []
    colors = plt.get_cmap("tab10").colors

    def save(fig, name: str):
        p1 = FIG / f"{name}.png"
        p2 = FIG / f"{name}.pdf"
        fig.savefig(p1, dpi=200, bbox_inches="tight")
        fig.savefig(p2, bbox_inches="tight")
        plt.close(fig)
        paths.extend([str(p1.relative_to(ROOT)), str(p2.relative_to(ROOT))])

    # ---- fig1: E1 policy comparison (RHEY + deadline compliance) ----
    summ = results["e1_summary"]
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.6))
    x = np.arange(len(ARCH_ORDER))
    w = 0.13
    for j, pol in enumerate(POLICY_ORDER):
        ys, errs = [], []
        for arch in ARCH_ORDER:
            r = summ[(summ["archetype"] == arch) & (summ["policy"] == pol) & (summ["metric"] == "rhey_normalized")]
            ys.append(float(r["mean"].iloc[0]))
            errs.append(float(r["mean"].iloc[0] - r["ci95_low"].iloc[0]))
        axes[0].bar(x + (j - 2.5) * w, ys, w, yerr=errs, capsize=2,
                    color=colors[j], label=POLICY_LABEL[pol])
    axes[0].set_xticks(x); axes[0].set_xticklabels([SHORT[a] for a in ARCH_ORDER])
    axes[0].set_ylabel("Normalised residual HNDL exposure-years (RHEY, lower is better)")
    axes[0].set_title("E1: RHEY by policy (20 seeds, mean ± 95% CI)")
    axes[0].legend(fontsize=7, ncol=2)
    for j, pol in enumerate(POLICY_ORDER):
        ys, errs = [], []
        for arch in ARCH_ORDER:
            r = summ[(summ["archetype"] == arch) & (summ["policy"] == pol) & (summ["metric"] == "deadline_compliance_rate")]
            ys.append(float(r["mean"].iloc[0]))
            errs.append(float(r["mean"].iloc[0] - r["ci95_low"].iloc[0]))
        axes[1].bar(x + (j - 2.5) * w, ys, w, yerr=errs, capsize=2, color=colors[j])
    axes[1].set_xticks(x); axes[1].set_xticklabels([SHORT[a] for a in ARCH_ORDER])
    axes[1].set_ylabel("Deadline compliance rate (higher is better)")
    axes[1].set_title("E1: deadline compliance by policy")
    save(fig, "fig1_e1_policy_comparison")

    # ---- fig2: E2 ablation delta ----
    delta = results["e2"]["delta_pct"]
    abls = list(delta.index)
    fig, ax = plt.subplots(figsize=(9, 4.2))
    w = 0.18
    for j, arch in enumerate(ARCH_ORDER):
        vals = [float(delta.loc[a, arch]) if arch in delta.columns else np.nan for a in abls]
        ax.bar(np.arange(len(abls)) + (j - 1.5) * w, vals, w, color=colors[j], label=SHORT[arch])
    ax.axhline(0, color="k", lw=0.8)
    ax.set_xticks(np.arange(len(abls))); ax.set_xticklabels(abls, rotation=15)
    ax.set_ylabel("ΔRHEY vs MILP-Full (%)")
    ax.set_title("E2: constraint ablation — ΔRHEY vs MILP-Full (negative = relaxation lowers RHEY)")
    ax.legend(fontsize=8)
    save(fig, "fig2_e2_ablation")

    # ---- fig3: bottleneck curves ----
    th = pd.read_csv(OUT / "phase2_e3_threshold_summary.csv")
    fig, axes = plt.subplots(2, 2, figsize=(11, 7))
    for arch in ARCH_ORDER:
        g = th[(th["sweep"] == "budget") & (th["archetype"] == arch)].sort_values("mult")
        axes[0, 0].plot(g["mult"], g["rhey_normalized"], marker="o", color=colors[ARCH_ORDER.index(arch)], label=SHORT[arch])
        g2 = th[(th["sweep"] == "staffing") & (th["archetype"] == arch)].sort_values("mult")
        axes[0, 1].plot(g2["mult"], g2["rhey_normalized"], marker="o", color=colors[ARCH_ORDER.index(arch)], label=SHORT[arch])
        g3 = th[(th["sweep"] == "budget") & (th["archetype"] == arch)].sort_values("mult")
        axes[1, 0].plot(g3["mult"], g3["max_quarter_budget_utilization"], marker="o", color=colors[ARCH_ORDER.index(arch)])
        g4 = th[(th["sweep"] == "staffing") & (th["archetype"] == arch)].sort_values("mult")
        axes[1, 1].plot(g4["mult"], g4["max_quarter_workforce_utilization"], marker="o", color=colors[ARCH_ORDER.index(arch)])
    axes[0, 0].set_xlabel("Budget multiplier (× B)"); axes[0, 0].set_ylabel("Normalised RHEY")
    axes[0, 0].set_title("RHEY vs budget level"); axes[0, 0].legend(fontsize=7)
    axes[0, 1].set_xlabel("Quarterly staffing multiplier (× K_q)"); axes[0, 1].set_ylabel("Normalised RHEY")
    axes[0, 1].set_title("RHEY vs staffing capacity")
    axes[1, 0].set_xlabel("Budget multiplier (× B)"); axes[1, 0].set_ylabel("Max-quarter budget utilisation")
    axes[1, 0].axhline(1.0, color="k", ls="--", lw=0.8); axes[1, 0].set_title("Budget binds at high multiplier")
    axes[1, 1].set_xlabel("Quarterly staffing multiplier (× K_q)"); axes[1, 1].set_ylabel("Max-quarter workforce utilisation")
    axes[1, 1].axhline(1.0, color="k", ls="--", lw=0.8); axes[1, 1].set_title("Staffing binds at low multiplier")
    fig.tight_layout()
    save(fig, "fig3_bottleneck_curves")

    # ---- fig4: Monte Carlo distributions ----
    draws = pd.read_csv(OUT / "phase2_e3_mc_draws.csv")
    fig, axes = plt.subplots(1, 4, figsize=(15, 4.4), sharey=True)
    for ax, arch in zip(axes, ARCH_ORDER):
        data = [draws[(draws["archetype"] == arch) & (draws["policy"] == pol)]["rhey_norm"].to_numpy() for pol in POLICY_ORDER]
        bp = ax.boxplot(data, tick_labels=[POLICY_LABEL[p] for p in POLICY_ORDER], showfliers=False, patch_artist=True)
        for patch, c in zip(bp["boxes"], colors):
            patch.set_facecolor(c); patch.set_alpha(0.5)
        ax.set_title(ARCH_LABEL[arch])
        ax.tick_params(axis="x", rotation=60, labelsize=7)
    axes[0].set_ylabel("Normalised RHEY under scenario (1,000 draws)")
    fig.suptitle("E3: out-of-sample Monte Carlo RHEY distribution of fixed plans (seed 1000)")
    fig.tight_layout()
    save(fig, "fig4_montecarlo_rhey")

    # ---- fig5: scalability ----
    sc = pd.read_csv(OUT / "phase2_e4_scalability.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    for mode, marker in (("matheuristic", "o"), ("block_decomposed_matheuristic", "s"), ("exact_milp", "^")):
        g = sc[sc["solver_mode"] == mode].sort_values("n_assets")
        if len(g):
            axes[0].plot(g["n_assets"], g["runtime_s_mean"], marker=marker, label=mode)
            axes[1].plot(g["n_assets"], g["gap_vs_lp_bound_mean"], marker=marker, label=mode)
    axes[0].set_xlabel("Assets"); axes[0].set_ylabel("Solve time (s)")
    axes[0].set_title("E4: runtime vs estate size"); axes[0].legend(fontsize=7)
    axes[1].set_xlabel("Assets"); axes[1].set_ylabel("Gap to LP lower bound")
    axes[1].set_title("E4: optimality gap vs LP relaxation bound"); axes[1].legend(fontsize=7)
    save(fig, "fig5_scalability")

    # ---- fig6: regulatory scenarios ----
    e6s = pd.read_csv(OUT / "phase2_e6_summary.csv")
    profiles = ["kr_2026_draft", "eu_2025", "us_nist_8547", "uk_ncsc_2025", "no_deadline"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))
    w = 0.16
    for j, prof in enumerate(profiles):
        g = e6s[e6s["profile"] == prof].set_index("archetype").reindex(ARCH_ORDER)
        axes[0].bar(np.arange(4) + (j - 2) * w, g["rhey_normalized"], w, label=prof)
        axes[1].bar(np.arange(4) + (j - 2) * w, g["deadline_compliance_rate"], w, label=prof)
    for ax, yl, title in ((axes[0], "Normalised RHEY", "E6: RHEY by regulatory deadline profile"),
                          (axes[1], "Deadline compliance", "E6: deadline compliance by profile")):
        ax.set_xticks(np.arange(4)); ax.set_xticklabels([SHORT[a] for a in ARCH_ORDER])
        ax.set_ylabel(yl); ax.set_title(title); ax.legend(fontsize=7)
    save(fig, "fig6_regulatory_scenarios")

    # ---- fig7: evidence gate ----
    e7s = pd.read_csv(OUT / "phase2_e7_summary.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    for gate, ls in ((0.5, "-"), (1.0, "--")):
        g = e7s[e7s["gate_fraction"] == gate].sort_values("workload_mult")
        axes[0].plot(g["workload_mult"], g["rhey_mean"], marker="o", ls=ls, label=f"gate {gate:g}")
        axes[1].plot(g["workload_mult"], g["crs_mean"], marker="o", ls=ls, label=f"gate {gate:g}")
    g0 = e7s[e7s["gate_fraction"] == 0.0]
    if len(g0):
        axes[0].axhline(float(g0["rhey_mean"].iloc[0]), color="grey", ls=":", label="gate 0 (no evidence work)")
        axes[1].axhline(float(g0["crs_mean"].iloc[0]), color="grey", ls=":", label="gate 0")
    axes[0].set_xlabel("Evidence workload multiplier"); axes[0].set_ylabel("Mean normalised RHEY")
    axes[0].set_title("E7: audit cost vs evidence workload"); axes[0].legend(fontsize=7)
    axes[1].set_xlabel("Evidence workload multiplier"); axes[1].set_ylabel("CRS")
    axes[1].set_title("E7: compliance readiness score"); axes[1].legend(fontsize=7)
    save(fig, "fig7_evidence_gate")

    # ---- fig8: weight sensitivity ----
    wdf = pd.read_csv(OUT / "phase2_e5_weights.csv")
    kinds = ["w_conf_x1.5", "w_conf_x0.5", "w_sig_x1.5", "w_sig_x0.5", "asset_lognormal_error"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))
    w = 0.18
    for j, arch in enumerate(ARCH_ORDER):
        g = wdf[wdf["archetype"] == arch].groupby("perturbation")[["kendall_tau_b", "top100_jaccard"]].mean().reindex(kinds)
        axes[0].bar(np.arange(len(kinds)) + (j - 1.5) * w, g["kendall_tau_b"], w, label=SHORT[arch])
        axes[1].bar(np.arange(len(kinds)) + (j - 1.5) * w, g["top100_jaccard"], w, label=SHORT[arch])
    for ax, yl, title in ((axes[0], "Kendall tau-b (base vs perturbed ranking)", "E5: rank stability under weight perturbation"),
                          (axes[1], "Top-100 Jaccard", "E5: top-100 set overlap")):
        ax.set_xticks(np.arange(len(kinds))); ax.set_xticklabels(kinds, rotation=20, fontsize=7)
        ax.set_ylabel(yl); ax.set_title(title); ax.set_ylim(0, 1.05); ax.legend(fontsize=7)
    save(fig, "fig8_weight_sensitivity")

    # ---- fig9: Z stability ----
    zs = results["e3"]["z_stability"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    for arch in ARCH_ORDER:
        g = zs[zs["archetype"] == arch].sort_values("Z")
        axes[0].plot(g["Z"], g["kendall_tau_b_vs_base"], marker="o", label=SHORT[arch])
        axes[1].plot(g["Z"], g["top10_jaccard_vs_base"], marker="o", label=SHORT[arch])
    axes[0].axhline(0.8, color="k", ls="--", lw=0.8)
    axes[0].set_xlabel("Quantum arrival Z (year)"); axes[0].set_ylabel("Kendall tau-b vs Z=2035 order")
    axes[0].set_title("E3: priority-rank stability across Z"); axes[0].legend(fontsize=7)
    axes[1].set_xlabel("Quantum arrival Z (year)"); axes[1].set_ylabel("Top-10% set Jaccard vs Z=2035")
    axes[1].set_title("E3: top-10% priority set overlap")
    save(fig, "fig9_z_stability")
    return paths


# ---------------------------------------------------------------------------
# Tables markdown + manifest + meta
# ---------------------------------------------------------------------------
def md_table(df: pd.DataFrame, floatfmt: str = "{:.4f}") -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(str(c) for c in cols) + " |",
             "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, r in df.iterrows():
        vals = []
        for c in cols:
            v = r[c]
            if isinstance(v, (float, np.floating)):
                vals.append("" if np.isnan(v) else floatfmt.format(float(v)))
            else:
                vals.append(str(v))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def write_tables_md(results: dict[str, Any]) -> None:
    parts: list[str] = []
    summ = results["e1_summary"]
    piv = summ[summ["metric"] == "rhey_normalized"].pivot_table(index="archetype", columns="policy", values="mean")
    piv = piv.reindex(ARCH_ORDER)[POLICY_ORDER].round(4)
    parts.append("## Table 1. E1 normalised RHEY (mean over 20 main seeds)\n\n" + md_table(piv.reset_index()))
    piv2 = summ[summ["metric"] == "deadline_compliance_rate"].pivot_table(index="archetype", columns="policy", values="mean")
    piv2 = piv2.reindex(ARCH_ORDER)[POLICY_ORDER].round(3)
    parts.append("## Table 2. E1 deadline compliance rate (mean over 20 main seeds)\n\n" + md_table(piv2.reset_index()))
    tests = results["e1_tests"]
    tt = tests[tests["baseline"].isin(POLICY_NAMES)][["group", "baseline", "n_pairs", "mean_rel_reduction",
                                                      "median_rel_reduction", "p_value", "p_holm", "rank_biserial", "cohens_dz"]]
    parts.append("## Table 3. E1 paired Wilcoxon tests (MILP-Full vs baselines; Holm within 25 tests)\n\n" + md_table(tt))
    parts.append("## Table 4. E2 ablation ΔRHEY% vs MILP-Full (mean over 4 seeds)\n\n" + md_table(results["e2"]["delta_pct"].reset_index()))
    mc = results["e3"]["mc_summary"]
    parts.append("## Table 5. E3 Monte Carlo summary (1,000 draws per archetype)\n\n" + md_table(
        mc[["archetype", "policy", "rhey_norm_mean", "rhey_norm_sd", "rhey_norm_cvar90", "rhey_norm_median",
            "deadline_compliance_mean", "budget_feasible_rate", "regret_mean", "regret_cvar90"]].round(4)))
    sc = pd.read_csv(OUT / "phase2_e4_scalability.csv")
    parts.append("## Table 6. E4 scalability\n\n" + md_table(
        sc[["instance", "solver_mode", "n_assets", "n_seeds", "runtime_s_mean", "gap_vs_lp_bound_mean", "rhey_normalized_mean"]].round(4)))
    e6 = results["e6_summary"]
    parts.append("## Table 7. E6 regulatory deadline profiles\n\n" + md_table(e6.round(4)))
    e7 = results["e7_summary"]
    parts.append("## Table 8. E7 evidence gate / workload sensitivity\n\n" + md_table(e7.round(4)))
    (OUT / "phase2_tables.md").write_text("\n\n".join(parts) + "\n", encoding="utf-8")


def main() -> int:
    print("analysing E1 ...", flush=True)
    e1_summary, e1_tests, e1_extra = analyse_e1()
    e1_summary.to_csv(OUT / "phase2_stats_e1_summary.csv", index=False, float_format="%.6g")
    e1_tests.to_csv(OUT / "phase2_stats_e1_tests.csv", index=False, float_format="%.6g")
    e1_extra["agreement"].to_csv(OUT / "phase2_e1_priority_agreement.csv", index=False, float_format="%.6g")
    e1_extra["holdout_summary"].to_csv(OUT / "phase2_e1_holdout_summary.csv", index=False, float_format="%.6g")
    e1_extra["best_cells"].to_csv(OUT / "phase2_e1_best_baseline_cells.csv", index=False, float_format="%.6g")

    print("analysing E2 ...", flush=True)
    e2_delta, e2_res = analyse_e2()
    e2_delta.to_csv(OUT / "phase2_e2_delta_pct.csv")

    print("analysing E3 ...", flush=True)
    e3 = analyse_e3()

    print("analysing E4 ...", flush=True)
    e4_df, e4_h6 = analyse_e4()

    print("analysing E5 ...", flush=True)
    e5_df, e5_plan, e5_res = analyse_e5()

    print("analysing E6 ...", flush=True)
    e6s = analyse_e6()

    print("analysing E7 ...", flush=True)
    e7s = analyse_e7()

    print("analysing E8 ...", flush=True)
    e8_df, e8_sum = analyse_e8()

    results = {"e1_summary": e1_summary, "e1_tests": e1_tests, "e1_extra": e1_extra,
               "e2": {"delta_pct": e2_delta, **e2_res}, "e3": e3, "e4_h6": e4_h6,
               "e5_plan": e5_plan, "e6_summary": e6s, "e7_summary": e7s, "e8": e8_sum}

    # ---- hypothesis verdicts ----
    h1 = e1_extra["h1"]
    H1_supported = bool(h1["win_rate_vs_best_baseline"] >= 0.80 and h1["median_rel_reduction_vs_best"] >= 0.15)
    h2s = e2_res["H2"]
    H2_supported = bool(h2s["no_rto_share_violating_transitioned_mean"] >= 0.20 and h2s["full_rto_violations_total"] == 0
                        and h2s["rto_rhey_increase_median"] <= 0.05)
    h3s = e2_res["H3"]
    H3_a = bool(h3s["no_hybrid_reduction_mean"] >= 0.10)
    H3_b = bool(not np.isnan(h3s["high_shelf_long_lag_share_mean"]) and h3s["high_shelf_long_lag_share_mean"] >= 0.50)
    # H4
    g1 = e7s[(e7s["gate_fraction"] == 1.0) & (e7s["workload_mult"] == 1.0)].iloc[0]
    g0 = e7s[e7s["gate_fraction"] == 0.0].iloc[0]
    audit_cost_e7 = float((float(g1["rhey_mean"]) - float(g0["rhey_mean"])) / float(g1["rhey_mean"]))
    # same-settings comparison from E2 (MILP-Full fast vs no_evidence fast, seeds 1000-1002)
    e2raw = pd.read_csv(OUT / "phase2_e2_ablation.csv")
    e2sub = e2raw[e2raw["seed"].isin(phase2.E7_SEEDS)]
    f2 = e2sub[e2sub["ablation"] == "MILP-Full"].set_index(["archetype", "seed"])["rhey_normalized"]
    n2 = e2sub[e2sub["ablation"] == "no_evidence"].set_index(["archetype", "seed"])["rhey_normalized"].reindex(f2.index)
    audit_cost_e2 = float(((f2 - n2) / f2).mean())
    audit_cost = audit_cost_e2
    H4_supported = bool(abs(float(g1["verified_completion_mean"]) - 1.0) < 1e-6 and audit_cost <= 0.10)
    # H5
    zs = e3["z_stability"]
    tau_min = float(zs[zs["Z"] != 2035.0]["kendall_tau_b_vs_base"].min())
    tau_mean = float(zs[zs["Z"] != 2035.0]["kendall_tau_b_vs_base"].mean())
    H5_stability = bool(tau_mean >= 0.80)
    # H6
    H6_exact = False  # 2000-asset exact MILP MemoryError in this container
    hyp = {
        "H1": {"supported": H1_supported, "criteria": ">=80% of 80 cells MILP < best baseline AND median relative reduction >= 15%",
               "observed": {"win_rate": h1["win_rate_vs_best_baseline"], "median_rel_reduction": h1["median_rel_reduction_vs_best"],
                            "mean_rel_reduction": h1["mean_rel_reduction_vs_best"], "by_archetype": h1["by_archetype"],
                            "holdout": h1["holdout"]}},
        "H2": {"supported": H2_supported, "criteria": "no_rto: >=20% of transitioned assets violate cap; Full: 0 RTO violations; median RHEY increase <= 5%",
               "observed": h2s},
        "H3": {"supported": bool(H3_a and H3_b), "criterion_1_reduction_ge_10pct": H3_a,
               "criterion_2_ge_50pct_from_high_shelf_long_lag": H3_b, "observed": h3s},
        "H4": {"supported": H4_supported, "criteria": "Tier-1 gate completeness = 1.0 AND audit cost <= 10% of no-gate RHEY",
               "observed": {"gate1_verified_completion_rate": float(g1["verified_completion_mean"]),
                            "gate1_gate_pass_rate_all_tr": float(g1["gate_pass_mean"]),
                            "audit_cost_e2_same_settings": audit_cost_e2,
                            "audit_cost_e7_gate1_vs_gate0": audit_cost_e7,
                            "gate1_crs": float(g1["crs_mean"]), "gate0_crs": float(g0["crs_mean"])}},
        "H5": {"supported": H5_stability, "criteria": "Kendall tau >= 0.8 of top-priority order across Z in [2032,2045]; thresholds B*, h* reported",
               "observed": {"kendall_tau_mean": tau_mean, "kendall_tau_min": tau_min,
                            "thresholds": e3["thresholds"],
                            "top10_jaccard_min": float(zs[zs["Z"] != 2035.0]["top10_jaccard_vs_base"].min())}},
        "H6": {"supported": H6_exact, "criteria": "2,000-asset instance solved by HiGHS to gap <= 1% within 60 s",
               "observed": e4_h6,
               "note": "exact full-option MILP exceeds the 2 GB/process memory limit at 2,000 assets; the LP-guided matheuristic "
                       "reaches a RHEY gap to the LP bound of ~1.4% in ~22 s (20 seeds)"},
        "e8": e8_sum,
        "milp_full_e1": h1,
    }
    (OUT / "phase2_hypotheses.json").write_text(json.dumps(hyp, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")

    write_tables_md(results)

    print("figures ...", flush=True)
    figs = make_figures(results)

    # ---- manifest (computed after meta so that phase2_meta.json is covered) ----
    manifest = {}
    for p in sorted(OUT.rglob("*")):
        if p.is_file() and p.name != "manifest_sha256.json":
            manifest[str(p.relative_to(OUT))] = {"sha256": _sha256_file(p), "bytes": p.stat().st_size}
    (OUT / "manifest_sha256.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    meta = {
        "phase": "Phase 2 — E1–E8 main experiments, Monte Carlo, figures, manuscript draft",
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_label": "synthetic",
        "run_label": "phase2",
        "author": {"name": "Jongjae Lee", "affiliation": "Independent Researcher",
                   "email": "privat@naver.com", "orcid": "0009-0001-2693-1482"},
        "python": platform.python_version(),
        "platform": platform.platform(),
        "versions": {"pqc_planner": "0.1.0", "generator_version": "0.1.0",
                     "numpy": np.__version__, "pandas": pd.__version__,
                     "scipy": __import__("scipy").__version__},
        "seeds": {"main": "1000-1019", "holdout": "2000-2004", "e2": phase2.E2_SEEDS,
                  "e6": phase2.E6_SEEDS, "e7": phase2.E7_SEEDS, "e3_mc_draws_per_arch": phase2.E3_MC_DRAWS_PER_ARCH},
        "solver_protocol": {
            "model": "time-indexed MILP (model_milp.build_milp_problem, evidence_vars=False for full scale)",
            "exact_milp": "full-option HiGHS MILP (scipy.optimize.milp) — tractable here up to ~800 assets; 1,200 at 30 s gap ~2-10%; 2,000 → MemoryError",
            "matheuristic": "LP relaxation (HiGHS linprog) → per-asset candidate pool (LP support + K reduced-cost options) → restricted MIP (HiGHS) → fix-and-optimize LNS",
            "solver_mode_column": "matheuristic | exact_milp | baseline_simulator | build_attempt | analytic",
            "rhey_lower_bound": "LP relaxation bound RHEY_LP (valid full-model lower bound)",
        },
        "figures": figs,
        "hypotheses_file": "phase2_hypotheses.json",
        "deviations_note": "see docs/DEVIATIONS.md (Phase 2 entries)",
        "files_count": len(manifest) + 1,
    }
    (OUT / "phase2_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    # refresh the manifest entry of phase2_meta.json (written after the first manifest pass)
    manifest["phase2_meta.json"] = {"sha256": _sha256_file(OUT / "phase2_meta.json"),
                                    "bytes": (OUT / "phase2_meta.json").stat().st_size}
    (OUT / "manifest_sha256.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("analysis done; manifest files:", len(manifest), flush=True)
    print(json.dumps({"H1": H1_supported, "H2": H2_supported, "H3": bool(H3_a and H3_b), "H4": H4_supported, "H5": H5_stability, "H6": H6_exact}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
