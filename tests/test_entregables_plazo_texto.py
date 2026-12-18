"""Los plazos de cada entregable admiten condiciones y periodicidad en texto."""
import asyncio
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import fitz
import pytest
from docx import Document
from docx.oxml.ns import qn

from app.services import documentos_tecnicos as dt, editor_documentos_ia as ai
from app.services import plantillas_tecnicas as pt

CAMPO = "entregables_descripcion"
PLAZOS = ("Dentro de 15 días calendario de culminada la implementación.",
          "Mensual, durante los 365 días del servicio.")


def filas(tipo, plazos=PLAZOS):
    return [[str(i), "1" if tipo == "EETT" else "Informe de prueba", "Detalle del entregable", plazo]
            for i, plazo in enumerate(plazos, 1)]


def formulario(tipo, plazos=PLAZOS):
    return {"tipo": tipo, pt.campo_plazo_total(tipo): "365", CAMPO: filas(tipo, plazos)}


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_recoger_y_reabrir_conserva_las_condiciones_de_entrega(tipo):
    datos = dt.recoger(formulario(tipo))
    assert datos[CAMPO] == filas(tipo)
    assert dt.cargar(dt.serializar(datos))[CAMPO] == filas(tipo)


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_word_y_pdf_conservan_el_texto_completo_del_plazo(tipo):
    datos = dt.recoger(formulario(tipo))
    word = pt.generar_docx(datos, borrador=True)
    document = Document(BytesIO(word))
    texto = " ".join(t.text or "" for t in document.element.body.iter(qn("w:t")))
    for plazo in PLAZOS:
        assert plazo in texto
    with fitz.open(stream=pt.pdf_desde_docx(word, "QA-ENTREGABLES", 1), filetype="pdf") as pdf:
        texto_pdf = " ".join(" ".join(page.get_text() for page in pdf).split())
        for plazo in PLAZOS:
            assert plazo in texto_pdf


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
@pytest.mark.parametrize("plazo", ["0", "-1", "1.5", "366", "400 días calendario"])
def test_los_plazos_numericos_siguen_validando_duracion_y_total(tipo, plazo):
    with pytest.raises(dt.ErrorDocumento) as error:
        dt.recoger(formulario(tipo, [plazo]))
    assert error.value.campo == CAMPO


@pytest.mark.parametrize("plazo", ["", "x" * 1501, "Mensual\x01"])
def test_conserva_los_limites_y_la_seguridad_del_texto(plazo):
    with pytest.raises(dt.ErrorDocumento) as error:
        dt.recoger(formulario("TDR", [plazo]))
    assert error.value.campo == CAMPO


def test_el_plazo_general_continua_siendo_numerico():
    form = formulario("TDR")
    form[pt.campo_plazo_total("TDR")] = "Mensual"
    with pytest.raises(dt.ErrorDocumento) as error:
        dt.recoger(form)
    assert error.value.campo == pt.campo_plazo_total("TDR")


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_ia_acepta_plazos_descriptivos_y_no_exige_convertirlos_en_enteros(tipo):
    datos = {key: "Dato de prueba" for key in ai.GENERALES}
    datos[pt.campo_plazo_total(tipo)] = "365"
    proveedor = AsyncMock(return_value={"resultado": {CAMPO: filas(tipo)}})
    settings = SimpleNamespace(groq_enabled=True, groq_api_key="prueba", tdr_ia_max_tokens=4096)
    with patch.object(ai, "cfg", return_value=settings), patch.object(ai.groq_ai, "generar_contenido_json", proveedor):
        result = asyncio.run(ai.completar({"tipo": tipo, "paso": "entrega", "datos": datos}))
    assert result["campos"][CAMPO] == filas(tipo)
    assert "como un entero de días calendario" not in proveedor.await_args.args[0]


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_ia_no_reemplaza_plazos_ya_escritos(tipo):
    datos = {**{key: "Dato de prueba" for key in ai.GENERALES}, **formulario(tipo)}
    _, _, contexto, pendientes = ai.validar_contexto({"tipo": tipo, "paso": "entrega", "datos": datos})
    assert contexto[CAMPO] == filas(tipo)
    assert CAMPO not in pendientes
