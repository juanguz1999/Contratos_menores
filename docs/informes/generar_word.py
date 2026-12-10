"""Convierte la documentación de arquitectura en el informe Word solicitado."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION_START
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
PARTS = ROOT / "arquitectura"
DIAGRAMS = Path(__file__).resolve().parent / "diagramas"
OUTPUT = Path(__file__).resolve().parent / "Informe_Arquitectura_Contratos_Menores.docx"


def field(paragraph, instruction: str) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    code = OxmlElement("w:instrText")
    code.set(qn("xml:space"), "preserve")
    code.text = instruction
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for element in (begin, code, separate, end):
        run._r.append(element)


def inline(paragraph, text: str) -> None:
    text = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", text)
    text = text.replace("**", "")
    for segment in re.split(r"(`[^`]+`)", text):
        if not segment:
            continue
        run = paragraph.add_run(segment.strip("`") if segment.startswith("`") else segment)
        if segment.startswith("`"):
            run.font.name = "Consolas"
            run.font.size = Pt(8)


def shade(cell) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    color = OxmlElement("w:shd")
    color.set(qn("w:fill"), "DDE9F0")
    tc_pr.append(color)


def table(doc, raw_lines: list[str]) -> None:
    rows = [line.strip().strip("|") for line in raw_lines]
    parsed = [[x.strip().replace("\\|", "|") for x in re.split(r"(?<!\\)\|", row)] for row in rows]
    parsed = [row for row in parsed if not all(re.fullmatch(r"[-: ]+", x or "") for x in row)]
    if not parsed:
        return
    count = max(len(row) for row in parsed)
    wide = count >= 6
    if wide:
        section = doc.add_section(WD_SECTION_START.NEW_PAGE)
        section.orientation = WD_ORIENT.LANDSCAPE
        section.page_width, section.page_height = section.page_height, section.page_width
    obj = doc.add_table(rows=1, cols=count)
    obj.style = "Table Grid"
    for j, value in enumerate(parsed[0]):
        inline(obj.rows[0].cells[j].paragraphs[0], value)
        shade(obj.rows[0].cells[j])
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    obj.rows[0]._tr.get_or_add_trPr().append(header)
    for row in parsed[1:]:
        cells = obj.add_row().cells
        for j, value in enumerate(row[:count]):
            inline(cells[j].paragraphs[0], value)
    if wide:
        section = doc.add_section(WD_SECTION_START.NEW_PAGE)
        section.orientation = WD_ORIENT.PORTRAIT
        section.page_width, section.page_height = section.page_height, section.page_width


def diagram(doc, source: str, number: int, missing: list[str]) -> None:
    import hashlib

    digest = hashlib.sha256((source.strip() + "\n").encode()).hexdigest()
    for path in DIAGRAMS.glob("*.mmd"):
        if hashlib.sha256(path.read_text(encoding="utf-8").encode()).hexdigest() == digest:
            png = path.with_suffix(".png")
            if png.exists():
                doc.add_picture(str(png), width=Inches(5.9))
                doc.add_paragraph(f"Figura {number}: {path.stem}", style="Caption")
                return
    missing.append(source)
    doc.add_paragraph(f"Figura {number}: código Mermaid en anexo", style="Caption")


def add_markdown(doc, path: Path, missing: list[str], figures: list[int]) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("|"):
            batch = []
            while index < len(lines) and lines[index].startswith("|"):
                batch.append(lines[index])
                index += 1
            table(doc, batch)
            continue
        if line.startswith("```mermaid"):
            code = []
            index += 1
            while index < len(lines) and lines[index] != "```":
                code.append(lines[index])
                index += 1
            figures[0] += 1
            diagram(doc, "\n".join(code), figures[0], missing)
            index += 1
            continue
        if line.startswith("```"):
            index += 1
            while index < len(lines) and lines[index] != "```":
                p = doc.add_paragraph(style="No Spacing")
                run = p.add_run(lines[index])
                run.font.name = "Consolas"
                run.font.size = Pt(8)
                index += 1
            index += 1
            continue
        if line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            doc.add_heading(line[level:].strip(), level=min(level, 3))
        elif line.strip():
            p = doc.add_paragraph(style="List Bullet" if line.startswith("- ") else None)
            inline(p, line[2:] if line.startswith("- ") else line)
        index += 1


def main() -> None:
    doc = Document()
    update_fields = OxmlElement("w:updateFields")
    update_fields.set(qn("w:val"), "true")
    doc.settings.element.append(update_fields)
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    for section in doc.sections:
        section.top_margin = section.bottom_margin = Cm(2.54)
        section.left_margin = section.right_margin = Cm(2.54)
        footer = section.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        field(footer, "PAGE")
    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.add_run("Informe de Arquitectura – Sistema de Contratos Menores")
    for value in (
        "AMSAC",
        "Departamento de Tecnologías de la Información y Comunicaciones",
        date.today().strftime("%d/%m/%Y"),
        "Versión 1.0",
        "Uso interno – Confidencial",
    ):
        p = doc.add_paragraph(value)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_page_break()
    doc.add_heading("Índice", level=1)
    field(doc.add_paragraph(), 'TOC \\o "1-3" \\h \\z \\u')
    for path in sorted(PARTS.glob("[0-2][0-9]_*.md")):
        title_line = path.read_text(encoding="utf-8").splitlines()[0]
        doc.add_paragraph(title_line.lstrip("# "), style="List Bullet")
    doc.add_page_break()
    missing: list[str] = []
    figures = [0]
    for path in sorted(PARTS.glob("[0-2][0-9]_*.md")):
        add_markdown(doc, path, missing, figures)
    if missing:
        doc.add_heading("Anexo: diagramas Mermaid sin PNG", level=1)
        for n, source in enumerate(missing, 1):
            doc.add_heading(f"Diagrama sin imagen {n}", level=2)
            for line in source.splitlines():
                p = doc.add_paragraph(style="No Spacing")
                run = p.add_run(line)
                run.font.name = "Consolas"
                run.font.size = Pt(8)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUTPUT)
    print(f"Word: {OUTPUT}; figuras: {figures[0]}; sin PNG: {len(missing)}")


if __name__ == "__main__":
    main()
