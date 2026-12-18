"""Las listas del editor conservan la sangría del apartado en Word y PDF."""
from io import BytesIO

import fitz
import pytest
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.text.paragraph import Paragraph

from app.services import plantillas_tecnicas as pt
from app.services.tdr.word_lists import WordLists


@pytest.mark.parametrize("base", [0, 15.5, 30])
@pytest.mark.parametrize("kind", ["b", "d", "n"])
def test_lista_suma_sangria_al_apartado_sin_acumular_entre_hermanos(base, kind):
    doc = Document()
    lists = WordLists(doc)
    for level, extra in ((0, 0), (0, 0), (1, 0), (0, 2)):
        paragraph = doc.add_paragraph("Contenido")
        paragraph.paragraph_format.left_indent = Pt(base)
        lists.apply(paragraph, {"l": kind, "d": str(level), "i": str(extra)})
        indent = paragraph.paragraph_format.left_indent.pt
        hanging = paragraph.paragraph_format.first_line_indent.pt
        assert indent == base + 18 * (level + 1) + 16.5 * extra
        assert hanging == -12
        assert indent + hanging >= base


def test_lista_respeta_sangria_heredada_del_estilo_y_prioridad_del_parrafo():
    doc = Document()
    parent = doc.styles.add_style("Base de apartado QA", WD_STYLE_TYPE.PARAGRAPH)
    parent.paragraph_format.left_indent = Pt(25)
    child = doc.styles.add_style("Apartado QA", WD_STYLE_TYPE.PARAGRAPH)
    child.base_style = parent
    lists = WordLists(doc)
    for explicit, expected in ((None, 43), (0, 18), (10, 28)):
        paragraph = doc.add_paragraph("Contenido", style=child)
        if explicit is not None:
            paragraph.paragraph_format.left_indent = Pt(explicit)
        lists.apply(paragraph, {"l": "b"})
        assert paragraph.paragraph_format.left_indent.pt == expected


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_word_y_pdf_alinean_vinetas_y_sus_lineas_de_continuacion(tipo):
    tokens = " ".join(f"LISTA{index:03d}" for index in range(40))
    objetivo = ("[[p:a=left]]BASELISTAQA Texto anterior a las viñetas.\n"
                f"[[p:a=left;l=b;d=0]]• {tokens}\n"
                "[[p:a=left;l=b;d=0]]• OTRALISTAQA Segundo elemento.")
    raw = pt.generar_docx({"tipo": tipo, "objetivo": objetivo}, borrador=True)
    doc = Document(BytesIO(raw))
    paragraphs = [Paragraph(node, doc) for node in doc.element.body.iter(qn("w:p"))]
    base = next(p for p in paragraphs if p.text.startswith("BASELISTAQA"))
    listed = [p for p in paragraphs if p.text.startswith(("LISTA000", "OTRALISTAQA"))]
    base_indent = base.paragraph_format.left_indent.pt
    assert len(listed) == 2
    for paragraph in listed:
        assert paragraph.paragraph_format.left_indent.pt == base_indent + 18
        assert paragraph.paragraph_format.first_line_indent.pt == -12
    with fitz.open(stream=pt.pdf_desde_docx(raw, "QA-SANGRIA", 1), filetype="pdf") as pdf:
        words = [word for page in pdf for word in page.get_text("words")]
    base_x = next(word[0] for word in words if word[4] == "BASELISTAQA")
    list_words = [word for word in words if word[4].startswith("LISTA") and word[4][5:].isdigit()]
    assert len(list_words) == 40
    first_x = next(word[0] for word in list_words if word[4] == "LISTA000")
    lines = {}
    for word in list_words:
        key = round(word[1], 1)
        lines[key] = min(lines.get(key, word[0]), word[0])
    assert len(lines) >= 3
    assert first_x == pytest.approx(base_x + 18, abs=1)
    assert all(x == pytest.approx(first_x, abs=1) for x in lines.values())
    sibling_x = next(word[0] for word in words if word[4] == "OTRALISTAQA")
    assert sibling_x == pytest.approx(first_x, abs=1)
