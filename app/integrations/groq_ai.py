"""Análisis de documentos con Groq (API compatible con OpenAI).

Groq se usa únicamente para tareas de análisis sobre texto ya extraído
(por `app.services.ocr`, local): clasificar documentos, extraer datos
estructurados, analizar TDR/EETT, extraer datos de cotizaciones y comparar
TDR-CV / EETT-ficha técnica. Groq nunca reemplaza al OCR.

Si Groq está deshabilitado o no hay API key, cada función devuelve
`{"disponible": False, ...}` sin llamar a la red, para que el resto de la
aplicación pueda seguir funcionando (mismo patrón de fallback que ya usa
`app/integrations/amsac_ai.py`).
"""

import asyncio
import json
import logging
import re
from typing import Any, Optional

import httpx

from app.config import cfg

logger = logging.getLogger(__name__)

# Límite de caracteres de texto por documento enviado al modelo. La cuenta
# de Groq usada en este proyecto tiene un límite de 8,000 tokens/minuto en
# el nivel gratis/on-demand; con dos documentos (p. ej. TDR + CV) hay que
# dejar margen para el prompt de sistema y la respuesta (hasta
# GROQ_MAX_TOKENS). 6,000 caracteres (~1,500 tokens en español) por
# documento deja ese margen. Ajustar solo si se cambia de nivel en Groq.
_MAX_TEXTO = 6000


def _recortar(texto: str) -> str:
    return (texto or "")[:_MAX_TEXTO]


async def extraer_requisitos_tdr(texto: str) -> dict[str, Any]:
    """Extrae los requisitos de todo el TDR con llamadas acotadas."""
    if not (texto or "").strip():
        return {"disponible": False, "resultado": None, "bruto": None,
                "modelo_utilizado": None, "error": "El TDR no contiene texto para evaluar."}
    requisitos: list[str] = []
    vistos: set[str] = set()
    partes = [texto[i:i + 5500] for i in range(0, len(texto), 5500)]
    ultimo_modelo = None
    for numero, parte in enumerate(partes, 1):
        respuesta = await _llamar_groq(
            "Extrae hasta 3 requisitos obligatorios y verificables más importantes del fragmento "
            "de TDR. Prioriza cantidades, montos, plazos, experiencia, seguridad y documentos "
            "indispensables. Conserva cifras exactas; no inventes. Responde JSON: "
            "lista_requisitos (lista de textos breves).",
            f"Fragmento {numero}/{len(partes)}:\n{parte}", max_tokens=500, temperature=0.1,
        )
        if respuesta.get("error") or not respuesta.get("disponible"):
            return {**respuesta, "resultado": None}
        ultimo_modelo = respuesta.get("modelo_utilizado") or ultimo_modelo
        datos = respuesta.get("resultado") or {}
        extraidos = datos.get("lista_requisitos") or datos.get("requisitos") or datos.get("requisitos_obligatorios") or []
        if isinstance(extraidos, str):
            extraidos = [extraidos]
        for item in extraidos if isinstance(extraidos, list) else []:
            valor = (item.get("requisito") or item.get("texto") if isinstance(item, dict) else item)
            if isinstance(valor, str):
                valor = " ".join(valor.split()).strip()
                if valor and len(valor) <= 1000 and valor.casefold() not in vistos:
                    vistos.add(valor.casefold())
                    requisitos.append(valor)
    if not requisitos:
        return {"disponible": True, "resultado": None, "bruto": None,
                "modelo_utilizado": ultimo_modelo,
                "error": "La IA no identifico requisitos verificables en el TDR."}
    return {"disponible": True, "resultado": {"lista_requisitos": requisitos},
            "bruto": None, "modelo_utilizado": ultimo_modelo, "error": None}


