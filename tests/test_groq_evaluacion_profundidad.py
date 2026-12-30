import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.integrations import groq_ai


def test_comparar_tdr_cv_envia_contexto_ampliado_y_exige_evidencia():
    tdr = "REQ" + (" detalle técnico " * 1000)
    cv = "CV" + (" experiencia documentada " * 1000)

    respuesta = {
        "disponible": True,
        "resultado": {"resultado_general": "REQUIERE_VALIDACION", "criterios": [], "resumen": ""},
        "bruto": None,
        "modelo_utilizado": "modelo-prueba",
        "error": None,
    }

    with patch.object(groq_ai, "_llamar_groq", new_callable=AsyncMock, return_value=respuesta) as llamar:
        resultado = asyncio.run(groq_ai.comparar_tdr_cv(tdr, cv, ["Experiencia de cinco años"]))

    assert resultado["disponible"] is True
    system_prompt, user_prompt = llamar.await_args.args
    assert "evidencia concreta" in system_prompt
    assert "Similaridad de servicios" in system_prompt
    assert "NO_ACREDITADO" in system_prompt
    assert "cálculos clave" in system_prompt
    assert "Experiencia de cinco años" in user_prompt
    assert len(user_prompt) > 6000


def test_validador_acepta_el_json_raiz_que_exige_el_prompt():
    respuesta = {
        "disponible": True,
        "resultado": {"resultado_general": "REQUIERE_VALIDACION", "criterios": [
            {"requisito": "Experiencia SaaS", "resultado": "NO_ACREDITADO"}
        ], "resumen": ""},
        "bruto": None,
        "modelo_utilizado": "modelo-prueba",
        "error": None,
    }

    with patch.object(groq_ai, "_llamar_groq", new_callable=AsyncMock, return_value=respuesta) as llamar:
        asyncio.run(groq_ai.comparar_tdr_cv("TDR", "Documentos", ["Experiencia SaaS"]))

    validar = llamar.await_args.kwargs["validar_resultado"]
    assert validar({"resultado_general": "REQUIERE_VALIDACION", "criterios": [
        {"requisito": "Experiencia SaaS"}
    ], "resumen": ""})


def test_lista_comun_usa_ids_compactos_y_reconstruye_textos_exactos():
    requisitos = ["Requisito extenso de experiencia", "Certificación de seguridad"]
    respuesta = {
        "disponible": True,
        "resultado": {"resultado_general": "REQUIERE_VALIDACION", "criterios": [
            {"id": 1, "resultado": "NO_ACREDITADO", "evidencia": "Sin constancia", "justificacion": "No se adjuntó evidencia.", "subsanable": True},
            {"id": 2, "resultado": "CUMPLE", "evidencia": "Certificado vigente", "justificacion": "Acredita lo solicitado.", "subsanable": False},
        ], "resumen": "Resumen."},
        "bruto": None,
        "modelo_utilizado": "modelo-prueba",
        "error": None,
    }

    with patch.object(groq_ai, "_llamar_groq", new_callable=AsyncMock, return_value=respuesta) as llamar:
        resultado = asyncio.run(groq_ai.comparar_tdr_cv("TDR", "Documentos", requisitos))

    system_prompt = llamar.await_args.args[0]
    validar = llamar.await_args.kwargs["validar_resultado"]
    assert "No repitas el texto del requisito" in system_prompt
    assert validar({"criterios": [{"id": 1}, {"id": 2}]})
    assert not validar({"criterios": [{"id": 1}, {"id": 1}]})
    assert [c["requisito"] for c in resultado["resultado"]["criterios"]] == requisitos


def test_no_guarda_evaluacion_si_falta_un_requisito_comun():
    respuesta = {
        "disponible": True,
        "resultado": {"resultado_general": "CUMPLE", "criterios": [
            {"requisito": "Experiencia SaaS", "resultado": "CUMPLE"}
        ], "resumen": ""},
        "bruto": None,
        "modelo_utilizado": "modelo-prueba",
        "error": None,
    }
    with patch.object(groq_ai, "_llamar_groq", new_callable=AsyncMock, return_value=respuesta):
        resultado = asyncio.run(groq_ai.comparar_tdr_cv(
            "TDR", "Documentos", ["Experiencia SaaS", "Seguridad de datos"]
        ))
    assert resultado["error"]


