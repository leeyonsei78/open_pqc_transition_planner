#!/usr/bin/env python
"""Build the Word copy of the manuscript from paper/draft_en.md (python-docx).

The Markdown draft is the source of truth. This builder joins soft-wrapped
Markdown lines into single Word paragraphs, renders Markdown tables as Word
tables, applies the inline markup used in the draft (**bold**, *italic*,
`code`), and embeds `![Figure N: caption](relative/path.png)` image lines as a
centred picture sized to the A4 body width with its caption kept on the same
page.

Usage:
    python scripts/build_manuscript.py                 # paper/draft_en.md -> paper/manuscript_draft_en.docx
    python scripts/build_manuscript.py IN.md OUT.docx  # explicit paths
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.image.image import Image as DocxImage
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BODY_FONT = "Times New Roman"
BODY_PT = 11
TABLE_PT = 8.5
FIG_CAPTION_PT = 10
FIG_MAX_W_CM = 15.5  # A4 body width is 16.0 cm (21.0 - 2 x 2.5 cm margins)
FIG_MAX_H_CM = 19.5
HEADING_PT = {0: 18, 1: 15, 2: 13, 3: 12}

_META_RE = re.compile(r"^\*\*(Author|Affiliation|E-mail|ORCID):\*\*")
_NUMBERED_RE = re.compile(r"^\d+\.\s")
_IMAGE_RE = re.compile(r"^!\[(?P<alt>.+)\]\((?P<src>[^)]+)\)\s*$")
_FIG_LABEL_RE = re.compile(r"^(?:Figure|Fig\.?)\s+\d+$")
_INLINE_RE = re.compile(
    r"(\*\*.+?\*\*|`.+?`|(?<![\w*])\*(?!\s)[^*\n]+?(?<!\s)\*(?![\w*]))"
)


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
    """Resolve a Markdown image path relative to the draft or the repo root."""
    candidates = [md_path.parent / src, md_path.parent.parent / src, Path(src)]
    for cand in candidates:
        if cand.is_file():
            return cand
    raise FileNotFoundError(f"image for Markdown draft not found: {src}")


def _figure_dimensions(path: Path, max_w_cm: float, max_h_cm: float) -> tuple[float, float]:
    """Scale a figure to fit the body width and height while keeping its aspect ratio."""
    img = DocxImage.from_file(str(path))
    w_px, h_px = img.px_width, img.px_height
    w_cm = max_w_cm
    h_cm = max_w_cm * h_px / w_px
    if h_cm > max_h_cm:
        h_cm = max_h_cm
        w_cm = max_h_cm * w_px / h_px
    return w_cm, h_cm


def _add_figure(doc, md_path: Path, alt: str, src: str) -> None:
    """Render an image line as a centred picture plus its caption.

    The alt text is the caption ("Figure N: ..."); the label becomes a bold
    "Figure N." lead-in. The picture paragraph keeps with the next paragraph so
    the caption cannot be orphaned on the following page.
    """
    path = _resolve_image(md_path, src)
    w_cm, h_cm = _figure_dimensions(path, FIG_MAX_W_CM, FIG_MAX_H_CM)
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
    pic_par.paragraph_format.space_before = Pt(6)
    pic_par.paragraph_format.space_after = Pt(4)
    run = pic_par.add_run()
    inline = run.add_picture(str(path), width=Cm(w_cm), height=Cm(h_cm))
    doc_pr = inline._inline.docPr
    doc_pr.set("descr", alt)
    if fig_name:
        doc_pr.set("name", fig_name)

    cap_par = doc.add_paragraph()
    cap_par.paragraph_format.keep_together = True
    cap_par.paragraph_format.space_after = Pt(10)
    _add_runs(cap_par, caption)
    for r in cap_par.runs:
        if r.font.size is None:
            r.font.size = Pt(FIG_CAPTION_PT)


def _set_style_font(style, name: str, size_pt: int, bold: bool | None = None) -> None:
    style.font.name = name
    style.font.size = Pt(size_pt)
    style.font.color.rgb = RGBColor(0, 0, 0)
    if bold is not None:
        style.font.bold = bold
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is not None:
        for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rfonts.set(qn(attr), name)


def build(md_path: Path, out_path: Path) -> None:
    lines = md_path.read_text(encoding="utf-8").splitlines()
    doc = Document()
    _set_style_font(doc.styles["Normal"], BODY_FONT, BODY_PT)
    for lvl, size in HEADING_PT.items():
        style_name = "Title" if lvl == 0 else f"Heading {lvl}"
        if style_name in [s.name for s in doc.styles]:
            _set_style_font(doc.styles[style_name], BODY_FONT, size, bold=True)

    for section in doc.sections:
        section.page_width = Cm(21.0)
        section.page_height = Cm(29.7)
        for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
            setattr(section, side, Cm(2.5))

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
            i += 1
            continue

        if stripped == "":
            i += 1
            continue

        # Markdown image line: ![Figure N: caption](path.png)
        if stripped.startswith("!["):
            m = _IMAGE_RE.match(stripped)
            if m:
                _add_figure(doc, md_path, m.group("alt").strip(), m.group("src").strip())
                i += 1
                continue

        # tables: a block of consecutive | lines; skip separator lines
        if stripped.startswith("|") and i + 1 < n and lines[i + 1].strip().startswith("|"):
            block = []
            while i < n and lines[i].strip().startswith("|"):
                if not _is_table_sep(lines[i]):
                    block.append(_parse_table_row(lines[i]))
                i += 1
            if block:
                ncol = max(len(r) for r in block)
                table = doc.add_table(rows=len(block), cols=ncol)
                try:
                    table.style = "Light Grid Accent 1"
                except Exception:
                    table.style = "Table Grid"
                for r_i, row in enumerate(block):
                    for c_i in range(ncol):
                        cell = table.cell(r_i, c_i)
                        txt = row[c_i] if c_i < len(row) else ""
                        cell.text = ""
                        par = cell.paragraphs[0]
                        _add_runs(par, txt)
                        for run in par.runs:
                            if run.font.size is None:
                                run.font.size = Pt(TABLE_PT)
                            if r_i == 0:
                                run.bold = True
                doc.add_paragraph()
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

        if _META_RE.match(stripped):
            p = doc.add_paragraph()
            _add_runs(p, stripped)
            i += 1
            continue

        # ordinary paragraph: join soft-wrapped continuation lines
        parts = [stripped]
        i += 1
        while i < n and not _is_block_start(lines, i):
            parts.append(lines[i].strip())
            i += 1
        text = " ".join(parts)
        p = doc.add_paragraph()
        _add_runs(p, text)

        if text.startswith("**Keywords:**") and keywords_text is None:
            keywords_text = text.split("**Keywords:**", 1)[1].strip()

    if title_text:
        doc.core_properties.title = title_text
    doc.core_properties.author = "Jongjae Lee"
    doc.core_properties.last_modified_by = "Jongjae Lee"
    if keywords_text:
        doc.core_properties.keywords = keywords_text

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    print(f"wrote {out_path}")


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    md = root / "paper" / "draft_en.md"
    out = root / "paper" / "manuscript_draft_en.docx"
    if len(sys.argv) > 1:
        md = Path(sys.argv[1])
    if len(sys.argv) > 2:
        out = Path(sys.argv[2])
    build(md, out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
