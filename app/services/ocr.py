"""Extracción de texto híbrida: PyMuPDF (texto nativo) + hasta cuatro
proveedores de OCR en cascada: Hugging Face (nube) → Groq visión (nube,
respaldo) → Gemini/Google AI Studio (nube, segundo respaldo) → PaddleOCR
(local, último recurso).

Diseño:

- Se intenta primero el texto nativo de cada página con PyMuPDF (rápido,
  exacto, sin coste). Solo si el texto nativo de esa página es insuficiente
  se renderiza la página como imagen y se corre OCR sobre ella.
- Si hay un token de Hugging Face configurado, se intenta primero (más
  rápido, no consume la CPU local). Si falla o no hay token, se prueba con
  el modelo con visión de Groq, luego con Gemini — cada uno es una
  cuenta/cuota distinta, así que cuando una se queda sin créditos, la
  siguiente puede seguir funcionando. Si las tres fallan o no están
  configuradas, y `OCR_LOCAL_ENABLED` sigue activo, se usa PaddleOCR local —
  nunca se detiene el procesamiento por falta de una sola de las opciones.
- Con `OCR_LOCAL_ENABLED=false` nunca se instancia ni se usa PaddleOCR: si
  los tres proveedores en la nube fallan, la página conserva su texto
  nativo.
- El motor PaddleOCR (cuando está habilitado) se carga una sola vez por
  proceso (instanciarlo toma varios segundos) y se reutiliza entre páginas y
  entre documentos.
- Un error en una página no interrumpe el procesamiento de las demás.
"""

from __future__ import annotations

import base64
import hashlib
import logging
from typing import Any, Optional

import fitz  # PyMuPDF

from app.config import cfg
from app.integrations import google_ai, groq_ai

logger = logging.getLogger(__name__)

try:
    from paddleocr import PaddleOCR

    OCR_AVAILABLE = True
except Exception:  # ImportError u otros problemas de carga nativa (DLL, etc.)
    PaddleOCR = None  # type: ignore[assignment]
    OCR_AVAILABLE = False

try:
    from huggingface_hub import InferenceClient

    CLOUD_OCR_AVAILABLE = True
except Exception:  # ImportError u otros problemas de carga
    InferenceClient = None  # type: ignore[assignment]
    CLOUD_OCR_AVAILABLE = False


_engine: Optional["PaddleOCR"] = None
_engine_failed = False
_cloud_client: Optional["InferenceClient"] = None


def _get_engine() -> Optional["PaddleOCR"]:
    """Instancia PaddleOCR una única vez por proceso (carga de modelos)."""
    global _engine, _engine_failed

    if not OCR_AVAILABLE or _engine_failed:
        return None
    if _engine is not None:
        return _engine

    settings = cfg()
    try:
        _engine = PaddleOCR(
            lang=settings.ocr_lang,
            device="cpu",
            use_textline_orientation=True,
            use_doc_orientation_classify=True,
            use_doc_unwarping=True,
        )
    except Exception as error:
        logger.error("No se pudo inicializar PaddleOCR: %s", error)
        _engine_failed = True
        return None

    return _engine


def _get_cloud_client() -> Optional["InferenceClient"]:
    """Instancia el cliente de Hugging Face una única vez por proceso."""
    global _cloud_client

    settings = cfg()
    if not CLOUD_OCR_AVAILABLE or not settings.huggingface_token:
        return None
    if _cloud_client is None:
        _cloud_client = InferenceClient(
            api_key=settings.huggingface_token,
            timeout=settings.ocr_cloud_timeout,
        )
    return _cloud_client


