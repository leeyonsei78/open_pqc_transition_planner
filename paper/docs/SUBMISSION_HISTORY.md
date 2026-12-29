# Submission history — `open_pqc_transition_planner`

**Internal repository record (author reference only).**
This file is **not** part of any submission package. Manuscript, cover letter,
declarations and metadata must never mention prior journals, manuscript IDs,
editors or rejection history (see the trace-check files
`documents/ijcip-upload-20261226/ijcip_traces_check.txt` and
`documents/dss-upload-20261228/dss_traces_check.txt` in the workspace).

**Author metadata used in every version:** Jongjae Lee, Independent Researcher
(no university affiliation), privat@naver.com, ORCID 0009-0001-2693-1482.

---

## 1. Lineage (chronological)

| # | Journal | Manuscript ID | Submitted (KST) | Decision (KST) | Handling editor | Reason | Resubmission restriction | Next step |
|---|---|---|---|---|---|---|---|---|
| 1 | International Journal of Critical Infrastructure Protection (Elsevier; ISSN 1874-5482; hybrid, subscription route `$0`) | **IJCIP-D-26-01459** | 2026-12-26 21:28 (portal; branch `paper/ijcip-submission`, commit `4fb0848`) | **2026-12-28 00:55:35 — desk reject (before review)** | Roberto Setola, Editor-in-Chief | **Scope mismatch**: "your manuscript does not fit within the scope of the journal" (decision mail, NAVER Junk uid 190986; Comments block empty) | **None stated** in the decision mail | Closed — do not resubmit to IJCIP; move the line to DSS |
| 2 | **Decision Support Systems (DSS)** (Elsevier; ISSN 0167-9236, eISSN 1873-5797; hybrid, subscription route `$0`, OA APC US$4,060 excl. taxes; double-anonymized review; Editorial Manager `https://www.editorialmanager.com/dss/`) | **DECSUP-D-26-04715** | 2026-12-28 07:54 (portal; branch `paper/dss-submission`, head `ec1adb0`) | **2026-12-30 07:55:31 — desk reject (before review)** | Andrew N. K. Chen, Editor-in-Chief | **"Reject-No Fit Letter"** — aims & scope mismatch + "I do not see a significant contribution from your study to our past DSS literature" (decision mail, NAVER Junk uid 191081) | **None stated** in the decision mail | Closed — do not resubmit to DSS; move the lineage to ANOR (backup package `paper/anor-submission`, head `89055b5`) |
| 3 | **Annals of Operations Research (ANOR)** (Springer; ISSN 0254-5330, eISSN 1572-9338; hybrid, subscription route `$0`, Open Choice APC ~US$3,090–3,190; Editorial Manager `https://www.editorialmanager.com/anor/`) | *(not yet submitted)* | — | — | — | Branch `paper/anor-submission`, cut from `ec1adb0` on 2026-12-28: OR repositioning (computational-study article type), APA 7 author–date references, N1–N9 corrections, double-anonymized split; re-gate 2026-12-30 → upload bundle `documents/anor-upload-20261230/` (patched build: §1.3 DSS trace removed, W1–W4 fixed, ANOR journal references added, verify PASS) | — | **Package ready** — author logs in to the ANOR Editorial Manager, uploads and presses final Submit; mint the Zenodo DOI |

### Status note (2026-12-26)

- `paper/ijcip-submission` carries the IJCIP submission draft prepared on
  2026-12-26 (source: `paper/draft_en.md` → `paper/manuscript_draft_en.docx`).
  A follow-up commit on the same day added captions and embedded Figures 1–9.
  A second follow-up commit on the same day corrected the Fig. 3 bottom-left
  panel title (`Budget binds at high multiplier` → `Budget binds at low
  multiplier`) and renumbered the figures in order of appearance (Figure 1–9;
  source filenames keep their original `figN` IDs).
- IJCIP is not listed in any active, rejected or 6-month-restricted entry of
  the submission ledger (`documents/논문_투고_원장_2026-12-21.md`): no overlap
  and no resubmission restriction.
- No portal draft was created and no Submit button was pressed.

### Status note (2026-12-28) — IJCIP outcome and DSS transition

- **IJCIP outcome**: desk reject on 2026-12-28 00:55:35 KST, `IJCIP-D-26-01459`,
  Editor-in-Chief **Roberto Setola**: "your manuscript does not fit within the
  scope of the journal" (decision mail, NAVER Junk uid 190986; reviewer-assigned
  2026-12-27 01:42; no reviewer reports). **No resubmission restriction** (no
  six-month or other exclusion clause in the decision mail).