async def _llamar_groq(
    system_prompt: str,
    user_prompt: str,
    max_tokens: Optional[int] = None,
    temperature: Optional[float] = None,
) -> dict[str, Any]:
    """Llama a Groq con reintentos y modelos de reserva.

    `max_tokens`/`temperature` permiten a un llamador (como el generador de
    TDR/EETT) pedir respuestas más largas que las de análisis de documentos
    sin afectar los valores globales `groq_max_tokens`/`groq_temperature`.

    Devuelve siempre un dict: {"disponible": bool, "resultado": dict | None,
    "bruto": str | None, "modelo_utilizado": str | None, "error": str | None}.
    """
    settings = cfg()

    if not settings.groq_enabled or not settings.groq_api_key:
        return {
            "disponible": False,
            "resultado": None,
            "bruto": None,
            "modelo_utilizado": None,
            "error": "Groq está deshabilitado o no tiene API key configurada.",
        }

    modelos = [settings.groq_model] + [
        modelo.strip()
        for modelo in settings.groq_fallback_models.split(",")
        if modelo.strip()
    ]

    headers = {
        "Authorization": f"Bearer {settings.groq_api_key}",
        "Content-Type": "application/json",
    }

    max_tokens = settings.groq_max_tokens if max_tokens is None else max_tokens
    temperature = settings.groq_temperature if temperature is None else temperature

    ultimo_error: Optional[str] = None
    limite_alcanzado = False

    for modelo in modelos:
        payload = {
            "model": modelo,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
        }
        if modelo.startswith("openai/gpt-oss-") and settings.groq_reasoning_effort in {"low", "medium", "high"}:
            payload["reasoning_effort"] = settings.groq_reasoning_effort

        for intento in range(settings.groq_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=settings.groq_timeout) as client:
                    respuesta = await client.post(
                        settings.groq_api_url, json=payload, headers=headers
                    )
                if respuesta.status_code == 200:
                    datos = respuesta.json()
                    contenido = (
                        datos.get("choices", [{}])[0]
                        .get("message", {})
                        .get("content", "")
                    )
                    try:
                        resultado = json.loads(contenido)
                        return {
                            "disponible": True,
                            "resultado": resultado,
                            "bruto": None,
                            "modelo_utilizado": modelo,
                            "error": None,
                        }
                    except json.JSONDecodeError:
                        return {
                            "disponible": True,
                            "resultado": None,
                            "bruto": contenido,
                            "modelo_utilizado": modelo,
                            "error": "La respuesta no fue JSON válido.",
                        }

                ultimo_error = f"Groq respondió {respuesta.status_code}: {respuesta.text[:300]}"
                logger.warning(
                    "Groq (%s, intento %s) falló: %s", modelo, intento + 1, ultimo_error
                )
                if respuesta.status_code == 429:
                    limite_alcanzado = True
                if respuesta.status_code == 404:
                    # Un modelo inexistente no se arregla repitiendo la llamada.
                    break
                if respuesta.status_code == 429 and intento < settings.groq_retries:
                    coincidencia = re.search(r"try again in ([\d.]+)\s*(ms|s)", respuesta.text, re.IGNORECASE)
                    if coincidencia:
                        espera = float(coincidencia.group(1)) / (1000 if coincidencia.group(2).lower() == "ms" else 1)
                    else:
                        espera = 8.0
                    await asyncio.sleep(min(60.0, max(espera + 1.0, 2.0)))
            except httpx.HTTPError as error:
                ultimo_error = f"Error de red llamando a Groq: {error}"
                logger.warning(
                    "Groq (%s, intento %s) error de red: %s", modelo, intento + 1, error
                )

    return {
        "disponible": True,
        "resultado": None,
        "bruto": None,
        "modelo_utilizado": None,
        "error": ("Groq alcanzó el límite temporal de solicitudes." if limite_alcanzado
                  else ultimo_error or "No se pudo obtener respuesta de Groq."),
    }


