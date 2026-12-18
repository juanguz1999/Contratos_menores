"""Contrato de formato entre los campos del editor y las plantillas institucionales."""

from io import BytesIO

import pytest
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

from app.services import plantillas_tecnicas as pt


def parrafos(document):
    from docx.text.paragraph import Paragraph
    return [Paragraph(element, document) for element in document.element.body.iter(qn("w:p"))]


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_plantillas_conservan_formato_por_parrafo(tipo):
    datos = {
        "tipo": tipo,
        "objetivo": "\n".join([
            "[[p:a=left]]IZQUIERDA texto normal",
            "[[p:a=center]]CENTRO **resaltado**",
            "[[p:a=right]]DERECHA texto normal",
            "[[p:a=justify;i=2;s=1.5;h=1;b=1]]JUSTIFICADO texto normal",
            "[[p:a=left]]• Viñeta verificable",
            "[[p:a=left]]1. Numeración verificable",
        ]),
    }
    document = Document(BytesIO(pt.generar_docx(datos, borrador=True)))
    paragraphs = parrafos(document)
    for label, alignment in (("IZQUIERDA", WD_ALIGN_PARAGRAPH.LEFT),
                             ("CENTRO", WD_ALIGN_PARAGRAPH.CENTER),
                             ("DERECHA", WD_ALIGN_PARAGRAPH.RIGHT),
                             ("JUSTIFICADO", WD_ALIGN_PARAGRAPH.JUSTIFY)):
        paragraph = next(p for p in paragraphs if p.text.startswith(label))
        assert paragraph.alignment == alignment
    center = next(p for p in paragraphs if p.text.startswith("CENTRO"))
    assert [run.text for run in center.runs if run.bold] == ["resaltado"]
    justified = next(p for p in paragraphs if p.text.startswith("JUSTIFICADO"))
    assert justified.paragraph_format.left_indent.pt == 33
    assert justified.paragraph_format.line_spacing == 1.5
    assert justified._p.pPr.find(qn("w:shd")) is not None
    assert justified._p.pPr.find(qn("w:pBdr")) is not None
    for text in ("Viñeta verificable", "Numeración verificable"):
        paragraph = next(p for p in paragraphs if p.text == text)
        assert paragraph._p.pPr.numPr is not None
    assert not any("[[p:" in p.text or "**" in p.text for p in paragraphs)


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_pdf_conserva_contenido_largo_y_negrita(tipo):
    import fitz

    text = "Contenido largo verificable para revisar la distribución del documento. " * 40
    word = pt.generar_docx({"tipo": tipo, "objetivo": "[[p:a=justify]]" + text,
                            "finalidad_publica": "[[p:a=left]]Inicio **DESTACADOQA** y FINALQA."}, borrador=True)
    with fitz.open(stream=pt.pdf_desde_docx(word, "FORMATO-QA", 1), filetype="pdf") as pdf:
        spans = [span for page in pdf for block in page.get_text("dict")["blocks"]
                 if "lines" in block for line in block["lines"] for span in line["spans"]]
        output = " ".join(" ".join(span["text"] for span in spans).split())
        assert "DESTACADOQA" in output and "FINALQA" in output
        assert output.count("Contenido largo verificable") == 40
        assert any("DESTACADOQA" in span["text"] and span["flags"] & 16 for span in spans)
        assert "[[p:" not in output and "___FILA" not in output