def _ocr_page_cloud(page: "fitz.Page", dpi: int) -> dict[str, Any]:
    """Extrae el texto de una página usando un modelo con visión en la nube."""
    settings = cfg()
    client = _get_cloud_client()
    if client is None:
        raise RuntimeError("El OCR en la nube no está configurado.")

    pixmap = page.get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72))
    imagen_base64 = base64.b64encode(pixmap.tobytes("png")).decode("utf-8")
    image_url = f"data:image/png;base64,{imagen_base64}"

    respuesta = client.chat.completions.create(
        model=settings.ocr_cloud_model,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "Extrae todo el texto de este documento en español, "
                            "tal como aparece, respetando el orden de lectura. "
                            "Si hay tablas, devuélvelas en formato Markdown. No "
                            "agregues comentarios ni explicaciones, solo el "
                            "contenido del documento."
                        ),
                    },
                    {"type": "image_url", "image_url": {"url": image_url}},
                ],
            }
        ],
        max_tokens=settings.ocr_cloud_max_tokens,
    )

    texto = (respuesta.choices[0].message.content or "").strip()
    # El modelo con visión no da una confianza calibrada por palabra como un
    # motor OCR clásico; se deja explícito en vez de simular un número.
    return {"texto": texto, "confianza": None, "fragmentos_baja_confianza": []}


def _ocr_page_groq_vision(page: "fitz.Page", dpi: int) -> dict[str, Any]:
    """Extrae el texto de una página usando el modelo con visión de Groq.

    Segundo proveedor en la nube: se prueba cuando Hugging Face no está
    configurado o falla (p. ej. créditos agotados). Al ser una cuenta/cuota
    distinta, permite seguir sin depender de OCR local.
    """
    settings = cfg()
    pixmap = page.get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72))
    imagen_base64 = base64.b64encode(pixmap.tobytes("png")).decode("utf-8")

    resultado = groq_ai.ocr_imagen_groq(imagen_base64)
    if not resultado["disponible"] or resultado["error"]:
        raise RuntimeError(resultado["error"] or "Groq (visión) no disponible.")

    return {
        "texto": resultado["texto"] or "",
        "confianza": None,
        "fragmentos_baja_confianza": [],
    }


def _ocr_page_google_vision(page: "fitz.Page", dpi: int) -> dict[str, Any]:
    """Extrae el texto de una página usando Gemini (Google AI Studio).

    Tercer proveedor en la nube: se prueba cuando Hugging Face y Groq visión
    fallan o no están configurados. Al ser otra cuenta/cuota distinta,
    permite seguir sin depender de OCR local.
    """
    pixmap = page.get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72))
    imagen_base64 = base64.b64encode(pixmap.tobytes("png")).decode("utf-8")

    resultado = google_ai.ocr_imagen_google(imagen_base64)
    if not resultado["disponible"] or resultado["error"]:
        raise RuntimeError(resultado["error"] or "Gemini no disponible.")

    return {
        "texto": resultado["texto"] or "",
        "confianza": None,
        "fragmentos_baja_confianza": [],
    }


def _is_text_sufficient(texto: str, minimo: int) -> bool:
    """Heurística por página: ¿el texto nativo alcanza o hace falta OCR?"""
    return len(texto.strip()) >= minimo


