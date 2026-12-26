# open_pqc_transition_planner

**Budget-, Downtime-, and Evidence-Constrained Planning of Post-Quantum Cryptography Migration: A Time-Indexed Portfolio Optimization Model for Financial and Public Institutions** — Phase 0 scaffold + **Phase 1** time-indexed MILP + **Phase 2** full-scale experiments (E1–E8), Monte Carlo, figures and manuscript draft (`v0.1.0`, 2026-12-26)

> **한 줄 요지** — 금융·공공기관 전체의 암호자산 포트폴리오(기관당 500–2,000자산, 4개 원형)에 대해
> **언제 · 어떤 경로(직접 vs 하이브리드 선행)로** PQC 전환할지를 예산·인력·선행관계·자산별 RTO 상한·
> 규제 티어 마감·감사 증적 게이트와 함께 푸는 시점 인덱스 최적화 연구의 **Phase 0 스캐폴드**입니다.
> 현재 저장소에는 합성 CBOM 생성기, 지표·제약 검사기, 기준선 5종, JSON 스키마, 결정적 스모크 벤치마크가 들어 있습니다.

- **Author:** Jongjae Lee — Independent Researcher — `privat@naver.com` — ORCID [`0009-0001-2693-1482`](https://orcid.org/0009-0001-2693-1482)
- **Status:** **Phase 0** (design frozen, synthetic generator + metrics + baselines + smoke benchmark) **+ Phase 1** (`model_milp.py` time-indexed MILP with HiGHS, six-ablation interface, small-scale smoke benchmark, E8 propositions) **+ Phase 2** (full-scale E1–E8 runs on 4 archetypes × 20 main seeds + 5 holdout seeds, 1,000-draw Monte Carlo, scalability to 4,500 assets, 9 figures, `paper/draft_en.md` + `.docx`, SHA-256 manifest).
- **Data:** **100% synthetic** (`synthetic: true` on every record). No real-institution or personal data.
- **License:** code MIT; synthetic data outputs & documentation CC-BY-4.0 (see [License](#license)).

---

## 1. Problem statement

PQC migration literature splits across (a) regulation and standard timelines (NIST IR 8547 final,
EU NIS CG roadmap, UK NCSC timelines, KR NIS/KISA drafts), (b) single-asset scoring/ranking
(e.g. QARS), (c) one-shot budget-constrained portfolio selection (e.g. QuantumShield-Finance,
96 assets; SBSeg QUBO, 1,609 assets) and (d) precedence-only scheduling (Gyawali 2026). No prior
work jointly decides, for an **institution-wide estate**, **when** each cryptographic asset
transitions, **through which route** (direct PQC vs. hybrid-first two-phase), while respecting
**per-asset downtime (RTO) caps, precedence, quarterly budget/workforce, tiered regulatory
deadlines and machine-readable audit-evidence requirements** — nor publishes a multi-archetype
synthetic benchmark to evaluate that decision layer.

This repository is the reproducible artifact for that gap:

1. **Model (Phase 1):** time-indexed MILP — route choice (direct / hybrid-first two-phase),
   completion quarter, per-asset RTO caps, precedence DAG, quarterly budget & workforce, tiered
   deadlines, evidence gate; objective = residual HNDL exposure-years (RHEY) + signature-trust
   exposure.
2. **Evidence schema & metrics (Phase 0):** control→evidence schema **EV-01..EV-12** linked to
   CycloneDX CBOM 1.6/1.7, metrics **CRS** (Compliance Readiness Score) and **AEC**
   (Audit-Evidence Completeness), evidence gate ("no completion claim without verified evidence").
3. **Benchmark (Phase 0):** four archetypes — Tier-1 bank 2,000 / life insurer 1,200 /
   regional public agency 800 / mid-size fintech 500 assets — 20 main seeds + 5 holdout seeds,
   deterministic generator, manifest and SHA-256.
4. **Evaluation (Phase 1–2):** five baselines, six ablations, Monte Carlo (E3), scalability (E4),
   weight sensitivity (E5), regulatory scenarios (E6), audit cost (E7), propositions (E8).

## 2. Overlap separation (strict)

| Track (repository · status) | Analysis unit | Core contribution | What this repository does **not** do | Touch point (citation / reuse only) |
|---|---|---|---|---|
| **Q-Migrate engine** (`qmigrate_poc`, JSS `JSSOFTWARE-D-26-03807`) | Single DB/HSM instance, one table | Zero-downtime, rollback-safe key-transition state machine S0–S4; PostgreSQL load (E1), fault injection (E2), SoftHSM2 (E3), model checking (E4) | Transition engine implementation, liveness proofs, transaction benchmarks, state machine | Measured RTO/RPO used only as calibrated cost priors (citation, not re-published) |
| **Q-Migrate PoC** (`qmigrate_poc` `paper/ist-submission`, IST `INFSOF-D-26-03294`) | Single institution, offline 4-stage pipeline | CBOM scan → WSPT priority → re-encrypt/re-wrap → SHA-256 verify, 10k records median 93.39 s, air-gapped | CBOM scanner, crypto throughput, WSPT single-bottleneck optimality | Partial CBOM data-model subset only; 10k measurement cited only |
| **PQC legislation** (`open_pqc_legislation`, 《IT와 법 연구》 v9, KCI) | National statute–regulation–notice | Three-tier statutory draft, legal-reservation analysis, Mosca-differentiated deadlines | Legislative drafting, statutory interpretation, penalty design | Regulatory deadlines enter only as exogenous tier parameters |
| **x402 · PQC bottleneck** (`open_x402_pqc_bottleneck`, `paper/jsuper-submission`) | x402 payment protocol (HTTP headers, gas, commitments) | Transport limits (8,192 B), on-chain verification gas, commitment-based migration path | x402, smart contracts, gas, header-size experiments | None (mention only) |
| **Insurance HNDL** (`open_insurance_pqc_hndl`, JNSM v2) | DEK cohort of a single cloud storage service | Retention-based ML-KEM-768 re-wrapping schedule (WSPT), on-chain audit, KMS/S3 measurements | Retention-only scheduling, on-chain audit, KMS, re-wrapping benchmarks | Re-wrapping latency / DEK size as cost-prior citation only |
| **▶ This repository** (`open_pqc_transition_planner`, new) | **Institution-wide cryptographic asset portfolio (500–2,000 assets, 4 archetypes)** | ① time-indexed MILP (route, timing, RTO, evidence, deadlines) ② evidence schema + CRS/AEC ③ synthetic benchmark ④ ablations, Monte Carlo, scalability | — (Q-Migrate is explicitly a *companion execution engine*) | — |

Anti-salami rules: different unit (portfolio of heterogeneous assets, not records inside one
service), different decision problem (which asset, when, which route, with which evidence — not
"in what order inside one asset"), different metrics (RHEY, CRS, AEC, budget utilisation, RTO
violations — not TPS/µs/ms), zero code/data reuse (synthetic data only), self-citation discipline
(companion work cited in one sentence only).

## 3. Repository layout (Phase 0 + Phase 1)

```
open_pqc_transition_planner/
├─ README.md
├─ LICENSE                       # MIT (code); synthetic outputs & docs CC-BY-4.0
├─ CITATION.cff
├─ pyproject.toml
├─ docs/
│  ├─ PREREGISTRATION.md         # frozen design: H1–H6, archetypes, metrics, seeds, caveats
│  ├─ PROPOSITIONS.md            # Phase 1 (E8): P1 knapsack reduction, P2 hybrid dominance, P3 static-ranking bound, P4 LP bound
│  ├─ model_card.md              # 1-page model card (synthetic, assumptions, intended use)
│  ├─ evidence-mapping.md        # EV-01..EV-12 ↔ KR/US/EU/UK regime mapping (provisional)
│  ├─ schema.md                  # CBOM asset + evidence pack schema notes
│  ├─ limitations.md             # limitations & threats to validity
│  └─ DEVIATIONS.md              # deviation log (Phase 1 modelling notes recorded)
├─ schemas/
│  ├─ cbom_asset.schema.json     # CycloneDX-CBOM-inspired asset record (synthetic: true)
│  └─ evidence_pack.schema.json  # EV-01..EV-12 audit-evidence pack, regime mapping
├─ src/pqc_planner/
│  ├─ archetypes.py              # 4 archetype configs, horizon, provisional jurisdiction profiles
│  ├─ generator.py               # deterministic seeded synthetic CBOM generator (v0.1.0)
│  ├─ evidence.py                # EV-01..EV-12 catalog, regime mapping, AEC/CRS, evidence pack builder
│  ├─ metrics.py                 # RHEY, CRS, AEC, budget/workforce/change-window/RTO/precedence/deadline checks
│  ├─ baselines.py               # 5 baseline policies + shared constraint-enforcing simulator
│  ├─ model_milp.py              # Phase 1: time-indexed MILP (HiGHS via scipy.optimize.milp), 6-ablation interface, LP bound, evidence gate e_{i,k,t}, LNS polish
│  ├─ phase1.py                  # Phase 1 small-scale smoke runner (scaled instances, ablations, staffing sensitivity, resumable)
│  ├─ schema.py                  # JSON Schema (Draft 2020-12) validation helpers
│  └─ cli.py                     # `pqc-planner smoke | synth | check-env`
├─ scripts/run_smoke.py          # thin wrapper → results/smoke/ (smoke_summary.csv, smoke_meta.json)
├─ scripts/run_phase1_smoke.py   # Phase 1 smoke → results/phase1_smoke/ (resumable; --max-seconds)
├─ tests/test_phase0.py          # determinism, synthetic invariant, DAG acyclicity, bounds, feasibility, schemas
├─ tests/test_phase1.py          # MILP feasibility, MILP ≤ best baseline, ablation monotonicity, evidence gate, LP bound, propositions, smoke runner
├─ results/smoke/
│  ├─ smoke_summary.csv          # 40 rows = 4 archetypes × 2 smoke seeds × 5 policies
│  └─ smoke_meta.json            # seeds, priors, solver availability, versions, SHA-256s
└─ results/phase1_smoke/
   ├─ phase1_smoke_summary.csv   # 24 rows = 4 archetypes × (5 baselines + MILP-Full), 150-asset scaled instances, seed 1000
   ├─ phase1_ablation.csv        # 24 rows = 4 archetypes × (MILP-Full + 5 ablations)
   ├─ phase1_capacity_sensitivity.csv  # 12 rows = 4 archetypes × K_q {1.0, 1.5, 2.0}
   ├─ phase1_meta.json           # solver status, MIP gaps, LP bounds, runtimes, SHA-256s
   └─ _progress.json             # resumable per-solve record store
```

## 4. Reproducibility (3 commands)

Requirements: Python ≥ 3.11, `numpy`, `scipy`, `pandas`, `jsonschema` (and `pytest` for tests).

```bash
# 1) install (editable) — or run from source with PYTHONPATH=src
python -m pip install -e .

# 2) unit tests (determinism, synthetic invariant, DAG, metric bounds, feasibility, schemas)
pytest -q

# 3) deterministic Phase 0 smoke benchmark → results/smoke/smoke_summary.csv + smoke_meta.json
python scripts/run_smoke.py
```

Equivalent CLI forms:

```bash
python -m pqc_planner.cli check-env                             # MILP solver availability (HiGHS via scipy.optimize.milp)
python -m pqc_planner.cli synth --archetype bank --seed 1000   # write one synthetic CBOM (JSONL)
python -m pqc_planner.cli smoke --out results/smoke --seeds 1000,1001
```

Phase 1 smoke (time-limited HiGHS solves; resumable — finished solves are stored in
`results/phase1_smoke/_progress.json` and skipped on the next call):

```bash
# full smoke (4 archetypes × 150-asset scaled instances × seed 1000): ~30 min of solver time,
# split into chunks with --max-seconds; repeat until "complete=True"
python scripts/run_phase1_smoke.py --max-seconds 240
# or a single archetype from scratch
python scripts/run_phase1_smoke.py --archetypes fintech --force --max-seconds 240
# finalize only (all tasks already in _progress.json)
python scripts/run_phase1_smoke.py --quiet
```

The smoke CSV is deterministic: the same seeds produce a byte-identical `smoke_summary.csv`
(its SHA-256 is recorded in `results/smoke/smoke_meta.json` alongside the SHA-256 of
`docs/PREREGISTRATION.md`). On the session Linux environment (Python 3.12) the full smoke run
takes ~3 s. Full experiment grid (Phase 2) and the MILP model (Phase 1) are not part of Phase 0.

## 5. Smoke benchmark highlights (SYNTHETIC · SMOKE ONLY)

> **Label:** all rows are `run_label = smoke`, `data_label = synthetic` (seeds 1000–1001 only,
> a 2-seed subset of the 20 main seeds). **This is not evidence for H1–H6** — there is no MILP in
> Phase 0. It shows the generator, metrics and baselines run deterministically and that every
> baseline plan satisfies all hard constraints (**0 budget, workforce, change-window, RTO and
> precedence violations** in all 40 runs).

Mean over seeds 1000–1001 (per archetype):

| Archetype | Policy | RHEY (normalised ↓) | CRS ↑ | Deadline compliance ↑ | Tier-1 compliance ↑ | Hybrid share | Budget utilisation |
|---|---|---:|---:|---:|---:|---:|---:|
| bank | `deadline_first` | 0.532 | 0.748 | 0.436 | 0.445 | 0.140 | 0.780 |
| bank | `mosca_only` | 0.543 | 0.699 | 0.447 | 0.198 | 0.154 | 0.779 |
| bank | `criticality_first` | 0.543 | 0.739 | 0.427 | 0.431 | 0.147 | 0.780 |
| bank | `greedy_rhey_per_cost` | **0.352** | 0.784 | 0.551 | 0.477 | 0.126 | 0.758 |
| bank | `hybrid_first_all` | 0.598 | 0.710 | 0.360 | 0.419 | 0.954 | 0.795 |
| insurer | `deadline_first` | 0.683 | 0.662 | 0.171 | 0.352 | 0.194 | 0.682 |
| insurer | `mosca_only` | 0.692 | 0.641 | 0.245 | 0.106 | 0.224 | 0.674 |
| insurer | `criticality_first` | 0.681 | 0.658 | 0.196 | 0.280 | 0.218 | 0.682 |
| insurer | `greedy_rhey_per_cost` | **0.490** | 0.713 | 0.347 | 0.361 | 0.183 | 0.650 |
| insurer | `hybrid_first_all` | 0.721 | 0.638 | 0.140 | 0.336 | 0.953 | 0.691 |
| public_agency | `deadline_first` | 0.621 | 0.673 | 0.247 | 0.440 | 0.196 | 0.786 |
| public_agency | `mosca_only` | 0.647 | 0.635 | 0.319 | 0.117 | 0.172 | 0.775 |
| public_agency | `criticality_first` | 0.633 | 0.658 | 0.264 | 0.390 | 0.167 | 0.787 |
| public_agency | `greedy_rhey_per_cost` | **0.443** | 0.711 | 0.406 | 0.435 | 0.140 | 0.746 |
| public_agency | `hybrid_first_all` | 0.664 | 0.655 | 0.211 | 0.428 | 0.937 | 0.794 |
| fintech | `deadline_first` | 0.485 | 0.785 | 0.504 | 0.456 | 0.180 | 0.584 |
| fintech | `mosca_only` | 0.502 | 0.745 | 0.526 | 0.221 | 0.181 | 0.581 |
| fintech | `criticality_first` | 0.491 | 0.775 | 0.501 | 0.456 | 0.192 | 0.584 |
| fintech | `greedy_rhey_per_cost` | **0.331** | 0.809 | 0.590 | 0.447 | 0.200 | 0.565 |
| fintech | `hybrid_first_all` | 0.562 | 0.746 | 0.415 | 0.429 | 0.943 | 0.601 |

Reading the smoke table (synthetic/modeled, not a finding):

- `greedy_rhey_per_cost` is the strongest baseline on RHEY in every archetype in the smoke subset — it is the baseline the Phase 1 MILP must beat (H1).
- `hybrid_first_all` (blanket hybrid-first) has the **worst** RHEY in every archetype despite ~94–95% hybrid share: the 15–60% hybrid overhead consumes scarce capacity and signature trust clears only at stage 2.
- `mosca_only` produces the lowest Tier-1 deadline compliance (0.11–0.22): the Mosca margin ignores tier deadlines (the P3 argument in miniature).
- Under the blueprint's budget/workforce figures, **quarterly workforce is the binding resource** (≈ 99% utilisation; budget ≈ 57–80%) — only ~34–57% of transition-required assets fit in the 36-quarter horizon, and deadline compliance is 0.12–0.60. This assumption tension is recorded for Phase 1 (see `docs/limitations.md`).
- `rto_blocked_assets` (no route satisfies the RTO cap): bank 63, insurer 73, public_agency 46, fintech 21 per seed; because a blocked parent cannot reach its milestone, descendants become `precedence_blocked` (e.g. bank ≈ 525 of 1,756 transition-required assets for `deadline_first`).

## 6. Phase 1 smoke — `MILP-Full` vs baselines, ablations, staffing sensitivity (SYNTHETIC · PHASE 1 SMOKE ONLY)

> **Label:** every row is `run_label = phase1_smoke`, `data_label = synthetic`
> (seed 1000 only, **150-asset scaled instances**). **This is not evidence for
> H1–H6** — it is the Phase 1 formulation smoke check of
> `src/pqc_planner/model_milp.py`. The main run (4 archetypes × 20 main seeds,
> E2 ablations, Monte Carlo 1,000 draws, holdout seeds 2000–2004) is Phase 2.

### 6.1 Setup

- **Scale.** `generate_cbom(archetype, 1000, n_assets=150)` (first 150 records of the
  seeded stream) with quarterly caps scaled by `α = 150 / archetype_n_assets`
  (bank 0.075, insurer 0.125, public_agency 0.1875, fintech 0.30) → the same
  per-asset capacity regime as the full archetype.
- **Solver.** HiGHS via `scipy.optimize.milp`. `MILP-Full`: time limit 60 s, then a
  deterministic large-neighborhood polish (≤ 3 rounds × 8 s, stops when the gap to the
  dual bound ≤ 2 %). Ablations and sensitivity: 30 s + the same polish. LP relaxation
  (`integrality = 0`) lower bound solved for every instance.
- **Deadlines.** `hard` for the MILP (`milestone ≤ deadline_quarter`, 2031Q4 / 2035Q4);
  the baselines keep the frozen Phase 0 semantics (deadlines measured, not enforced).
- **Evidence gate.** `MILP-Full` books the evidence work `evidence_work_pw` and pins
  `e_{i,k,t} = C_i(t)` (completion claim requires a verified evidence bundle);
  `no_evidence` removes the gate and the evidence work (`evidence_complete=False`).
- **Feasibility.** every `MILP-Full` row has **0** budget / workforce / change-window /
  RTO / precedence violations under the Phase 0 `metrics.py` checkers.

### 6.2 Main comparison — RHEY normalised (↓), 150 assets, seed 1000

| Archetype | `deadline_first` | `mosca_only` | `criticality_first` | `greedy_rhey_per_cost` | `hybrid_first_all` | **`MILP-Full`** | MILP vs best baseline | MIP gap | LP bound | dual bound |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bank | 0.455 | 0.421 | 0.477 | 0.340 | 0.523 | **0.241** | **−29.1 %** | 4.0 % | 0.211 | 0.211 |
| insurer | 0.688 | 0.650 | 0.668 | 0.544 | 0.675 | **0.509** | **−6.3 %** | 6.9 % | 0.470 | 0.475 |
| public_agency | 0.544 | 0.672 | 0.559 | 0.437 | 0.594 | **0.410** | **−6.2 %** | 2.9 % | 0.391 | 0.393 |
| fintech | 0.463 | 0.451 | 0.459 | 0.376 | 0.503 | **0.333** | **−11.4 %** | 2.7 % | 0.313 | 0.315 |

`MILP-Full` deadline compliance 0.695 / 0.431 / 0.492 / 0.651 (bank / insurer /
public_agency / fintech) vs 0.550 / 0.307 / 0.429 / 0.574 for
`greedy_rhey_per_cost`; hybrid share 0.21 / 0.25 / 0.37 / 0.20 vs
0.93 / 0.80 / 0.91 / 0.90 for `hybrid_first_all`.
"LP bound" is a valid lower bound on RHEY; "dual bound" is HiGHS' after cuts
(`rhey_lower_bound = max(LP, dual)`), so the optimum lies between the bound and the
reported incumbent (column `rhey_gap_vs_bound` in the CSV: 12.5 % / 6.7 % / 4.1 % / 5.4 %).
`greedy_rhey_per_cost` is the strongest baseline in all four archetypes.

### 6.3 Constraint ablations (E2 smoke) — ΔRHEY vs `MILP-Full` (%)

| Ablation | bank | insurer | public_agency | fintech | violation / debt in the ablated plan |
|---|---:|---:|---:|---:|---|
| `no_precedence` | −14.0 | −30.1 | −33.3 | −35.3 | precedence violations 55 / 49 / 38 / 47 |
| `no_rto` | −5.0 | −7.6 | −13.5 | −29.5 | RTO violations 10 / 11 / 10 / 17 |
| `no_hybrid` | +39.6 | +0.9 | +30.6 | +52.3 | direct-only: loss of the hybrid option |
| `no_staffing` | −41.0 | −22.3 | −13.3 | −32.8 | workforce violations 34 / 34 / 32 / 31 |
| `no_evidence` | −23.2 | −9.3 | −5.9 | −13.2 | evidence-gate pass rate 0; evidence debt 103 / 64 / 64 / 92 assets |

Relaxing a constraint never increases optimal RHEY (all Δ < 0; removing the hybrid
option is a restriction, Δ > 0). `constraint_rhey_penalty = RHEY(Full) − RHEY(ablation)`
is the shadow-price analogue of each constraint. Full table:
`results/phase1_smoke/phase1_ablation.csv`.

### 6.4 Capacity-regime sensitivity — `K_q × {1.0, 1.5, 2.0}` (MILP-Full, 30 s + polish)

| Archetype | RHEY 1.0× | 1.5× | 2.0× | budget util 1.0× → 1.5× → 2.0× | workforce util 1.0× → 1.5× → 2.0× |
|---|---:|---:|---:|---|---|
| bank | 0.241 | 0.148 | 0.141 | 0.71 → 0.92 → 0.94 | 0.96 → 0.82 → 0.62 |
| insurer | 0.509 | 0.399 | 0.397 | 0.59 → 0.89 → 0.90 | 0.89 → 0.89 → 0.68 |
| public_agency | 0.410 | 0.332 | 0.337 | 0.73 → 0.96 → 0.95 | 0.96 → 0.83 → 0.62 |
| fintech | 0.333 | 0.257 | 0.223 | 0.52 → 0.84 → 0.87 | 0.94 → 0.95 → 0.74 |

At `K_q × 1.0` the quarterly workforce cap binds (max-quarter workforce utilisation
0.998–0.999) while budget stays at 52–73 %: this is the Phase 0 finding
(`docs/limitations.md` #3). Raising `K_q` to 1.5× (or 2×) lowers RHEY by 19–39 % and
moves the bottleneck to the budget (max-quarter budget utilisation 0.998–0.999,
total 0.84–0.96). From 1.5× to 2× the change is small in three archetypes
(bank −4.7 %, insurer −0.5 %, public_agency +1.5 % within time-limit noise) and
−13.2 % in fintech, consistent with the budget becoming the binding constraint. No hard
constraint violations in any of the 12 rows (`workforce_violations = 0`).

### 6.5 Files

`results/phase1_smoke/phase1_smoke_summary.csv` (24 rows), `phase1_ablation.csv`
(24 rows), `phase1_capacity_sensitivity.csv` (12 rows), `phase1_meta.json`
(solver status, MIP gaps, LP bounds, runtimes, SHA-256 of inputs and outputs,
LNS setting per solve). Propositions P1–P4: `docs/PROPOSITIONS.md`.
Phase 1 modelling notes are logged in `docs/DEVIATIONS.md`.

## 7. Phase 2 — E1–E8 main experiments (SYNTHETIC · full archetype scale)

> **Label:** all rows are `run_label = phase2`, `data_label = synthetic` (seeds 1000–1019 main,
> 2000–2004 holdout, one shot). Every instance is generated by the frozen Phase 0 generator
> (`synthetic: true`). Full-scale solves use the **LP-guided restricted-option matheuristic +
> LNS** (`solver_mode = matheuristic`; see `docs/DEVIATIONS.md`), because the full-option exact
> HiGHS MILP exceeds the 2 GB/process memory limit at 2,000 assets; exact HiGHS is reported in
> E4 for 500–1,200 assets (30 s). Every matheuristic plan satisfies the frozen `metrics.py`
> checkers (0 budget / workforce / change-window / RTO / precedence violations).

### 7.1 E1 main comparison (80 cells = 4 archetypes × 20 seeds)

Normalised RHEY (lower is better; mean over 20 seeds, 95 % CI in
`results/phase2/phase2_stats_e1_summary.csv`):

| Archetype | deadline_first | mosca_only | criticality_first | greedy_rhey_per_cost | hybrid_first_all | **MILP-Full** |
|---|---:|---:|---:|---:|---:|---:|
| bank (2,000) | 0.511 | 0.550 | 0.524 | 0.336 | 0.573 | **0.249** |
| insurer (1,200) | 0.664 | 0.708 | 0.665 | 0.485 | 0.708 | **0.432** |
| public_agency (800) | 0.649 | 0.665 | 0.655 | 0.475 | 0.695 | **0.407** |
| fintech (500) | 0.484 | 0.504 | 0.481 | 0.332 | 0.553 | **0.262** |

- MILP-Full is lower than the strongest baseline in **80/80 cells**; median relative reduction
  **16.8 %** (mean 18.1 %; by archetype 25.9 / 10.9 / 14.4 / 21.4 %). Holdout 5 seeds: 100 % wins,
  mean reduction 23.8 / 12.1 / 14.7 / 22.6 %.
- Wilcoxon signed-rank (paired, two-sided) p = 1.9e-6 per archetype and 7.9e-15 pooled, all
  significant after Holm correction; rank-biserial = 1.0; Cohen d_z 3.8–20.3.
- Deadline compliance 0.43–0.69 (baselines 0.17–0.61); Tier-1 compliance 0.47–0.69.
- Gap to the LP lower bound: 1.40 % / 0.96 % / 1.63 % / 4.80 % (bank / insurer / public / fintech);
  mean runtime 22.1 / 12.1 / 12.2 / 9.8 s.

### 7.2 E2–E8 — summary

| Exp. | Actual scale | Headline result |
|---|---|---|
| E2 ablation | 4 arch × 4 seeds, 6 arms (fast settings) | ΔRHEY vs Full: no_precedence −30 to −35 %, no_staffing −18 to −48 %, no_rto −8 to −21 %, no_evidence −9 to −20 %, no_hybrid +24 to +78 % |
| E3 Monte Carlo | 4 arch × 1,000 draws (seed-1000 plans) | MILP-Full has the lowest mean / CVaR90 RHEY in every archetype; Z explains 54–59 % and k 43–46 % of variance; 10-draw re-optimised oracle regret ≈ 0; thresholds B* 0.5–0.75, K* 2.0, h* not reached in [0.5, 1.5]; Z-stability τ 0.88–0.95 (H5 supported) |
| E4 scalability | 500–2,000 (5 seeds, matheuristic) + 4,500 block-decomposed; exact MILP 500–1,200 (2 seeds, 30 s) | 2,000 assets: 20.6 s, 1.49 % gap vs LP bound; exact at 2,000 → MemoryError; 4,500: 54.8 s, 1.62 % gap |
| E5 weights | 4 arch × 20 seeds (rank) + seed 1000 (plan) | Kendall τ 0.89–0.96, top-100 Jaccard 0.70–0.88; re-optimising under per-asset weight error gains only 0.3–1.6 % RHEY |
| E6 regulatory | 4 arch × 2 seeds × 5 profiles | EU profile adds 2.5–7.7 exposure points and cuts compliance to 0.45–0.60; US/UK between KR and EU; no-deadline lowers RHEY by 0.2–4.0 % |
| E7 evidence | 4 arch × 3 seeds × {gate 0.5, 1.0} × {0.5×, 1×, 2×} (+ gate 0) | full gate: verified completion 1.000, CRS 0.753 (no gate 0.479); audit cost 13.2 % RHEY (H4 rejected, threshold 10 %) |
| E8 propositions | constructed + 392-phase-2-solve LP bound check | P1 8.5 vs 7.5; P3 family ratio → 1; LP bound valid 392/392 |

Hypotheses (frozen criteria): **H1 supported** (80/80 cells, median 16.8 % ≥ 15 %), **H2 rejected**
(15.9 % violating assets < 20 %; RTO shadow price 11.5 % > 5 %), **H3 partially supported**
(30.0 % reduction ≥ 10 %, but only 11.9 % from X ≥ 10 & lag ≥ 4 assets < 50 %), **H4 rejected**
(13.2 % audit cost > 10 %), **H5 supported** (τ 0.913 mean, 0.880 min), **H6 rejected for exact
HiGHS** (MemoryError at 2,000; matheuristic: 1.49 % gap in 20.6 s). Full verdicts:
`results/phase2/phase2_hypotheses.json`.

### 7.3 Phase 2 files and reproduction

```
python scripts/run_phase2.py --exp E1 --worker 0 --nworkers 3 --max-seconds 220   # resumable shards
python scripts/run_phase2.py --finalize-all                                         # merge shards → CSVs
python scripts/phase2_prepare_aux.py --part A|B|C|D                                # reference plans, H3, E6 shift
python scripts/make_phase2_analysis.py                                              # stats, MC, figures, manifest
python scripts/build_manuscript.py                                                  # paper/*.docx
```

- `results/phase2/`: `phase2_e1_main.csv` (480 rows), `phase2_e1_holdout.csv` (120), `phase2_e2_ablation.csv` (96),
  `phase2_e3_mc_draws.csv` (24,000), `phase2_e3_mc_summary.csv`, `phase2_e3_mc_variance.csv`, `phase2_e3_oracle_regret.csv`,
  `phase2_e3_threshold_summary.csv`, `phase2_e3_z_stability.csv`, `phase2_e4_scalability.csv`, `phase2_e4_exact.csv`,
  `phase2_e5_weights.csv`, `phase2_e5_plan_regret.csv`, `phase2_e6_summary.csv`, `phase2_e6_plan_shift.csv`, `phase2_e7_summary.csv`,
  `phase2_e7_all.csv`, `phase2_e8_propositions.csv`, `phase2_e8_lp_bound_check.csv`, `phase2_stats_e1_summary.csv`,
  `phase2_stats_e1_tests.csv`, `phase2_e1_holdout_summary.csv`, `phase2_e1_priority_agreement.csv`, `phase2_h3_hybrid_decomposition.csv`,
  `phase2_hypotheses.json`, `phase2_meta.json`, `phase2_tables.md`, `phase2_digest.txt`, `manifest_sha256.json`,
  `figures/fig1…fig9` (PNG + PDF), `_records/` (shards), `_aux/` (reference plans).
- `paper/draft_en.md` — full English manuscript draft (abstract ~190 words, 9 figures, 16 tables,
  8 declarations; `[VERIFY]` markers where primary-source verification is pending);
  `paper/manuscript_draft_en.docx` — python-docx build of the same.

All Phase 2 deviations from the preregistered grid (matheuristic at full scale, E2 4 seeds,
E6 2 seeds, E7 3 seeds, oracle subset, block decomposition of the 4,500-asset instance, no CBC)
are logged in `docs/DEVIATIONS.md` and `docs/limitations.md` (items 13–18).

## 8. Synthetic-data notice

- Every record produced by `pqc_planner.generator` carries `"synthetic": true`,
  `"provenance": "generated"`, `"generator_version": "0.1.0"` and the `seed`; the JSON schema
  enforces `"synthetic": {"const": true}`.
- **No real institution, no employer or insurer data, and no personal data are used.** All distributions,
  cost medians, RTO values, deadlines and regime mappings are modelling **assumptions**
  (`assumed`), not measurements. The only measured figures this line of work cites (Q-Migrate
  rollback RTO 574.957 ms, ML-KEM-768 re-wrapping 92.8 µs, etc.) are companion-work citations and
  are **not** reproduced in this repository.

## 9. Phase 0 vs. Phase 1 vs. Phase 2

| Stage | Content | Status |
|---|---|---|
| **Phase 0** | repository scaffold, CBOM + evidence schemas, deterministic 4-archetype generator, metrics/constraint checkers, 5 baselines with shared simulator, unit tests, deterministic smoke benchmark, preregistration freeze | done (2026-12-26) |
| **Phase 1** | `model_milp.py` (time-indexed MILP with `scipy.optimize.milp` / HiGHS, time limit 60 s, gap + LP lower bound, 6-ablation interface, evidence-gate variables `e_{i,k,t}`, deterministic LNS polish), small-scale smoke, E8 propositions, Phase 1 tests | done (2026-12-26) |
| **Phase 2** | `phase2_solver.py` (LP-guided restricted-option matheuristic + LNS), `phase2.py` + `phase2_montecarlo.py`, `scripts/run_phase2.py`, `scripts/phase2_prepare_aux.py`, `scripts/make_phase2_analysis.py`, `scripts/build_manuscript.py`; E1–E8 full-scale runs (4 archetypes, 20 main + 5 holdout seeds, 1,000 MC draws, 4,500-asset scalability), 9 figures, `paper/draft_en.md` + `.docx`, `results/phase2/` + manifest | **this release** (2026-12-26) |
| **Next** | IJCIP submission package, two pending E2 arms (static 1-period knapsack, budget carry-over), primary-source verification of regulatory items and references, Zenodo release | after author review |

Solver status checked in this environment: `scipy 1.16.0` provides `scipy.optimize.milp` (HiGHS);
`pulp`, `ortools` and `highspy` are not installed. See `results/smoke/smoke_meta.json`
(`solver_availability`).

## 10. License

- **Code** (everything under `src/`, `scripts/`, `tests/`, `schemas/`): **MIT** — see [`LICENSE`](LICENSE).
- **Synthetic benchmark outputs and documentation** (`results/`, `docs/`, `README.md`): **CC-BY-4.0**
  (attribution: Jongjae Lee, Independent Researcher, ORCID 0009-0001-2693-1482).

## 11. Citation

See [`CITATION.cff`](CITATION.cff). Author metadata is fixed as: **Jongjae Lee — Independent
Researcher — ORCID 0009-0001-2693-1482**.