- **Elsevier Transfer**: the same minute (00:55:30 KST, Junk uid 190985) Elsevier
  sent the Transfer Your Manuscript suggestion (5 journals). All five are
  JCR 2025 Q1 but **Gold Open Access only** (APC US$2,080–4,190) → no `$0`
  subscription route; **no transfer was accepted and no Transfer/Decline
  button was clicked** (transfer page read-only review, 06:42–06:48 KST;
  evidence `documents/ijcip_transfer_20261228/`).
- **Backup gate** (`documents/ijcip_transfer_review_20261228.md`, 06:41–06:52 KST):
  Q1–Q2 `$0` candidates — **1) Decision Support Systems (DSS)** Q1 · IF 7.5 ·
  subscription `$0`, OA $4,060 · double anonymized · ≤34 pages double-spaced ·
  abstract ≤250 words · keywords 1–7 · Highlights 3–5 (≤85 chars) · numbered
  references · Option C data · AI declaration; **2) Computers & Security**;
  **3) Computers & Industrial Engineering**. The author chose **DSS** on
  2026-12-28 (reposition as a decision support artifact).
- **DSS package**: branch `paper/dss-submission` (cut from `4fb0848`; `main`
  and `paper/ijcip-submission` untouched). Sources in `paper/dss_submission/`,
  build/verify scripts `scripts/build_dss_submission.py` and
  `scripts/verify_dss_submission.py`, upload bundle in
  `documents/dss-upload-20261228/`, summary report
  `documents/dss_summary_20261228.md`. Portal was not opened; **no Submit**.
  No change was made to `documents/논문_투고_원장_2026-12-21.md`.

### Status note (2026-12-30) — DSS outcome and ANOR transition

- **DSS outcome**: desk reject on **2026-12-30 07:55:31 KST**, `DECSUP-D-26-04715`,
  Editor-in-Chief **Andrew N. K. Chen**, "**Reject-No Fit Letter**": the manuscript
  "does not fall within the aims and scope of DECISION SUPPORT SYSTEMS" and "I do not see a
  significant contribution from your study to our past DSS literature" (decision mail,
  NAVER Junk uid 191081; submitted 2026-12-28 07:54 KST, 2.0 days, no reviewer reports).
  **No resubmission restriction** stated in the decision mail.
- **Elsevier Transfer**: the Transfer suggestion mail (NAVER Junk uid 191080, 5 journals)
  included 3 subscription `$0` Q1 journals (ESWA, IPM, EAAI), but the transfer was **not
  accepted** because of conflicts (ESWA: two manuscripts under review; IPM: RAG 1st-priority
  line + IS scope; EAAI: insufficient AI contribution). **Neither Transfer nor Decline all
  was clicked.** The lineage moves to the ANOR backup.
- **ANOR backup re-gate (2026-12-30)**: `documents/anor_regate_20261230.md` found the ANOR
  package upload-ready after 1 required fix (§1.3 leftover "decision support systems (DSS)"
  wording) and 4 numeric/wording warnings. Branch `paper/anor-submission` patched: §1.3
  rewritten as "four elements of the decision support artifact"; `verify_anor_submission.py`
  anonymity list extended (`Decision Support Systems`, `DSS`, `DECSUP`); W1 Table 12
  exact-MILP x-vars/rows as two-seed ranges; W2 cover-letter/title-page date 30 December
  2026; W3 hybrid-sweep RHEY change +3.3% to +8.9%; W4 "five constraint ablations plus
  MILP-Full (the six Phase 1 arms)"; three ANOR articles added to §2.3, §5.4 and the
  reference list (Abreu & Prata 2026; Blanco et al. 2026; Chen et al. 2026 — all
  Crossref-checked 2026-12-30). Bundle rebuilt to `documents/anor-upload-20261230/`;
  `verify_anor_submission.py` 종합 PASS. **No portal login, no Submit.**

---

## 2. Journal-specific changes on `paper/ijcip-submission`

