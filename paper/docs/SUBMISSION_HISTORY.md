# Submission history — `open_pqc_transition_planner`

**Internal repository record (author reference only).**
This file is **not** part of any submission package. Manuscript, cover letter,
declarations and metadata must never mention prior journals, manuscript IDs,
editors or rejection history (see the trace-check file
`documents/ijcip-upload-20261226/ijcip_traces_check.txt` in the workspace).

**Author metadata used in every version:** Jongjae Lee, Independent Researcher
(no university affiliation), privat@naver.com, ORCID 0009-0001-2693-1482.

---

## 1. Lineage (chronological)

| # | Journal | Manuscript ID | Submitted (KST) | Decision (KST) | Handling editor | Reason | Resubmission restriction | Next step |
|---|---|---|---|---|---|---|---|---|
| 1 | International Journal of Critical Infrastructure Protection (Elsevier; ISSN 1874-5482; hybrid, subscription route `$0`) | *(not yet submitted)* | — | — | — | Branch `paper/ijcip-submission`, cut from baseline `3a0e4da` on 2026-12-26: reference corrections and verified bibliographic records, §1.1 regulatory text, 6 keywords, Highlights ≤ 85 characters, AI-declaration heading, scope framing (critical infrastructure protection — banking and finance — law and policy) | — | **Pending**: author submits via `submit.elsevier.com/IJCIP`; mint the Zenodo DOI |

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
