#!/usr/bin/env python
"""Build the Annals of Operations Research (ANOR) backup submission package for
`open_pqc_transition_planner` (double-anonymized: title page separate from the
anonymized manuscript). Not submitted from this script; package preparation only.

Sources (branch `paper/anor-submission`):
    paper/anor_submission/manuscript_anor.md   anonymized manuscript (no author details)
    paper/anor_submission/title_page_anor.md   title page (author details)
    paper/anor_submission/cover_letter_anor.md
    paper/anor_submission/COMMIT.txt          content commit hash (optional; git HEAD fallback)

Output bundle:
    <workspace>/documents/anor-upload-20261230/   (override: env ANOR_OUT)
        manuscript_anor.{docx,md}, title_page_anor.{docx,md},
        cover_letter_anor.{docx,md}, figures/Figure_1.png ... Figure_9.png, figures/README.md

Manuscript layout (recycled from the DSS package; Springer ANOR original guide
was unavailable (HTTP 503) on 2026-12-28, so no ANOR-specific layout rule was
verified; ANOR has no page limit):
    * A4, 1-inch (2.54 cm) margins on all sides
    * Times New Roman >= 11.5 pt, double-spaced body text
    * headings single-spaced (formatting convention), tables 8.5 pt single-spaced
      with horizontal rules only (no vertical rules, no shading)
    * 9 figures embedded at <= 14.0 cm width with 10 pt captions
    * anonymized DOCX carries no author metadata (core properties scrubbed)

Usage:
    python scripts/build_anor_submission.py           # build all files in the bundle
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.image.image import Image as DocxImage
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
SRC = ROOT / "paper" / "anor_submission"
OUT = Path(os.environ.get("ANOR_OUT", WORKSPACE / "documents" / "anor-upload-20261230"))
FIG_SRC = ROOT / "results" / "phase2" / "figures"
MANIFEST = ROOT / "results" / "phase2" / "manifest_sha256.json"

# Upload Figure n <- source figM (order of appearance in the manuscript)
SRC_FIG = {1: 1, 2: 2, 3: 3, 4: 4, 5: 9, 6: 5, 7: 8, 8: 6, 9: 7}
SRC_FIG_NAMES = {
    1: "fig1_e1_policy_comparison.png",
    2: "fig2_e2_ablation.png",
    3: "fig3_bottleneck_curves.png",
    4: "fig4_montecarlo_rhey.png",
    5: "fig9_z_stability.png",
    6: "fig5_scalability.png",
    7: "fig8_weight_sensitivity.png",
    8: "fig6_regulatory_scenarios.png",
    9: "fig7_evidence_gate.png",
}

FONT = "Times New Roman"
BODY_PT = 11.5          # same manuscript layout as the DSS package (ANOR: no page/format limit recorded)
TABLE_PT = 8.5
CAPTION_PT = 10
FIG_MAX_W_CM = 14.0     # A4 body width with 1-inch margins is 15.92 cm
FIG_MAX_H_CM = 19.5
HEADING_PT = {0: 16, 1: 13, 2: 11.5, 3: 11.5}

_META_RE = re.compile(r"^\*\*(Author|Affiliation|E-mail|ORCID|Corresponding author|Article type):\*\*")
_NUMBERED_RE = re.compile(r"^\d+\.\s")
_IMAGE_RE = re.compile(r"^!\[(?P<alt>.+)\]\((?P<src>[^)]+)\)\s*$")
_FIG_LABEL_RE = re.compile(r"^(?:Figure|Fig\.?)\s+\d+$")
_INLINE_RE = re.compile(
    r"(\*\*.+?\*\*|`.+?`|(?<![A-Za-z0-9_*])\*(?!\s)[^*\n]+?(?<![\s*])\*(?![A-Za-z0-9_*]))"
)


# --------------------------------------------------------------------------- helpers
def commit_hash() -> str:
    """Content commit hash: COMMIT.txt if present, else `git rev-parse --short HEAD`."""
    cfile = SRC / "COMMIT.txt"
    if cfile.is_file():
        val = cfile.read_text(encoding="utf-8").strip()
        if val:
            return val
    try:
        return subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], text=True
        ).strip()
    except Exception:  # pragma: no cover
        return "HEAD"


def fill_commit(text: str) -> str:
    return text.replace("__COMMIT__", commit_hash())


def _set_style_font(style, name: str, size_pt: float, bold: bool | None = None) -> None:
    style.font.name = name
    style.font.size = Pt(size_pt)
    style.font.color.rgb = RGBColor(0, 0, 0)
    if bold is not None:
        style.font.bold = bold
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), name)


def _add_runs(par, text: str) -> None:
    """Add text with **bold**, *italic* and `code` inline markup."""
    for tok in _INLINE_RE.split(text):
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**") and len(tok) > 4:
            r = par.add_run(tok[2:-2])
            r.bold = True
        elif tok.startswith("`") and tok.endswith("`") and len(tok) > 2:
            r = par.add_run(tok[1:-1])
            r.font.name = "Consolas"
            r.font.size = Pt(9)
        elif tok.startswith("*") and tok.endswith("*") and len(tok) > 2:
            r = par.add_run(tok[1:-1])
            r.italic = True
        else:
            par.add_run(tok)


def _is_table_sep(line: str) -> bool:
    s = line.strip()
    if not s.startswith("|"):
        return False
    cells = [c.strip() for c in s.strip("|").split("|")]
    return all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c)


def _parse_table_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def _is_block_start(lines: list[str], i: int) -> bool:
    s = lines[i].strip()
    if s == "" or s == "---" or s.startswith("#") or s.startswith("|") or s.startswith("```"):
        return True
    if s.startswith("!["):
        return True
    if s.startswith("- ") or _NUMBERED_RE.match(s) or _META_RE.match(s):
        return True
    return False


def _resolve_image(md_path: Path, src: str) -> Path:
    candidates = [md_path.parent / src, md_path.parent.parent / src, ROOT / src, Path(src)]
    for cand in candidates:
        if cand.is_file():
            return cand
    raise FileNotFoundError(f"image for Markdown draft not found: {src}")


def _figure_dimensions(path: Path) -> tuple[float, float]:
    img = DocxImage.from_file(str(path))
    w_px, h_px = img.px_width, img.px_height
    w_cm = FIG_MAX_W_CM
    h_cm = FIG_MAX_W_CM * h_px / w_px
    if h_cm > FIG_MAX_H_CM:
        h_cm = FIG_MAX_H_CM
        w_cm = FIG_MAX_H_CM * w_px / h_px
    return w_cm, h_cm


def _add_table_borders(table, header_bottom: bool = True) -> None:
    """Horizontal rules only: top/bottom of the table and bottom of the header row."""
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "bottom"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), "8")
        e.set(qn("w:space"), "0")
        e.set(qn("w:color"), "000000")
        borders.append(e)
    tblPr.append(borders)
    if header_bottom and table.rows:
        for cell in table.rows[0].cells:
            tcPr = cell._tc.get_or_add_tcPr()
            tcb = OxmlElement("w:tcBorders")
            bottom = OxmlElement("w:bottom")
            bottom.set(qn("w:val"), "single")
            bottom.set(qn("w:sz"), "6")
            bottom.set(qn("w:space"), "0")
            bottom.set(qn("w:color"), "000000")
            tcb.append(bottom)
            tcPr.append(tcb)


def new_document(double: bool, body_pt: float = BODY_PT) -> Document:
    doc = Document()
    _set_style_font(doc.styles["Normal"], FONT, body_pt)
    st = doc.styles["Normal"].paragraph_format
    st.line_spacing_rule = WD_LINE_SPACING.DOUBLE if double else WD_LINE_SPACING.SINGLE
    st.space_after = Pt(0 if double else 6)
    st.space_before = Pt(0)

    for lvl, size in HEADING_PT.items():
        style_name = "Title" if lvl == 0 else f"Heading {lvl}"
        if style_name in [s.name for s in doc.styles]:
            _set_style_font(doc.styles[style_name], FONT, size, bold=True)
            pf = doc.styles[style_name].paragraph_format
            pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
            pf.space_before = Pt(4 if lvl > 0 else 0)
            pf.space_after = Pt(2 if lvl > 0 else 6)
            pf.keep_with_next = True

    for nm in ("List Bullet", "List Number"):
        if nm in [s.name for s in doc.styles]:
            _set_style_font(doc.styles[nm], FONT, body_pt)
            pf = doc.styles[nm].paragraph_format
            pf.line_spacing_rule = WD_LINE_SPACING.DOUBLE if double else WD_LINE_SPACING.SINGLE
            pf.space_after = Pt(0)

    for section in doc.sections:
        section.page_width = Cm(21.0)
        section.page_height = Cm(29.7)
        for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
            setattr(section, side, Cm(2.54))  # 1 inch
    return doc


def _add_figure(doc, md_path: Path, alt: str, src: str) -> None:
    path = _resolve_image(md_path, src)
    w_cm, h_cm = _figure_dimensions(path)
    label, sep, rest = alt.partition(":")
    if sep and _FIG_LABEL_RE.match(label.strip()):
        caption = f"**{label.strip()}.** {rest.strip()}"
        fig_name = label.strip()
    else:
        caption = alt
        fig_name = ""

    pic_par = doc.add_paragraph()
    pic_par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pic_par.paragraph_format.keep_with_next = True
    pic_par.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    pic_par.paragraph_format.space_before = Pt(6)
    pic_par.paragraph_format.space_after = Pt(2)
    run = pic_par.add_run()
    inline = run.add_picture(str(path), width=Cm(w_cm), height=Cm(h_cm))
    doc_pr = inline._inline.docPr
    doc_pr.set("descr", alt)
    if fig_name:
        doc_pr.set("name", fig_name)

    cap_par = doc.add_paragraph()
    cap_par.paragraph_format.keep_together = True
    cap_par.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    cap_par.paragraph_format.space_after = Pt(6)
    _add_runs(cap_par, caption)
    for r in cap_par.runs:
        if r.font.size is None:
            r.font.size = Pt(CAPTION_PT)


def build_markdown(md_text: str, md_path: Path, out_path: Path, *, double: bool,
                   body_pt: float = BODY_PT, title: str | None = None,
                   author: str = "", last_modified_by: str = "",
                   keywords: str = "", doc_title: str = "",
                   scrub_all: bool = False) -> Document:
    lines = md_text.splitlines()
    doc = new_document(double=double, body_pt=body_pt)
    title_text: str | None = None
    keywords_text: str | None = None

    in_code = False
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("```"):
            in_code = not in_code
            i += 1
            continue
        if in_code:
            par = doc.add_paragraph()
            run = par.add_run(line)
            run.font.name = "Consolas"
            run.font.size = Pt(9)
            par.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
            i += 1
            continue

        if stripped == "":
            i += 1
            continue

        if stripped.startswith("!["):
            m = _IMAGE_RE.match(stripped)
            if m:
                _add_figure(doc, md_path, m.group("alt").strip(), m.group("src").strip())
            i += 1
            continue

        if stripped.startswith("|") and i + 1 < n and lines[i + 1].strip().startswith("|"):
            block = []
            while i < n and lines[i].strip().startswith("|"):
                if not _is_table_sep(lines[i]):
                    block.append(_parse_table_row(lines[i]))
                i += 1
            if block:
                ncol = max(len(r) for r in block)
                table = doc.add_table(rows=len(block), cols=ncol)
                table.autofit = True
                _add_table_borders(table)
                # repeat header row on continuation pages; never split a row across pages
                trPr0 = table.rows[0]._tr.get_or_add_trPr()
                th = OxmlElement("w:tblHeader")
                th.set(qn("w:val"), "true")
                trPr0.append(th)
                for row in table.rows:
                    row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
                for r_i, row in enumerate(block):
                    for c_i in range(ncol):
                        cell = table.cell(r_i, c_i)
                        txt = row[c_i] if c_i < len(row) else ""
                        cell.text = ""
                        par = cell.paragraphs[0]
                        par.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
                        par.paragraph_format.space_after = Pt(0)
                        _add_runs(par, txt)
                        for run in par.runs:
                            if run.font.size is None:
                                run.font.size = Pt(TABLE_PT)
                            if run.font.name is None:
                                run.font.name = FONT
                            if r_i == 0:
                                run.bold = True
                spacer = doc.add_paragraph()
                spacer.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
                spacer.paragraph_format.space_after = Pt(0)
                spacer.paragraph_format.space_before = Pt(0)
                r = spacer.add_run(" ")
                r.font.size = Pt(2)
            continue

        if stripped == "---":
            i += 1
            continue

        if stripped.startswith("### "):
            doc.add_heading(stripped[4:].strip(), level=2)
            i += 1
            continue
        if stripped.startswith("## "):
            doc.add_heading(stripped[3:].strip(), level=1)
            i += 1
            continue
        if stripped.startswith("# "):
            title_text = stripped[2:].strip()
            doc.add_heading(title_text, level=0)
            i += 1
            continue

        if stripped.startswith("- "):
            parts = [stripped[2:].strip()]
            i += 1
            while i < n and not _is_block_start(lines, i):
                parts.append(lines[i].strip())
                i += 1
            p = doc.add_paragraph(style="List Bullet")
            _add_runs(p, " ".join(parts))
            continue

        if _NUMBERED_RE.match(stripped):
            parts = [re.sub(r"^\d+\.\s", "", stripped)]
            i += 1
            while i < n and not _is_block_start(lines, i):
                parts.append(lines[i].strip())
                i += 1
            p = doc.add_paragraph(style="List Number")
            _add_runs(p, " ".join(parts))
            continue

        if _META_RE.match(stripped) or stripped.startswith("**Corresponding author:**"):
            p = doc.add_paragraph()
            _add_runs(p, stripped)
            i += 1
            continue

        parts = [stripped]
        i += 1
        while i < n and not _is_block_start(lines, i):
            parts.append(lines[i].strip())
            i += 1
        text = " ".join(parts)
        p = doc.add_paragraph()
        _add_runs(p, text)
        if re.match(r"^\*\*Table \d+", text):
            # table caption: single-spaced 10 pt (same as figure captions)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
            p.paragraph_format.keep_together = True
            p.paragraph_format.space_after = Pt(10)
            for r in p.runs:
                if r.font.size is None:
                    r.font.size = Pt(CAPTION_PT)
        if text.startswith("**Keywords:**") and keywords_text is None:
            keywords_text = text.split("**Keywords:**", 1)[1].strip()

    cp = doc.core_properties
    if scrub_all:
        cp.title = ""
        cp.author = ""
        cp.last_modified_by = ""
        cp.comments = ""
        cp.subject = ""
        cp.category = ""
        cp.keywords = ""
        cp.identifier = ""
        cp.language = ""
        cp.content_status = ""
        cp.version = ""
    else:
        cp.title = doc_title or title_text or title or ""
        cp.author = author
        cp.last_modified_by = last_modified_by
        cp.comments = ""
        cp.subject = ""
        cp.category = ""
        cp.keywords = keywords or keywords_text or ""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    print(f"wrote {out_path}")
    return doc


def build_cover_letter(md_text: str, out_path: Path) -> None:
    doc = new_document(double=False, body_pt=11)
    blocks = [b.strip("\n") for b in md_text.strip().split("\n\n") if b.strip()]
    for b in blocks:
        lines = [l.strip() for l in b.split("\n") if l.strip()]
        first = lines[0]
        if (first.startswith("The Editor-in-Chief") or first.startswith("Dear Editor")
                or first == "Sincerely," or first == "Jongjae Lee"
                or re.fullmatch(r"\d{1,2} \w+ \d{4}", first)):
            for l in lines:
                doc.add_paragraph(l)
            continue
        para = " ".join(lines)
        para = re.sub(r"\*\*(.+?)\*\*", r"\1", para)
        doc.add_paragraph(para)
    cp = doc.core_properties
    cp.title = "Cover letter — Annals of Operations Research submission"
    cp.author = "Jongjae Lee"
    cp.last_modified_by = "Jongjae Lee"
    doc.save(str(out_path))
    print(f"wrote {out_path}")


def build_highlights(md_text: str, out_path: Path) -> None:
    bullets = [l[2:].strip() for l in md_text.splitlines() if l.startswith("- ")]
    assert 3 <= len(bullets) <= 5, len(bullets)
    assert max(len(b) for b in bullets) <= 85, [len(b) for b in bullets]
    doc = new_document(double=False, body_pt=12)
    doc.add_heading("Highlights", level=1)
    for b in bullets:
        doc.add_paragraph(b, style="List Bullet")
    cp = doc.core_properties
    cp.title = "Highlights"
    cp.author = "Jongjae Lee"
    cp.last_modified_by = "Jongjae Lee"
    doc.save(str(out_path))
    print(f"wrote {out_path}", [len(b) for b in bullets])


def copy_figures() -> None:
    fig_dir = OUT / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for n in range(1, 10):
        src = FIG_SRC / SRC_FIG_NAMES[n]
        dst = fig_dir / f"Figure_{n}.png"
        shutil.copyfile(src, dst)
        h = hashlib.sha256(dst.read_bytes()).hexdigest()
        rows.append((n, SRC_FIG_NAMES[n], h))
    lines = [
        "# ANOR figure files (separate upload)",
        "",
        "PNG copies (unmodified bytes) of `results/phase2/figures/` from branch",
        "`paper/anor-submission` (`leeyonsei78/open_pqc_transition_planner`). The same PNGs are",
        "embedded in `manuscript_anor.docx` at 14.0 cm width (inside the 15.92 cm A4 body width",
        "with 1-inch margins), each directly above its caption. Figure numbers follow the order",
        "of appearance in the manuscript; the source filenames keep their original `figN` IDs.",
        "",
        "| Upload file | Source file on the branch | Caption no. |",
        "|---|---|---|",
    ]
    captions = {
        1: "E1: normalised RHEY and deadline compliance by policy (4 archetypes, 20 seeds)",
        2: "E2: ΔRHEY of the five constraint ablations vs MILP-Full",
        3: "E3: budget and staffing bottleneck sweeps (RHEY and utilisation)",
        4: "E3: Monte Carlo RHEY distributions of the fixed seed-1000 plans",
        5: "E3: priority-rank stability and top-10% set overlap across Z",
        6: "E4: solve time and gap to the LP bound vs estate size",
        7: "E5: rank stability (Kendall τ-b) and top-100 Jaccard under weight perturbation",
        8: "E6: RHEY and deadline compliance by regulatory deadline profile",
        9: "E7: evidence gate and audit cost (RHEY and CRS vs workload)",
    }
    for n, src_name, _ in rows:
        lines.append(f"| Figure_{n}.png | {src_name} | Figure {n} | {captions[n]} |")
    lines += ["", "SHA-256 (identical to the source PNGs on the branch):", "",
              "| Upload file | SHA-256 |", "|---|---|"]
    for n, _, h in rows:
        lines.append(f"| Figure_{n}.png | `{h}` |")
    (fig_dir / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("copied 9 figures ->", fig_dir)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    commit = commit_hash()
    print("content commit:", commit)

    # --- anonymized manuscript ---
    ms_md_raw = (SRC / "manuscript_anor.md").read_text(encoding="utf-8")
    ms_md = fill_commit(ms_md_raw)
    (OUT / "manuscript_anor.md").write_text(ms_md, encoding="utf-8")
    build_markdown(
        ms_md, OUT / "manuscript_anor.md", OUT / "manuscript_anor.docx",
        double=True, body_pt=BODY_PT, author="", last_modified_by="",
        doc_title="", scrub_all=True,
    )

    # --- title page ---
    tp_md = fill_commit((SRC / "title_page_anor.md").read_text(encoding="utf-8"))
    (OUT / "title_page_anor.md").write_text(tp_md, encoding="utf-8")
    build_markdown(
        tp_md, OUT / "title_page_anor.md", OUT / "title_page_anor.docx",
        double=False, body_pt=11, author="Jongjae Lee", last_modified_by="Jongjae Lee",
        doc_title="Title page — Annals of Operations Research submission",
    )

    # --- cover letter ---
    cl_md = fill_commit((SRC / "cover_letter_anor.md").read_text(encoding="utf-8"))
    (OUT / "cover_letter_anor.md").write_text(cl_md, encoding="utf-8")
    build_cover_letter(cl_md, OUT / "cover_letter_anor.docx")

    copy_figures()
    print("bundle written to", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
