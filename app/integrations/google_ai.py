"""OCR de respaldo con Gemini (Google AI Studio).

Tercer proveedor de OCR en la nube (después de Hugging Face y Groq visión):
al ser una cuenta y cuota completamente distintas, sirve para seguir
procesando páginas escaneadas cuando los otros dos fallan o se quedan sin
créditos, sin depender de OCR local.

Nota sobre el nivel gratuito: el free tier de Gemini tiene límites de
solicitudes por minuto (RPM) y por día (RPD) bastante bajos, así que es
normal recibir errores 429 (RESOURCE_EXHAUSTED) si se procesan varias
páginas escaneadas seguidas. Google indica cuánto esperar en el propio
cuerpo del error (`retryDelay`); se respeta ese valor antes de reintentar.
"""

import logging
import re
import time
from typing import Any, Optional

import httpx

from app.config import cfg

logger = logging.getLogger(__name__)

_MAX_ESPERA_RATE_LIMIT_SEGUNDOS = 30


def _tiempo_espera_retry(respuesta: httpx.Response) -> float:
    """Extrae `retryDelay` (p. ej. "20s") del error 429 de Gemini, si viene."""
    try:
        detalles = respuesta.json().get("error", {}).get("details", [])
        for detalle in detalles:
            retry_delay = detalle.get("retryDelay")
            if retry_delay:
                coincidencia = re.match(r"([\d.]+)s?", str(retry_delay))
                if coincidencia:
                    return min(
                        float(coincidencia.group(1)), _MAX_ESPERA_RATE_LIMIT_SEGUNDOS
                    )
    except Exception:
        pass
    return min(5.0, _MAX_ESPERA_RATE_LIMIT_SEGUNDOS)


def ocr_imagen_google(imagen_base64: str) -> dict[str, Any]:
    """OCR de una página escaneada con Gemini (Google AI Studio).

    Llamada síncrona (con `httpx.Client`), porque `process_pdf` corre en un
    threadpool, no en el event loop. Devuelve {"disponible": bool,
    "texto": str | None, "error": str | None}.
    """
    settings = cfg()

    if not settings.google_api_key:
        return {
            "disponible": False,
            "texto": None,
            "error": "Google AI (Gemini) no tiene API key configurada.",
        }

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.google_vision_model}:generateContent"
    )
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": settings.google_api_key,
    }
    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": (
                            "Extrae todo el texto de este documento en español, "
                            "tal como aparece, respetando el orden de lectura. Si "
                            "hay tablas, devuélvelas en formato Markdown. No "
                            "agregues comentarios ni explicaciones, solo el "
                            "contenido del documento."
                        )
                    },
                    {
                        "inline_data": {
                            "mime_type": "image/png",
                            "data": imagen_base64,
                        }
                    },
                ]
            }
        ],
        "generationConfig": {
            "maxOutputTokens": settings.google_vision_max_tokens,
        },
    }

    ultimo_error: Optional[str] = None
    for intento in range(settings.google_retries + 1):
        try:
            with httpx.Client(timeout=settings.google_timeout) as client:
                respuesta = client.post(url, json=payload, headers=headers)
            if respuesta.status_code == 200:
                datos = respuesta.json()
                candidatos = datos.get("candidates") or []
                texto = ""
                if candidatos:
                    partes = candidatos[0].get("content", {}).get("parts", [])
                    texto = "".join(
                        parte.get("text", "") for parte in partes
                    ).strip()
                return {"disponible": True, "texto": texto, "error": None}

            ultimo_error = (
                f"Gemini respondió {respuesta.status_code}: {respuesta.text[:300]}"
            )

            if respuesta.status_code == 429 and intento < settings.google_retries:
                espera = _tiempo_espera_retry(respuesta)
                logger.warning(
                    "Gemini (intento %s) alcanzó el límite de tasa (free tier); "
                    "se espera %.1fs antes de reintentar: %s",
                    intento + 1, espera, ultimo_error,
                )
                time.sleep(espera)
                continue

            logger.warning(
                "Gemini (intento %s) falló: %s", intento + 1, ultimo_error
            )
        except httpx.HTTPError as error:
            ultimo_error = f"Error de red llamando a Gemini: {error}"
            logger.warning(
                "Gemini (intento %s) error de red: %s", intento + 1, error
            )

    return {
        "disponible": True,
        "texto": None,
        "error": ultimo_error or "No se pudo obtener respuesta de Gemini.",
    }
