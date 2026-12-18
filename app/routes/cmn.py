"""Cuadro Multianual de Necesidades (Anexo N.° 02).

No es un historial: solo existe UN cuadro vigente. Si hay cambios, se
vuelve a subir el Excel completo y reemplaza por completo al anterior en la
base de datos (sus ítems se eliminan; el Excel anterior se conserva en el
disco como respaldo).

La carga es en dos pasos para no reemplazar a ciegas:
  1. "Analizar": el Excel se guarda en una carpeta temporal y se muestra una
     vista previa (período, entidad, ítems, total, hojas ignoradas y
     advertencias por fila).
  2. "Confirmar reemplazo": aplica lo analizado. "Cancelar" lo descarta.
"""

import io
import json
import logging
import re
import secrets
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from app.template_engine import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app.config import cfg
from app.db import get_db
from app.flash import flash
from app.models import Auditoria, CuadroNecesidades, CuadroNecesidadesItem
from app.routes.web import ctx
from app.services.cmn_parser import COLUMNAS_PLANTILLA, parsear_cmn
from app.services.excel_storage import save_excel

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).parents[1] / "templates"))
settings = cfg()
logger = logging.getLogger(__name__)

# Permisos (decisión por defecto, ver `permissions.gestiona_cmn`): todos los
# usuarios activos consultan y descargan el cuadro, pero solo ADMINISTRADOR y
# ANALISTA_COMPRAS lo suben, reemplazan o eliminan: es un insumo institucional
# de Logística y un cambio afecta a todos los que lo consultan.
_SIN_PERMISO_CMN = (
    "Solo un administrador o un analista de compras puede registrar, "
    "reemplazar o eliminar el Cuadro Multianual de Necesidades. Si necesita "
    "actualizarlo, comuníquese con el área de Logística."
)

# Análisis pendiente de confirmar: en la sesión solo va el identificador
# aleatorio; el Excel y el resumen quedan en la carpeta temporal (la cookie
# de sesión no admite las advertencias de un cuadro grande).
_ANALISIS_KEY = "cmn_analisis"
_TOKEN_VALIDO = re.compile(r"^[0-9a-f]{32}$")
_VIGENCIA_TEMPORAL_SEG = 24 * 60 * 60
# Advertencias que se muestran en la vista previa (el resto se resume).
_MAX_ADVERTENCIAS_VISTA = 300


def _require_gestion_cmn(request: Request, db: Session):
    usuario = permissions.require_login(request, db)
    if not permissions.gestiona_cmn(usuario):
        raise HTTPException(status_code=403, detail=_SIN_PERMISO_CMN)
    return usuario


def _cuadro_actual(db: Session) -> CuadroNecesidades | None:
    return db.scalar(
        select(CuadroNecesidades)
        .options(
            selectinload(CuadroNecesidades.items),
            selectinload(CuadroNecesidades.registrado_por),
        )
        .order_by(CuadroNecesidades.fecha_registro.desc())
        .limit(1)
    )


# ============================================================
# ARCHIVOS TEMPORALES DEL ANÁLISIS
# ============================================================

def _carpeta_temporal() -> Path:
    """Junto al almacenamiento del CMN (uploads/cmn/_temporal)."""
    carpeta = settings.upload_dir / "cmn" / "_temporal"
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def _rutas_temporales(token: str) -> tuple[Path, Path]:
    carpeta = _carpeta_temporal()
    return carpeta / f"{token}.xlsx", carpeta / f"{token}.json"


def _borrar_temporal(token: Optional[str]) -> None:
    if not token or not _TOKEN_VALIDO.match(token):
        return
    for ruta in _rutas_temporales(token):
        try:
            ruta.unlink(missing_ok=True)
        except OSError:
            logger.warning("No se pudo borrar el temporal del CMN %s", ruta)


def _limpiar_temporales_viejos() -> None:
    """Borra los análisis de más de un día (no confirmados ni cancelados)."""
    limite = time.time() - _VIGENCIA_TEMPORAL_SEG
    for ruta in _carpeta_temporal().iterdir():
        try:
            if ruta.is_file() and ruta.stat().st_mtime < limite:
                ruta.unlink()
        except OSError:
            logger.warning("No se pudo borrar el temporal viejo del CMN %s", ruta)


