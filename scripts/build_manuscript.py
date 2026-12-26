#!/usr/bin/env python
"""Build paper/manuscript_draft_en.docx from paper/draft_en.md (python-docx)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor


def _add_runs(par, text: str) -> None:
    """Add text with **bold** and `code` inline markup."""
    tokens = re.split(r"(\*\*.+?\*\*|`.+?`)", text)
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**"):
            r = par.add_run(tok[2:-2])
            r.bold = True
        elif tok.startswith("`") and tok.endswith("`"):
            r = par.add_run(tok[1:-1])
            r.font.name = "Consolas"
            r.font.size = Pt(9)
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


def build(md_path: Path, out_path: Path) -> None:
    lines = md_path.read_text(encoding="utf-8").splitlines()
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)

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
                            run.font.size = Pt(8.5)
                            if r_i == 0:
                                run.bold = True
                doc.add_paragraph()
            continue

        if stripped.startswith("# "):
            p = doc.add_heading(stripped[2:].strip(), level=0)
            i += 1
            continue
        if stripped.startswith("### "):
            doc.add_heading(stripped[4:].strip(), level=3)
            i += 1
            continue
        if stripped.startswith("## "):
            doc.add_heading(stripped[3:].strip(), level=1)
            i += 1
            continue
        if stripped == "---":
            i += 1
            continue
        if stripped.startswith("- "):
            p = doc.add_paragraph(style="List Bullet")
            _add_runs(p, stripped[2:].strip())
            i += 1
            continue
        if re.match(r"^\d+\.\s", stripped):
            p = doc.add_paragraph(style="List Number")
            _add_runs(p, re.sub(r"^\d+\.\s", "", stripped))
            i += 1
            continue
        if stripped.startswith("**Table") and stripped.endswith("**"):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(stripped[2:-2])
            r.bold = True
            r.font.size = Pt(9)
            i += 1
            continue
        if stripped == "":
            i += 1
            continue
        p = doc.add_paragraph()
        _add_runs(p, stripped)
        i += 1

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
