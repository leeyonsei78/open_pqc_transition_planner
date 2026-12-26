"""E3 Monte Carlo uncertainty propagation (SYNTHETIC ONLY).

Scenarios (1,000 draws per archetype; deterministic seeded RNG):

* quantum arrival ``Z`` ~ categorical {2030, 2032, 2035, 2040, 2045, 2050}
  with probabilities {0.05, 0.15, 0.25, 0.25, 0.15, 0.15} (blueprint §3.7
  assumption); logistic slope ``k`` ~ Uniform{0.5, 1, 2};
* deadline shift ``delta`` ~ Uniform{-4, 0, +4} quarters (about +/-1 year);
* budget level ``b`` ~ Uniform{0.5, 0.75, 1.0, 1.25, 1.5} x B;
* cost multiplier per asset: correlated lognormal, ``log m_i = 0.25 *
  (sqrt(rho) g0 + sqrt(1-rho) e_i)``, ``g0, e_i ~ N(0,1)``, ``rho = 0.3``,
  clipped to [0.5, 2.0];
* hybrid overhead shock ``h_mult`` ~ Triangular(0.85, 1.0, 1.5): hybrid-route
  assets' cost becomes ``c_D (1 + h_i * h_mult)``.

Fixed plans from E1 (seed 1000, 6 policies) are evaluated on every draw
without re-optimisation (out-of-sample evaluation).  A small oracle subset
(10 draws per archetype) is re-optimised by the Phase 2 solver under the drawn
scenario (Z, k, deadline shift, budget level, realized cost multipliers,
hybrid shock) to measure the regret of a fixed plan against a re-optimised
plan.

All data are synthetic; scenario probabilities and shock sizes are modelling
assumptions, not measurements.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from .archetypes import HORIZON_QUARTERS
from .metrics import default_params

MC_Z_VALUES = np.array([2030.0, 2032.0, 2035.0, 2040.0, 2045.0, 2050.0])
MC_Z_PROBS = np.array([0.05, 0.15, 0.25, 0.25, 0.15, 0.15])
MC_K_VALUES = np.array([0.5, 1.0, 2.0])
MC_DELTA_SHIFT = np.array([-4, 0, 4])
MC_BUDGET_LEVELS = np.array([0.5, 0.75, 1.0, 1.25, 1.5])
MC_COST_SIGMA = 0.25
MC_COST_RHO = 0.3
MC_COST_CLIP = (0.5, 2.0)
MC_HYBRID_TRI = (0.85, 1.0, 1.5)

ARCH_INDEX = {"bank": 0, "insurer": 1, "public_agency": 2, "fintech": 3}


@dataclass
class ScenarioSet:
    archetype: str
    n_draws: int
    tr_ids: list[str]
    Z: np.ndarray
    k: np.ndarray
    deadline_shift_q: np.ndarray
    budget_level: np.ndarray
    hybrid_mult: np.ndarray
    M: np.ndarray  # (n_tr, n_draws) cost multipliers

    def scenario_at(self, d: int) -> dict[str, Any]:
        return {
            "scenario_id": int(d),
            "Z": float(self.Z[d]),
            "k": float(self.k[d]),
            "deadline_shift_q": int(self.deadline_shift_q[d]),
            "budget_level": float(self.budget_level[d]),
            "hybrid_mult": float(self.hybrid_mult[d]),
            "cost_multipliers": {self.tr_ids[i]: float(self.M[i, d]) for i in range(len(self.tr_ids))},
        }


def make_scenarios(archetype: str, n_draws: int = 1000, seed_offset: int = 0) -> ScenarioSet:
    """Draw ``n_draws`` scenarios for one archetype (deterministic)."""
    from .phase2 import base_cbom, E3_SEED

    cbom = base_cbom(archetype, E3_SEED)
    tr = [a for a in cbom if a["transition_required"]]
    n_tr = len(tr)
    rng = np.random.default_rng(777000 + 1000 * ARCH_INDEX.get(archetype, 9) + int(seed_offset))

    Zs = rng.choice(MC_Z_VALUES, size=n_draws, p=MC_Z_PROBS)
    ks = rng.choice(MC_K_VALUES, size=n_draws)
    deltas = rng.choice(MC_DELTA_SHIFT, size=n_draws).astype(int)
    bs = rng.choice(MC_BUDGET_LEVELS, size=n_draws)
    h_mult = rng.triangular(MC_HYBRID_TRI[0], MC_HYBRID_TRI[1], MC_HYBRID_TRI[2], size=n_draws)

    g0 = rng.standard_normal(n_draws)
    e = rng.standard_normal((n_tr, n_draws))
    log_m = MC_COST_SIGMA * (np.sqrt(MC_COST_RHO) * g0[None, :] + np.sqrt(1.0 - MC_COST_RHO) * e)
    M = np.clip(np.exp(log_m), MC_COST_CLIP[0], MC_COST_CLIP[1])
    return ScenarioSet(
        archetype=archetype, n_draws=int(n_draws), tr_ids=[a["asset_id"] for a in tr],
        Z=Zs.astype(float), k=ks.astype(float), deadline_shift_q=deltas,
        budget_level=bs.astype(float), hybrid_mult=h_mult.astype(float), M=M,
    )


def _scenario_A_matrix(Zs: np.ndarray, ks: np.ndarray, T: int = HORIZON_QUARTERS) -> np.ndarray:
    """Return ``A[d, m]`` (n_draws x (T+1)) clearing-credit vector per draw."""
    p = default_params()
    delta = float(p["delta_years"])
    start_year = float(p["start_year"])
    years = start_year + delta * np.arange(1, T + 1)
    A = np.zeros((len(Zs), T + 1), dtype=float)
    combos: dict[tuple[float, float], np.ndarray] = {}
    for d, (z, k) in enumerate(zip(Zs, ks)):
        key = (round(float(z), 3), round(float(k), 3))
        if key not in combos:
            F = 1.0 / (1.0 + np.exp(-float(k) * (years - float(z))))
            a = np.zeros(T + 1, dtype=float)
            a[:T] = np.cumsum((F * delta)[::-1])[::-1]
            combos[key] = a
        A[d] = combos[key]
    return A


def _plan_structures(
    cbom: list[dict[str, Any]], cfg: dict[str, Any], schedule: dict[str, dict[str, Any] | None]
) -> dict[str, Any]:
    """Pre-compute per-plan vectors/matrices for fast scenario evaluation."""
    T = HORIZON_QUARTERS
    tr = [a for a in cbom if a["transition_required"]]
    n_tr = len(tr)
    wc = np.zeros(n_tr)
    ws = np.zeros(n_tr)
    Bq_c = np.zeros(T + 1)
    Bq_s = np.zeros(T + 1)
    dl = np.zeros(n_tr, dtype=int)
    ms = np.full(n_tr, T, dtype=int)
    C = np.zeros((T, n_tr), dtype=float)
    alpha = np.zeros(n_tr, dtype=float)
    B_total = float(cfg["budget_total_ncu"])
    for i, a in enumerate(tr):
        aid = a["asset_id"]
        wc[i] = float(a["w_conf"])
        ws[i] = float(a["w_sig"])
        dl[i] = int(a["deadline_quarter"])
        entry = (schedule or {}).get(aid)
        if entry is None:
            continue
        m = int(entry["milestone"])
        ms[i] = m
        Bq_c[m] += wc[i]
        if entry["route"] == "D":
            f = m
            L = int(a["duration_direct_q"])
            start = m - L + 1
            c = float(a["cost_direct_ncu"])
            for q in range(max(0, start), m + 1):
                C[q, i] += c / L
            if ws[i]:
                Bq_s[f] += ws[i]
        else:
            f = int(entry.get("final", m + int(a["vendor_readiness_lag_q"])))
            L = int(a["duration_hybrid_q"])
            start = m - L + 1
            c = float(a["cost_hybrid_ncu"])
            for q in range(max(0, start), m + 1):
                C[q, i] += 0.6 * c / L
            if 0 <= f < T:
                C[f, i] += 0.4 * c
            alpha[i] = float(a["hybrid_overhead"]) / (1.0 + float(a["hybrid_overhead"]))
            if ws[i]:
                Bq_s[min(f, T)] += ws[i]
    return {
        "wc": wc, "ws": ws, "Bq_c": Bq_c, "Bq_s": Bq_s, "dl": dl, "ms": ms, "C": C, "alpha": alpha,
        "wsum": float(wc.sum() + ws.sum()), "B_total": B_total, "T": T, "n_tr": n_tr,
        "tr_ids": [a["asset_id"] for a in tr],
    }


def _deadline_compliance(dl: np.ndarray, ms: np.ndarray, shift: int) -> float:
    if len(dl) == 0:
        return 0.0
    limit = np.clip(dl + int(shift), 0, HORIZON_QUARTERS - 1)
    return float(np.mean(ms <= limit))


def evaluate_plans_montecarlo(
    cbom: list[dict[str, Any]],
    cfg: dict[str, Any],
    plans: dict[str, dict[str, dict[str, Any] | None]],
    archetype: str,
    n_draws: int = 1000,
    seed_offset: int = 0,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Evaluate fixed plans on 1,000 drawn scenarios.

    Returns ``(draws_df, summary_df, variance_df)``.
    """
    scen = make_scenarios(archetype, n_draws=n_draws, seed_offset=seed_offset)
    Zs, ks = scen.Z, scen.k
    deltas, bs, hmult = scen.deadline_shift_q, scen.budget_level, scen.hybrid_mult
    T = HORIZON_QUARTERS
    A = _scenario_A_matrix(Zs, ks, T)
    tr_ids = scen.tr_ids
    tr_index = {aid: i for i, aid in enumerate(tr_ids)}
    # reorder M rows to the cbom child order (same order in practice)
    cbom_tr_ids = [a["asset_id"] for a in cbom if a["transition_required"]]
    order = [tr_index[aid] for aid in cbom_tr_ids]
    M = scen.M[order, :]

    draws_rows: list[dict[str, Any]] = []
    summary_rows: list[dict[str, Any]] = []
    per_policy_rhey: dict[str, np.ndarray] = {}
    for pol, sched in plans.items():
        st = _plan_structures(cbom, cfg, sched)
        credit = A @ st["Bq_c"] + A @ st["Bq_s"]
        no_action = st["wsum"] * A[:, 0] if st["wsum"] > 0 else np.ones(n_draws)
        rhey = no_action - credit
        rhey_norm = rhey / no_action
        per_policy_rhey[pol] = rhey_norm
        comp_by_shift = {int(s): _deadline_compliance(st["dl"], st["ms"], int(s)) for s in MC_DELTA_SHIFT}
        dcomp = np.array([comp_by_shift[int(d)] for d in deltas])
        V = M * (1.0 + st["alpha"][:, None] * (hmult[None, :] - 1.0))
        used = st["C"] @ V
        Bq = st["B_total"] / T
        maxq_ratio = used.max(axis=0) / (bs * Bq) if Bq > 0 else np.zeros(n_draws)
        tot_ratio = used.sum(axis=0) / (bs * st["B_total"]) if st["B_total"] > 0 else np.zeros(n_draws)
        for d in range(n_draws):
            draws_rows.append({
                "archetype": archetype, "policy": pol, "scenario_id": int(d),
                "Z": float(Zs[d]), "k": float(ks[d]),
                "deadline_shift_q": int(deltas[d]), "budget_level": float(bs[d]),
                "hybrid_mult": float(hmult[d]),
                "rhey_norm": float(rhey_norm[d]),
                "no_action_rhey": float(no_action[d]),
                "deadline_compliance": float(dcomp[d]),
                "budget_maxq_ratio": float(maxq_ratio[d]),
                "budget_total_ratio": float(tot_ratio[d]),
                "budget_feasible": bool(maxq_ratio[d] <= 1.0 + 1e-9),
            })

    draws_df = pd.DataFrame(draws_rows)
    oracle_fixed = draws_df.groupby("scenario_id")["rhey_norm"].transform("min")
    draws_df["regret_vs_fixed_oracle"] = draws_df["rhey_norm"] - oracle_fixed

    for (arch, pol), g in draws_df.groupby(["archetype", "policy"]):
        r = np.sort(g["rhey_norm"].to_numpy())
        n_tail = max(1, int(np.ceil(0.10 * len(r))))
        reg = np.sort(g["regret_vs_fixed_oracle"].to_numpy())
        summary_rows.append({
            "archetype": arch, "policy": pol, "n_draws": int(len(g)),
            "rhey_norm_mean": float(np.mean(r)), "rhey_norm_sd": float(np.std(r, ddof=1)),
            "rhey_norm_median": float(np.median(r)),
            "rhey_norm_p05": float(np.percentile(r, 5)), "rhey_norm_p95": float(np.percentile(r, 95)),
            "rhey_norm_cvar90": float(np.mean(r[-n_tail:])),
            "rhey_norm_worst": float(r[-1]),
            "deadline_compliance_mean": float(g["deadline_compliance"].mean()),
            "budget_feasible_rate": float(g["budget_feasible"].mean()),
            "budget_maxq_ratio_mean": float(g["budget_maxq_ratio"].mean()),
            "budget_total_ratio_mean": float(g["budget_total_ratio"].mean()),
            "regret_mean": float(g["regret_vs_fixed_oracle"].mean()),
            "regret_cvar90": float(np.mean(reg[-n_tail:])),
            "regret_max": float(reg[-1]),
        })
    summary_df = pd.DataFrame(summary_rows)

    var_rows: list[dict[str, Any]] = []
    for arch in sorted(draws_df["archetype"].unique()):
        g = draws_df[(draws_df["archetype"] == arch) & (draws_df["policy"] == "MILP-Full")]
        if not len(g):
            g = draws_df[draws_df["archetype"] == arch]
        y = g["rhey_norm"].to_numpy()
        ss_tot = float(np.sum((y - y.mean()) ** 2))
        for factor in ("Z", "k", "deadline_shift_q", "budget_level"):
            groups = g.groupby(factor)["rhey_norm"]
            ss_between = float(sum(len(gg) * (gg.mean() - y.mean()) ** 2 for _, gg in groups))
            var_rows.append({"archetype": arch, "factor": factor,
                             "eta_squared": (ss_between / ss_tot) if ss_tot > 0 else 0.0})
    var_df = pd.DataFrame(var_rows)
    return draws_df, summary_df, var_df
