"""Generador de TDR (servicios) y EETT (bienes) con IA.

Página independiente (no ligada a un expediente): cualquier usuario
autenticado llena el formulario, la IA completa los campos que se dejan
vacíos y descarga el .docx resultante para adjuntarlo manualmente donde
corresponda. Es la adaptación del generador standalone TDR_AMSAC al esquema
de esta app; el armado del documento vive en `app.services.tdr`.
"""

import io
import json
import logging
import re
import secrets
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from app.template_engine import Jinja2Templates
from sqlalchemy.orm import Session

from app import areas, permissions
from app.config import cfg
from app.db import get_db
from app.routes.web import ctx
from app.services import completado_ia_config
from app.services.tdr import generator

router = APIRouter()
logger = logging.getLogger(__name__)
templates = Jinja2Templates(directory=str(Path(__file__).parents[1] / "templates"))


@router.get("/tdr", response_class=HTMLResponse)
def formulario(request: Request, db: Session = Depends(get_db)):
    if not isinstance(request.session.get("user"), dict):
        return RedirectResponse(url="/login", status_code=303)
    permissions.require_login(request, db)

    return templates.TemplateResponse(
        "tdr_form.html",
        ctx(
            request, "tdr",
            # Catálogo central de áreas y UIT vigente (UIT_VALOR en .env).
            areas_usuarias=areas.opciones(),
            uit_valor=cfg().uit_valor,
            completado_ia_habilitado=completado_ia_config.estado(db).habilitado,
        ),
    )


def _error_generacion(status_code: int, mensaje: str, error: Exception) -> JSONResponse:
    """Respuesta JSON {"detail": ...} para el fetch de tdr_form.html.

    Nunca expone el nombre ni el texto técnico de la excepción: el detalle
    queda en el log con un código de referencia que se le muestra al usuario.
    """
    referencia = secrets.token_hex(4).upper()
    logger.error(
        "[%s] Error generando TDR/EETT: %s",
        referencia, error, exc_info=(type(error), error, error.__traceback__),
    )
    return JSONResponse(
        {
            "detail": (
                f"{mensaje} Si el problema persiste, comuníquese con el administrador "
                f"del sistema e indique el código de referencia {referencia}."
            ),
            "referencia": referencia,
        },
        status_code=status_code,
    )


# Campos que tdr_form.html marca como required, con el texto de su etiqueta.
_OBLIGATORIOS_COMUNES = {
    "denominacion": "Denominación de la contratación",
    "plazo": "Plazo de ejecución / entrega",
    "monto": "Monto estimado (S/)",
    "forma_pago": "Forma de pago",
    "area_conformidad": "Área que otorga conformidad",
    "admin_titular": "Administrador del contrato (titular)",
    "admin_suplente": "Administrador del contrato (suplente)",
}
_OBLIGATORIOS_BIENES = {
    "area_recepcion": "Área que recibe los bienes",
}
# Mismo patrón que el input #monto del formulario.
_PATRON_MONTO = re.compile(r"[0-9]{1,3}(,?[0-9]{3})*(\.[0-9]{1,2})?")


def _validar_obligatorios(form, tipo: str) -> dict[str, str]:
    """{campo: mensaje} con los obligatorios vacíos o mal escritos."""
    obligatorios = dict(_OBLIGATORIOS_COMUNES)
    if tipo == "bienes":
        obligatorios.update(_OBLIGATORIOS_BIENES)
    errores: dict[str, str] = {}
    for campo, etiqueta in obligatorios.items():
        if not str(form.get(campo) or "").strip():
            errores[campo] = f"Complete «{etiqueta}»."
    monto = str(form.get("monto") or "").strip()
    if monto and "monto" not in errores and not _PATRON_MONTO.fullmatch(monto):
        errores["monto"] = (
            "El monto estimado debe ser solo el número, con o sin comas de miles "
            "y hasta 2 decimales (por ejemplo 35,000.00)."
        )
    return errores


@router.post("/tdr/generar")
async def generar(request: Request, db: Session = Depends(get_db)):
    # Sin sesión (401) o cuenta inactiva (403): el manejador de errores de
    # app/main.py responde JSON {"detail": ...} para esta ruta.
    permissions.require_login(request, db)

    form = await request.form()
    if form.get("usar_ia") == "on" and not completado_ia_config.estado(db).habilitado:
        return JSONResponse({"detail": completado_ia_config.MENSAJE_DESHABILITADO},
                            status_code=403, headers={"Cache-Control": "no-store"})
    tipo = str(form.get("tipo_documento", "servicios"))
    if tipo not in generator.CONFIGS:
        return JSONResponse(
            {"detail": "Seleccione si el documento es un TDR (servicios) o unas EETT (bienes)."},
            status_code=422,
        )
    # El área usuaria debe venir del catálogo central (app/areas.py).
    if not areas.es_valida(str(form.get("area_usuaria") or "")):
        return JSONResponse(
            {"detail": "Seleccione el área usuaria de la lista.", "campos": ["area_usuaria"]},
            status_code=422,
        )
    # Mismos obligatorios que marca tdr_form.html (required / pattern).
    errores = _validar_obligatorios(form, tipo)
    if errores:
        return JSONResponse(
            {
                "detail": "Revise los datos: " + " ".join(errores.values()),
                "campos": list(errores),
                "errores": errores,
            },
            status_code=422,
        )

    try:
        contenido, nombre, resumen = await generator.generar_tdr_o_eett_con_resumen(form, tipo)
    except ValueError as error:
        # Problemas de configuración o del armado (plantilla faltante,
        # documento vacío): no se resuelven reintentando con otros datos.
        return _error_generacion(
            500,
            "No fue posible armar el documento con la plantilla institucional.",
            error,
        )
    except Exception as error:
        return _error_generacion(
            500,
            "Ocurrió un error inesperado al generar el documento. Intente nuevamente en unos minutos.",
            error,
        )

    # Resumen para tdr_form.html: si la IA falló o quedaron campos con
    # [COMPLETAR MANUALMENTE], la página avisa en lugar de dar por bueno el
    # documento. La lista va como JSON URL-encoded (cabeceras solo ASCII).
    return StreamingResponse(
        io.BytesIO(contenido),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Content-Disposition": f'attachment; filename="{nombre}"',
            "X-TDR-Usa-IA": "1" if resumen.usar_ia else "0",
            "X-TDR-IA-Fallida": "1" if resumen.ia_fallida else "0",
            "X-TDR-IA-Lotes-Fallidos": str(resumen.lotes_ia_fallidos),
            "X-TDR-Campos-Pendientes": str(len(resumen.campos_pendientes)),
            "X-TDR-Campos-Pendientes-Lista": quote(
                json.dumps(resumen.etiquetas_pendientes, ensure_ascii=False), safe=""
            ),
            "Cache-Control": "no-store",
        },
    )
