"""La plantilla debe fluir sin superponer cuadros ni imprimir números ocultos."""
from io import BytesIO
from copy import deepcopy

from docx import Document
from docx.oxml.ns import qn
import pytest

from app.services import plantillas_tecnicas as pt
from app.services.tdr.template_layout import corregir_copia


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_cuadro_general_reserva_espacio_en_el_flujo_y_conserva_encabezado(tipo):
    source = pt.ruta_plantilla(tipo).read_bytes()
    raw = pt.generar_docx({"tipo": tipo, "denominacion": "Denominación extensa " * 15,
                          "area_usuaria": "Departamento de pruebas",
                          "finalidad_publica": "Finalidad con varias líneas. " * 15}, borrador=True)
    document = Document(BytesIO(raw))
    general = document.tables[0]
    assert general._tbl.tblPr.find(qn("w:tblpPr")) is None, "El cuadro flotante puede superponerse a Finalidad pública."
    assert "Denominación extensa" in " ".join(cell.text for row in general.rows for cell in row.cells)
    original = Document(BytesIO(source))
    assert document.sections[0].header._element.xml == original.sections[0].header._element.xml
    assert pt.ruta_plantilla(tipo).read_bytes() == source


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_no_se_publican_numeros_vacios_ocultos_y_se_conservan_listas_del_usuario(tipo):
    raw = pt.generar_docx({"tipo": tipo, "objetivo": "[[p:a=left]]1. Primer objetivo\n[[p:a=left]]2. Segundo objetivo"}, borrador=True)
    document = Document(BytesIO(raw))
    empty_numbered = []
    user_list = []
    for paragraph in document.element.body.iter(qn("w:p")):
        text = "".join(node.text or "" for node in paragraph.iter(qn("w:t")))
        numbered = paragraph.find("w:pPr/w:numPr", paragraph.nsmap)
        if numbered is not None and not text.strip():
            empty_numbered.append(paragraph)
        if text in {"Primer objetivo", "Segundo objetivo"} and numbered is not None:
            user_list.append(text)
    assert not empty_numbered, "Los números ocultos de la plantilla aparecen como 1, 2, 3 en ONLYOFFICE."
    assert user_list == ["Primer objetivo", "Segundo objetivo"]


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_corregir_copia_heredada_conserva_texto_negrita_y_archivo_original(tipo):
    original = Document(pt.ruta_plantilla(tipo))
    original.add_paragraph("Cambio manual conservado").runs[0].bold = True
    buffer = BytesIO(); original.save(buffer)
    raw = buffer.getvalue()
    corrected = corregir_copia(raw)
    document = Document(BytesIO(corrected))
    assert document.tables[0]._tbl.tblPr.find(qn("w:tblpPr")) is None
    assert original.tables[0]._tbl.tblPr.find(qn("w:tblpPr")) is not None
    assert [(n.text, n.bold) for n in document.paragraphs[-1].runs] == [("Cambio manual conservado", True)]
    assert corregir_copia(corrected) == corrected


def documento_heredado(datos):
    document = Document(BytesIO(pt.generar_docx(datos, borrador=True)))
    original = Document(pt.ruta_plantilla(datos["tipo"]))
    floating = original.tables[0]._tbl.tblPr.find(qn("w:tblpPr"))
    document.tables[0]._tbl.tblPr.insert(1, deepcopy(floating))
    buffer = BytesIO(); document.save(buffer)
    return buffer.getvalue()


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_pdf_conserva_numeracion_institucional_al_retirar_contadores_vacios(tipo):
    import fitz
    import re
    raw = pt.generar_docx({"tipo": tipo}, borrador=True)
    with fitz.open(stream=pt.pdf_desde_docx(raw, "QA-DISPOSICION", 1), filetype="pdf") as pdf:
        text = " ".join(" ".join(page.get_text() for page in pdf).split())
    heading = "Características y condiciones" if tipo == "TDR" else "Descripción de los bienes a contratar"
    assert re.search(r"3\.1\s+" + re.escape(heading), text), text[:2200]
