#!/usr/bin/env python3
"""Render D1..D7 Markdown deliverables into selectable-text PDFs with embedded diagrams and build final submission ZIP."""

import pathlib
import re
import shutil
import zipfile

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent
PKG_DIR = ROOT / "dist" / "CECI_Submission_Package"
SUBMISSIONS_DIR = ROOT / "submissions"
ZIP_PATH = ROOT / "dist" / "SINKAR_ASHUTOSH_SolutionArchitect_CECI_THA.zip"


def xml_escape(text: str) -> str:
    # Protect inline code spans first so *, **, <, > inside code don't interfere with bold/italic regexes
    code_spans = []
    def _save_code(m):
        code_spans.append(m.group(1))
        return f"@@CODE{len(code_spans)-1}@@"

    text = re.sub(r"`([^`]+)`", _save_code, text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\w)\*(?!\s)([^*\n]+?)(?<!\s)\*(?!\w)", r"<i>\1</i>", text)
    for idx, code in enumerate(code_spans):
        safe_code = code.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        text = text.replace(f"@@CODE{idx}@@", f"<font name='Courier' size='8.5'>{safe_code}</font>")
    return text


def build_styles():
    base = getSampleStyleSheet()
    return {
        "h1": ParagraphStyle("H1", parent=base["Heading1"], fontSize=16, leading=20, textColor=colors.HexColor("#1E3A8A"), spaceAfter=6),
        "h2": ParagraphStyle("H2", parent=base["Heading2"], fontSize=12.5, leading=16, textColor=colors.HexColor("#1E40AF"), spaceBefore=10, spaceAfter=4),
        "h3": ParagraphStyle("H3", parent=base["Heading3"], fontSize=10.5, leading=14, textColor=colors.HexColor("#0F172A"), spaceBefore=8, spaceAfter=3),
        "body": ParagraphStyle("Body", parent=base["BodyText"], fontSize=9.2, leading=13, textColor=colors.HexColor("#111827"), spaceAfter=4),
        "bullet": ParagraphStyle("Bullet", parent=base["BodyText"], fontSize=9.0, leading=12.5, leftIndent=12, firstLineIndent=-8, textColor=colors.HexColor("#111827"), spaceAfter=2.5),
        "cell": ParagraphStyle("Cell", parent=base["BodyText"], fontSize=7.8, leading=10.2, textColor=colors.HexColor("#111827")),
        "cell_hdr": ParagraphStyle("CellHdr", parent=base["BodyText"], fontSize=8.0, leading=10.5, textColor=colors.white),
        "code": ParagraphStyle("Code", fontName="Courier", fontSize=7.5, leading=9.5, backColor=colors.HexColor("#F8FAFC"), leftIndent=6, rightIndent=6, spaceBefore=4, spaceAfter=6),
    }