| Change | Where |
|---|---|
| References [4]–[8], [10]–[22], [24] corrected to verified bibliographic records; [25] replaced by the verified CFDIR QRWG *Cryptographic-Agility Evaluation Framework with CBOM Support* (v01, 2026-11-02) | `paper/draft_en.md` References |
| §1.1 regulatory text: NIST IR 8547 final (HVA/HIS 2030-12-31 / 2031-12-31; TLS 1.3 2030-01-02); Korea — NIS/NSRI and MSIT/KISA drafts set 2031 as a policy target, Article 18-2 sets no date, FSC plan not available (2026-12-28 meeting listed), KR-FSS parameters are modelling assumptions | §1.1 |
| `[VERIFY]` (5 places) and `†` (6 reference entries) removed; EV-mapping wording changed to a proposed synthesis; E6 profile footnote; §7.3 limitations updated | §1.1, §4.1, §6.6, §7.3 |
| Table numbering: Table 3 (EV-01–EV-12 schema) caption added; all following captions and in-text table references shifted by one (E1 RHEY = Table 4 … Hypothesis verdicts = Table 15) | §4.1–§6.9 |
| Keywords 8 → 6; Highlights shortened to ≤ 85 characters each | front matter |
| Declarations restructured (Funding, Competing interests, Data availability with Zenodo placeholder, Code availability, Elsevier generative-AI declaration heading) | Declarations |
| Title/abstract/§1.1: scope framing around critical infrastructure protection, banking and finance, law and policy | front matter, §1.1 |
| `scripts/build_manuscript.py`: soft-wrapped Markdown lines are joined into Word paragraphs; italic markup supported; A4, Times New Roman 11 pt | `scripts/build_manuscript.py` |
| Figures 1–9: captions written from the figure contents; `![Figure N: ...](results/phase2/figures/figN_*.png)` anchors inserted in §6.1–§6.7 after the matching results; in-text `Figure N` references added for Figures 1, 5, 6, 7 and 8 (Figure 6 and 8 had none); builder embeds the PNG at 15.5 cm (inside the 16.0 cm A4 body width), centred, caption 10 pt kept on the same page; separate-upload copies `Figure_1.png`–`Figure_9.png` + mapping in `documents/ijcip-upload-20261226/figures/` | `paper/draft_en.md`, `scripts/build_manuscript.py` |
| Fig. 3 title fix + figure renumbering by order of appearance: `fig3_bottleneck_curves.png`/`.pdf` regenerated with the bottom-left panel title `Budget binds at low multiplier` (the budget utilisation curve is at 1.0 for 0.50–0.75× B and falls at higher multipliers); all manuscript figure numbers (captions, prose, table captions) renumbered 1–9 in order of appearance (old 1–4 unchanged; old 9→5, 5→6, 8→7, 6→8, 7→9; source filenames unchanged); `figures/Figure_1.png`–`Figure_9.png` and `figures/README.md` remapped; `results/phase2/manifest_sha256.json` updated for the two fig3 entries only | `scripts/make_phase2_analysis.py`, `results/phase2/figures/fig3_bottleneck_curves.{png,pdf}`, `results/phase2/manifest_sha256.json`, `paper/draft_en.md`, `paper/manuscript_draft_en.docx` |

Unchanged (sealed): `docs/PREREGISTRATION.md` (SHA-256 `46e5ab11…`),
`results/smoke/smoke_summary.csv` (SHA-256 `8080260b…`), all experiment CSVs.

---

## 3. Lessons learned

1. **Verify every candidate reference against a primary record before packaging.**
   One reference ([25]) could not be found in web or DataCite searches and was
   replaced by a verified document; [22] had the wrong issuing body and [12]
   pointed to a withdrawn NIST white paper (CSWP 39 → CSWP 39upd1).
2. **Keep policy claims to primary sources.** The Korean financial-sector PQC
   plan was not available in primary form on 2026-12-26 (the FSC weekly
   schedule lists the meeting for 2026-12-28). The manuscript treats
   KR-FSS parameters as modelling assumptions and cites only the NIS/KISA
   drafts and the EU/US/UK timelines as policy sources.
3. **Match the journal's scope vocabulary.** IJCIP's scope names critical
   infrastructure protection, the banking and finance sector, and "science,
   technology, law and policy"; the title, abstract and opening paragraphs
   state that connection explicitly.
4. **Single anonymized review means author details stay on the manuscript**;
   no separate anonymized manuscript is needed.
5. **Check table cross-references after editing.** One table had no caption
   and its number was reused; the renumbering was verified by script
   (every table reference resolves to a caption).
6. **Keep rejection/candidate-journal history out of submission documents.**
   The package is scanned by `tmp/ijcip_20261226/verify_ijcip.py` (all XML
   parts) and the result is stored in `ijcip_traces_check.txt`.
7. **Number figures in the order they appear.** The first packaging pass
   numbered figures by source file ID, so the manuscript showed 1, 2, 3, 4, 9,
   5, 8, 6, 7. Renumber captions, prose and table captions in one pass (use a
   single-pass map to avoid collisions), keep the source filenames, remap the
   separate-upload copies, and re-check that DOCX image, source PNG, upload
   copy and manifest hash still agree.