def test_extraccion_revisa_todo_el_tdr_y_conserva_monto_de_experiencia():
    respuesta = {"disponible": True, "error": None, "resultado": {"requisitos": [
        {"requisito": "Experiencia facturada acumulada de S/ 40 000 en 10 a?os", "tipo": "EXPERIENCIA", "texto_fuente": "IV"}
    ]}}
    tdr = "Inicio " + "x" * 16000 + "Experiencia facturada S/ 40 000 en 10 a?os"
    with patch.object(groq_ai, "_llamar_groq", new_callable=AsyncMock, return_value=respuesta) as llamar:
        resultado = asyncio.run(groq_ai.extraer_requisitos_tdr(tdr))

    assert llamar.await_count == 1
    assert "S/ 40 000" in resultado["resultado"]["lista_requisitos"][0]
    assert "Experiencia facturada S/ 40 000" in llamar.await_args.args[1]


def test_comparacion_con_lista_comun_no_reenvia_tdr_por_cada_proveedor():
    respuesta = {"disponible": True, "error": None, "resultado": {
        "resultado_general": "CUMPLE", "resumen": "", "criterios": [
            {"requisito": "Acreditar experiencia por S/ 40 000", "resultado": "CUMPLE"}
        ]
    }}
    with patch.object(groq_ai, "_llamar_groq", new_callable=AsyncMock, return_value=respuesta) as llamar:
        asyncio.run(groq_ai.comparar_tdr_cv(
            "MARCADOR_TDR_EXTENSO" * 1000, "Comprobantes de pago", ["Acreditar experiencia por S/ 40 000"]
        ))
    prompt = llamar.await_args.args[1]
    assert "Acreditar experiencia por S/ 40 000" in prompt
    assert "Comprobantes de pago" in prompt
    assert "MARCADOR_TDR_EXTENSO" not in prompt


def test_reevaluacion_reutiliza_la_lista_comun():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    route = (root / "app/routes/web/evaluacion.py").read_text(encoding="utf-8")
    template = (root / "app/templates/detalle.html").read_text(encoding="utf-8")

    assert "requisitos_evaluacion.listar(db, eid)" in route
    assert "groq_ai.extraer_requisitos_tdr(texto_tdr)" in route
    assert "_preparar_requisitos_base_tdr" in route
    assert "recalcular_requisitos: bool = False" in route
    assert "requisitos_referencia = [] if recalcular_requisitos" in route
    assert "'?recalcular_requisitos=1' if ev_v else ''" in template


def test_lista_base_tdr_se_persiste_antes_de_comparar_postor():
    from pathlib import Path
    from app.routes.web import evaluacion

    class FakeSession:
        commits = 0

        def commit(self):
            self.commits += 1

    respuesta = {
        "disponible": True,
        "error": None,
        "resultado": {"lista_requisitos": ["Experiencia mínima verificable"]},
    }
    db = FakeSession()
    with patch.object(groq_ai, "extraer_requisitos_tdr", new_callable=AsyncMock, return_value=respuesta), \
         patch.object(evaluacion.requisitos_evaluacion, "agregar", return_value=True) as agregar, \
         patch.object(evaluacion.requisitos_evaluacion, "listar", return_value=["Experiencia mínima verificable"]):
        requisitos = asyncio.run(evaluacion._preparar_requisitos_base_tdr(db, 15281, 9, "TDR"))

    assert requisitos == ["Experiencia mínima verificable"]
    assert db.commits == 1
    agregar.assert_called_once()
    route = (Path(__file__).resolve().parents[1] / "app/routes/web/evaluacion.py").read_text(encoding="utf-8")
    assert route.index("_preparar_requisitos_base_tdr(", route.index("async def _leer_y_comparar")) < route.index(
        "groq_ai.comparar_tdr_cv(", route.index("async def _leer_y_comparar")
    )


