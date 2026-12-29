#!/usr/bin/env python
"""Verify the Annals of Operations Research (ANOR) backup upload bundle in
`documents/anor-upload-20261230/` (open_pqc_transition_planner) — patched build of
2026-12-30 after the DSS desk reject (DECSUP-D-26-04715); the 2026-12-28 bundle is kept
as history. The bundle directory can be overridden with the env var ANOR_PKG.

This package is a BACKUP prepared after the DSS submission (DECSUP-D-26-04715).
It is not submitted from here. The manuscript applies the N1-N9 corrections from
`documents/dss_postsubmit_review_20261228.md` and converts citations to APA 7
author-date.

Checks:
  [1] SHA-256 of every scanned file
  [2] anonymity of the anonymized manuscript (md + every DOCX XML part + all core props)
  [3] cover-letter / title-page forbidden history strings (IJCIP, DSS, rejection, transfer, ...)
  [4] ANOR format (secondary records; Springer original unreachable, HTTP 503):
      abstract 150-250 words, keywords 4-6 (no "and"/"of"), no Highlights file
  [5] table numbering in order of appearance (1..16), captions, in-text references
  [6] figures 1..9 in order, embedded images identical to figures/ + source, captions,
      in-text references, alt text
  [7] author-date references: 28 entries (25 + 3 ANOR articles), alphabetical list, every entry cited,
      every author-date citation matched, no residual [n] numeric citations
  [8] title page items (full postal address, ORCID, e-mail, corresponding author,
      declarations, Data/Code availability, commit), Zenodo placeholder, branch
  [9] table numeric tokens vs the DSS manuscript: only the N1 correction tokens differ
      (removed 30.0%, added 46.9% and 42.9% in Table 16) -- no other table number changed
  [10] page count of manuscript_anor.docx measured with LibreOffice -> PDF (no ANOR page limit)
  [11] N1-N9 correction presence checks (old wrong strings absent, corrected strings present)

Writes documents/anor-upload-20261230/verify_anor_check.txt and copies this script into
the bundle as verify_anor_submission.py.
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
PKG = WORKSPACE / "documents" / os.environ.get("ANOR_PKG", "anor-upload-20261230")
OUT = PKG / "verify_anor_check.txt"
ORIG_MD = REPO / "paper" / "draft_en.md"            # IJCIP baseline (unchanged)
DSS_MD = WORKSPACE / "documents" / "dss-upload-20261228" / "manuscript_dss.md"

SCAN_FILES = [
    "manuscript_anor.md",
    "manuscript_anor.docx",
    "title_page_anor.md",
    "title_page_anor.docx",
    "cover_letter_anor.md",
    "cover_letter_anor.docx",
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
    ("Naebalsan", False), ("Gangseo", False), ("07645", False),
    ("Q-Migrate", False),
    ("Decision Support Systems", False), ("DSS", False), ("DECSUP", False),
    ("IJCIP", False), ("Elsevier", True),
]

# history traces that must be 0 in the cover letter, title page and highlights
HISTORY_FORBIDDEN = [
    ("IJCIP", False), ("International Journal of Critical Infrastructure Protection", False),
    ("Critical Infrastructure Protection", False), ("IJCIP-D-26-01459", False),
    ("DECSUP", False), ("Decision Support Systems", False), ("DSS", False),
    ("Elsevier", True),
    ("rejected", True), ("rejection", True), ("desk reject", True), ("desk-reject", True),
    ("previous submission", True), ("prior submission", True), ("previous journal", True),
    ("prior journal", True), ("transfer", True), ("resubmission", True), ("resubmit", True),
    ("Setola", False), ("editorialmanager", True), ("submit.elsevier.com", True),
    ("earlier journal", True), ("this journal", True),
]

# Author-date keys for the 28 reference entries, in the alphabetical order of the list.
# (reference prefix for matching, in-text key tokens, year token)
REFERENCE_KEYS = [
    ("Abreu", ["Abreu"], "2026"),
    ("Baradziej", ["Baradziej"], "2026"),
    ("Blanco", ["Blanco"], "2026"),
    ("Chen", ["Chen"], "2026"),
    ("EU NIS Cooperation Group", ["EU NIS Cooperation Group"], "2025"),
    ("Figueira", ["Figueira"], "2026"),
    ("Grigaliūnas", ["Grigaliūnas", "QARS"], "2025"),
    ("Gyawali", ["Gyawali"], "2026"),
    ("Hasan", ["Hasan"], "2024"),
    ("Ikwuogu", ["Ikwuogu"], "2026"),
    ("Loebenberger", ["Loebenberger"], "2025"),
    ("Malikova", ["Malikova"], "2026"),
    ("Ministry of Science and ICT", ["MSIT", "KISA"], "2026"),
    ("Mishra", ["Mishra"], "2026"),
    ("Mosca", ["Mosca"], "2018"),
    ("National Cyber Security Centre", ["NCSC"], "2025"),
    ("National Cybersecurity Center", ["NCCoE"], "2026"),
    ("National Institute of Standards", ["NIST"], "2026"),
    ("National Intelligence Service", ["NIS & NSRI", "NIS/NSRI"], "2026"),
    ("OWASP Foundation", ["OWASP Foundation"], "2024"),
    ("Phuong", ["Phuong"], "2026"),
    ("Quantum-Readiness Working Group", ["QRWG"], "2026a"),
    ("Quantum-Readiness Working Group", ["QRWG"], "2026b"),
    ("Republic of Korea", ["Republic of Korea"], "2026"),
    ("Roy", ["Roy"], "2026"),
    ("Shaw", ["Shaw"], "2026"),
    ("von Nethen", ["von Nethen"], "2024"),
    ("Wanko Naa", ["Wanko Naa"], "2026"),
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
    for tag in ("dc:title", "dc:creator", "cp:lastModifiedBy", "cp:keywords", "dc:description",
                "dc:subject", "cp:category", "dc:identifier", "dc:language",
                "cp:contentStatus", "cp:version"):
        m = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", raw, re.S)
        out[tag] = html.unescape(m.group(1)) if m else ""
    return out


def commit_ref() -> str:
    c = REPO / "paper" / "anor_submission" / "COMMIT.txt"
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
    return pages, str(pdf)


def table_tokens(text: str) -> Counter:
    toks: Counter = Counter()
    for l in text.splitlines():
        if l.strip().startswith("|") and not re.match(r"^\|[\s:\-|]+\|?$", l.strip()):
            for cell in l.strip().strip("|").split("|"):
                for t in re.findall(r"[−\-+]?\d+(?:[.,]\d+)*(?:%|×)?", cell):
                    toks[t] += 1
    return toks


def main() -> None:
    lines: list[str] = []
    L = lines.append
    L("verify_anor_check.txt — open_pqc_transition_planner ANOR 백업 패키지 (Annals of Operations Research, Springer)")
    L("  익명성·이력 금지 문자열·ANOR 규격(2차 기록)·표/그림/참조 정합·APA author-date 변환·N1–N9 정정·쪽수 실측 자동 검사")
    L("생성: 2026-12-30 08:xx KST (scripts/verify_anor_submission.py) — 2026-12-30 패치 빌드")
    L(f"대상 폴더: {PKG.relative_to(WORKSPACE).as_posix()}/")
    L("투고 아님 — DSS 제출(DECSUP-D-26-04715, 2026-12-30 데스크 리젝트) 후 ANOR 백업 패키지 재빌드")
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
    L("[2] 익명 원고(manuscript_anor) 식별 단서 검사 — 0건이어야 함")
    anon_files = ["manuscript_anor.md", "manuscript_anor.docx"]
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
    cp = core_props(PKG / "manuscript_anor.docx")
    core_ok = (cp["dc:creator"] == "" and cp["cp:lastModifiedBy"] == ""
               and cp["dc:title"] == "" and cp["cp:keywords"] == ""
               and cp["dc:description"] == "" and cp["dc:subject"] == ""
               and cp["cp:category"] == "" and cp["dc:identifier"] == ""
               and cp["cp:contentStatus"] == "" and cp["cp:version"] == "")
    L(f"  DOCX core props: title={cp['dc:title']!r}, author={cp['dc:creator']!r}, "
      f"last_modified_by={cp['cp:lastModifiedBy']!r}, keywords={cp['cp:keywords']!r}, "
      f"subject={cp['dc:subject']!r} — {'OK' if core_ok else 'FAIL'}")
    # title-page address must NOT be in the anonymized manuscript
    full_addr = "Naebalsan-dong, Gangseo-gu, Seoul 07645, Republic of Korea"
    L(f"  표지 전체 주소가 익명 원고에 없음: {'OK' if full_addr not in texts['manuscript_anor.md'] else 'FAIL'}")
    L(f"  => 익명성 금지 문자열 합계: {total_anon}건 + core props {'OK' if core_ok else 'FAIL'} — "
      f"{'PASS' if total_anon == 0 and core_ok else 'FAIL'}")
    L("")

    # ---------------- [3] history strings ----------------
    L("[3] 커버레터·표지의 이전 투고/리젝트/이관 흔적 검사 — 0건이어야 함")
    hist_files = ["cover_letter_anor.md", "cover_letter_anor.docx",
                  "title_page_anor.md", "title_page_anor.docx"]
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
    cl = texts["cover_letter_anor.md"]
    cl_low = cl.lower()
    why_ok = ("Annals of Operations Research" in cl and "computational studies" in cl_low
              and "operations research" in cl_low)
    sub_ok = ("subscription (non-open-access)" in cl_low and "no article publishing charge" in cl_low
              and "apc" in cl_low)
    L(f"  커버레터 'why ANOR' (journal name + OR scope + computational studies): {'OK' if why_ok else 'FAIL'}")
    L(f"  커버레터 구독형(non-OA)·APC 없음 명시: {'OK' if sub_ok else 'FAIL'}")
    L(f"  => 이전 이력 금지 문자열 합계: {total_hist}건 — {'PASS' if total_hist == 0 else 'FAIL'}")
    L(f"  참고: manuscript_anor.md의 'rejected' {texts['manuscript_anor.md'].lower().count('rejected')}건은 H2/H4/H6 가설 판정 문구(연구 결과) — 이력 아님")
    L("")

    # ---------------- [4] ANOR format ----------------
    doc = Document(str(PKG / "manuscript_anor.docx"))
    paras = [p.text for p in doc.paragraphs]
    md = (PKG / "manuscript_anor.md").read_text(encoding="utf-8")
    tbltext = "\n".join(c.text for t in doc.tables for r in t.rows for c in r.cells)

    abs_i = paras.index("Abstract")
    abstract = paras[abs_i + 1]
    kw_line = next(p for p in paras if p.startswith("Keywords:"))
    kws = [k.strip() for k in kw_line.split("Keywords:", 1)[1].split(";") if k.strip()]
    ref_i = paras.index("References")
    pre_ref = "\n".join(paras[:ref_i])
    w_par, w_tbl = len(pre_ref.split()), len(tbltext.split())

    L("[4] ANOR 규격 검사 — Springer 원문 재확인 불가(HTTP 503, 2026-12-28 08:1x KST)")
    L("  기준: documents/q1_q2_path_pqc_planner_20261228.md §B 07:56~08:15 확인값 (journalcompass 등 출판사 페이지 추출본·OpenAlex 교차)")
    L("        + 2차 확인(scispace 템플릿 2026-07-30: abstract 150–250, keywords 4–6, APA 7; journalsworld 2026-11-02: article types, editable source, ORCID, data availability statement, AI use in Methods)")
    L("  기사 유형: full-length research article / reports on computational studies (스콥 문장; 별도 제출 유형 코드는 미확인)")
    L("  참조 스타일: APA 7 author–date — 본 원고 author–date 전환 완료")
    L("  이중 익명: 확인값 = 이중 익명(별도 title page) — 원고·표지 분리 구성")
    L("  쪽수·분량: 한도 없음(확인값) · Highlights: Elsevier 제도 — Springer ANOR 요구 기록 없음(원문 미확인, 패키지에 미포함)")
    L("  Data availability: Springer Nature research data policy — 원고 Declarations·표지에 statement 포함(2차 출처)")
    L(f"  제목 = {paras[0]}")
    ab_n = len(abstract.split())
    L(f"  초록 단어 수: {ab_n} (ANOR 150–250) — {'OK' if 150 <= ab_n <= 250 else 'FAIL'}")
    L(f"  키워드 수: {len(kws)} (ANOR 4–6, ≥4 확인값) — {'OK' if 4 <= len(kws) <= 6 else 'FAIL'}")
    for i, k in enumerate(kws, 1):
        bad = bool(re.search(r"\b(and|of)\b", k, re.I))
        L(f"    {i}. {k}" + ("  [FAIL: contains and/of]" if bad else ""))
    kw_ok = all(not re.search(r"\b(and|of)\b", k, re.I) for k in kws) and 4 <= len(kws) <= 6
    no_hl_ok = "Highlights" not in md and not (PKG / "highlights_anor.docx").exists()
    L(f"  원고·번들에 Highlights 없음 (ANOR에 Highlights 요구 기록 없음): {'OK' if no_hl_ok else 'CHECK'}")
    L(f"  본문 단어 수: {w_par + w_tbl:,} (문단 {w_par:,} + 표 {w_tbl:,}; 참고문헌 제외) — ANOR 한도 없음")
    from docx.enum.text import WD_LINE_SPACING
    normal = doc.styles["Normal"]
    ls = normal.paragraph_format.line_spacing_rule
    L(f"  레이아웃: Normal {normal.font.name} {normal.font.size.pt if normal.font.size else '?'} pt · "
      f"line_spacing={ls} (DOUBLE={WD_LINE_SPACING.DOUBLE}) · margins(cm)="
      f"{[round(Emu(getattr(doc.sections[0], s)).cm, 2) for s in ('left_margin','right_margin','top_margin','bottom_margin')]} · "
      f"page={round(Emu(doc.sections[0].page_width).cm,1)}×{round(Emu(doc.sections[0].page_height).cm,1)} cm")
    L("  (레이아웃은 DSS 패키지 레이아웃 재사용 — ANOR 원문 503으로 전용 규격 미확인; A4 1인치 여백 TNR 11.5pt double)")
    L(f"  'Submission note' 메타 문단 없음: {'OK' if 'Submission note' not in md else 'FAIL'}")
    L("")

    # ---------------- [5] tables ----------------
    md_lines = md.splitlines()
    cap_order = []
    for l in md_lines:
        m = re.match(r"^\*\*Table ([0-9]+)[.\s]", l)
        if m:
            cap_order.append(int(m.group(1)))
    cap_nums_doc = [int(m.group(1)) for p in paras if (m := re.match(r"^Table (\d+)(?:\.|\s\()", p))]
    refs = [int(x) for x in re.findall(r"Table (\d+)", "\n".join(md_lines))]
    refs_set = set(refs)
    first_mentions = []
    for l in md_lines:
        if l.startswith("**Table ") or l.startswith("!["):
            continue
        for x in re.findall(r"Table (\d+)", l):
            if int(x) not in first_mentions:
                first_mentions.append(int(x))
    missing_mentions = sorted(set(cap_order) - set(first_mentions))
    tables_ok = (cap_order == list(range(1, len(cap_order) + 1)) and len(doc.tables) == len(cap_order)
                 and cap_nums_doc == cap_order and refs_set <= set(cap_order)
                 and not missing_mentions and first_mentions == list(range(1, len(cap_order) + 1)))
    L("[5] 표 번호(등장 순서) 검증 — Table 1..N 연속·캡션·본문 참조")
    L(f"  마크다운 표 캡션 순서: {cap_order} ({len(cap_order)}개)")
    L(f"  DOCX 표 개체 수: {len(doc.tables)} · DOCX 캡션 순서: {cap_nums_doc}")
    L(f"  본문 Table 참조 번호 집합: {sorted(refs_set)}; 캡션에 없는 참조: {sorted(refs_set - set(cap_order)) or '없음'}")
    L(f"  본문 첫 언급 순서(캡션·그림 앵커 제외): {first_mentions}")
    L(f"  본문 미언급 표: {missing_mentions or '없음'}")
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

    # ---------------- [7] author-date references ----------------
    body, refsec = md.split("## References", 1)
    ref_blocks = [b.strip() for b in re.split(r"\n\s*\n", refsec.strip()) if b.strip()]
    ref_blocks = [b.replace("\n", " ") for b in ref_blocks if not b.startswith("Sources were compiled")]
    ref_entries_doc = [p for p in paras[ref_i + 1:] if p.strip() and not p.startswith("Sources were compiled")]
    n_ref = len(REFERENCE_KEYS)
    L(f"[7] 참고문헌 author–date(APA 7) 정합성 — {n_ref}개·알파벳 목록·인용↔참조 매칭")
    L(f"  참고문헌 항목: md {len(ref_blocks)}개 · DOCX {len(ref_entries_doc)}개")
    alpha_ok = ref_blocks == sorted(ref_blocks, key=str.casefold)
    L(f"  알파벳 순서(목록 전체 문자열 기준): {'OK' if alpha_ok else 'FAIL'}")
    prefix_ok = True
    for i, (prefix, _, _) in enumerate(REFERENCE_KEYS):
        if i < len(ref_blocks) and not ref_blocks[i].startswith(prefix):
            prefix_ok = False
            L(f"  [순서 불일치] #{i+1}: 기대 '{prefix}' ≠ '{ref_blocks[i][:50]}'")
    L(f"  {n_ref}항목 머리말(expected author) 순서: {'OK' if prefix_ok else 'FAIL'}")
    bracket_ok = True
    for b in ref_blocks:
        if re.match(r"^\[\d+\]", b):
            bracket_ok = False
    L(f"  목록에 [n] 번호제 잔존 없음: {'OK' if bracket_ok else 'FAIL'}")

    # residual numeric citations in the body (ignore CI brackets such as [0.503, 0.520])
    residual = []
    for m in re.finditer(r"\[[0-9][0-9,\s–\-−]*\]", body):
        s = m.group(0)
        if re.search(r"\d\s*,\s*\d*\.|\d\.\d", s):
            continue
        if s in ("[0,1]",):
            continue
        residual.append(s)
    L(f"  본문에 남은 [n] 번호제 인용: {len(residual)}건 {residual[:10] if residual else ''}")

    cited_counts = []
    unmatched_cites = []
    for (prefix, keys, year) in REFERENCE_KEYS:
        pat = re.compile(
            r"(?:" + "|".join(re.escape(k) for k in keys) + r")"
            r"(?:\s+et\s+al\.)?(?:\s*&\s*[A-Za-zĀ-ž'\-]+)?\s*,?\s*\(?" + re.escape(year) + r"\)?"
        )
        hits = pat.findall(body)
        cited_counts.append(len(hits))
    for (prefix, keys, year), n in zip(REFERENCE_KEYS, cited_counts):
        L(f"  {prefix:<38} {year:>6}  본문 인용 {n:>2}회")
    # additional author-date-like tokens not covered: search "Name (YYYY)" / "Name, YYYY" patterns roughly
    covered_keys = "|".join(re.escape(k) for _, keys, _ in REFERENCE_KEYS for k in keys)
    extra = []
    for m in re.finditer(r"([A-Z][A-Za-zĀ-ž'\-]{2,}(?:\s+(?:et al\.|&\s+[A-Z][A-Za-zĀ-ž'\-]+))?)[ ,]*\(?((?:19|20)\d{2}[ab]?)\)?", body):
        name = m.group(1)
        if body[m.end(): m.end() + 1] == "-":   # publication date like (2026-11-16), not a citation
            continue
        window = body[max(0, m.start() - 45): m.end() + 5]
        if not re.search(covered_keys, name) and not re.search(covered_keys, window):
            extra.append(m.group(0))
    L(f"  참조 목록에 없는 author–date 인용 흔적: {len(extra)}건 {sorted(set(extra))[:15] if extra else ''}")
    uncited = [prefix for (prefix, _, _), n in zip(REFERENCE_KEYS, cited_counts) if n == 0]
    ref_ok = (len(ref_blocks) == n_ref and len(ref_entries_doc) == n_ref and alpha_ok and prefix_ok
              and bracket_ok and not residual and not uncited and len(extra) == 0)
    L(f"  인용된 참조: {sum(1 for n in cited_counts if n > 0)}/{n_ref} · 미인용: {uncited or '없음'} · "
      f"총 인용 매칭 {sum(cited_counts)}회")
    L(f"  참조 검증: {'PASS' if ref_ok else 'CHECK'}")
    L("")

    # ---------------- [8] title page + data availability ----------------
    tp = texts["title_page_anor.md"]
    c_expected = commit_ref()
    placeholders = "[ZENODO DOI — to be minted at camera-ready]"
    checks = {
        "제목 일치(title_page)": paras[0] in tp,
        "저자 Jongjae Lee (title_page)": "Jongjae Lee" in tp,
        "소속 Independent Researcher": "Independent Researcher" in tp,
        "전체 우편 주소(우편번호 포함)": full_addr in tp,
        "교신저자 전체 주소": f"**Corresponding author:** Jongjae Lee, Independent Researcher, {full_addr}" in tp,
        "ORCID": "0009-0001-2693-1482" in tp,
        "이메일 privat@naver.com": "privat@naver.com" in tp,
        "기사 유형(computational study)": "Article type" in tp and "computational study" in tp,
        "감사(Acknowledgments)": "## Acknowledgments" in tp,
        "이해관계(competing interests)": "competing interests" in tp.lower(),
        "연구비(Funding)": "## Funding" in tp,
        "CRediT": "CRediT" in tp,
        "Data availability(표지)": "## Data availability" in tp,
        "Code availability(표지)": "## Code availability" in tp,
        "AI 고지(표지)": "Declaration of generative AI" in tp,
        "Zenodo 자리표시자(원고)": placeholders in re.sub(r"\s+", " ", md),
        "Zenodo 자리표시자(표지)": placeholders in re.sub(r"\s+", " ", tp),
        "Zenodo 자리표시자(표지 DOCX)": "ZENODO DOI" in texts["title_page_anor.docx"],
        "GitHub URL(표지)": "https://github.com/leeyonsei78/open_pqc_transition_planner" in tp,
        "브랜치 paper/anor-submission(표지)": "paper/anor-submission" in tp,
        "커밋 해시(표지)": bool(c_expected) and c_expected in tp,
        "GitHub URL(커버레터)": "https://github.com/leeyonsei78/open_pqc_transition_planner" in cl,
        "브랜치 paper/anor-submission(커버레터)": "paper/anor-submission" in cl,
        "커밋 해시(커버레터)": bool(c_expected) and c_expected in cl,
        "익명 원고에 GitHub URL 없음": "github.com" not in md.lower(),
        "익명 원고에 GitHub 핸들 없음": "leeyonsei" not in md.lower(),
        "AI 고지 절(원고 말미, References 앞)": "Declaration of generative AI and AI-assisted technologies" in pre_ref,
        "원고 Data availability 절": "Data availability" in pre_ref and "withheld" in pre_ref,
    }
    L("[8] 표지·Data availability·커밋 참조 검사")
    for k, v in checks.items():
        L(f"  {'OK  ' if v else 'FAIL'} {k}")
    L(f"  (기대 커밋: {c_expected or '없음'})")
    L("")

    # ---------------- [9] unchanged table numbers (N1 corrections allowed) ----------------
    L("[9] 표 데이터 수치 토큰 검사 — DSS 제출본 대비 정정분(N1: Table 16 H3행)만 차이")
    ALLOWED_REMOVED = {"30.0%": 1}
    ALLOWED_ADDED = {"46.9%": 1, "42.9%": 1,
                      "22,880": 1, "13,444": 1, "28,754": 1, "20,397": 1}  # W1: Table 12 exact-MILP two-seed ranges
    if DSS_MD.is_file():
        dss_tokens = table_tokens(DSS_MD.read_text(encoding="utf-8"))
        new_tokens = table_tokens(md)
        removed = dss_tokens - new_tokens
        added = new_tokens - dss_tokens
        L(f"  표 셀 수치 토큰: DSS {sum(dss_tokens.values())}개 / ANOR {sum(new_tokens.values())}개")
        L(f"  DSS에만 있어 제거된 토큰: {dict(removed) or '없음'} (허용: {ALLOWED_REMOVED})")
        L(f"  ANOR에만 있어 추가된 토큰: {dict(added) or '없음'} (허용: {ALLOWED_ADDED})")
        nums_ok = (dict(removed) == ALLOWED_REMOVED and dict(added) == ALLOWED_ADDED)
        L(f"  표 수치 토큰 = DSS와 동일(정정 토큰 제외): {'PASS' if nums_ok else 'CHECK'}")
    else:
        nums_ok = True
        L("  DSS 원고 파일 없음 — 검사 생략")
    L("")

    # ---------------- [11-N] N1-N9 correction presence ----------------
    L("[10] N1–N9 정정 반영 확인 (DSS 검토 보고서 2026-12-28)")
    n_checks = {
        "N1 old '30.0% (median 26.9%; 19–43% by archetype)' gone": "19–43% by archetype" not in md,
        "N1 '46.9%' present (mean no_hybrid)": "46.9%" in md,
        "N1 '42.9%' present (median no_hybrid)": "42.9%" in md,
        "N1 two-seed decomposition 30.0% kept as separate source": "30.0%" in md and "two-seed re-solved" in md,
        "N2 old 'RHEY +24–78% vs. Full' gone": "RHEY +24–78% vs. Full" not in md,
        "N2 '64–130%' and '39–57%' present": "64–130%" in md and "39–57%" in md,
        "N3 old 'approaches 1 from' gone": "approaches 1 from" not in md,
        "N3 blocking example 'ratio 0.02' present": "ratio 0.02" in md and "W = 100" in md,
        "N4 old '6–9 points' gone": "6–9 points" not in md,
        "N4 '3–7 points' + '0.029–0.073' present": "3–7 points" in md and "0.029–0.073" in md,
        "N5 old '0.2–4.0%' gone": "0.2–4.0%" not in md,
        "N5 'at most 7.7%' / '7.7% (insurer' present": "7.7%" in md and "0.3% fintech" in md,
        "N6 old 'hence identical numbers' gone": "hence identical numbers" not in md,
        "N6 'at most 0.2 point' present": "at most 0.2 point" in md,
        "N7 'six constraint ablations' gone (abstract, C4, cover letter)": (
            "six constraint ablations" not in md and "six constraint ablations" not in cl),
        "N7 'five constraint ablations' present (abstract + C4)": md.count("five constraint ablations") >= 2,
        "N8 old '0.43–0.69' gone": "0.43–0.69" not in md,
        "N8 '0.48–0.69' present": "0.48–0.69" in md,
        "N9 manuscript: NIS/NSRI press release only": "NIS/NSRI guidebook was checked through" in md and "MSIT/KISA draft guide" in md,
        "N9 cover letter: NIS/NSRI press release only": "NIS/NSRI guidebook is cited from its press release only" in cl,
        "W5 'Q-Migrate' removed from manuscript (3 mentions)": "Q-Migrate" not in md,
        "W6 Table 4 & Table 16 cited in text": all(x in first_mentions for x in (4, 16)),
        "W9 'We do.' gone": "We do." not in md,
        "W9 'Table-level review' gone": "Table-level review" not in md,
        "W9 abbreviations defined (HNDL, CRQC, CDXA, QARS, FTE)": (
            "harvest-now-decrypt-later (HNDL)" in md and "cryptographically" in md
            and "CycloneDX Attestations (CDXA)" in md and "Quantum-Adjusted Risk Score (QARS" in md
            and "full-time-equivalent (FTE)" in md),
        "W10 holdout 'archetype median' stated": "archetype median" in md,
        "W10 variance budget ≤0.4%": "budget level (≤ 0.4%)" in md,
        "W10 E7 ratio-of-means / per-instance ratio note": "ratio of means" in md and "12.9%" in md,
        "§1.3 DSS scope wording gone": ("decision support systems (DSS)" not in md.lower()
                                        and "four elements of the decision support artifact" in md),
        "W1 Table 12 exact-MILP two-seed ranges present": (
            "22,713–22,880" in md and "12,613–13,444" in md
            and "28,754–28,789" in md and "20,219–20,397" in md),
        "W2 title page date 30 December 2026": "30 December 2026" in tp,
        "W2 cover letter date 30 December 2026": "30 December 2026" in texts["cover_letter_anor.md"],
        "W3 old 'at most 4–6%' gone": "at most 4–6%" not in md,
        "W3 hybrid-sweep RHEY +3.3% to +8.9% present": (
            "+3.3% to +8.9%" in md and "bank +6.5%, insurer +4.9%" in md),
        "W4 old 'six Phase 1 ablation arms' gone": "six Phase 1 ablation arms" not in md,
        "W4 'five constraint ablations plus MILP-Full' present": (
            "five constraint ablations plus MILP-Full" in md and "the six Phase 1 arms" in md),
        "R-F1 ANOR articles cited (Abreu & Prata 2026; Blanco et al. 2026; Chen et al. 2026)": (
            "Abreu & Prata (2026)" in md and "Blanco et al. (2026)" in md and "Chen et al. (2026)" in md
            and "10.1007/s10479-025-07010-y" in md and "10.1007/s10479-026-07314-7" in md
            and "10.1007/s10479-026-07087-z" in md),
    }
    for k, v in n_checks.items():
        L(f"  {'OK  ' if v else 'FAIL'} {k}")
    n_ok = all(n_checks.values())
    L("")

    # ---------------- [11] page count ----------------
    L("[11] 쪽수 실측 — LibreOffice PDF 변환 (Word 실측 아님; ANOR 쪽수 한도 없음)")
    pages, pdf = (None, "")
    with tempfile.TemporaryDirectory(prefix="anor_verify_") as td:
        pages, pdf = measure_pages(PKG / "manuscript_anor.docx", Path(td))
        if pages is not None:
            try:
                shutil.copyfile(pdf, PKG / "manuscript_anor_libreoffice.pdf")
            except Exception:
                pass
    if pages is None:
        L(f"  쪽수 측정 실패: {pdf}")
        pages_ok = False
    else:
        pages_ok = True  # informational only: ANOR has no page limit (the DSS 34-page cap does not apply)
        L(f"  manuscript_anor.docx → PDF 쪽수 = {pages} 쪽 (ANOR 쪽수 한도 없음 — 측정값 기록용)")
        L(f"  참고: DSS 34쪽 상한은 ANOR에 적용되지 않음 {'(≤34)' if pages <= 34 else '(DSS 상한 34쪽 초과 — 무관)'}")
        L("  전제: A4, 1인치 여백, Times New Roman 11.5 pt 본문 double spacing, 제목·표/그림 캡션 10 pt single, 표 8.5 pt single")
        L("  ※ Word가 아닌 LibreOffice 25.8.7.3 레이아웃(Liberation Serif 메트릭 호환 대체) — Word에서 1~2쪽 차이 가능")
    L("")

    # ---------------- [12] prior-journal trace scan of the whole bundle ----------------
    L("[12] 번들 전체 파일 이전 저널·흔적 문자열 스캔 — DOCX 전 XML 파트·PDF 텍스트·MD·그림 파일명 (내부 메모 제외)")
    TRACE_TOKENS = [("DSS", False), ("Decision Support Systems", True), ("IJCIP", True),
                    ("DECSUP", True), ("Elsevier", True), ("ScienceDirect", True),
                    ("Highlights", False)]
    skip_internal = {"verify_anor_check.txt", "verify_anor_submission.py", "README.md"}
    scan_files = []
    for p in sorted(PKG.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(PKG).as_posix()
        if rel in skip_internal:
            continue
        scan_files.append((rel, p))
    bundle_text: dict[str, str] = {}
    for rel, p in scan_files:
        if rel.endswith(".docx"):
            bundle_text[rel] = docx_text(p)
        elif rel.endswith(".pdf"):
            try:
                import fitz  # type: ignore
                with fitz.open(str(p)) as d:
                    bundle_text[rel] = "\n".join(page.get_text() for page in d)
            except Exception as exc:  # pragma: no cover
                bundle_text[rel] = ""
                L(f"  PDF 텍스트 추출 실패 {rel}: {exc}")
        elif rel.endswith(".png"):
            bundle_text[rel] = ""      # scanned by file name only
        else:
            bundle_text[rel] = p.read_text(encoding="utf-8", errors="ignore")
    names_blob = "\n".join(rel for rel, _ in scan_files)
    trace_total = 0
    for tok, ci in TRACE_TOKENS:
        hits = []
        for rel, _ in scan_files:
            hay = names_blob if rel.endswith(".png") else bundle_text[rel]
            hay = hay.lower() if ci else hay
            needle = tok.lower() if ci else tok
            c = hay.count(needle)
            if c:
                hits.append(f"{rel}×{c}")
        trace_total += sum(int(h.rsplit("×", 1)[-1]) for h in hits)
        L(f"  {tok:<28} {'CI ' if ci else '   '}{len(hits):>3}개 파일  {'; '.join(hits)}")
    trace_ok = trace_total == 0
    L(f"  스캔 파일 {len(scan_files)}개: " + ", ".join(rel for rel, _ in scan_files))
    L(f"  => 이전 저널·흔적 문자열: {trace_total}건 — {'PASS' if trace_ok else 'FAIL'}")
    L("")

    # ---------------- [13] verdict ----------------
    ok = (total_anon == 0 and core_ok and total_hist == 0 and why_ok and sub_ok
          and 150 <= ab_n <= 250 and kw_ok and no_hl_ok and tables_ok and figur_ok
          and ref_ok and all(checks.values()) and nums_ok and n_ok and pages_ok and trace_ok)
    L("[13] 종합")
    L(f"  익명성: {total_anon}건, core props {'OK' if core_ok else 'FAIL'}")
    L(f"  이력 금지 문자열(커버레터·표지): {total_hist}건")
    L(f"  초록 {ab_n}단어 / 키워드 {len(kws)}개 / Highlights 미포함")
    L(f"  표 {len(cap_order)}개 {'OK' if tables_ok else 'FAIL'} · 그림 9개 {'OK' if figur_ok else 'FAIL'} · 참조 {n_ref}개 {'OK' if ref_ok else 'CHECK'}")
    L(f"  N1–N9·W 정정 확인: {'OK' if n_ok else 'FAIL'} · 표 수치 토큰(정정분 제외): {'OK' if nums_ok else 'CHECK'}")
    L(f"  묶음 전체 이전 저널 문자열(DSS/IJCIP/DECSUP/Elsevier 등): {trace_total}건 {'OK' if trace_ok else 'FAIL'}")
    L(f"  쪽수: {pages if pages is not None else '미측정'} 쪽")
    L(f"  종합: {'PASS' if ok else 'CHECK — 위 항목 중 FAIL/CHECK 확인'}")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        shutil.copyfile(Path(__file__), PKG / "verify_anor_submission.py")
    except Exception:
        pass
    print("\n".join(lines))


if __name__ == "__main__":
    main()