def _ocr_page(page: "fitz.Page", dpi: int) -> dict[str, Any]:
    """Renderiza una página y corre OCR, devolviendo texto y confianza."""
    engine = _get_engine()
    if engine is None:
        raise RuntimeError("El motor OCR (PaddleOCR) no está disponible.")

    # Respeta la rotación declarada en el propio PDF antes de rasterizar.
    matrix = fitz.Matrix(dpi / 72, dpi / 72)
    pixmap = page.get_pixmap(matrix=matrix, colorspace=fitz.csRGB, alpha=False)
    image = pixmap.samples  # bytes RGB crudos
    import numpy as np

    array = np.frombuffer(image, dtype=np.uint8).reshape(
        pixmap.height, pixmap.width, 3
    )

    resultados = engine.predict(array)

    lineas: list[tuple[float, float, str, float]] = []
    for resultado in resultados:
        textos = resultado.get("rec_texts") or []
        puntajes = resultado.get("rec_scores") or []
        cajas = resultado.get("rec_polys")
        if cajas is None:
            cajas = resultado.get("dt_polys") or [None] * len(textos)

        for texto, score, caja in zip(textos, puntajes, cajas):
            if not texto or not texto.strip():
                continue
            if caja is not None:
                xs = [punto[0] for punto in caja]
                ys = [punto[1] for punto in caja]
                x_promedio = sum(xs) / len(xs)
                y_promedio = sum(ys) / len(ys)
            else:
                x_promedio = y_promedio = 0.0
            lineas.append((y_promedio, x_promedio, texto.strip(), float(score)))

    if not lineas:
        return {"texto": "", "confianza": None, "fragmentos_baja_confianza": []}

    # Orden de lectura: agrupa por filas (tolerancia vertical) y dentro de
    # cada fila ordena de izquierda a derecha, para no mezclar columnas ni
    # romper el orden de tablas.
    lineas.sort(key=lambda item: item[0])
    alto_linea = max(pixmap.height * 0.012, 8.0)
    filas: list[list[tuple[float, float, str, float]]] = []
    for linea in lineas:
        if filas and abs(linea[0] - filas[-1][-1][0]) <= alto_linea:
            filas[-1].append(linea)
        else:
            filas.append([linea])

    texto_final: list[str] = []
    confianzas: list[float] = []
    bajos: list[dict[str, Any]] = []
    umbral = cfg().ocr_low_confidence_threshold

    for fila in filas:
        fila.sort(key=lambda item: item[1])
        texto_final.append(" ".join(item[2] for item in fila))
        for item in fila:
            confianzas.append(item[3])
            if item[3] < umbral:
                bajos.append({"texto": item[2], "confianza": round(item[3], 3)})

    confianza_promedio = sum(confianzas) / len(confianzas) if confianzas else None

    return {
        "texto": "\n".join(texto_final),
        "confianza": confianza_promedio,
        "fragmentos_baja_confianza": bajos,
    }


