"""Los campos de una frase siguen en su párrafo al generar el documento."""
from io import BytesIO

import pytest
from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

from app.services import plantillas_tecnicas as pt


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_lugar_y_plazo_conservan_la_frase_y_el_formato(tipo):
    inicio = "inicio_plazo" if tipo == "TDR" else "plazo_entrega_detalle"
    data = {"tipo": tipo, pt.campo_plazo_total(tipo): "365",
            "lugar_ejecucion": "[[p:a=left]]Dirección **LUGARQA**",
            inicio: "[[p:a=left]]el día siguiente de notificada la orden INICIOQA."}
    doc = Document(BytesIO(pt.generar_docx(data, borrador=True)))
    paragraphs = [Paragraph(element, doc) for element in doc.element.body.iter(qn("w:p"))]
    lugar = next(p for p in paragraphs if "LUGARQA" in p.text)
    assert "se ejecutar" in lugar.text if tipo == "TDR" else "se entregan" in lugar.text
    assert any("LUGARQA" in run.text and run.bold for run in lugar.runs)
    comienzo = next(p for p in paragraphs if "INICIOQA" in p.text)
    assert "se computa desde" in comienzo.text
    if tipo == "TDR":
        assert "365 días calendario" in comienzo.text
        assert comienzo.text.endswith("INICIOQA.")
    assert not any("[[p:" in p.text for p in paragraphs)