8. **Check panel titles against the data.** A figure panel title can contradict
   the plotted data even when the axes, numbers and caption are right; the
   Fig. 3 budget-utilisation panel was labelled "high multiplier" although
   utilisation is 1.0 at 0.50–0.75× B and falls at higher multipliers. Fix the
   generating script, regenerate only that figure, and update only its two
   manifest entries.
9. **Number tables in the order they appear too.** The IJCIP draft's Table 3
   (EV schema, §4) appeared before Table 1 (§5.1) and Table 2b was not
   consecutive. DSS requires tables numbered by appearance; the DSS branch
   renumbers all 16 tables 1–16 in one pass (old 3→1, 1→2, 2→3, 2b→4,
   4–15→5–16) and `verify_dss_submission.py` checks the caption order.
10. **A double-anonymized journal needs the anonymized DOCX scrubbed, not only
    the text.** The repository URL (`leeyonsei78`), ORCID, e-mail and the DOCX
    core properties (`dc:creator`, `cp:lastModifiedBy`) are all identifying.
    The anonymized manuscript keeps the Zenodo placeholder and points to the
    separate title page for the repository link; the verifier scans every
    DOCX XML part including `docProps/core.xml`.
11. **Measure the page limit in the journal's own layout.** DSS's 34-page
    double-spaced 11.5 pt 1-inch-margin cap was measured by converting the
    built DOCX to PDF with LibreOffice (Word is not available here); state
    that it is a LibreOffice measurement, not Word.
12. **A scope desk reject points at the article type as much as the journal.**
    After IJCIP (critical-infrastructure scope) and DSS (decision-support scope),
    the same OR/MILP computational study fits an operations research journal
    whose named article types include "reports on computational studies"; state
    the matching article type, cite recent papers of that journal in the
    argument (R-F1) and check the anonymized text for the previous journal's
    scope vocabulary before upload.

---

## 4. DSS repositioning on `paper/dss-submission` (2026-12-28)

Cut from `4fb0848` (`paper/ijcip-submission`), branch `paper/dss-submission`.
`main` and `paper/ijcip-submission` are untouched.

| Change | Where |
|---|---|
| **Title**: "…A Time-Indexed Portfolio Optimization Model for Financial and Public-Sector Critical Infrastructure" → "…**A Decision Support Model and Audit-Evidence Pack** for Financial and Public-Sector Critical Infrastructure" | `paper/dss_submission/manuscript_dss.md`, title page, cover letter |
| **Abstract** rewritten as a decision support problem (239 words ≤ 250): cryptographic-asset manager decides when/route under budget/staffing/change-window limits; planner + evidence pack EV-01–EV-12 (AEC/CRS) + what-if/sensitivity/Monte Carlo; same numbers (median 16.8%, 80/80 cells, holdout 12.1–24.2%, 13.2% evidence cost) | front matter |
| **Introduction** gets a new opening decision-support paragraph; §1.1 renamed "Regulatory motivation and decision context" (critical infrastructure kept as application context); §1.2 gap closes with a decision-support-artifact sentence; §1.3 "Contributions: a decision support artifact" lists elements **(a) model, (b) decision workflow, (c) evaluation, (d) impact** and orders contributions C1 decision model → C2 machine-readable audit-evidence pack → C3 reproducible benchmark → C4 evaluation | §1 |
| **Section frame** for the four DSS artifact elements: §3 Decision model (formulation, solver and data) = (a); §4 Decision workflow and machine-readable audit-evidence pack = (b), with new §4.1 workflow (asset manager → plan → what-if review → evidence pack → audit sign-off), old §4.1→§4.2, old §4.2→§4.3; §5 Evaluation design and §6 Evaluation results = (c) (subsections renamed to decision-quality / constraints / what-if / sensitivity / regulatory what-if wording); §7 Impact: decision makers, organizations and regulatory response = (d) | §3–§7 |
| **Tables renumbered in order of appearance** 1–16 (old 3→1 EV schema, old 1→2, old 2→3, old 2b→4, old 4–15→5–16; Table 2b no longer exists). A stale "Section 8" cross-reference in the experiment-matrix caption corrected to "Section 7.4"; §7.3 EV mapping reference §4.1→§4.2 | whole manuscript |
| **Keywords** 6: decision support systems; post-quantum cryptography; PQC migration planning; portfolio optimization; mixed-integer programming; audit evidence (no "and"/"of") | front matter |
| **Highlights** 5 bullets ≤ 85 chars (68/76/73/73/69), decision-support wording; separate `highlights_dss.docx` | `paper/dss_submission/highlights_dss.md` |
| **Double-anonymized split**: `title_page_dss.docx` (title, author, affiliation, ORCID, e-mail, corresponding author, acknowledgments, competing interests, funding, CRediT, data/code availability, AI declaration) + `manuscript_dss.docx` (no author block, ORCID, e-mail, GitHub handle, affiliation, acknowledgments, funding; repository URL withheld and pointed to the title page; DOCX core properties author/lastModifiedBy empty) | `paper/dss_submission/`, bundle |
| **DSS layout**: A4, 1-inch margins, Times New Roman 11.5 pt, double-spaced body, single-spaced headings, 8.5 pt tables with horizontal rules only (no vertical rules/shading), 10 pt captions, figures at ≤15.4 cm; LibreOffice PDF page count recorded in `dss_traces_check.txt` — **not** a Word measurement | `scripts/build_dss_submission.py` |
| **Data availability**: Zenodo placeholder unchanged; repository URL + branch `paper/dss-submission` + content commit hash on the title page and cover letter; anonymized manuscript points to the title page | title page, cover letter, manuscript |
| **Cover letter** `cover_letter_dss.docx`: first two sentences = decision problem + subscription (non-OA) route with no APC; DSS scope terms; artifact elements; Q-Migrate boundary; policy-source boundary; double-anonymized file layout. No prior-journal / rejection / transfer wording (0 hits in `dss_traces_check.txt`) | `paper/dss_submission/cover_letter_dss.md` |
| **Verification**: `scripts/verify_dss_submission.py` → `documents/dss-upload-20261228/dss_traces_check.txt` (anonymity, cover-letter history strings, abstract/keywords/Highlights, table order, figures, references, title-page/commit checks, unchanged numeric values, page count); figures `figures/Figure_1.png`–`Figure_9.png` copied with SHA-256 | `scripts/`, bundle |