def ocr_imagen_groq(imagen_base64: str) -> dict[str, Any]:
    """OCR de una página escaneada con el modelo con visión de Groq.

    Se usa como segundo proveedor en la nube (respaldo de
    `app.services.ocr._ocr_page_cloud`, que usa Hugging Face) cuando este
    falla o se queda sin créditos: al ser una cuenta/cuota distinta a la de
    Hugging Face, permite seguir sin depender de OCR local. Es una llamada
    síncrona porque `process_pdf` corre en un threadpool, no en el event
    loop. Devuelve {"disponible": bool, "texto": str | None,
    "error": str | None}.
    """
    settings = cfg()

    if not settings.groq_enabled or not settings.groq_api_key:
        return {
            "disponible": False,
            "texto": None,
            "error": "Groq está deshabilitado o no tiene API key configurada.",
        }

    headers = {
        "Authorization": f"Bearer {settings.groq_api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.groq_vision_model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "Extrae todo el texto de este documento en español, "
                            "tal como aparece, respetando el orden de lectura. Si "
                            "hay tablas, devuélvelas en formato Markdown. No "
                            "agregues comentarios ni explicaciones, solo el "
                            "contenido del documento."
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{imagen_base64}"
                        },
                    },
                ],
            }
        ],
        "max_tokens": settings.groq_vision_max_tokens,
    }

    ultimo_error: Optional[str] = None
    for intento in range(settings.groq_retries + 1):
        try:
            with httpx.Client(timeout=settings.groq_timeout) as client:
                respuesta = client.post(
                    settings.groq_api_url, json=payload, headers=headers
                )
            if respuesta.status_code == 200:
                datos = respuesta.json()
                texto = (
                    datos.get("choices", [{}])[0]
                    .get("message", {})
                    .get("content", "")
                    or ""
                ).strip()
                return {"disponible": True, "texto": texto, "error": None}

            ultimo_error = (
                f"Groq (visión) respondió {respuesta.status_code}: "
                f"{respuesta.text[:300]}"
            )
            logger.warning(
                "Groq visión (intento %s) falló: %s", intento + 1, ultimo_error
            )
        except httpx.HTTPError as error:
            ultimo_error = f"Error de red llamando a Groq (visión): {error}"
            logger.warning(
                "Groq visión (intento %s) error de red: %s", intento + 1, error
            )

    return {
        "disponible": True,
        "texto": None,
        "error": ultimo_error or "No se pudo obtener respuesta de Groq (visión).",
    }


async def clasificar_documento(texto: str) -> dict[str, Any]:
    """Clasifica un documento técnico (TDR, EETT, cotización, CV, etc.)."""
    return await _llamar_groq(
        "Eres un asistente que clasifica documentos de contrataciones públicas "
        "peruanas. Responde solo JSON con las claves: tipo_documento "
        "(TDR, EETT, COTIZACION, CV, FICHA_TECNICA, CATALOGO, DECLARACION_JURADA, "
        "CERTIFICADO u OTRO), confianza (0 a 1) y justificacion (breve).",
        f"Clasifica el siguiente documento:\n\n{_recortar(texto)}",
    )


async def extraer_datos_estructurados(texto: str, tipo_documento: str) -> dict[str, Any]:
    """Extrae los campos estructurados relevantes de un documento técnico."""
    return await _llamar_groq(
        "Eres un asistente que extrae información estructurada de documentos de "
        "contrataciones públicas peruanas. Responde solo JSON con los campos "
        "relevantes que encuentres: objeto, monto, moneda, fechas, plazos, "
        "requisitos, entregables, y cualquier dato numérico o tabular relevante.",
        f"Tipo de documento: {tipo_documento}\n\nExtrae los datos estructurados "
        f"de:\n\n{_recortar(texto)}",
    )


async def analizar_tdr(texto: str) -> dict[str, Any]:
    """Analiza un Términos de Referencia (TDR)."""
    return await _llamar_groq(
        "Eres un especialista en contrataciones públicas peruanas. Analiza "
        "Términos de Referencia (TDR). Responde solo JSON con: objeto, "
        "perfil_requerido, experiencia_minima, entregables (lista), "
        "plazo_ejecucion, requisitos_obligatorios (lista), y observaciones.",
        f"Analiza este TDR:\n\n{_recortar(texto)}",
    )


