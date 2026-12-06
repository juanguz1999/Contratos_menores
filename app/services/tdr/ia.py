"""Generación de contenido TDR/EETT con IA: Groq primero, Qwen local complementa.

Mismo patrón de doble proveedor que el generador standalone TDR_AMSAC
original: Groq responde rápido y sirve de base; si deja campos vacíos o
falla del todo, un modelo local Qwen (LAN interna de AMSAC) intenta
completar solo esos campos. A diferencia del original, Groq se llama a
través de `app.integrations.groq_ai` (misma cuenta que usa el resto de la
aplicación para análisis de documentos) en vez de una API key propia.
"""

import json
import re
from typing import Any, Optional

import httpx

from app.config import cfg
from app.integrations import groq_ai

SYSTEM_PROMPT = (
    "Eres un asistente especializado en redacción de documentos "
    "de contratación pública y gestión de proyectos en Perú para Activos Mineros S.A.C. (AMSAC)."
)


def build_reglas_y_datos(p: dict[str, Any]) -> str:
    denominacion = p.get("denominacion", "").strip() or "N/A"
    contexto = p.get("contexto", "").strip()
    area = p.get("area_usuaria", "").strip() or "N/A"
    plazo = p.get("plazo", "").strip() or "N/A"
    monto = p.get("monto", "").strip() or "N/A"

    bloque_contexto = ""
    if contexto:
        bloque_contexto = f"INSTRUCCIONES DEL USUARIO (PRIORIDAD MÁXIMA):\n{contexto}\n\n"

    return (
        f"REGLAS (Ley N 32069 y D.S. N 009-2025-EF):\n"
        f"- Contratacion menor a 8 UIT\n"
        f"- Experiencia: solo monto facturado acumulado, NUNCA en tiempo\n"
        f"- Penalidades: entre 0.5% y 2% del monto\n"
        f"- NO inventes siglas, acronimos ni terminos inexistentes\n"
        f"- NO incluyas instrucciones genéricas en el texto generado\n"
        f"- Espanol formal de Peru\n"
        f"- RESPONDE SOLO JSON VALIDO, sin texto adicional\n\n"
        f"{bloque_contexto}"
        f"CLASIFICACIÓN AUTOMÁTICA — Lee la DENOMINACIÓN y el CONTEXTO para identificar "
        f"la naturaleza REAL de la contratación. Adaptar TODO el contenido generado.\n\n"
        f"DATOS DE LA CONTRATACIÓN:\n"
        f"- Denominacion: {denominacion}\n"
        f"- Area usuaria: {area}\n"
        f"- Plazo: {plazo}\n"
        f"- Monto: {monto}\n"
        f"- Contexto adicional: {contexto if contexto else 'No proporcionado'}\n\n"
    )


def _limpiar_json_raw(raw_text: Optional[str]) -> str:
    """Extrae y sanea el JSON que devuelve un modelo que no soporta modo JSON
    estricto (bloques ```json, saltos de línea sin escapar dentro de strings, etc.)."""
    if not raw_text:
        return ""

    marker = "`" * 3
    match = re.search(marker + r"(?:json)?\s*([\s\S]*?)" + marker, raw_text)
    if match:
        raw_text = match.group(1).strip()

    cleaned = re.sub(r"^" + marker + r"(?:json)?\s*", "", raw_text).strip()

    if not cleaned.endswith("}"):
        last_brace = cleaned.rfind("}")
        if last_brace > 0:
            cleaned = cleaned[:last_brace + 1]

    result = []
    in_string = False
    escape_next = False
    for char in cleaned:
        if escape_next:
            result.append(char)
            escape_next = False
            continue
        if char == "\\":
            result.append(char)
            escape_next = True
            continue
        if char == '"':
            in_string = not in_string
            result.append(char)
            continue
        if in_string:
            if char == "\n":
                result.append("\\n")
                continue
            if char == "\r":
                result.append("\\r")
                continue
            if char == "\t":
                result.append("\\t")
                continue
        result.append(char)
    return "".join(result)


def _es_campo_vacio(valor: Any) -> bool:
    if valor is None:
        return True
    if isinstance(valor, list):
        return len(valor) == 0
    if isinstance(valor, str):
        valor_limpio = valor.strip()
        if len(valor_limpio) < 5:
            return True
        genericos = ["[completar", "[indicar", "[describir", "no proporcionado"]
        if any(g in valor_limpio.lower() for g in genericos):
            return True
    return False


async def _consultar_groq(prompt: str) -> Optional[dict[str, Any]]:
    settings = cfg()
    respuesta = await groq_ai.generar_contenido_json(
        SYSTEM_PROMPT, prompt,
        max_tokens=settings.tdr_ia_max_tokens,
        temperature=settings.tdr_ia_temperature,
    )
    if respuesta.get("resultado") is not None:
        return respuesta["resultado"]

    bruto = respuesta.get("bruto")
    if bruto:
        cleaned = _limpiar_json_raw(bruto)
        if cleaned:
            try:
                return json.loads(cleaned)
            except json.JSONDecodeError:
                return None
    return None