## 5. Post-DSS ANOR backup package (2026-12-28)

**DSS 제출 후 ANOR 백업 패키지 준비(2026-12-28)** — DSS 제출(`DECSUP-D-26-04715`, 2026-12-28 07:54 KST) 후 `paper/dss-submission`(`ec1adb0`)에서 분기한 `paper/anor-submission`에 **Annals of Operations Research**(Springer, Q2, 구독형 `$0`) 백업 패키지를 준비(투고 안 함): APA 7 author–date 전환(참조 25편·알파벳), DSS 검토 N1–N9 정정, W5 Q-Migrate 번호 없는 언급 3건 정리, title page(우편번호 포함 전체 주소)·anonymous manuscript·cover letter·figures 번들 → `documents/anor-upload-20261228/`, 검증 `documents/anor-upload-20261228/verify_anor_check.txt`.

## 6. ANOR patched build after the DSS desk reject (2026-12-30)

- **Trigger**: DSS `DECSUP-D-26-04715` desk reject, 2026-12-30 07:55:31 KST (Junk uid 191081; Transfer mail uid 191080 not accepted). Re-gate report: `documents/anor_regate_20261230.md`.
- **Branch**: `paper/anor-submission` (base `89055b5`); `main` and the other paper branches untouched. No force-push.
- **Changes**: §1.3 DSS scope wording removed → "organized into four elements of the decision support artifact"; `verify_anor_submission.py` anonymity list + `Decision Support Systems`, `DSS`, `DECSUP`; W1 Table 12 exact-MILP x-vars/rows → two-seed ranges (Fintech 500 22,713–22,880 / 12,613–13,444; Public 800 28,754–28,789 / 20,219–20,397); W2 date 30 December 2026; W3 hybrid overhead sweep RHEY +3.3% to +8.9% (bank +6.5%, insurer +4.9%, public +3.3%, fintech +8.9%); W4 §7.4 "five constraint ablations plus MILP-Full (the six Phase 1 arms)"; §2.3 and §5.4 now cite three ANOR articles (Abreu & Prata, 2026, `10.1007/s10479-025-07010-y`; Blanco et al., 2026, `10.1007/s10479-026-07314-7`; Chen et al., 2026, `10.1007/s10479-026-07087-z`) → reference list 25 → 28 entries.
- **Bundle**: `documents/anor-upload-20261230/` (build script output path updated; the 2026-12-28 bundle is kept as history). **No portal login, no Submit.**
