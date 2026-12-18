"""Entradas pegadas o respuestas IA no pueden provocar fallos XML al generar Word."""
import pytest

from app.services import documentos_tecnicos as dt, editor_documentos_ia as ai
from app.services import plantillas_tecnicas as pt
from app.services.editor_ia_validacion import propuesta_valida


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
@pytest.mark.parametrize("control", ["\x01", "\x0b", "\ufffe", "\ud800"])
def test_formulario_rechaza_caracteres_no_admitidos_por_word(tipo, control):
    with pytest.raises(dt.ErrorDocumento) as error:
        dt.recoger({"tipo": tipo, "objetivo": "Texto" + control + "continuación"})
    assert error.value.campo == "objetivo"


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_tabla_rechaza_caracteres_invalidos_para_word(tipo):
    campo = "descripcion_servicio_items" if tipo == "TDR" else "descripcion_bienes_items"
    row = ["1"] * len(pt.columnas(campo, tipo))
    row[-1] = "Descripción\x01"
    with pytest.raises(ValueError):
        pt.leer_tabla({campo: [row]}, campo, tipo)


@pytest.mark.parametrize("control", ["\ufffe", "\uffff"])
def test_ia_rechaza_no_caracteres_xml(control):
    assert propuesta_valida("actividades", "Texto" + control, "TDR") is None


@pytest.mark.parametrize("plazo", ["treinta", "0", "3651", "²", "9999999999999999999"])
def test_contexto_ia_rechaza_plazo_invalido_antes_de_llamar_proveedor(plazo):
    datos = {k: "Dato de prueba" for k in ai.GENERALES}
    datos["plazo_ejecucion_detalle"] = plazo
    with pytest.raises(ai.ErrorIA) as error:
        ai.validar_contexto({"tipo": "TDR", "paso": "objeto", "datos": datos})
    assert "plazo_ejecucion_detalle" in error.value.campos


def test_formulario_rechaza_digito_unicode_sin_excepcion_no_controlada():
    with pytest.raises(dt.ErrorDocumento):
        dt.recoger({"tipo": "TDR", "plazo_ejecucion_detalle": "²"})