def flush_table(table_lines, story, styles, avail_w):
    rows = []
    for ln in table_lines:
        parts = [c.strip() for c in ln.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-+:?", p or "-") for p in parts):
            continue
        rows.append(parts)
    if not rows:
        return
    ncols = max(len(r) for r in rows)
    norm_rows = []
    for r_idx, r in enumerate(rows):
        padded = r + [""] * (ncols - len(r))
        st = styles["cell_hdr"] if r_idx == 0 else styles["cell"]
        norm_rows.append([Paragraph(xml_escape(c), st) for c in padded])

    col_w = avail_w / ncols
    tbl = Table(norm_rows, colWidths=[col_w] * ncols, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(tbl)
    story.append(Spacer(1, 5))


RUBRIC_SPAN_RE = re.compile(
    r"`?(?:APP|BIZ|INT|SEC|INF|DAT)-(?:B|S|G)\d+`?(?:\s*[–-]\s*`?(?:APP|BIZ|INT|SEC|INF|DAT)-(?:B|S|G)\d+`?)?"
)


def clean_line_for_pdf(ln: str) -> str | None:
    """Strip internal ArchEval rubric coverage lines and codes from rendered PDFs while preserving .md SSOT."""
    if re.match(r"^\s*-\s+\*\*(?:Primary\s+)?Rubric Coverage:\*\*", ln):
        return None
    if not RUBRIC_SPAN_RE.search(ln):
        return ln

    lead_len = len(ln) - len(ln.lstrip(" "))
    lead = ln[:lead_len]
    body = RUBRIC_SPAN_RE.sub("", ln[lead_len:])
    for _ in range(4):
        body = re.sub(r"\(\s*[,;/]\s*", "(", body)
        body = re.sub(r"\s*[,;/]\s*\)", ")", body)
        body = re.sub(r"\(\s+", "(", body)
        body = re.sub(r"\s+\)", ")", body)
        body = re.sub(r",\s*,+", ",", body)
        body = re.sub(r"\(\s*\)", "", body)
    body = re.sub(r"\s{2,}", " ", body).rstrip()
    body = re.sub(r"\s+([:;.,!?])", r"\1", body)
    body = re.sub(r"\s+\|", " |", body)
    body = re.sub(r"\|\s+\|", "| |", body)
    return f"{lead}{body}"


def md_to_pdf(md_path: pathlib.Path, out_pdf: pathlib.Path):
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    styles = build_styles()
    doc = SimpleDocTemplate(
        str(out_pdf),
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=md_path.stem,
    )
    avail_w = A4[0] - 30 * mm
    story = []
    raw_lines = md_path.read_text().splitlines()
    lines = [c for ln in raw_lines if (c := clean_line_for_pdf(ln)) is not None]

    i = 0
    in_code = False
    code_buf = []
    table_buf = []

    while i < len(lines):
        ln = lines[i]
        stripped = ln.strip()

        if stripped.startswith("```"):
            if table_buf:
                flush_table(table_buf, story, styles, avail_w)
                table_buf = []
            if in_code:
                story.append(Preformatted("\n".join(code_buf), styles["code"]))
                code_buf = []
                in_code = False
            else:
                in_code = True
            i += 1
            continue

        if in_code:
            code_buf.append(ln)
            i += 1
            continue

        if stripped.startswith("|") and "|" in stripped[1:]:
            table_buf.append(ln)
            i += 1
            continue
        elif table_buf:
            flush_table(table_buf, story, styles, avail_w)
            table_buf = []

        # Image embed ![alt](path)
        m_img = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", stripped)
        if m_img:
            img_rel = m_img.group(2)
            img_path = (md_path.parent / img_rel).resolve()
            if img_path.exists():
                im = Image(str(img_path))
                iw, ih = im.imageWidth, im.imageHeight
                scale = min(avail_w / iw, (185 * mm) / ih)
                im.drawWidth = iw * scale
                im.drawHeight = ih * scale
                story.append(im)
                story.append(Spacer(1, 5))
            i += 1
            continue

        if not stripped or stripped == "---":
            i += 1
            continue

        if stripped.startswith("# "):
            story.append(Paragraph(xml_escape(stripped[2:]), styles["h1"]))
        elif stripped.startswith("## "):
            story.append(Paragraph(xml_escape(stripped[3:]), styles["h2"]))
        elif stripped.startswith("### ") or stripped.startswith("#### "):
            txt = stripped.lstrip("# ").strip()
            story.append(Paragraph(xml_escape(txt), styles["h3"]))
        elif re.match(r"^[-*]\s+", stripped) or re.match(r"^\d+\.\s+", stripped):
            bullet_txt = re.sub(r"^[-*]\s+", "• ", stripped)
            story.append(Paragraph(xml_escape(bullet_txt), styles["bullet"]))
        elif stripped.startswith(">"):
            story.append(Paragraph(xml_escape(stripped.lstrip("> ").strip()), styles["body"]))
        else:
            story.append(Paragraph(xml_escape(stripped), styles["body"]))

        i += 1

    if table_buf:
        flush_table(table_buf, story, styles, avail_w)
    if code_buf:
        story.append(Preformatted("\n".join(code_buf), styles["code"]))

    doc.build(story)


def main():
    if PKG_DIR.exists():
        shutil.rmtree(PKG_DIR)
    PKG_DIR.mkdir(parents=True)

    mappings = [
        ("docs/D1_ArchitectureOverview/D1_ArchitectureOverview.md", "D1_ArchitectureOverview/D1_ArchitectureOverview.pdf"),
        ("docs/D2_IntegrationBlueprint/D2_IntegrationBlueprint.md", "D2_IntegrationBlueprint/D2_IntegrationBlueprint.pdf"),
        ("docs/D3_SecurityArchitecture/D3_SecurityArchitecture.md", "D3_SecurityArchitecture/D3_SecurityArchitecture.pdf"),
        ("docs/D4_InfrastructureDesign/D4_InfrastructureDesign.md", "D4_InfrastructureDesign/D4_InfrastructureDesign.pdf"),
        ("docs/D5_DataArchitecture/D5_DataArchitecture.md", "D5_DataArchitecture/D5_DataArchitecture.pdf"),
        ("docs/D7_AIJournal/D7_AIWorkingJournal.md", "D7_AIJournal/D7_AIWorkingJournal.pdf"),
    ]
    for adr in sorted((ROOT / "docs/D6_ADRs").glob("ADR-*.md")):
        mappings.append((f"docs/D6_ADRs/{adr.name}", f"D6_ADRs/{adr.stem}.pdf"))

    for src_rel, dst_rel in mappings:
        md_to_pdf(ROOT / src_rel, PKG_DIR / dst_rel)
        print(f"Rendered PDF: {dst_rel}")

    shutil.copy2(ROOT / "docs/D4_InfrastructureDesign/finops_model.xlsx", PKG_DIR / "D4_InfrastructureDesign/finops_model.xlsx")
    shutil.copy2(ROOT / "docs/D5_DataArchitecture/nfr_data_traceability.xlsx", PKG_DIR / "D5_DataArchitecture/nfr_data_traceability.xlsx")
    shutil.copy2(ROOT / "README.txt", PKG_DIR / "README.txt")

    if SUBMISSIONS_DIR.exists():
        shutil.rmtree(SUBMISSIONS_DIR)
    shutil.copytree(PKG_DIR, SUBMISSIONS_DIR)
    print(f"Synced submissions folder: {SUBMISSIONS_DIR.relative_to(ROOT)}/")

    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(PKG_DIR.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(PKG_DIR))
    print(f"Built submission ZIP: {ZIP_PATH.relative_to(ROOT)} ({ZIP_PATH.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
