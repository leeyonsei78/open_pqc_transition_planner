#!/usr/bin/env python
"""Verify the Decision Support Systems (DSS) upload bundle in
`documents/dss-upload-20261228/` (open_pqc_transition_planner).

Checks:
  [1] SHA-256 of every scanned file
  [2] anonymity of the anonymized manuscript (md + every DOCX XML part + core props)
  [3] cover-letter / title-page forbidden history strings (IJCIP, rejection, transfer, ...)
  [4] DSS format: abstract <= 250 words, 1-7 keywords (no "and"/"of"), highlights 3-5
      bullets of <= 85 characters each
  [5] table numbering in order of appearance (1..16), captions, in-text references
  [6] figures 1..9 in order, embedded images identical to figures/ + source, captions,
      in-text references, alt text
  [7] reference numbering closure [1]..[25], first-citation order, continuity
  [8] title page items, Data availability (Zenodo placeholder, GitHub branch + commit)
  [9] no new numbers: table-cell numeric values identical to paper/draft_en.md (IJCIP base)
  [10] page count of manuscript_dss.docx measured with LibreOffice -> PDF (Word not used)

Writes documents/dss-upload-20261228/dss_traces_check.txt and copies this script into
the bundle as verify_dss_submission.py.
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

from docx import Document
from docx.shared import Emu

WORKSPACE = Path("/workspace")
REPO = WORKSPACE / "open_pqc_transition_planner"
PKG = WORKSPACE / "documents" / "dss-upload-20261228"
OUT = PKG / "dss_traces_check.txt"
ORIG_MD = REPO / "paper" / "draft_en.md"  # IJCIP baseline (unchanged)

SCAN_FILES = [
    "manuscript_dss.md",
    "manuscript_dss.docx",
    "title_page_dss.md",
    "title_page_dss.docx",
    "highlights_dss.md",
    "highlights_dss.docx",
    "cover_letter_dss.md",
    "cover_letter_dss.docx",
    "figures/README.md",
]

# identity traces that must be 0 in the anonymized manuscript
ANON_FORBIDDEN = [
    ("Jongjae Lee", False), ("Jongjae", False), ("이종재", False),
    ("0009-0001-2693-1482", False), ("ORCID", False),
    ("privat@naver.com", False), ("naver.com", False),
    ("leeyonsei78", False), ("leeyonsei", False), ("github.com", False), ("github", True),
    ("Independent Researcher", False),
    ("Yonsei", False), ("연세대", False), ("연세", False),
    ("LINA", False), ("라이나", False),
    ("our earlier work", True), ("our previous work", True), ("our prior work", True),
    ("we previously", True), ("our own previous", True), ("our companion", True),
    ("companion work", True), ("Seoul", False),
]

# history traces that must be 0 in the cover letter and title page
HISTORY_FORBIDDEN = [
    ("IJCIP", False), ("International Journal of Critical Infrastructure Protection", False),
    ("Critical Infrastructure Protection", False), ("IJCIP-D-26-01459", False),
    ("rejected", True), ("rejection", True), ("desk reject", True), ("desk-reject", True),
    ("previous submission", True), ("prior submission", True), ("previous journal", True),
    ("prior journal", True), ("transfer", True), ("resubmission", True), ("resubmit", True),
    ("Setola", False), ("editorialmanager", True), ("submit.elsevier.com", True),
    ("earlier journal", True), ("this journal", True),
]


def docx_text(path: Path) -> str:
    """All text of every XML part of a DOCX (document, headers, footers, core props)."""
    with zipfile.ZipFile(path) as z:
        parts = []
        for name in sorted(z.namelist()):
            if not name.endswith(".xml") and not name.endswith(".rels"):
                continue
            raw = z.read(name).decode("utf-8", errors="ignore")
            raw = re.sub(r"<w:p[ >]", "\n<w:p ", raw)
            raw = re.sub(r"<[^>]+>", "", raw)
            parts.append(html.unescape(raw))
        return "\n".join(parts)


def file_text(name: str) -> str:
    p = PKG / name
    if name.endswith(".docx"):
        return docx_text(p)
    return p.read_text(encoding="utf-8")


def core_props(path: Path) -> dict:
    with zipfile.ZipFile(path) as z:
        raw = z.read("docProps/core.xml").decode("utf-8", errors="ignore")
    out = {}
    for tag in ("dc:title", "dc:creator", "cp:lastModifiedBy", "cp:keywords", "dc:description"):
        m = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", raw, re.S)
        out[tag] = html.unescape(m.group(1)) if m else ""
    return out


def commit_ref() -> str:
    c = REPO / "paper" / "dss_submission" / "COMMIT.txt"
    if c.is_file():
        return c.read_text(encoding="utf-8").strip()
    try:
        return subprocess.check_output(
            ["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"], text=True
        ).strip()
    except Exception:
        return ""


def measure_pages(docx_path: Path, workdir: Path) -> tuple[int | None, str]:
    """Convert the DOCX to PDF with LibreOffice (headless) and count pages."""
    soffice = os.environ.get("DSS_SOFFICE")
    if not soffice or not Path(soffice).is_file():
        for cand in (
            "/workspace/.tmp_lo/root/opt/libreoffice25.8/program/soffice",
            "/usr/bin/soffice", "/usr/bin/libreoffice",
        ):
            if Path(cand).is_file():
                soffice = cand
                break
    if not soffice or not Path(soffice).is_file():
        return None, "LibreOffice(soffice)을 찾지 못해 PDF 변환 실패"
    env = dict(os.environ)
    env["HOME"] = "/workspace/.tmp_lo/lohome"
    env["FONTCONFIG_FILE"] = "/workspace/.tmp_lo/fonts.conf"
    env["LD_LIBRARY_PATH"] = (
        "/workspace/.tmp_lo/libs/usr/lib/x86_64-linux-gnu:"
        "/workspace/.tmp_lo/root/usr/lib/x86_64-linux-gnu:"
        f"{Path(soffice).parent}"
    )
    outdir = workdir / "pdf"
    outdir.mkdir(parents=True, exist_ok=True)
    cmd = [
        soffice, "--headless", "--norestore",
        "-env:UserInstallation=file:///workspace/.tmp_lo/louser",
        "--convert-to", "pdf", "--outdir", str(outdir), str(docx_path),
    ]
    try:
        subprocess.run(cmd, env=env, check=True, capture_output=True, timeout=240)
    except Exception as exc:  # pragma: no cover
        return None, f"LibreOffice 변환 실패: {exc}"
    pdf = outdir / (docx_path.stem + ".pdf")
    if not pdf.is_file():
        return None, "PDF 출력 파일 없음"
    try:
        import fitz  # type: ignore
        with fitz.open(str(pdf)) as doc:
            pages = doc.page_count
    except Exception:
        b = pdf.read_bytes()
        pages = len(re.findall(rb"/Type\s*/Page[^s]", b))
    # text on the last page to judge how full it is
    return pages, str(pdf)


def main() -> None:
    lines: list[str] = []
    L = lines.append
    L("dss_traces_check.txt — open_pqc_transition_planner DSS 투고 패키지 (Decision Support Systems)")
    L("  익명성·커버레터 금지 문자열·DSS 규격·표/그림/참조 정합·쪽수 실측 자동 검사")
    L("생성: 2026-12-28 (scripts/verify_dss_submission.py)")
    L("대상 폴더: documents/dss-upload-20261228/")
    L("")

    L("[1] 검사 대상 파일과 SHA-256")
    for name in SCAN_FILES:
        p = PKG / name
        if not p.is_file():
            L(f"  MISSING  {name}")
            continue
        L(f"  {hashlib.sha256(p.read_bytes()).hexdigest()}  {name}")
    L("")

    texts = {name: file_text(name) for name in SCAN_FILES if (PKG / name).is_file()}

    # ---------------- [2] anonymity ----------------
    L("[2] 익명 원고(manuscript_dss) 식별 단서 검사 — 0건이어야 함")
    anon_files = ["manuscript_dss.md", "manuscript_dss.docx"]
    total_anon = 0
    for tok, ci in ANON_FORBIDDEN:
        cnt = 0
        where = []
        for name in anon_files:
            hay = texts[name].lower() if ci else texts[name]
            needle = tok.lower() if ci else tok
            c = hay.count(needle)
            if c:
                cnt += c
                where.append(f"{name}×{c}")
        L(f"  {tok:<40} {cnt:>4}  {'CI ' if ci else ''}{'; '.join(where)}".rstrip())
        total_anon += cnt
    cp = core_props(PKG / "manuscript_dss.docx")
    author_ok = cp["dc:creator"] == "" and cp["cp:lastModifiedBy"] == ""
    L(f"  DOCX core property author={cp['dc:creator']!r}, last_modified_by={cp['cp:lastModifiedBy']!r} — {'OK' if author_ok else 'FAIL'}")
    L(f"  => 익명성 금지 문자열 합계: {total_anon}건 + core props {'OK' if author_ok else 'FAIL'} — {'PASS' if total_anon == 0 and author_ok else 'FAIL'}")
    L("")

    # ---------------- [3] history strings in cover letter / title page / highlights ----------------
    L("[3] 커버레터·표지·하이라이트의 이전 투고/리젝트/이관 흔적 검사 — 0건이어야 함")
    hist_files = ["cover_letter_dss.md", "cover_letter_dss.docx",
                  "title_page_dss.md", "title_page_dss.docx",
                  "highlights_dss.md", "highlights_dss.docx"]
    total_hist = 0
    for tok, ci in HISTORY_FORBIDDEN:
        cnt = 0
        where = []
        for name in hist_files:
            hay = texts[name].lower() if ci else texts[name]
            needle = tok.lower() if ci else tok
            c = hay.count(needle)
            if c:
                cnt += c
                where.append(f"{name}×{c}")
        L(f"  {tok:<48} {cnt:>4}  {'CI ' if ci else ''}{'; '.join(where)}".rstrip())
        total_hist += cnt
    # cover letter required first two sentences
    cl_flat = re.sub(r"\s+", " ", texts["cover_letter_dss.md"])
    m_first = re.search(r"Dear Editor,\s*(.+?\.)\s*(.+?\.)", cl_flat)
    s1, s2 = (m_first.group(1), m_first.group(2)) if m_first else ("", "")
    first_ok = ("cryptographic-asset manager" in s1 and "decide" in s1 and "subscription" in s2.lower()
                and "no article publishing charge" in s2.lower() and "apc" in s2.lower())
    L(f"  커버레터 첫 두 문장 — 1) 의사결정 문제: {'present' if 'cryptographic-asset manager' in s1 else 'MISSING'} · 2) 구독형·APC 없음: {'present' if ('subscription' in s2.lower() and 'no article publishing charge' in s2.lower()) else 'MISSING'} — {'OK' if first_ok else 'FAIL'}")
    L(f"  => 이전 이력 금지 문자열 합계: {total_hist}건 — {'PASS' if total_hist == 0 else 'FAIL'}")
    # note: the manuscript itself legitimately contains the word 'rejected' in hypothesis verdicts
    L(f"  참고: manuscript_dss.md의 'rejected' {texts['manuscript_dss.md'].lower().count('rejected')}건은 H2/H4/H6 가설 판정 문구(연구 결과) — 이력 아님")
    L("")

    # ---------------- [4] DSS format ----------------
    doc = Document(str(PKG / "manuscript_dss.docx"))
    paras = [p.text for p in doc.paragraphs]
    md = (PKG / "manuscript_dss.md").read_text(encoding="utf-8")
    tbltext = "\n".join(c.text for t in doc.tables for r in t.rows for c in r.cells)

    abs_i = paras.index("Abstract")
    abstract = paras[abs_i + 1]
    kw_line = next(p for p in paras if p.startswith("Keywords:"))
    kws = [k.strip() for k in kw_line.split("Keywords:", 1)[1].split(";") if k.strip()]
    hl_doc = Document(str(PKG / "highlights_dss.docx"))
    hl = [p.text.strip() for p in hl_doc.paragraphs if p.style.name == "List Bullet"]
    ref_i = paras.index("References")
    pre_ref = "\n".join(paras[:ref_i])
    w_par, w_tbl = len(pre_ref.split()), len(tbltext.split())

    L("[4] DSS 규격 검사 (Guide for Authors, 2026-12-28 재확인)")
    L(f"  제목 = {paras[0]}")
    L(f"  초록 단어 수: {len(abstract.split())} (DSS ≤250) — {'OK' if len(abstract.split()) <= 250 else 'FAIL'}")
    L(f"  키워드 수: {len(kws)} (DSS 1–7) — {'OK' if 1 <= len(kws) <= 7 else 'FAIL'}")
    for i, k in enumerate(kws, 1):
        bad = bool(re.search(r"\b(and|of)\b", k, re.I))
        L(f"    {i}. {k}" + ("  [FAIL: contains and/of]" if bad else ""))
    kw_ok = all(not re.search(r"\b(and|of)\b", k, re.I) for k in kws) and 1 <= len(kws) <= 7
    hl_ok = 3 <= len(hl) <= 5 and max(len(x) for x in hl) <= 85
    L(f"  Highlights: {len(hl)}개 (DSS 3–5), 각 ≤85자 — {'OK' if hl_ok else 'FAIL'}")
    for i, h in enumerate(hl, 1):
        L(f"    {i}. [{len(h)}자] {h}")
    L(f"  본문 단어 수: {w_par + w_tbl:,} (문단 {w_par:,} + 표 {w_tbl:,}; 참고문헌 제외)")
    # layout spec of the docx
    from docx.enum.text import WD_LINE_SPACING
    normal = doc.styles["Normal"]
    ls = normal.paragraph_format.line_spacing_rule
    L(f"  레이아웃: Normal {normal.font.name} {normal.font.size.pt if normal.font.size else '?'} pt · "
      f"line_spacing={ls} (DOUBLE={WD_LINE_SPACING.DOUBLE}) · margins(cm)="
      f"{[round(Emu(getattr(doc.sections[0], s)).cm, 2) for s in ('left_margin','right_margin','top_margin','bottom_margin')]} · "
      f"page={round(Emu(doc.sections[0].page_width).cm,1)}×{round(Emu(doc.sections[0].page_height).cm,1)} cm")
    layout_ok = (normal.font.size is not None and normal.font.size.pt >= 11.5
                 and ls == WD_LINE_SPACING.DOUBLE
                 and all(abs(Emu(getattr(doc.sections[0], s)).cm - 2.54) < 0.02
                         for s in ("left_margin", "right_margin", "top_margin", "bottom_margin")))
    L(f"  레이아웃 규격(≥11.5pt, double, 1인치 여백) — {'OK' if layout_ok else 'FAIL'}")
    # manuscript must not include Highlights (separate file per DSS)
    L(f"  원고 내 Highlights 절 없음 — {'OK' if 'Highlights' not in md else 'CHECK'}")
    L("")

    # ---------------- [5] tables ----------------
    md_lines = md.splitlines()
    cap_order = []
    for l in md_lines:
        m = re.match(r"^\*\*Table ([0-9]+)[.\s]", l)
        if m:
            cap_order.append(int(m.group(1)))
    cap_nums_doc = [int(m.group(1)) for p in paras if (m := re.match(r"^Table (\d+)(?:\.|\s\()", p))]
    # all in-text references
    refs = [int(x) for x in re.findall(r"Table (\d+)", "\n".join(md_lines))]
    refs_set = set(refs)
    # first mention order excluding caption lines
    first_mentions = []
    for l in md_lines:
        if l.startswith("**Table "):
            continue
        for x in re.findall(r"Table (\d+)", l):
            if int(x) not in first_mentions:
                first_mentions.append(int(x))
    tables_ok = (cap_order == list(range(1, len(cap_order) + 1)) and len(doc.tables) == len(cap_order)
                 and cap_nums_doc == cap_order and refs_set <= set(cap_order))
    L("[5] 표 번호(등장 순서) 검증 — Table 1..N 연속·캡션·본문 참조")
    L(f"  마크다운 표 캡션 순서: {cap_order} ({len(cap_order)}개)")
    L(f"  DOCX 표 개체 수: {len(doc.tables)} · DOCX 캡션 순서: {cap_nums_doc}")
    L(f"  본문 Table 참조 번호 집합: {sorted(refs_set)}; 캡션에 없는 참조: {sorted(refs_set - set(cap_order)) or '없음'}")
    L(f"  본문 첫 언급 순서(캡션 제외): {first_mentions}")
    L(f"  표 검증: {'PASS' if tables_ok else 'FAIL'}")
    L("")

    # ---------------- [6] figures ----------------
    manifest = json.loads((REPO / "results" / "phase2" / "manifest_sha256.json").read_text(encoding="utf-8"))
    anchors = []
    for l in md_lines:
        m = re.match(r"^!\[Figure (\d+): (.+)\]\(([^)]+)\)\s*$", l)
        if m:
            anchors.append((int(m.group(1)), m.group(2), m.group(3)))
    anchor_nums = [a[0] for a in anchors]
    shapes = list(doc.inline_shapes)
    fig_dir = PKG / "figures"
    figur_ok = anchor_nums == list(range(1, 10)) and len(shapes) == 9
    L("[6] 그림 1–9 검증 — 등장 순 번호·내장 이미지·캡션·본문 참조·해시")
    L(f"  마크다운 그림 앵커 순서: {anchor_nums} ({'OK' if anchor_nums == list(range(1,10)) else 'FAIL'})")

    # extract embedded images in document order
    embeds = []
    for par in doc.paragraphs:
        for blip in par._p.xpath(".//a:blip"):
            rid = blip.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed")
            part = doc.part.related_parts[rid]
            embeds.append(hashlib.sha256(part.blob).hexdigest())
    L(f"  DOCX 인라인 그림 {len(shapes)}개 · 내장 이미지 blob {len(embeds)}개")

    cap_paras = [p.text for p in doc.paragraphs if re.match(r"^Figure \d+\. ", p.text)]
    cap_fig_nums = [int(re.match(r"^Figure (\d+)\.", t).group(1)) for t in cap_paras]
    if cap_fig_nums != list(range(1, 10)):
        figur_ok = False
    for j, (n, alt, src) in enumerate(anchors):
        src_path = REPO / src
        h_src = hashlib.sha256(src_path.read_bytes()).hexdigest() if src_path.is_file() else ""
        h_man = manifest.get("figures/" + Path(src).name, {}).get("sha256", "")
        up = fig_dir / f"Figure_{n}.png"
        h_up = hashlib.sha256(up.read_bytes()).hexdigest() if up.is_file() else ""
        h_emb = embeds[j] if j < len(embeds) else ""
        ok = bool(h_src) and h_src == h_man == h_up == h_emb
        shape = shapes[j] if j < len(shapes) else None
        wcm = round(Emu(shape.width).cm, 2) if shape is not None else None
        alt_ok = shape is not None and shape._inline.docPr.get("descr") == f"Figure {n}: {alt}"
        cap_ok = cap_paras[j].startswith(f"Figure {n}. ") if j < len(cap_paras) else False
        width_ok = shape is not None and Emu(shape.width).cm <= 15.92
        figur_ok = figur_ok and ok and alt_ok and cap_ok and width_ok
        L(f"  Fig {n} ← {Path(src).name}: src/manifest/upload/embed hash {'MATCH' if ok else 'MISMATCH'} · "
          f"docx {wcm} cm {'OK' if width_ok else 'FAIL'} · alt {'OK' if alt_ok else 'FAIL'} · caption {'OK' if cap_ok else 'FAIL'} · "
          f"upload=Figure_{n}.png {'OK' if h_up else 'MISSING'}")
    body_wo_anchors = "\n".join(l for l in md_lines if not l.startswith("!["))
    fig_refs = Counter(int(x) for x in re.findall(r"Figure (\d+)", body_wo_anchors))
    ref_missing = [k for k in range(1, 10) if fig_refs.get(k, 0) < 1]
    L(f"  본문 Figure N 참조(앵커 제외): {dict(sorted(fig_refs.items()))} — 미참조: {ref_missing or '없음'}")
    if ref_missing or any(k > 9 or k < 1 for k in fig_refs):
        figur_ok = False
    L(f"  그림 검증: {'PASS' if figur_ok else 'FAIL'}")
    L("")

    # ---------------- [7] references ----------------
    body, refsec = md.split("## References", 1)
    refnums = [int(x) for x in re.findall(r"^\[(\d+)\] ", refsec, re.M)]
    ref_entries = [p for p in paras[ref_i + 1:] if re.match(r"^\[\d+\] ", p)]
    cites: set[int] = set()
    cite_order: list[int] = []
    for m in re.finditer(r"(?<![A-Za-z0-9_])\[([0-9]+(?:\s*[–\-−,]\s*[0-9]+)*)\]", body):
        s = m.group(1)
        if s == "0,1":
            continue
        for part in re.split(r"\s*,\s*", s):
            if re.search(r"[–\-−]", part):
                a, b = re.split(r"\s*[–\-−]\s*", part)
                for x in range(int(a), int(b) + 1):
                    cites.add(x)
                    if x not in cite_order:
                        cite_order.append(x)
            else:
                x = int(part)
                cites.add(x)
                if x not in cite_order:
                    cite_order.append(x)
    L("[7] 참고문헌 번호 정합성 — 번호제 [n], 등장 순")
    L(f"  참고문헌 항목: {len(refnums)}개, {min(refnums)}–{max(refnums)}, 중복 {'없음' if len(refnums) == len(set(refnums)) else '있음'} · DOCX 항목 {len(ref_entries)}")
    L(f"  본문 인용 번호: {len(cites)}개 (최소 {min(cites)}, 최대 {max(cites)})")
    L(f"  목록에 없는 인용: {sorted(cites - set(refnums)) or '없음'} · 미인용 항목: {sorted(set(refnums) - cites) or '없음'}")
    L(f"  번호 연속성: {'OK' if refnums == list(range(1, len(refnums) + 1)) else 'GAP'}")
    L(f"  첫 인용 등장 순서: {cite_order}")
    ref_ok = (not (cites - set(refnums)) and not (set(refnums) - cites)
              and refnums == list(range(1, len(refnums) + 1)) and cite_order == refnums)
    L(f"  참조 검증: {'PASS' if ref_ok else 'CHECK'}")
    L("")

    # ---------------- [8] title page + data availability ----------------
    tp = texts["title_page_dss.md"]
    cl = texts["cover_letter_dss.md"]
    c_expected = commit_ref()
    placeholders = "[ZENODO DOI — to be minted at camera-ready]"
    checks = {
        "제목 일치(title_page)": paras[0] in tp,
        "저자 Jongjae Lee (title_page)": "Jongjae Lee" in tp,
        "소속 Independent Researcher": "Independent Researcher" in tp,
        "ORCID": "0009-0001-2693-1482" in tp,
        "이메일 privat@naver.com": "privat@naver.com" in tp,
        "감사(Acknowledgments)": "## Acknowledgments" in tp or "Acknowledgments" in tp,
        "이해관계(competing interests)": "competing interests" in tp.lower(),
        "연구비(Funding)": "Funding" in tp,
        "교신저자(corresponding author)": "Corresponding author" in tp,
        "Zenodo 자리표시자(원고)": placeholders in re.sub(r"\s+", " ", md),
        "Zenodo 자리표시자(표지)": placeholders in re.sub(r"\s+", " ", tp),
        "Zenodo 자리표시자(표지 DOCX)": "ZENODO DOI" in texts["title_page_dss.docx"],
        "GitHub URL(표지)": "https://github.com/leeyonsei78/open_pqc_transition_planner" in tp,
        "브랜치 paper/dss-submission(표지)": "paper/dss-submission" in tp,
        "커밋 해시(표지)": bool(c_expected) and c_expected in tp,
        "GitHub URL(커버레터)": "https://github.com/leeyonsei78/open_pqc_transition_planner" in cl,
        "브랜치 paper/dss-submission(커버레터)": "paper/dss-submission" in cl,
        "커밋 해시(커버레터)": bool(c_expected) and c_expected in cl,
        "익명 원고에 GitHub URL 없음": "github.com" not in md.lower(),
        "AI 고지 절(원고 말미, References 앞)": "Declaration of generative AI and AI-assisted technologies"
            in pre_ref and pre_ref.find("Declaration of generative AI and AI-assisted technologies") >= 0,
    }
    L("[8] 표지·Data availability·커밋 참조 검사")
    for k, v in checks.items():
        L(f"  {'OK  ' if v else 'FAIL'} {k}")
    L(f"  (기대 커밋: {c_expected or '없음'})")
    L("")

    # ---------------- [9] unchanged numbers ----------------
    L("[9] 신규 수치 없음 검사 — 표 데이터 수치가 IJCIP 기준(paper/draft_en.md)과 동일한가")
    def table_tokens(text: str) -> Counter:
        toks = Counter()
        for l in text.splitlines():
            if l.strip().startswith("|") and not re.match(r"^\|[\s:\-|]+\|?$", l.strip()):
                for cell in l.strip().strip("|").split("|"):
                    for t in re.findall(r"[−\-+]?\d+(?:[.,]\d+)*(?:%|×)?", cell):
                        toks[t] += 1
        return toks
    if ORIG_MD.is_file():
        old_tokens = table_tokens(ORIG_MD.read_text(encoding="utf-8"))
        new_tokens = table_tokens(md)
        diff_old = old_tokens - new_tokens
        diff_new = new_tokens - old_tokens
        nums_ok = not diff_old and not diff_new
        L(f"  표 셀 수치 토큰: 기준 {sum(old_tokens.values())}개 / DSS {sum(new_tokens.values())}개")
        L(f"  기준에만 있는 수치: {dict(diff_old) or '없음'}")
        L(f"  DSS에만 있는 수치: {dict(diff_new) or '없음'}")
        L(f"  표 수치 동일: {'PASS' if nums_ok else 'CHECK'}")
    else:
        nums_ok = True
        L("  원본 draft_en.md 없음 — 검사 생략")
    L("")

    # ---------------- [10] page count ----------------
    L("[10] 34쪽 제한 실측 — LibreOffice PDF 변환 쪽수 (Word 실측 아님)")
    pages, pdf = (None, "")
    with tempfile.TemporaryDirectory(prefix="dss_verify_") as td:
        pages, pdf = measure_pages(PKG / "manuscript_dss.docx", Path(td))
        if pages is not None:
            # copy PDF next to the bundle for the record
            try:
                shutil.copyfile(pdf, PKG / "manuscript_dss_libreoffice.pdf")
            except Exception:
                pass
    if pages is None:
        L(f"  쪽수 측정 실패: {pdf}")
        pages_ok = False
    else:
        pages_ok = pages <= 34
        L(f"  manuscript_dss.docx → PDF 쪽수 = {pages} 쪽 (DSS 상한 34쪽, 초록·본문·표·그림·참조·부록 전부 포함)")
        L(f"  판정: {'OK (≤34)' if pages_ok else 'OVER (+%d쪽)' % (pages - 34)}")
        L("  전제: A4, 1인치 여백, Times New Roman 11.5 pt 본문 double spacing, 제목·표/그림 캡션 10 pt single, 표 8.5 pt single(세로선·음영 없음, 머리행 반복)")
        L("  ※ Word가 아닌 LibreOffice 25.8.7.3 레이아웃(Liberation Serif 메트릭 호환 대체) — Word에서 1~2쪽 차이 가능")
    L("")

    # ---------------- [11] verdict ----------------
    ok = (total_anon == 0 and author_ok and total_hist == 0 and first_ok
          and len(abstract.split()) <= 250 and kw_ok and hl_ok and layout_ok
          and tables_ok and figur_ok and ref_ok and all(checks.values())
          and pages_ok)
    L("[11] 종합")
    L(f"  익명성: {total_anon}건, core props {'OK' if author_ok else 'FAIL'}")
    L(f"  이력 금지 문자열(커버레터·표지): {total_hist}건")
    L(f"  초록 {len(abstract.split())}단어 / 키워드 {len(kws)}개 / Highlights {len(hl)}개 최대 {max(len(x) for x in hl)}자")
    L(f"  표 {len(cap_order)}개 순서 {'OK' if tables_ok else 'FAIL'} · 그림 9개 {'OK' if figur_ok else 'FAIL'} · 참조 25개 {'OK' if ref_ok else 'CHECK'}")
    L(f"  쪽수: {pages if pages is not None else '미측정'} 쪽 (≤34 {'OK' if pages_ok else 'FAIL/OVER'})")
    L(f"  종합: {'PASS' if ok else 'CHECK — 위 항목 중 FAIL/OVER 확인'}")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    # keep a copy of this verifier in the bundle
    try:
        shutil.copyfile(Path(__file__), PKG / "verify_dss_submission.py")
    except Exception:
        pass
    print("\n".join(lines))


if __name__ == "__main__":
    main()