def test_extraccion_persiste_maximo_20_requisitos_priorizados():
    from app.routes.web import evaluacion

    class FakeSession:
        def commit(self):
            pass

    extraidos = [f"Requisito general {i}" for i in range(30)]
    extraidos += ["Acreditar experiencia facturada de S/ 40 000", "Licencia para 12 usuarios"]
    respuesta = {"disponible": True, "error": None,
                 "resultado": {"lista_requisitos": extraidos}}
    guardados = []
    with patch.object(groq_ai, "extraer_requisitos_tdr", new_callable=AsyncMock,
                      return_value=respuesta), \
         patch.object(evaluacion.requisitos_evaluacion, "agregar",
                      side_effect=lambda _db, _eid, texto, _fuente, _uid: guardados.append(texto)), \
         patch.object(evaluacion.requisitos_evaluacion, "listar", side_effect=lambda _db, _eid: guardados):
        requisitos = asyncio.run(evaluacion._preparar_requisitos_base_tdr(FakeSession(), 7, 9, "TDR"))

    assert len(requisitos) == 20
    assert "Acreditar experiencia facturada de S/ 40 000" in requisitos
    assert "Licencia para 12 usuarios" in requisitos


def test_espera_429_respeta_retry_after_y_el_mensaje():
    assert groq_ai._segundos_espera_429("", "4") == 5
    assert groq_ai._segundos_espera_429("Please try again in 2500ms") == 3.5


def test_429_prueba_modelo_de_reserva():
    from unittest.mock import AsyncMock, MagicMock, patch

    respuesta_429 = MagicMock(status_code=429, text="Rate limit reached", headers={})
    respuesta_200 = MagicMock(status_code=200, headers={}, text="")
    respuesta_200.json.return_value = {
        "choices": [{"message": {"content": '{"resultado": "ok"}'}}]
    }

    with patch.object(groq_ai, "cfg", return_value=SimpleNamespace(
        groq_enabled=True,
        groq_api_key="prueba",
        groq_model="openai/gpt-oss-120b",
        groq_fallback_models="openai/gpt-oss-20b",
        groq_api_url="https://groq.local/v1/chat/completions",
        groq_reasoning_effort="low",
        groq_max_tokens=2500,
        groq_temperature=0.15,
        groq_retries=0,
        groq_timeout=10,
    )), patch("app.integrations.groq_ai.httpx.AsyncClient") as cliente:
        contexto = cliente.return_value
        contexto.__aenter__.return_value.post = AsyncMock(side_effect=[respuesta_429, respuesta_200])
        resultado = asyncio.run(groq_ai._llamar_groq("Sistema", "Usuario"))

    assert resultado["disponible"] is True
    assert resultado["modelo_utilizado"] == "openai/gpt-oss-20b"


def test_json_valido_pero_incompleto_prueba_modelos_de_reserva():
    from unittest.mock import AsyncMock, MagicMock, patch

    respuestas = []
    for contenido in ('{"criterios": []}', '{"criterios": ["completo"]}'):
        respuesta = MagicMock(status_code=200, headers={}, text="")
        respuesta.json.return_value = {
            "choices": [{"message": {"content": contenido}}]
        }
        respuestas.append(respuesta)

    with patch.object(groq_ai, "cfg", return_value=SimpleNamespace(
        groq_enabled=True,
        groq_api_key="prueba",
        groq_model="openai/gpt-oss-120b",
        groq_fallback_models="openai/gpt-oss-20b",
        groq_api_url="https://groq.local/v1/chat/completions",
        groq_reasoning_effort="low",
        groq_max_tokens=2500,
        groq_temperature=0.15,
        groq_retries=0,
        groq_timeout=10,
    )), patch("app.integrations.groq_ai.httpx.AsyncClient") as cliente:
        cliente.return_value.__aenter__.return_value.post = AsyncMock(side_effect=respuestas)
        resultado = asyncio.run(groq_ai._llamar_groq(
            "Sistema", "Usuario", validar_resultado=lambda datos: len(datos["criterios"]) == 1
        ))

    assert resultado["disponible"] is True
    assert resultado["modelo_utilizado"] == "openai/gpt-oss-20b"
    assert cliente.return_value.__aenter__.return_value.post.await_count == 2


