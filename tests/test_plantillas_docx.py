"""Comprueba que todas las plantillas DOCX se puedan renderizar."""

from io import BytesIO
from pathlib import Path

import pytest
from docx import Document
from docxtpl import DocxTemplate


PLANTILLAS = sorted((Path(__file__).resolve().parents[1] / "app" / "assets").rglob("*.docx"))


def test_hay_plantillas_docx():
    assert PLANTILLAS


@pytest.mark.parametrize("plantilla", PLANTILLAS, ids=lambda ruta: ruta.name)
def test_plantilla_docx_renderiza(plantilla):
    documento = DocxTemplate(str(plantilla))
    contexto = {nombre: "" for nombre in documento.get_undeclared_template_variables()}
    documento.render(contexto)
    salida = BytesIO()
    documento.save(salida)
    Document(BytesIO(salida.getvalue()))