async def analizar_eett(texto: str) -> dict[str, Any]:
    """Analiza Especificaciones Técnicas (EETT)."""
    return await _llamar_groq(
        "Eres un especialista en contrataciones públicas peruanas. Analiza "
        "Especificaciones Técnicas (EETT) de bienes o suministros. Responde "
        "solo JSON con: objeto, especificaciones_tecnicas (lista de "
        "característica/valor requerido), cantidad, unidad_medida, "
        "requisitos_obligatorios (lista), y observaciones.",
        f"Analiza estas EETT:\n\n{_recortar(texto)}",
    )


async def extraer_datos_cotizacion(texto: str) -> dict[str, Any]:
    """Extrae los datos clave de una cotización de proveedor."""
    return await _llamar_groq(
        "Eres un asistente que extrae datos de cotizaciones de proveedores. "
        "Responde solo JSON con: proveedor, ruc, items (lista de "
        "descripcion/cantidad/precio_unitario/subtotal), moneda, monto_total, "
        "plazo_entrega, validez_oferta y forma_pago.",
        f"Extrae los datos de esta cotización:\n\n{_recortar(texto)}",
    )


async def comparar_tdr_cv(
    tdr_texto: str, cv_texto: str, requisitos: Optional[list[str]] = None
) -> dict[str, Any]:
    """Compara los requisitos de un TDR contra un CV/perfil propuesto.

    Si se pasa `requisitos`, la IA evalúa exactamente esa lista (ni un
    punto más ni menos) en vez de derivarla de nuevo del TDR. Así, cuando
    hay varios proveedores en el mismo expediente, todos se miden con los
    mismos puntos: el primero evaluado fija la lista y los siguientes la
    reciben aquí ya armada.
    """
    if requisitos:
        lista_requisitos = "\n".join(f"- {r}" for r in requisitos)
        instrucciones_lista = (
            "Ya existe una lista fija de requisitos para este TDR, "
            "definida al evaluar a otro proveedor del mismo expediente. "
            "Evalúa el CV contra EXACTAMENTE estos requisitos, en este "
            "mismo orden y redacción, sin agregar, quitar ni reformular "
            f"ninguno (para poder comparar a todos los proveedores con los "
            f"mismos puntos):\n{lista_requisitos}\n\n"
        )
    else:
        instrucciones_lista = ""

    return await _llamar_groq(
        "Eres un evaluador técnico de contrataciones públicas peruanas. "
        "Compara los requisitos del TDR contra el CV del profesional "
        "propuesto. Para cada requisito, sé estricto con la evidencia: solo "
        "márcalo CUMPLE si el CV lo acredita explícitamente. Si el CV no "
        "dice nada al respecto (ni a favor ni en contra), usa NO_ACREDITADO "
        "en vez de asumir que cumple por defecto — nunca le des el "
        "beneficio de la duda a un requisito sin evidencia. El "
        "resultado_general sigue esta regla fija: NO_CUMPLE si algún "
        "requisito es NO_CUMPLE; CUMPLE si todos son CUMPLE; en otro caso "
        "(hay NO_ACREDITADO y ningún NO_CUMPLE) REQUIERE_VALIDACION. El "
        "resumen debe ser coherente con ese resultado. Redacta el resumen "
        "en español claro para el usuario, sin códigos internos como "
        "NO_ACREDITADO o REQUIERE_VALIDACION. Responde solo "
        "JSON con: resultado_general (CUMPLE, NO_CUMPLE o "
        "REQUIERE_VALIDACION), criterios (lista de objetos con: requisito, "
        "resultado (CUMPLE, NO_CUMPLE o NO_ACREDITADO), evidencia, "
        "justificacion), y resumen.",
        f"{instrucciones_lista}TDR:\n{_recortar(tdr_texto)}\n\n---\n\nCV del "
        f"profesional propuesto:\n{_recortar(cv_texto)}",
    )