def test_error_de_evaluacion_indica_que_todos_los_modelos_rechazaron_cuota():
    from app.routes.web.comun import _mensaje_error_ia

    mensaje = _mensaje_error_ia(
        "Todos los modelos de evaluación disponibles agotaron su cuota o límite de solicitudes."
    )

    assert "todos los modelos" in mensaje
    assert "cuota" in mensaje


def test_timeout_de_nvidia_se_muestra_y_pausa_lote():
    from pathlib import Path
    from app.routes.web.comun import _mensaje_error_ia

    mensaje = _mensaje_error_ia("Error de red llamando a NVIDIA (ReadTimeout).")
    componente = (
        Path(__file__).resolve().parents[1] / "frontend/src/ExpedienteSeleccionIA.vue"
    ).read_text(encoding="utf-8")

    assert "NVIDIA NIM no empezó a responder" in mensaje
    assert "stopReason = 'el servicio de IA no respondió a tiempo'" in componente

    error_credencial = _mensaje_error_ia("NVIDIA respondió HTTP 401: Unauthorized")
    assert "NVIDIA rechazó la clave" in error_credencial


def test_401_de_groq_se_muestra_como_clave_rechazada_y_no_prueba_reservas():
    from unittest.mock import AsyncMock, MagicMock, patch
    from app.routes.web.comun import _mensaje_error_ia

    respuesta_401 = MagicMock(status_code=401, text="Unauthorized", headers={})
    with patch.object(groq_ai, "cfg", return_value=SimpleNamespace(
        groq_enabled=True,
        groq_api_key="clave-sintetica-de-prueba",
        groq_model="openai/gpt-oss-120b",
        groq_fallback_models="openai/gpt-oss-20b,qwen/qwen3.8-27b",
        groq_api_url="https://groq.local/v1/chat/completions",
        groq_reasoning_effort="low",
        groq_max_tokens=2500,
        groq_temperature=0.15,
        groq_retries=0,
        groq_timeout=10,
    )), patch("app.integrations.groq_ai.httpx.AsyncClient") as cliente:
        post = AsyncMock(return_value=respuesta_401)
        cliente.return_value.__aenter__.return_value.post = post
        resultado = asyncio.run(groq_ai._llamar_groq("Sistema", "Usuario"))

    assert "HTTP 401" in resultado["error"]
    assert post.await_count == 1
    assert "HTTP 401" in _mensaje_error_ia(resultado["error"])


def test_429_de_groq_usa_nvidia_como_respaldo_configurado():
    from unittest.mock import AsyncMock, MagicMock, patch

    respuesta_429 = MagicMock(status_code=429, text="Rate limit", headers={})
    respuesta_nvidia = {
        "disponible": True,
        "resultado": {"ok": True},
        "bruto": None,
        "modelo_utilizado": "nvidia/nemotron-3.5-bolt-e4b",
        "error": None,
    }
    configuracion = SimpleNamespace(
        groq_enabled=True,
        groq_api_key="clave-sintetica",
        groq_model="openai/gpt-oss-120b",
        groq_fallback_models="",
        groq_api_url="https://groq.local/v1/chat/completions",
        groq_reasoning_effort="low",
        groq_max_tokens=2500,
        groq_temperature=0.15,
        groq_retries=0,
        groq_timeout=10,
        nvidia_api_key="clave-nvidia-sintetica",
        nvidia_model="nvidia/nemotron-3.5-bolt-e4b",
    )
    with patch.object(groq_ai, "cfg", return_value=configuracion), \
         patch("app.integrations.groq_ai.httpx.AsyncClient") as cliente, \
         patch.object(groq_ai, "_llamar_nvidia", new_callable=AsyncMock, return_value=respuesta_nvidia) as llamar_nvidia:
        cliente.return_value.__aenter__.return_value.post = AsyncMock(
            side_effect=[respuesta_429, respuesta_429, respuesta_429]
        )
        resultado = asyncio.run(groq_ai._llamar_groq("Sistema", "Usuario"))

    assert resultado["modelo_utilizado"] == "nvidia/nemotron-3.5-bolt-e4b"
    llamar_nvidia.assert_awaited_once()