def _analisis_pendiente(request: Request, usuario_id: int) -> Optional[dict]:
    """Resumen del análisis de la sesión, si sigue disponible y es del
    usuario; si no, se olvida."""
    token = request.session.get(_ANALISIS_KEY)
    if not token:
        return None
    if not isinstance(token, str) or not _TOKEN_VALIDO.match(token):
        request.session.pop(_ANALISIS_KEY, None)
        return None
    excel, resumen = _rutas_temporales(token)
    try:
        datos = json.loads(resumen.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        datos = None
    if not datos or datos.get("usuario_id") != usuario_id or not excel.exists():
        request.session.pop(_ANALISIS_KEY, None)
        return None
    datos["token"] = token
    return datos


# ============================================================
# CONSULTA
# ============================================================

@router.get("/cmn", response_class=HTMLResponse)
def ver(request: Request, db: Session = Depends(get_db)):
    if not isinstance(request.session.get("user"), dict):
        return RedirectResponse(url="/login", status_code=303)
    usuario = permissions.require_login(request, db)
    puede_gestionar = permissions.gestiona_cmn(usuario)

    cuadro = _cuadro_actual(db)
    grupos: list[dict] = []
    if cuadro:
        agrupado: dict[str, dict] = {}
        for item in cuadro.items:
            clave = item.area_usuaria or "Sin área usuaria"
            grupo = agrupado.setdefault(clave, {"area_usuaria": clave, "items": [], "subtotal": 0.0})
            grupo["items"].append(item)
            grupo["subtotal"] += float(item.importe or 0)
        grupos = list(agrupado.values())

    return templates.TemplateResponse(
        "cmn.html",
        ctx(
            request,
            "cmn",
            cuadro=cuadro,
            grupos=grupos,
            puede_gestionar_cmn=puede_gestionar,
            max_excel_mb=settings.max_excel_mb,
            analisis=_analisis_pendiente(request, usuario.id) if puede_gestionar else None,
            max_advertencias=_MAX_ADVERTENCIAS_VISTA,
            anio_actual=datetime.now().year,
        ),
    )


# ============================================================
# CARGA EN DOS PASOS: ANALIZAR -> CONFIRMAR (o CANCELAR)
# ============================================================

@router.post("/cmn/analizar")
def analizar(
    request: Request,
    db: Session = Depends(get_db),
    file: UploadFile = File(...),
):
    """Paso 1: lee el Excel y deja una vista previa. No toca el cuadro vigente."""
    usuario = _require_gestion_cmn(request, db)

    if not file.filename or not file.filename.lower().endswith((".xlsx", ".xlsm")):
        flash(request, "Solo se admiten archivos Excel (.xlsx o .xlsm).", "warning")
        return RedirectResponse(url="/cmn", status_code=303)

    raw = file.file.read()
    if not raw.startswith(b"PK"):
        flash(request, "El archivo no parece ser un Excel (.xlsx) válido. Ábralo en Excel y guárdelo como .xlsx.", "warning")
        return RedirectResponse(url="/cmn", status_code=303)
    if len(raw) > settings.max_excel_mb * 1024 * 1024:
        flash(request, f"El Excel supera el límite permitido ({settings.max_excel_mb} MB).", "warning")
        return RedirectResponse(url="/cmn", status_code=303)

    # Un análisis anterior sin confirmar se reemplaza por este, y de paso
    # se limpian los temporales abandonados.
    _borrar_temporal(request.session.pop(_ANALISIS_KEY, None))
    _limpiar_temporales_viejos()

    try:
        resultado = parsear_cmn(io.BytesIO(raw))
    except ValueError as error:
        flash(request, str(error), "warning")
        return RedirectResponse(url="/cmn", status_code=303)

    token = secrets.token_hex(16)
    excel, resumen = _rutas_temporales(token)
    excel.write_bytes(raw)
    resumen.write_text(
        json.dumps(
            {
                "usuario_id": usuario.id,
                "nombre_archivo": Path(file.filename).name,
                "fecha": datetime.now().strftime("%d/%m/%Y %H:%M"),
                "periodo": resultado.periodo,
                "entidad": resultado.entidad,
                "cantidad_items": resultado.cantidad_items,
                "monto_total": resultado.monto_total,
                "hoja": resultado.hoja,
                "hojas_ignoradas": resultado.hojas_ignoradas,
                "total_advertencias": len(resultado.advertencias),
                "advertencias": resultado.advertencias[:_MAX_ADVERTENCIAS_VISTA],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    request.session[_ANALISIS_KEY] = token
    return RedirectResponse(url="/cmn#vista-previa", status_code=303)


@router.post("/cmn/confirmar")
def confirmar(
    request: Request,
    db: Session = Depends(get_db),
    token: str = Form(...),
    periodo: str = Form(""),
):
    """Paso 2: reemplaza el cuadro vigente con el Excel analizado."""
    usuario = _require_gestion_cmn(request, db)

    analisis = _analisis_pendiente(request, usuario.id)
    if analisis is None or analisis["token"] != token:
        flash(
            request,
            "El análisis ya no está disponible (se confirmó, se canceló o pasó más de un día). "
            "Vuelva a analizar el Excel.",
            "warning",
        )
        return RedirectResponse(url="/cmn", status_code=303)

    excel, _resumen = _rutas_temporales(token)
    raw = excel.read_bytes()
    try:
        resultado = parsear_cmn(io.BytesIO(raw))
    except ValueError as error:
        flash(request, str(error), "warning")
        return RedirectResponse(url="/cmn#vista-previa", status_code=303)

    # El período detectado en el Excel manda; si no se detectó, es
    # obligatorio indicarlo (antes se usaba el año actual sin avisar).
    periodo_final = resultado.periodo
    if periodo_final is None:
        texto = periodo.strip()
        if not texto.isdigit() or not 2000 <= int(texto) <= 2100:
            flash(
                request,
                "No se detectó el período en el Excel: indique el año del cuadro (p. ej. "
                f"{datetime.now().year}) antes de confirmar.",
                "warning",
            )
            return RedirectResponse(url="/cmn#vista-previa", status_code=303)
        periodo_final = int(texto)
    entidad = resultado.entidad or "ACTIVOS MINEROS SAC"
    nombre_archivo = analisis.get("nombre_archivo") or "cuadro.xlsx"

    try:
        _raw, ruta_archivo, hash_archivo = save_excel(
            UploadFile(file=io.BytesIO(raw), filename=nombre_archivo), periodo_final
        )
    except ValueError as error:
        flash(request, str(error), "warning")
        return RedirectResponse(url="/cmn#vista-previa", status_code=303)

    # Solo existe un cuadro vigente: el que se sube ahora reemplaza por
    # completo al anterior (y sus ítems, por cascade) en la base de datos.
    # El Excel original anterior NO se borra del disco: queda como respaldo
    # (uploads/cmn/<periodo>/, con el prefijo de su hash) por si el reemplazo
    # fue un error, y su ruta queda registrada en la auditoría. Además, si se
    # vuelve a subir el mismo archivo, su ruta coincide con la nueva y
    # borrarlo eliminaría el Excel recién guardado.
    anteriores = db.scalars(select(CuadroNecesidades)).all()
    respaldos = [a.url_archivo for a in anteriores if a.url_archivo]
    for anterior in anteriores:
        db.delete(anterior)
    db.flush()

    cuadro = CuadroNecesidades(
        periodo=periodo_final,
        entidad=entidad,
        nombre_archivo=nombre_archivo,
        url_archivo=ruta_archivo,
        hash_sha256=hash_archivo,
        cantidad_items=resultado.cantidad_items,
        monto_total=resultado.monto_total,
        registrado_por_id=usuario.id,
    )
    db.add(cuadro)
    db.flush()

    for numero_orden, item in enumerate(resultado.items, start=1):
        db.add(
            CuadroNecesidadesItem(
                cuadro_id=cuadro.id,
                numero_orden=numero_orden,
                **item,
            )
        )

    db.add(
        Auditoria(
            usuario_id=usuario.id,
            usuario_correo=usuario.correo,
            evento="CMN_REGISTRADO" if not anteriores else "CMN_REEMPLAZADO",
            entidad="CUADRO_NECESIDADES",
            entidad_id=str(cuadro.id),
            detalle=(
                f"Cuadro Multianual de Necesidades {periodo_final} "
                f"{'registrado' if not anteriores else 'reemplazado'}: "
                f"{nombre_archivo} ({resultado.cantidad_items} ítems, "
                f"S/ {resultado.monto_total:,.2f}"
                + ("" if resultado.periodo else "; período indicado a mano")
                + (f"; {len(resultado.advertencias)} advertencia(s) en la vista previa" if resultado.advertencias else "")
                + ")."
                + (
                    f" Archivo anterior conservado como respaldo: {'; '.join(respaldos)}."
                    if respaldos else ""
                )
            ),
            direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            resultado="EXITOSO",
        )
    )
    db.commit()

    _borrar_temporal(token)
    request.session.pop(_ANALISIS_KEY, None)
    flash(
        request,
        f"Cuadro {periodo_final} {'reemplazado' if anteriores else 'registrado'}: "
        f"{resultado.cantidad_items} ítems por S/ {resultado.monto_total:,.2f}.",
    )
    return RedirectResponse(url="/cmn", status_code=303)


@router.post("/cmn/cancelar")
def cancelar(request: Request, db: Session = Depends(get_db)):
    """Descarta el análisis pendiente sin tocar el cuadro vigente."""
    _require_gestion_cmn(request, db)
    _borrar_temporal(request.session.pop(_ANALISIS_KEY, None))
    flash(request, "Análisis descartado. El cuadro vigente no se modificó.", "info")
    return RedirectResponse(url="/cmn", status_code=303)


@router.get("/cmn/plantilla")
def plantilla(request: Request, db: Session = Depends(get_db)):
    """Excel de ejemplo con las columnas que reconoce el lector (se genera
    al vuelo: no hay una plantilla oficial en el repositorio)."""
    permissions.require_login(request, db)
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    libro = Workbook()
    hoja = libro.active
    hoja.title = "CMN"
    hoja["A1"] = "CUADRO MULTIANUAL DE NECESIDADES - ANEXO N.° 02"
    hoja["A1"].font = Font(bold=True, size=13)
    hoja["A2"] = "ENTIDAD: ACTIVOS MINEROS SAC"
    hoja["A3"] = f"PERIODO: {datetime.now().year}"
    fila_encabezado = 5
    for columna, (_campo, titulo) in enumerate(COLUMNAS_PLANTILLA, start=1):
        celda = hoja.cell(row=fila_encabezado, column=columna, value=titulo)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="1F3A5F")
        celda.alignment = Alignment(wrap_text=True, vertical="center")
        hoja.column_dimensions[celda.column_letter].width = 46 if _campo in {"descripcion", "clasificador_gasto"} else 20
    hoja.freeze_panes = hoja.cell(row=fila_encabezado + 1, column=1)

    ayuda = libro.create_sheet("Instrucciones")
    for n, texto in enumerate([
        "Llene la hoja CMN a partir de la fila 6: una necesidad por fila.",
        "Obligatorio: «Descripción de la necesidad» e «Importe (S/)» (número, sin texto).",
        "Indique el año en la celda PERIODO (fila 3) y el nombre de la entidad en ENTIDAD (fila 2).",
        "No agregue filas de total o subtotal: el sistema calcula los totales.",
        "Las demás columnas son opcionales; puede dejar en blanco las que no use.",
    ], start=1):
        ayuda.cell(row=n, column=1, value=texto)
    ayuda.column_dimensions["A"].width = 100

    salida = io.BytesIO()
    libro.save(salida)
    return Response(
        content=salida.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="plantilla_cuadro_multianual_necesidades.xlsx"'},
    )


@router.get("/cmn/descargar")
def descargar(request: Request, db: Session = Depends(get_db)):
    permissions.require_login(request, db)

    cuadro = _cuadro_actual(db)
    if cuadro is None or not cuadro.url_archivo:
        raise HTTPException(status_code=404, detail="No hay ningún cuadro registrado.")

    ruta = Path(cuadro.url_archivo)
    if not ruta.exists():
        raise HTTPException(status_code=404, detail="Archivo no encontrado.")

    return FileResponse(
        ruta,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=cuadro.nombre_archivo,
    )


@router.post("/cmn/eliminar")
def eliminar(request: Request, db: Session = Depends(get_db)):
    """Elimina el cuadro vigente y BORRA su Excel del disco (a diferencia del
    reemplazo, que conserva el Excel anterior como respaldo)."""
    usuario = _require_gestion_cmn(request, db)

    cuadro = _cuadro_actual(db)
    if cuadro is None:
        flash(request, "No hay ningún cuadro registrado para eliminar.", "info")
        return RedirectResponse(url="/cmn", status_code=303)

    periodo = cuadro.periodo
    nombre_archivo = cuadro.nombre_archivo
    cuadro_id = cuadro.id

    if cuadro.url_archivo:
        ruta = Path(cuadro.url_archivo)
        if ruta.exists():
            ruta.unlink()

    db.delete(cuadro)
    db.add(
        Auditoria(
            usuario_id=usuario.id,
            usuario_correo=usuario.correo,
            evento="CMN_ELIMINADO",
            entidad="CUADRO_NECESIDADES",
            entidad_id=str(cuadro_id),
            detalle=f"Cuadro Multianual de Necesidades {periodo} eliminado: {nombre_archivo} (Excel borrado del servidor).",
            direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            resultado="EXITOSO",
        )
    )
    db.commit()

    flash(request, f"Cuadro {periodo} eliminado junto con su archivo Excel.")
    return RedirectResponse(url="/cmn", status_code=303)