async def recomendar_proveedor(tdr_texto: str, resumen_evaluaciones: str) -> dict[str, Any]:
    """Compara las evaluaciones TDR-CV de varios proveedores (requisitos y
    montos cotizados) y recomienda a cuál contratar. El `comparativo` llena
    la fila «Análisis de la IA» del cuadro comparativo de la pestaña
    Selección."""
    return await _llamar_groq(
        "Eres un evaluador técnico de contrataciones públicas peruanas. Se te "
        "entregan las evaluaciones individuales de varios proveedores frente a "
        "un mismo TDR, con el resultado de cada requisito y el monto que "
        "cotizó cada uno. Arma un cuadro comparativo y, al final, recomienda "
        "a qué proveedor contratar: primero deben cumplir los requisitos "
        "obligatorios; entre los que cumplen, pesa el menor monto y la mayor "
        "solidez de la evidencia. No inventes datos que no estén en las "
        "evaluaciones. "
        "Responde solo JSON con: resultado_general (CUMPLE si hay al menos un "
        "proveedor recomendable, NO_CUMPLE si ninguno cumple los requisitos, o "
        "REQUIERE_VALIDACION si la información es insuficiente para decidir), "
        "comparativo (lista con un objeto por proveedor, con: proveedor "
        "(la razón social EXACTAMENTE como se te dio), cumple (true/false), "
        "fortalezas (lista breve de puntos a favor), debilidades (lista breve "
        "de puntos en contra o requisitos no acreditados) y justificacion "
        "(una frase)), proveedor_recomendado (razón social EXACTA del "
        "proveedor recomendado, o null si ninguno es recomendable) y resumen "
        "(la sugerencia final: a quién contratar y por qué frente a los "
        "demás, en 2 a 4 frases).",
        f"TDR:\n{_recortar(tdr_texto)}\n\n---\n\nEvaluaciones de los "
        f"proveedores participantes:\n{resumen_evaluaciones[:8000]}",
    )


async def comparar_eett_ficha(eett_texto: str, ficha_texto: str) -> dict[str, Any]:
    """Compara las EETT contra la ficha técnica o catálogo del proveedor."""
    return await _llamar_groq(
        "Eres un evaluador técnico de contrataciones públicas peruanas. "
        "Compara las Especificaciones Técnicas (EETT) contra la ficha técnica "
        "o catálogo presentado por el proveedor. Para cada especificación, sé "
        "estricto con la evidencia: solo márcala CUMPLE si la ficha técnica lo "
        "acredita explícitamente. Si la ficha no dice nada al respecto (ni a "
        "favor ni en contra), usa NO_ACREDITADO en vez de asumir que cumple "
        "por defecto — nunca le des el beneficio de la duda a una "
        "especificación sin evidencia. Responde solo JSON con: "
        "resultado_general (CUMPLE, NO_CUMPLE o REQUIERE_VALIDACION), "
        "criterios (lista de objetos con: especificacion_requerida, "
        "valor_ofertado, resultado (CUMPLE, NO_CUMPLE o NO_ACREDITADO), "
        "justificacion), y resumen. Redacta el resumen en español claro "
        "para el usuario, sin códigos internos de resultado.",
        f"EETT:\n{_recortar(eett_texto)}\n\n---\n\nFicha técnica / catálogo del "
        f"proveedor:\n{_recortar(ficha_texto)}",
    )


async def generar_contenido_json(
    system_prompt: str,
    user_prompt: str,
    max_tokens: Optional[int] = None,
    temperature: Optional[float] = None,
) -> dict[str, Any]:
    """Genera contenido JSON libre con Groq, con `max_tokens`/`temperature`
    propios en vez de los globales de análisis de documentos.

    Usado por el generador de TDR/EETT (`app.services.tdr`), cuyos prompts
    de redacción necesitan respuestas más largas que las de clasificar o
    comparar documentos. El texto de entrada no se recorta (a diferencia
    del resto de funciones de este módulo) porque aquí el prompt ya lo arma
    el llamador con los datos exactos de la contratación, no un documento
    completo.
    """
    return await _llamar_groq(system_prompt, user_prompt, max_tokens=max_tokens, temperature=temperature)