async def _consultar_local(prompt: str) -> Optional[dict[str, Any]]:
    settings = cfg()
    if not settings.tdr_ia_local_enabled:
        return None

    payload = {
        "model": settings.tdr_ia_local_model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        "temperature": settings.tdr_ia_temperature,
        "max_tokens": settings.tdr_ia_max_tokens,
    }

    for _intento in range(settings.tdr_ia_retries + 1):
        try:
            async with httpx.AsyncClient(timeout=settings.tdr_ia_local_timeout) as client:
                resp = await client.post(settings.tdr_ia_local_url, json=payload)
            resp.raise_for_status()
            raw_text = resp.json()["choices"][0]["message"]["content"].strip()
            cleaned = _limpiar_json_raw(raw_text)
            if not cleaned:
                continue
            return json.loads(cleaned)
        except (httpx.HTTPError, json.JSONDecodeError, KeyError, IndexError):
            continue
    return None


async def consultar_ia_json(prompt: str) -> dict[str, Any]:
    """Groq primero; si falla del todo o deja campos vacíos, Qwen local completa."""
    resultado_groq = await _consultar_groq(prompt)

    if resultado_groq is None:
        resultado_local = await _consultar_local(prompt)
        if resultado_local is not None:
            return resultado_local
        return {"error": "Ambos proveedores de IA fallaron"}

    campos_vacios = [k for k, v in resultado_groq.items() if _es_campo_vacio(v)]
    if not campos_vacios:
        return resultado_groq

    resultado_local = await _consultar_local(prompt)
    if resultado_local is None:
        return resultado_groq

    for campo in campos_vacios:
        if campo in resultado_local and not _es_campo_vacio(resultado_local[campo]):
            resultado_groq[campo] = resultado_local[campo]

    return resultado_groq


def formatear_contenido_ia(contenido_ia: dict[str, Any]) -> dict[str, str]:
    formateado: dict[str, str] = {}
    campos_sin_prefijo = {"obligaciones_contratista", "obligaciones_entidad"}
    campos_con_vinetas = {
        "servicios_similares", "medidas_control", "normas_reglamentos",
        "prestaciones_accesorias", "documentacion_pago", "personal_clave_perfil",
    }

    for key, value in contenido_ia.items():
        if key == "error":
            continue

        if isinstance(value, list):
            lineas = []
            sin_prefijo = key in campos_sin_prefijo
            usar_vinetas = key in campos_con_vinetas

            for i, item in enumerate(value, 1):
                if isinstance(item, dict):
                    partes = [f"{k}: {v}" for k, v in item.items()]
                    if sin_prefijo:
                        lineas.append(" | ".join(partes))
                    elif usar_vinetas:
                        lineas.append("- " + " | ".join(partes))
                    else:
                        lineas.append(f"{i}. " + " | ".join(partes))
                else:
                    texto = str(item).strip()
                    texto = re.sub(r"^\d+[\.\)\-]\s*", "", texto)
                    texto = re.sub(r"^[-\u2022]\s*", "", texto)
                    if sin_prefijo:
                        lineas.append(texto)
                    elif usar_vinetas:
                        lineas.append(f"- {texto}")
                    else:
                        lineas.append(f"{i}. {texto}")
            formateado[key] = "\n".join(lineas)

        elif isinstance(value, dict):
            lineas = [f"- {k}: {v}" for k, v in value.items()]
            formateado[key] = "\n".join(lineas)

        else:
            texto = str(value).strip()
            if key in campos_sin_prefijo:
                lineas_limpias = []
                for linea in texto.split("\n"):
                    linea = re.sub(r"^\s*[-\u2022]\s*", "", linea)
                    linea = re.sub(r"^\s*\d+[\.\)\-]\s*", "", linea)
                    lineas_limpias.append(linea)
                texto = "\n".join(lineas_limpias)
            formateado[key] = texto

    for key in formateado:
        texto = formateado[key]
        if re.search(r"\b[a-d]\)", texto):
            texto = re.sub(r"\s*\b([b-d])\)", r"\n\1)", texto)
            formateado[key] = texto

    return formateado


def aplicar_ia(params: dict[str, Any], contenido_ia: dict[str, Any], tipo: str) -> bool:
    if "error" in contenido_ia:
        return False

    formateado = formatear_contenido_ia(contenido_ia)
    campos_aplicados = 0
    for key, value in formateado.items():
        valor_actual = params.get(key, "")
        if not valor_actual or (isinstance(valor_actual, str) and not valor_actual.strip()) or valor_actual == "[COMPLETAR MANUALMENTE]":
            params[key] = value
            campos_aplicados += 1
    return campos_aplicados > 0
