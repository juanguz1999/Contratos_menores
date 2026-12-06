"""Revisión opcional de consistencia del PDF vigente de un TDR/EETT."""

import asyncio
import json
import logging
from pathlib import Path

from fastapi.concurrency import run_in_threadpool

from app.db import Session
from app.integrations import groq_ai
from app.models import Auditoria
from app.services.ocr import process_pdf

logger = logging.getLogger(__name__)
EVENTO = "REVISION_INTEGRAL_TDR_IA"


def _bloques(texto: str, tamano: int = 5400) -> list[str]:
    """Divide sin descartar caracteres y conserva las marcas de página."""
    return [texto[i:i + tamano] for i in range(0, len(texto), tamano)]


async def _consultar_con_espera(system_prompt: str, user_prompt: str, max_tokens: int) -> dict:
    """Reintenta los fallos temporales de cuota sin perder el avance del PDF."""
    respuesta = {}
    for intento in range(3):
        respuesta = await asyncio.wait_for(
            groq_ai.generar_contenido_json(
                system_prompt, user_prompt, max_tokens=max_tokens, temperature=0.1,
            ),
            timeout=180,
        )
        if not respuesta.get("error") and isinstance(respuesta.get("resultado"), dict):
            return respuesta
        if intento < 2:
            await asyncio.sleep(30 * (intento + 1))
    return respuesta


async def ejecutar(auditoria_id: int, ruta: str, tipo: str) -> None:
    """Trabaja fuera de la solicitud HTTP y publica avance en Auditoria."""
    with Session() as db:
        fila = db.get(Auditoria, auditoria_id)
        if fila is None:
            return
        estado = json.loads(fila.detalle or "{}")
        try:
            raw = await run_in_threadpool(Path(ruta).read_bytes)
            pdf = await run_in_threadpool(process_pdf, raw)
            texto = (pdf.get("texto_completo") or "").strip()
            if len(texto) < 80:
                raise ValueError("No se pudo extraer texto suficiente del PDF para revisar el documento completo.")
            bloques = _bloques(texto)
            estado.update(total_bloques=len(bloques), bloques_revisados=0,
                          paginas=pdf.get("total_paginas", 0), hallazgos=[])
            fila.detalle = json.dumps(estado, ensure_ascii=False)
            db.commit()

            resumenes: list[str] = []
            for indice, bloque in enumerate(bloques, 1):
                respuesta = await _consultar_con_espera(
                        "Eres revisor de TDR/EETT de contrataciones peruanas. Revisa SOLO el texto recibido. "
                        "Busca contradicciones, cifras, fechas o plazos incompatibles, referencias cruzadas "
                        "incorrectas, requisitos ambiguos, vacíos relevantes y errores de coherencia. "
                        "No inventes normas ni hallazgos. Prioriza hasta 5 hallazgos claros por parte y "
                        "redacta cada explicación y sugerencia en una frase breve. Responde JSON con 'resumen' breve y 'hallazgos' "
                        "(lista de objetos: tipo, severidad [alta/media/baja], pagina, evidencia, explicacion, sugerencia). "
                        "Cita la evidencia textual breve y la página; si no hay hallazgos, devuelve lista vacía.",
                        f"Documento {tipo}; bloque {indice}/{len(bloques)}. Analiza todo este bloque:\n\n{bloque}",
                        max_tokens=1200,
                )
                if respuesta.get("error") or not isinstance(respuesta.get("resultado"), dict):
                    motivo = " por un límite temporal del servicio" if "límite temporal" in str(respuesta.get("error")) else ""
                    raise RuntimeError(f"La IA no pudo completar la parte {indice} de {len(bloques)}{motivo}. Puede reintentar la revisión.")
                datos = respuesta["resultado"]
                hallazgos = datos.get("hallazgos")
                if not isinstance(hallazgos, list):
                    raise RuntimeError(f"La IA no devolvió hallazgos válidos en el bloque {indice}.")
                for hallazgo in hallazgos:
                    if isinstance(hallazgo, dict):
                        estado["hallazgos"].append({
                            clave: str(hallazgo.get(clave) or "")[:1200]
                            for clave in ("tipo", "severidad", "pagina", "evidencia", "explicacion", "sugerencia")
                        })
                resumenes.append(str(datos.get("resumen") or "")[:500])
                estado["bloques_revisados"] = indice
                fila.detalle = json.dumps(estado, ensure_ascii=False)
                db.commit()
                if indice < len(bloques):
                    await asyncio.sleep(10)

            # Segunda pasada: contradicciones entre partes distantes del PDF.
            if len(bloques) > 1:
                await asyncio.sleep(10)
                respuesta = await _consultar_con_espera(
                        "Compara los resúmenes de todas las partes de un mismo TDR/EETT. "
                        "Señala solo contradicciones ENTRE partes respaldadas por los resúmenes. "
                        "Responde JSON con 'resumen' y 'hallazgos' (lista de objetos: tipo, severidad, "
                        "pagina, evidencia, explicacion, sugerencia). Si no hay contradicciones, lista vacía.",
                        "\n".join(f"Parte {i}: {r}" for i, r in enumerate(resumenes, 1)),
                        max_tokens=1000,
                )
                if respuesta.get("error") or not isinstance(respuesta.get("resultado"), dict):
                    raise RuntimeError("La revisión cruzada entre secciones no se completó.")
                datos = respuesta["resultado"]
                for hallazgo in datos.get("hallazgos") or []:
                    if isinstance(hallazgo, dict):
                        estado["hallazgos"].append({
                            clave: str(hallazgo.get(clave) or "")[:1200]
                            for clave in ("tipo", "severidad", "pagina", "evidencia", "explicacion", "sugerencia")
                        })
                estado["resumen"] = str(datos.get("resumen") or "Revisión completada.")[:1000]
            else:
                estado["resumen"] = resumenes[0] or "Revisión completada."
            estado["estado"] = "EXITOSO"
            fila.resultado = "EXITOSO"
            fila.detalle = json.dumps(estado, ensure_ascii=False)
            db.commit()
        except Exception as error:
            logger.exception("Revisión integral con IA falló para auditoría %s", auditoria_id)
            estado["estado"] = "ERROR"
            estado["error"] = str(error)[:500]
            fila.resultado = "ERROR"
            fila.detalle = json.dumps(estado, ensure_ascii=False)
            db.commit()
