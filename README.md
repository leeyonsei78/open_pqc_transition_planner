# open_pqc_transition_planner

**Budget-, Downtime-, and Evidence-Constrained Planning of Post-Quantum Cryptography Migration: A Time-Indexed Portfolio Optimization Model for Financial and Public Institutions** — Phase 0 scaffold (`v0.1.0`, 2026-12-26)

> **한 줄 요지** — 금융·공공기관 전체의 암호자산 포트폴리오(기관당 500–2,000자산, 4개 원형)에 대해
> **언제 · 어떤 경로(직접 vs 하이브리드 선행)로** PQC 전환할지를 예산·인력·선행관계·자산별 RTO 상한·
> 규제 티어 마감·감사 증적 게이트와 함께 푸는 시점 인덱스 최적화 연구의 **Phase 0 스캐폴드**입니다.
> 현재 저장소에는 합성 CBOM 생성기, 지표·제약 검사기, 기준선 5종, JSON 스키마, 결정적 스모크 벤치마크가 들어 있습니다.

- **Author:** Jongjae Lee — Independent Researcher — `privat@naver.com` — ORCID [`0009-0001-2693-1482`](https://orcid.org/0009-0001-2693-1482)
- **Status:** **Phase 0** (design frozen, synthetic generator + metrics + baselines + smoke benchmark). The MILP model itself is Phase 1.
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

## 3. Repository layout (Phase 0)

```
open_pqc_transition_planner/
├─ README.md
├─ LICENSE                       # MIT (code); synthetic outputs & docs CC-BY-4.0
├─ CITATION.cff
├─ pyproject.toml
├─ docs/
│  ├─ PREREGISTRATION.md         # frozen design: H1–H6, archetypes, metrics, seeds, caveats
│  ├─ model_card.md              # 1-page model card (synthetic, assumptions, intended use)
│  ├─ evidence-mapping.md        # EV-01..EV-12 ↔ KR/US/EU/UK regime mapping (provisional)
│  ├─ schema.md                  # CBOM asset + evidence pack schema notes
│  ├─ limitations.md             # limitations & threats to validity
│  └─ DEVIATIONS.md              # deviation log (empty at freeze)
├─ schemas/
│  ├─ cbom_asset.schema.json     # CycloneDX-CBOM-inspired asset record (synthetic: true)
│  └─ evidence_pack.schema.json  # EV-01..EV-12 audit-evidence pack, regime mapping
├─ src/pqc_planner/
│  ├─ archetypes.py              # 4 archetype configs, horizon, provisional jurisdiction profiles
│  ├─ generator.py               # deterministic seeded synthetic CBOM generator (v0.1.0)
│  ├─ evidence.py                # EV-01..EV-12 catalog, regime mapping, AEC/CRS, evidence pack builder
│  ├─ metrics.py                 # RHEY, CRS, AEC, budget/workforce/change-window/RTO/precedence/deadline checks
│  ├─ baselines.py               # 5 baseline policies + shared constraint-enforcing simulator
│  ├─ schema.py                  # JSON Schema (Draft 2020-12) validation helpers
│  └─ cli.py                     # `pqc-planner smoke | synth | check-env`
├─ scripts/run_smoke.py          # thin wrapper → results/smoke/ (smoke_summary.csv, smoke_meta.json)
├─ tests/test_phase0.py          # determinism, synthetic invariant, DAG acyclicity, bounds, feasibility, schemas
└─ results/smoke/
   ├─ smoke_summary.csv          # 40 rows = 4 archetypes × 2 smoke seeds × 5 policies
   └─ smoke_meta.json            # seeds, priors, solver availability, versions, SHA-256s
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

## 6. Synthetic-data notice

- Every record produced by `pqc_planner.generator` carries `"synthetic": true`,
  `"provenance": "generated"`, `"generator_version": "0.1.0"` and the `seed`; the JSON schema
  enforces `"synthetic": {"const": true}`.
- **No real institution, no employer or insurer data, and no personal data are used.** All distributions,
  cost medians, RTO values, deadlines and regime mappings are modelling **assumptions**
  (`assumed`), not measurements. The only measured figures this line of work cites (Q-Migrate
  rollback RTO 574.957 ms, ML-KEM-768 re-wrapping 92.8 µs, etc.) are companion-work citations and
  are **not** reproduced in this repository.

## 7. Phase 0 vs. what comes next

| Stage | Content | Status |
|---|---|---|
| **Phase 0** | repository scaffold, CBOM + evidence schemas, deterministic 4-archetype generator, metrics/constraint checkers, 5 baselines with shared simulator, unit tests, deterministic smoke benchmark, preregistration freeze | **this release** |
| **Phase 1** | `model_milp.py` (time-indexed MILP with `scipy.optimize.milp` / HiGHS, time limit 60 s, gap + LP lower bound), small-scale E1/E2 (200–500 assets), E8 propositions, evidence-gate variables, first manuscript sections | next (2026-12-29 → 2027-01-02) |
| **Phase 2** | E1 (4 × 20 main seeds), E2 (10 seeds), E3 Monte Carlo (1,000 draws), E4 scalability, E5–E7, holdout seeds 2000–2004 once, SHA-256 manifest, tables/figures, full draft, Zenodo release | 2027-01-03 → 01-14 |

Solver status checked in this environment: `scipy 1.16.0` provides `scipy.optimize.milp` (HiGHS);
`pulp`, `ortools` and `highspy` are not installed. See `results/smoke/smoke_meta.json`
(`solver_availability`).

## 8. License

- **Code** (everything under `src/`, `scripts/`, `tests/`, `schemas/`): **MIT** — see [`LICENSE`](LICENSE).
- **Synthetic benchmark outputs and documentation** (`results/`, `docs/`, `README.md`): **CC-BY-4.0**
  (attribution: Jongjae Lee, Independent Researcher, ORCID 0009-0001-2693-1482).

## 9. Citation

See [`CITATION.cff`](CITATION.cff). Author metadata is fixed as: **Jongjae Lee — Independent
Researcher — ORCID 0009-0001-2693-1482**.