def test_adaptador_nvidia_lee_json_streaming_y_normaliza_bearer():
    from unittest.mock import MagicMock, patch
    from app.integrations import nvidia_ai

    class StreamResponse:
        status_code = 200

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def aread(self):
            return b""

        async def aiter_lines(self):
            yield 'data: {"choices":[{"delta":{"content":"{\\"ok\\": true}"}}]}'
            yield "data: [DONE]"

    configuracion = SimpleNamespace(
        nvidia_api_key="Bearer clave-sintetica",
        nvidia_api_url="https://nvidia.local/v1/chat/completions",
        nvidia_model="nvidia/nemotron-3.5-bolt-e4b",
        nvidia_timeout=30,
        nvidia_max_tokens=4096,
    )
    with patch.object(nvidia_ai, "cfg", return_value=configuracion), \
         patch("app.integrations.nvidia_ai.httpx.AsyncClient") as cliente:
        http_client = cliente.return_value.__aenter__.return_value
        http_client.stream = MagicMock(return_value=StreamResponse())
        result = asyncio.run(nvidia_ai.completar_json("system", "user", 3000, 0.1))

    request = http_client.stream.call_args.kwargs
    payload = request["json"]
    assert result.contenido == '{"ok": true}'
    assert request["headers"]["Authorization"] == "Bearer clave-sintetica"
    assert request["headers"]["Accept"] == "text/event-stream"
    assert payload["stream"] is True
    assert payload["response_format"] == {"type": "json_object"}
    assert payload["chat_template_kwargs"]["enable_thinking"] is False


def test_comparacion_no_presenta_requisitos_historicos_como_lista_del_tdr():
    from pathlib import Path

    template = (Path(__file__).resolve().parents[1] / "app/templates/detalle.html").read_text(encoding="utf-8")
    assert "ns_cc.requisitos = ns_cc.requisitos + [txt]" not in template
    assert "requisitos_evaluacion if requisitos_base_tdr else []" in template


def test_comparacion_serializa_criterios_legacy_sin_requisito():
    from jinja2 import Environment

    template = Environment().from_string(
        "{% set rows = namespace(items=[]) %}"
        "{% for cr in criterios %}"
        "{% set _ = rows.items.append(cr.requisito | default(cr.especificacion_requerida | default(''), true)) %}"
        "{% endfor %}{{ rows.items | tojson }}"
    )

    assert template.render(criterios=[{"resultado": "NO_CUMPLE"}]) == '[""]'


def test_estado_evaluacion_serializa_resumen_legacy_ausente():
    from jinja2 import Environment

    template = Environment().from_string(
        "{{ (((evaluation.datos.resumen | default('', true)) if evaluation and evaluation.datos else '') | tojson) }}"
    )

    assert template.render(evaluation={"datos": {"resultado_general": "NO_CUMPLE"}}) == '""'


def test_recomendacion_pide_comparacion_profundidad():
    respuesta = {
        "disponible": True,
        "resultado": {"resultado_general": "CUMPLE", "comparativo": [], "resumen": ""},
        "bruto": None,
        "modelo_utilizado": "modelo-prueba",
        "error": None,
    }

    with patch.object(groq_ai, "_llamar_groq", new_callable=AsyncMock, return_value=respuesta) as llamar:
        asyncio.run(groq_ai.recomendar_proveedor("TDR sintético", "Evaluaciones sintéticas"))

    system_prompt, _ = llamar.await_args.args
    assert "Cumplimiento técnico" in system_prompt
    assert "No reduzcas la recomendación al menor precio" in system_prompt
