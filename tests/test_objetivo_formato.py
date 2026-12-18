"""El objetivo específico conserva texto, separación, alineación y viñetas."""
import json
import re
from io import BytesIO
from pathlib import Path

import fitz
import pytest
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

from app.services import plantillas_tecnicas as pt

FIXTURE = json.loads((Path(__file__).parent / "fixtures/objetivo_formato.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_word_objetivo_conserva_parrafos_y_vinetas_en_orden(tipo):
    raw = pt.generar_docx({"tipo": tipo, **FIXTURE}, borrador=True)
    doc = Document(BytesIO(raw))
    paragraphs = [Paragraph(element, doc) for element in doc.element.body.iter(qn("w:p"))]
    start = next(i for i, paragraph in enumerate(paragraphs) if paragraph.text == "2.1 OBJETIVO GENERAL")
    objetivo = paragraphs[start:start + 7]
    expected = [re.sub(r"^\[\[p:[^]]+\]\](?:• )?", "", line).replace("**", "")
                for line in FIXTURE["objetivo"].splitlines()]
    assert [paragraph.text for paragraph in objetivo] == expected
    assert [paragraph.alignment for paragraph in objetivo] == [WD_ALIGN_PARAGRAPH.LEFT] + [WD_ALIGN_PARAGRAPH.JUSTIFY] * 6
    for index in (0, 3):
        assert all(run.bold for run in objetivo[index].runs if run.text)
    for paragraph in objetivo[-2:]:
        assert paragraph._p.pPr.numPr is not None
    with fitz.open(stream=pt.pdf_desde_docx(raw, "QA-OBJETIVO", 1), filetype="pdf") as pdf:
        texto = "".join("".join(page.get_text().split()) for page in pdf)
        for line in expected:
            assert "".join(line.split()) in texto
        assert "[[p:" not in texto
