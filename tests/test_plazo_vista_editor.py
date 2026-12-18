"""El plazo ingresado se reutiliza en la vista y en el documento generado."""
import re
from io import BytesIO

import pytest
from docx import Document
from docx.oxml.ns import qn

from app.services import plantillas_tecnicas as pt
from app.services.editor_ia_validacion import propuesta_valida


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_marcadores_del_apartado_reutilizan_el_plazo_general(tipo):
    campo = pt.campo_plazo_total(tipo)
    marcadores = pt.campos_por_marcador(tipo)
    lineas = pt.vista_editor_por_seccion(tipo)["lugar"]
    variables = re.findall(r"{{\s*(?:r\s+)?([^}]+?)\s*}}", " ".join(lineas))
    assert any(marcadores.get(variable, variable) == campo for variable in variables)
    datos = {campo: "365"}
    texto = re.sub(r"{{\s*(?:r\s+)?([^}]+?)\s*}}",
                   lambda match: datos.get(marcadores.get(match[1], match[1]), ""), " ".join(lineas))
    assert "365" in texto
    assert "Dato por completar" not in texto
    # La correspondencia de campos no convierte los marcadores escalares en tablas.
    assert all(clave in pt.TABLAS for clave in pt.marcadores_para_tipo(tipo).values())


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_word_usa_el_plazo_general_una_sola_vez(tipo):
    word = pt.generar_docx({"tipo": tipo, pt.campo_plazo_total(tipo): "365"}, borrador=True)
    documento = Document(BytesIO(word))
    texto = " ".join(nodo.text or "" for nodo in documento.element.body.iter(qn("w:t")))
    assert texto.count("365") == 1
    assert "{{" not in texto


@pytest.mark.parametrize("campo,tipo", [("inicio_plazo", "TDR"), ("plazo_entrega_detalle", "EETT")])
def test_ia_no_confunde_duracion_con_inicio_del_computo(campo, tipo):
    assert propuesta_valida(campo, "Hasta quince (15) días calendario", tipo) is None
    assert propuesta_valida(campo, "365 días calendario", tipo) is None
    inicio = "Desde el día siguiente de notificada la orden de servicio."
    assert propuesta_valida(campo, inicio, tipo) == inicio
