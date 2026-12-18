"""La ayuda de IA solo propone contenido válido para campos vacíos del paso."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.services import editor_documentos_ia as ai


def solicitar(resultado, **datos):
    contexto = {k: "Dato de prueba" for k in ai.GENERALES}
    contexto.update(plazo_ejecucion_detalle="30", **datos)
    settings = SimpleNamespace(groq_enabled=True, groq_api_key="prueba", tdr_ia_max_tokens=4096)
    with patch.object(ai, "cfg", return_value=settings), patch.object(
        ai.groq_ai, "generar_contenido_json", AsyncMock(return_value=resultado)
    ):
        return asyncio.run(ai.completar({"tipo": "TDR", "paso": "objeto", "datos": contexto}))


@pytest.mark.parametrize("resultado", [None, [], "respuesta inesperada", {"resultado": []}])
def test_respuesta_inesperada_devuelve_error_controlado(resultado):
    with pytest.raises(ai.ErrorIA) as error:
        solicitar(resultado)
    assert error.value.status == 503


@pytest.mark.parametrize("texto", ["[COMPLETAR MANUALMENTE]", "{{variable}}", "<p>Contenido</p>",
                                    "Texto\x01inválido", "x" * 3001, "[[p:a=right]]"])
def test_descarta_relleno_marcadores_html_y_texto_fuera_del_contrato(texto):
    respuesta = solicitar({"resultado": {"actividades": texto}})
    assert "actividades" not in respuesta["campos"]
    assert "actividades" in respuesta["pendientes"]


def test_no_sobrescribe_datos_ni_admite_claves_fuera_del_paso():
    result = solicitar({"resultado": {"actividades": "Texto que no debe reemplazar", "equipamiento": "Otro paso",
                                       "numero_cmn": "Inventado", "plan_trabajo": "Coordinar las actividades previstas."}},
                       actividades="Texto elegido por el usuario")
    assert result["campos"] == {"plan_trabajo": "Coordinar las actividades previstas."}


def test_no_convierte_objetos_anidados_en_celdas_imprimibles():
    result = solicitar({"resultado": {"descripcion_servicio_items": [["1", "1", {"texto": "Actividad"}]]}})
    assert "descripcion_servicio_items" not in result["campos"]
    assert "descripcion_servicio_items" in result["pendientes"]