def process_pdf(raw: bytes) -> dict[str, Any]:
    """Procesa un PDF completo con el flujo híbrido y devuelve el resultado.

    Devuelve un diccionario con: texto_completo, total_paginas,
    paginas_con_ocr, ocr_utilizado, confianza_promedio,
    fragmentos_baja_confianza, errores_por_pagina, hash_sha256,
    motor_utilizado.
    """
    settings = cfg()
    hash_sha256 = hashlib.sha256(raw).hexdigest()

    documento = fitz.open(stream=raw, filetype="pdf")
    total_paginas = len(documento)

    if settings.ocr_max_pages and total_paginas > settings.ocr_max_pages:
        documento.close()
        raise ValueError(
            f"El documento tiene {total_paginas} páginas y supera el límite de "
            f"{settings.ocr_max_pages} páginas permitido para el análisis con IA."
        )

    textos_por_pagina: list[str] = []
    paginas_con_ocr = 0
    confianzas: list[float] = []
    fragmentos_baja_confianza: list[dict[str, Any]] = []
    errores_por_pagina: dict[int, str] = {}
    ocr_intentado = False
    motores_usados: set[str] = set()
    cloud_disponible = CLOUD_OCR_AVAILABLE and bool(settings.huggingface_token)
    groq_vision_disponible = settings.groq_enabled and bool(settings.groq_api_key)
    google_vision_disponible = bool(settings.google_api_key)
    local_disponible = OCR_AVAILABLE and settings.ocr_local_enabled
    ocr_disponible = (
        cloud_disponible
        or groq_vision_disponible
        or google_vision_disponible
        or local_disponible
    ) and settings.ocr_enabled

    for indice, pagina in enumerate(documento):
        numero_pagina = indice + 1
        try:
            texto_nativo = pagina.get_text("text") or ""
        except Exception as error:
            errores_por_pagina[numero_pagina] = f"Error leyendo texto nativo: {error}"
            texto_nativo = ""

        if _is_text_sufficient(texto_nativo, settings.ocr_min_chars_per_page):
            textos_por_pagina.append(texto_nativo)
            continue

        if not ocr_disponible:
            # Sin ningún motor OCR: se conserva lo que haya de texto nativo
            # (aunque sea poco) en vez de perder la página entera.
            textos_por_pagina.append(texto_nativo)
            continue

        ocr_intentado = True
        resultado_ocr = None
        error_hf: Optional[Exception] = None
        error_groq_vision: Optional[Exception] = None
        error_google_vision: Optional[Exception] = None
        error_local: Optional[Exception] = None

        if cloud_disponible:
            try:
                resultado_ocr = _ocr_page_cloud(pagina, settings.ocr_cloud_dpi)
                motores_usados.add("HuggingFace Qwen2.5-VL")
            except Exception as error:
                error_hf = error
                logger.warning(
                    "OCR en Hugging Face falló en la página %s, se prueba el "
                    "siguiente proveedor: %s",
                    numero_pagina, error,
                )

        if resultado_ocr is None and groq_vision_disponible:
            try:
                resultado_ocr = _ocr_page_groq_vision(pagina, settings.ocr_cloud_dpi)
                motores_usados.add(f"Groq visión ({settings.groq_vision_model})")
            except Exception as error:
                error_groq_vision = error
                logger.warning(
                    "OCR con Groq (visión) falló en la página %s, se prueba el "
                    "siguiente proveedor: %s",
                    numero_pagina, error,
                )

        if resultado_ocr is None and google_vision_disponible:
            try:
                resultado_ocr = _ocr_page_google_vision(pagina, settings.ocr_cloud_dpi)
                motores_usados.add(f"Gemini ({settings.google_vision_model})")
            except Exception as error:
                error_google_vision = error
                logger.warning(
                    "OCR con Gemini falló en la página %s, se prueba el "
                    "siguiente proveedor: %s",
                    numero_pagina, error,
                )

        if resultado_ocr is None and local_disponible:
            try:
                resultado_ocr = _ocr_page(pagina, settings.ocr_render_dpi)
                motores_usados.add("PaddleOCR")
            except Exception as error:
                error_local = error
                logger.warning("OCR local falló en la página %s: %s", numero_pagina, error)

        if resultado_ocr is None:
            errores = {
                "HuggingFace": error_hf,
                "Groq visión": error_groq_vision,
                "Gemini": error_google_vision,
                "PaddleOCR": error_local,
            }
            detalle_error = "; ".join(
                f"{nombre}: {error}" for nombre, error in errores.items() if error
            )
            if detalle_error and numero_pagina not in errores_por_pagina:
                errores_por_pagina[numero_pagina] = detalle_error
            textos_por_pagina.append(texto_nativo)
            continue

        textos_por_pagina.append(resultado_ocr["texto"] or texto_nativo)
        if resultado_ocr["texto"]:
            paginas_con_ocr += 1
        if resultado_ocr["confianza"] is not None:
            confianzas.append(resultado_ocr["confianza"])
        for fragmento in resultado_ocr["fragmentos_baja_confianza"]:
            fragmento["pagina"] = numero_pagina
            fragmentos_baja_confianza.append(fragmento)

    documento.close()

    texto_completo = "\n\n".join(
        f"[PÁGINA {i + 1}]\n{texto}" for i, texto in enumerate(textos_por_pagina)
    )

    if (
        not cloud_disponible
        and not groq_vision_disponible
        and not google_vision_disponible
        and not local_disponible
    ):
        motor_utilizado = "PyMuPDF (OCR no disponible)"
    elif not settings.ocr_enabled:
        motor_utilizado = "PyMuPDF (OCR deshabilitado)"
    elif motores_usados:
        motor_utilizado = "PyMuPDF+" + "+".join(sorted(motores_usados))
    elif ocr_intentado:
        motor_utilizado = "PyMuPDF (OCR intentado sin resultados)"
    else:
        motor_utilizado = "PyMuPDF"

    return {
        "texto_completo": texto_completo,
        "total_paginas": total_paginas,
        "paginas_con_ocr": paginas_con_ocr,
        "ocr_utilizado": paginas_con_ocr > 0,
        "confianza_promedio": (
            round(sum(confianzas) / len(confianzas), 3) if confianzas else None
        ),
        "fragmentos_baja_confianza": fragmentos_baja_confianza,
        "errores_por_pagina": errores_por_pagina,
        "hash_sha256": hash_sha256,
        "motor_utilizado": motor_utilizado,
    }
