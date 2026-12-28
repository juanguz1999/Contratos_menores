"""Rutas administrativas para usuarios y asignación de expedientes."""

import html
import logging
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Optional
from urllib.parse import parse_qsl, urlencode, urlsplit

import anyio
import httpx
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from app.template_engine import Jinja2Templates
from sqlalchemy import case, func, or_, select, update
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app.config import cfg
from app.db import get_db
from app.flash import flash
from app.integrations import graph_directory, graph_mail
from app.models import AprobadorFlujo, Auditoria, ConfiguracionAprobacionPaso, ConfiguracionFirmaPaso, CriterioEvaluacion, Documento, Expediente, FichaPresupuestal, HistorialEstado, Notificacion, OrdenExpediente, ParticipanteExpediente, RevisionAprobador, Rol, SeleccionProveedor, TdrFirmado, TdrFirmadoRevision, Usuario, UsuarioRol
from app.routes.web import _correo_aviso_html, ctx
from app.services import firma_orden, flujos, sincronizacion_entra, avisos_ssoma, secciones_revision

router = APIRouter(prefix="/admin", tags=["Administración"])
from app.routes.calendario_laboral import router as calendario_laboral_router
router.include_router(calendario_laboral_router)
templates = Jinja2Templates(directory=str(Path(__file__).parents[1] / "templates"))
settings = cfg()
logger = logging.getLogger(__name__)

ALLOWED_ROLES = {
    "USUARIO",
    permissions.DASHBOARD,
    "ANALISTA_COMPRAS",
    "GERENTE_GENERAL",
    "ADMINISTRADOR",
    "PRESUPUESTO",
    "CONTABILIDAD",
    "SSOMA",
    "JEFE_LOGISTICA",
    "GERENTE",
    "GERENTE_OPERACIONES",
    "GERENTE_LEGAL",
    "GERENTE_INVERSION_PRIVADA",
}
MANUALLY_ASSIGNABLE_ROLES = ALLOWED_ROLES - {permissions.ADMIN}


def _context(request: Request, administrator: Usuario, section: str, **kwargs: Any):
    """Contexto común de la app (`ctx`, el mismo menú y badges que el resto
    de páginas) más los datos propios de las vistas de administración."""
    context = ctx(request, section)
    context.update({
        "database_user": administrator,
        "is_admin": True,
    })
    context.update(kwargs)
    return context


def _enviar_correo(destinatarios: list[str], asunto: str, cuerpo_html: str) -> bool:
    """Envía un aviso desde una ruta síncrona (corre en el threadpool de
    Starlette, por eso usa `anyio.from_thread`). Nunca lanza excepción.
    También deja el aviso en la campana del sistema, aunque el correo falle."""
    from app.services import notificaciones

    notificaciones.desde_correo(destinatarios, asunto, cuerpo_html)
    try:
        return bool(anyio.from_thread.run(
            graph_mail.send_mail, destinatarios, asunto, cuerpo_html
        ))
    except Exception:
        logger.exception("No se pudo enviar el correo de aviso: %s", asunto)
        return False


def _avisar_asignacion(expediente: Expediente, analista: Usuario, motivo: str) -> bool:
    """Correo al analista al que se le asigna un expediente."""
    if not analista.correo:
        return False
    cuerpo = _correo_aviso_html(
        f"Se le asignó el expediente {html.escape(expediente.codigo)}",
        [
            f"Hola {html.escape(analista.nombre_completo or analista.correo)}:",
            f"El administrador le asignó el expediente <b>{html.escape(expediente.codigo)}</b> "
            f"(requerimiento {html.escape(expediente.requisicion_numero or '-')}) "
            "como analista responsable.",
        ] + ([f"<b>Motivo:</b> {html.escape(motivo)}"] if motivo else []),
        "Ver expediente",
        f"{settings.app_base_url.rstrip('/')}/expedientes/{expediente.id}",
        tipo="info",
        etiqueta="Expediente asignado",
    tipo_correo="expediente_asignado")
    return _enviar_correo(
        [analista.correo],
        f"[Contratos Menores] Expediente asignado — {expediente.codigo}",
        cuerpo,
    )


def _avisar_retiro(expediente: Expediente, analista: Usuario, motivo: str) -> bool:
    """Correo al analista que deja de ser responsable de un expediente."""
    if not analista.correo:
        return False
    cuerpo = _correo_aviso_html(
        f"Ya no es responsable del expediente {html.escape(expediente.codigo)}",
        [
            f"Hola {html.escape(analista.nombre_completo or analista.correo)}:",
            f"El administrador retiró su asignación como analista responsable del "
            f"expediente <b>{html.escape(expediente.codigo)}</b>.",
            f"<b>Motivo:</b> {html.escape(motivo)}",
        ],
        "Ver expediente",
        f"{settings.app_base_url.rstrip('/')}/expedientes/{expediente.id}",
        tipo="warning",
        etiqueta="Asignación retirada",
    tipo_correo="expediente_retiro")
    return _enviar_correo(
        [analista.correo],
        f"[Contratos Menores] Asignación retirada — {expediente.codigo}",
        cuerpo,
    )


def _audit(
    request: Request,
    administrator: Usuario,
    event: str,
    entity: str,
    entity_id: str,
    detail: str,
    expediente_id: int | None = None,
) -> Auditoria:
    return Auditoria(
        usuario_id=administrator.id,
        usuario_correo=administrator.correo,
        expediente_id=expediente_id,
        evento=event,
        entidad=entity,
        entidad_id=entity_id,
        detalle=detail,
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        resultado="EXITOSO",
    )


# Expedientes cerrados: ya no se asigna ni se retira al analista. Mismos
# estados que `_ESTADOS_CERRADOS` en app/routes/web/postulantes.py.
ESTADOS_EXPEDIENTE_CERRADO = {"CULMINADO", "CANCELADO"}


def puede_desvincular_tdr(db: Session, tdr: TdrFirmado) -> bool:
    """Solo se corrige un vínculo que todavía no produjo actuaciones."""
    expediente = db.get(Expediente, tdr.expediente_id) if tdr.expediente_id else None
    if not expediente or tdr.estado != "CONFORME" or expediente.estado != "PENDIENTE_ENVIO_APROBACION":
        return False
    for modelo in (RevisionAprobador, FichaPresupuestal, SeleccionProveedor,
                   OrdenExpediente, ParticipanteExpediente, CriterioEvaluacion):
        if db.scalar(select(modelo.id).where(modelo.expediente_id == expediente.id).limit(1)) is not None:
            return False
    documentos = db.scalars(select(Documento).where(Documento.expediente_id == expediente.id)).all()
    return all(d.tipo_documento in {tdr.tipo_documento, "PROVEEDORES_PROPUESTOS", "INFORME_TECNICO_PREVIO"}
               for d in documentos)


@router.post("/tdr-eett/{tid}/desvincular-expediente")
def desvincular_tdr_expediente(
    tid: int, request: Request, motivo: str = Form(...), db: Session = Depends(get_db),
):
    administrador = permissions.require_admin(request, db)
    motivo = motivo.strip()
    if len(motivo) < 10 or len(motivo) > 2000:
        flash(request, "Indique un motivo de 10 a 2000 caracteres.", "warning")
        return RedirectResponse(f"/tdr-eett/{tid}", status_code=303)
    tdr = db.get(TdrFirmado, tid)
    if tdr is None:
        raise HTTPException(404, "TDR/EETT no encontrado.")
    # Serializa la corrección frente a otra acción sobre el expediente.
    expediente = db.execute(select(Expediente).where(Expediente.id == tdr.expediente_id)
                           .with_hint(Expediente, "WITH (UPDLOCK, ROWLOCK)", dialect_name="mssql")
                           ).scalar_one_or_none() if tdr.expediente_id else None
    if expediente is None or not puede_desvincular_tdr(db, tdr):
        db.rollback()
        flash(request, "El expediente ya avanzó o contiene actuaciones adicionales; no se puede desvincular.", "warning")
        return RedirectResponse(f"/tdr-eett/{tid}", status_code=303)
    comentario = (f"Vínculo corregido por el administrador: {tdr.codigo} liberado del expediente "
                  f"{expediente.codigo} (requerimiento {expediente.requisicion_numero}). Motivo: {motivo}")
    for documento in db.scalars(select(Documento).where(Documento.expediente_id == expediente.id)):
        documento.estado_documento = "HISTORICO"
    tdr.expediente_id = None
    tdr.edicion += 1
    expediente.estado = "CANCELADO"
    # El registro cancelado queda para auditoría, pero libera el código
    # EXP-<requerimiento> para una vinculación correcta posterior.
    expediente.codigo = f"EXP-C{expediente.id}"
    expediente.observaciones = comentario
    expediente.modificado_por_id = administrador.id
    expediente.fecha_modificacion = datetime.now()
    db.add(TdrFirmadoRevision(tdr_id=tdr.id, version=tdr.version,
        accion="DESVINCULADO_EXPEDIENTE", comentario=comentario, usuario_id=administrador.id))
    db.add(HistorialEstado(expediente_id=expediente.id, estado_anterior="PENDIENTE_ENVIO_APROBACION",
        estado_nuevo="CANCELADO", comentario=comentario, usuario_id=administrador.id))
    db.add(_audit(request, administrador, "TDR_DESVINCULADO_EXPEDIENTE", "TDR_FIRMADO",
                  str(tdr.id), comentario, expediente.id))
    db.commit()
    flash(request, f"{tdr.codigo} quedó disponible para vincularlo al requerimiento correcto.", "success")
    return RedirectResponse(f"/tdr-eett/{tid}", status_code=303)

_RUTA_ASIGNACIONES = "/admin/asignaciones"


def _volver_asignaciones(volver: str, eid: Optional[int] = None) -> RedirectResponse:
    """Vuelve a la bandeja de asignaciones con los mismos filtros y página
    (`volver`, la ruta con su query que envía el formulario) y con el ancla
    de la fila del expediente. Solo se acepta la propia ruta interna: así un
    valor manipulado no puede redirigir a otro sitio."""
    destino = _RUTA_ASIGNACIONES
    partes = urlsplit((volver or "").strip())
    if (
        not partes.scheme and not partes.netloc
        and partes.path == _RUTA_ASIGNACIONES
        and not any(c in volver for c in "\\\r\n")
    ):
        query = urlencode([
            (clave, valor) for clave, valor in parse_qsl(partes.query)
            if clave in {"q", "estado", "analista_id", "page", "per_page"}
        ])
        if query:
            destino += f"?{query}"
    if eid is not None:
        destino += f"#exp-{eid}"
    return RedirectResponse(destino, status_code=303)


def _assigned_count(db: Session, user_id: int) -> int:
    """Cuenta cuántos expedientes tiene asignados un usuario actualmente."""
    return db.scalar(
        select(func.count())
        .select_from(Expediente)
        .where(Expediente.analista_responsable_id == user_id)
    ) or 0


@router.get("", include_in_schema=False)
def admin_home():
    return RedirectResponse("/admin/asignaciones", status_code=303)


@router.get("/asignaciones", response_class=HTMLResponse)
def assignments(
    request: Request,
    db: Session = Depends(get_db),
    q: str = "",
    estado: str = "",
    analista_id: str = "",
    page: int = 1,
    per_page: int = 20,
):
    administrator = permissions.require_admin(request, db)

    q = q.strip()
    estado = estado.strip()
    analista_id = analista_id.strip()
    page = max(1, page)
    per_page = max(10, min(per_page, 100))

    # Indicadores: siempre sobre el universo completo, no sobre el filtro.
    total = db.scalar(select(func.count()).select_from(Expediente)) or 0
    unassigned = db.scalar(
        select(func.count())
        .select_from(Expediente)
        .where(Expediente.analista_responsable_id.is_(None))
    ) or 0
    assigned = total - unassigned
    active_analysts = db.scalar(
        select(func.count())
        .select_from(Usuario)
        .join(UsuarioRol, UsuarioRol.usuario_id == Usuario.id)
        .where(
            Usuario.activo == True,  # noqa: E712 - SQL Server BIT
            UsuarioRol.rol == permissions.ANALISTA,
        )
    ) or 0
    avg_load = round(assigned / active_analysts, 1) if active_analysts else 0

    workload = db.execute(
        select(
            Usuario.nombre_completo,
            Usuario.correo,
            func.count(Expediente.id),
        )
        .join(UsuarioRol, UsuarioRol.usuario_id == Usuario.id)
        .outerjoin(Expediente, Expediente.analista_responsable_id == Usuario.id)
        .where(
            Usuario.activo == True,  # noqa: E712
            UsuarioRol.rol == permissions.ANALISTA,
        )
        .group_by(Usuario.id, Usuario.nombre_completo, Usuario.correo)
        .order_by(func.count(Expediente.id).desc())
    ).all()

    estados_disponibles = [
        row for row in db.scalars(
            select(Expediente.estado).distinct().order_by(Expediente.estado)
        ).all()
        if row
    ]

    analysts = db.scalars(
        select(Usuario)
        .join(UsuarioRol, UsuarioRol.usuario_id == Usuario.id)
        .where(
            Usuario.activo == True,  # noqa: E712
            UsuarioRol.rol == permissions.ANALISTA,
        )
        .order_by(Usuario.nombre_completo, Usuario.correo)
    ).all()

    tdr_pendientes = db.scalars(
        select(TdrFirmado)
        .options(selectinload(TdrFirmado.analista_revisor), selectinload(TdrFirmado.cargado_por),
                 selectinload(TdrFirmado.revision_pasos))
        .where(TdrFirmado.estado == "PENDIENTE_VERIFICACION")
        .order_by(TdrFirmado.id.desc())
        .limit(50)
    ).all()

    conditions = []
    if q:
        like = f"%{q}%"
        conditions.append(
            (Expediente.codigo.ilike(like)) | (Expediente.requisicion_numero.ilike(like))
        )
    if estado:
        conditions.append(Expediente.estado == estado)
    if analista_id == "none":
        conditions.append(Expediente.analista_responsable_id.is_(None))
    elif analista_id.isdigit():
        conditions.append(Expediente.analista_responsable_id == int(analista_id))

    count_query = select(func.count()).select_from(Expediente)
    query = select(Expediente).options(selectinload(Expediente.analista_responsable))
    for condition in conditions:
        count_query = count_query.where(condition)
        query = query.where(condition)

    filtered_total = db.scalar(count_query) or 0
    total_pages = (filtered_total + per_page - 1) // per_page
    if total_pages and page > total_pages:
        page = total_pages

    # Primero lo que hay que atender: los expedientes en curso sin analista
    # (la tarea principal de esta pantalla); después el resto, el más
    # reciente primero.
    sin_asignar_primero = case(
        (
            Expediente.analista_responsable_id.is_(None)
            & Expediente.estado.notin_(ESTADOS_EXPEDIENTE_CERRADO),
            0,
        ),
        else_=1,
    )
    expedientes = db.scalars(
        query.order_by(sin_asignar_primero, Expediente.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    ).all()

    pagination = {
        "page": page,
        "per_page": per_page,
        "total_items": filtered_total,
        "total_pages": total_pages,
        "has_prev": page > 1,
        "has_next": page < total_pages,
        "prev_page": page - 1 if page > 1 else None,
        "next_page": page + 1 if page < total_pages else None,
    }

    # Estado de presentación serializable: Vue solo dibuja y envía formularios;
    # las autorizaciones y validaciones siguen en las rutas POST.
    from app.template_filters import estado_clase, estado_label

    from app.services import analista_predeterminado
    preferencia_analista = analista_predeterminado.consultar(db)
    vista_vue = {
        "defaultAnalyst": {"id": preferencia_analista.analista_id, "version": preferencia_analista.version, "available": preferencia_analista.disponible},
        "stats": {"total": total, "unassigned": unassigned, "assigned": assigned,
                  "activeAnalysts": active_analysts, "avgLoad": avg_load},
        "filters": {"q": q, "estado": estado, "analista_id": analista_id},
        "pagination": pagination,
        "returnUrl": _RUTA_ASIGNACIONES + (f"?{request.url.query}" if request.url.query else ""),
        "analysts": [{"id": a.id, "name": a.nombre_completo or a.correo, "email": a.correo} for a in analysts],
        "statuses": [{"value": value, "label": estado_label(value)} for value in estados_disponibles],
        "workload": [{"name": name or "Sin nombre", "email": email, "count": count} for name, email, count in workload],
        "tdr": [{"id": t.id, "code": t.codigo, "title": t.denominacion,
                 "author": (t.cargado_por.nombre_completo or t.cargado_por.correo) if t.cargado_por else "—",
                 "authorId": t.cargado_por_id, "reviewerId": t.analista_revisor_id,
                 "reviewer": (t.analista_revisor.nombre_completo or t.analista_revisor.correo) if t.analista_revisor else "Cualquier analista habilitado",
                 "status": estado_label(t.estado), "statusClass": estado_clase(t.estado),
                 "canAssign": any(p.version == t.version and p.rol == "ANALISTA_COMPRAS" and p.estado == "PENDIENTE" for p in t.revision_pasos)}
                for t in tdr_pendientes],
        "cases": [{"id": e.id, "code": e.codigo, "requisition": e.requisicion_numero or "—",
                   "status": estado_label(e.estado), "statusClass": estado_clase(e.estado),
                   "closed": e.estado in ESTADOS_EXPEDIENTE_CERRADO,
                   "analystId": e.analista_responsable_id,
                   "analyst": (e.analista_responsable.nombre_completo or "Sin nombre") if e.analista_responsable else "",
                   "analystEmail": e.analista_responsable.correo if e.analista_responsable else ""}
                  for e in expedientes],
    }

    return templates.TemplateResponse(
        "admin/asignaciones.html",
        _context(
            request,
            administrator,
            "admin_asignaciones",
            vue_state=vista_vue,
        ),
    )


@router.post("/tdr-eett/{tid}/asignar-analista")
def asignar_analista_tdr(
    tid: int, request: Request, analista_id: int = Form(...),
    motivo: str = Form(""), db: Session = Depends(get_db),
):
    administrator = permissions.require_admin(request, db)
    tdr = db.get(TdrFirmado, tid)
    if tdr is None:
        raise HTTPException(404, "TDR/EETT no encontrado.")
    if tdr.estado != "PENDIENTE_VERIFICACION":
        flash(request, "Este TDR/EETT ya no está pendiente de revisión.", "warning")
        return RedirectResponse("/admin/asignaciones#revision-tdr", status_code=303)
    from app.services import documentos_tecnicos as dt
    if not any(p.rol == permissions.ANALISTA and p.estado == "PENDIENTE"
               for p in dt.pasos_vigentes(tdr)):
        flash(request, "Este documento no tiene un paso pendiente para Analista de compras.", "warning")
        return RedirectResponse("/admin/asignaciones#revision-tdr", status_code=303)
    analista = db.get(Usuario, analista_id)
    if not analista or not analista.activo or permissions.ANALISTA not in permissions.get_role_codes(analista):
        flash(request, "Seleccione un analista de compras activo.", "warning")
        return RedirectResponse("/admin/asignaciones#revision-tdr", status_code=303)
    if analista.id == tdr.cargado_por_id:
        flash(request, "El elaborador no puede revisar su propio TDR/EETT.", "warning")
        return RedirectResponse("/admin/asignaciones#revision-tdr", status_code=303)
    if tdr.analista_revisor_id == analista.id:
        flash(request, "Ese analista ya está asignado a la revisión.", "warning")
        return RedirectResponse("/admin/asignaciones#revision-tdr", status_code=303)
    if tdr.analista_revisor_id and not motivo.strip():
        flash(request, "Indique el motivo de la reasignación.", "warning")
        return RedirectResponse("/admin/asignaciones#revision-tdr", status_code=303)
    anterior = tdr.analista_revisor_id
    resultado = db.execute(update(TdrFirmado).where(
        TdrFirmado.id == tid, TdrFirmado.estado == "PENDIENTE_VERIFICACION",
        TdrFirmado.analista_revisor_id == anterior,
    ).values(analista_revisor_id=analista.id, edicion=TdrFirmado.edicion + 1)
        .execution_options(synchronize_session=False))
    if resultado.rowcount != 1:
        db.rollback()
        flash(request, "La asignación cambió. Actualice la página e inténtelo nuevamente.", "warning")
        return RedirectResponse("/admin/asignaciones#revision-tdr", status_code=303)
    detalle = f"Analista revisor: {anterior or 'sin asignar'} → {analista.correo}. Motivo: {motivo.strip() or 'asignación inicial'}"
    db.add(TdrFirmadoRevision(tdr_id=tdr.id, version=tdr.version,
        accion="ANALISTA_REASIGNADO", comentario=detalle, usuario_id=administrator.id))
    db.add(Notificacion(usuario_id=analista.id, titulo=f"Revisar {tdr.codigo}",
        mensaje="Se le asignó la revisión del TDR/EETT.", url=f"/tdr-eett/{tdr.id}", tipo="info"))
    db.add(_audit(request, administrator, "ANALISTA_REASIGNADO_TDR", "TDR_FIRMADO", str(tdr.id), detalle))
    db.commit()
    flash(request, f"Revisión de {tdr.codigo} asignada a {analista.nombre_completo or analista.correo}.", "success")
    return RedirectResponse("/admin/asignaciones#revision-tdr", status_code=303)


@router.post("/expedientes/{eid}/asignar")
def assign_analyst(
    eid: int,
    request: Request,
    analista_id: int = Form(...),
    motivo: str = Form(""),
    volver: str = Form(""),
    db: Session = Depends(get_db),
):
    administrator = permissions.require_admin(request, db)
    expediente = db.get(Expediente, eid)
    if not expediente:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if expediente.estado in ESTADOS_EXPEDIENTE_CERRADO:
        flash(
            request,
            f"{expediente.codigo} está cerrado: ya no se puede asignar ni reasignar.",
            "warning",
        )
        return _volver_asignaciones(volver, eid)

    # El motivo solo es obligatorio al reasignar (se le quita el expediente
    # a otro analista); en la primera asignación es opcional.
    motivo = motivo.strip()
    if not motivo and expediente.analista_responsable_id is not None:
        flash(request, "Debe indicar un motivo para la reasignación.", "warning")
        return _volver_asignaciones(volver, eid)

    analyst = db.get(Usuario, analista_id)
    if not analyst or not analyst.activo:
        flash(request, "El analista seleccionado no está activo.", "warning")
        return _volver_asignaciones(volver, eid)
    if permissions.ANALISTA not in permissions.get_role_codes(analyst):
        flash(request, "El usuario seleccionado no es analista.", "warning")
        return _volver_asignaciones(volver, eid)

    previous = expediente.analista_responsable
    if expediente.analista_responsable_id == analyst.id:
        flash(
            request,
            f"{expediente.codigo} ya está asignado a "
            f"{analyst.nombre_completo or analyst.correo}. No se realizaron cambios.",
            "info",
        )
        return _volver_asignaciones(volver, eid)

    event = "ANALISTA_REASIGNADO" if previous else "ANALISTA_ASIGNADO"
    previous_text = previous.correo if previous else "Sin asignar"
    expediente.analista_responsable_id = analyst.id
    expediente.modificado_por_id = administrator.id
    expediente.fecha_modificacion = datetime.now()

    detail = (
        f"Analista anterior: {previous_text}. Nuevo analista: {analyst.correo}."
        + (f" Motivo: {motivo}." if motivo else "")
    )
    db.add(HistorialEstado(
        expediente_id=expediente.id,
        estado_anterior=expediente.estado,
        estado_nuevo=expediente.estado,
        comentario=detail,
        usuario_id=administrator.id,
    ))
    db.add(_audit(
        request, administrator, event, "EXPEDIENTE", str(expediente.id),
        detail, expediente.id,
    ))
    db.commit()

    nuevo_avisado = _avisar_asignacion(expediente, analyst, motivo)
    anterior_avisado = _avisar_retiro(expediente, previous, motivo) if previous else None

    nombre = analyst.nombre_completo or analyst.correo
    accion = "reasignado" if previous else "asignado"
    if nuevo_avisado and anterior_avisado is not False:
        aviso = (
            "Se avisó por correo a ambos analistas." if previous
            else "Se le avisó por correo."
        )
        flash(request, f"{expediente.codigo} {accion} a {nombre}. {aviso}")
    else:
        sin_aviso = []
        if not nuevo_avisado:
            sin_aviso.append(nombre)
        if anterior_avisado is False:
            sin_aviso.append(previous.nombre_completo or previous.correo)
        flash(
            request,
            f"{expediente.codigo} {accion} a {nombre}, pero no se pudo enviar el "
            f"correo de aviso a: {', '.join(sin_aviso)}. Avíseles por otro medio.",
            "warning",
        )
    return _volver_asignaciones(volver, eid)


@router.post("/expedientes/{eid}/retirar-analista")
def remove_analyst(
    eid: int,
    request: Request,
    motivo: str = Form(...),
    volver: str = Form(""),
    db: Session = Depends(get_db),
):
    administrator = permissions.require_admin(request, db)
    expediente = db.get(Expediente, eid)
    if not expediente:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if expediente.estado in ESTADOS_EXPEDIENTE_CERRADO:
        flash(
            request,
            f"{expediente.codigo} está cerrado: ya no se puede retirar al analista.",
            "warning",
        )
        return _volver_asignaciones(volver, eid)

    previous = expediente.analista_responsable
    if not previous:
        flash(
            request,
            f"{expediente.codigo} no tiene un analista asignado. No hay nada que retirar.",
            "info",
        )
        return _volver_asignaciones(volver, eid)

    motivo = motivo.strip()
    if not motivo:
        flash(request, "Debe indicar un motivo para retirar al analista.", "warning")
        return _volver_asignaciones(volver, eid)

    detail = f"Se retiró la asignación de {previous.correo}. Motivo: {motivo}."
    expediente.analista_responsable_id = None
    expediente.modificado_por_id = administrator.id
    expediente.fecha_modificacion = datetime.now()
    db.add(HistorialEstado(
        expediente_id=expediente.id,
        estado_anterior=expediente.estado,
        estado_nuevo=expediente.estado,
        comentario=detail,
        usuario_id=administrator.id,
    ))
    db.add(_audit(
        request, administrator, "ANALISTA_RETIRADO", "EXPEDIENTE",
        str(expediente.id), detail, expediente.id,
    ))
    db.commit()

    nombre = previous.nombre_completo or previous.correo
    if _avisar_retiro(expediente, previous, motivo):
        flash(request, f"Analista {nombre} retirado de {expediente.codigo}. Se le avisó por correo.")
    else:
        flash(
            request,
            f"Analista {nombre} retirado de {expediente.codigo}, pero no se pudo "
            "enviar el correo de aviso. Avísele por otro medio.",
            "warning",
        )
    return _volver_asignaciones(volver, eid)


@router.get("/usuarios", response_class=HTMLResponse)
def users(request: Request, db: Session = Depends(get_db)):
    administrator = permissions.require_admin(request, db)
    role_catalog = db.scalars(
        select(Rol).where(
            Rol.activo == True,
            Rol.codigo.in_(MANUALLY_ASSIGNABLE_ROLES - {permissions.USUARIO}),
        )
    ).all()
    priority = {code: index for index, code in enumerate(permissions.ROLE_PRIORITY)}
    role_catalog.sort(key=lambda role: (priority.get(role.codigo, len(priority)), role.nombre))
    items = db.scalars(select(Usuario).order_by(Usuario.nombre_completo, Usuario.correo)).all()
    return templates.TemplateResponse(
        "admin/usuarios.html",
        _context(
            request,
            administrator,
            "admin_usuarios",
            items=items,
            # Administrador proviene exclusivamente del App Role de Entra ID.
            roles=[role.codigo for role in role_catalog],
            role_names={role.codigo: role.nombre for role in role_catalog},
            # Para replicar en la pantalla la regla de `update_role`.
            operational_roles=sorted(permissions.OPERATIONAL_ROLES),
        ),
    )


@router.get("/directorio")
async def search_directory_users(
    request: Request,
    q: str = "",
    db: Session = Depends(get_db),
):
    permissions.require_admin(request, db)
    query = q.strip()
    if len(query) < 2:
        return {"items": []}

    token = await graph_directory.acquire_app_token()
    if not token:
        raise HTTPException(
            status_code=503,
            detail="No está disponible la búsqueda del directorio de Microsoft 365.",
        )

    prefix = query.replace("'", "''")
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                "https://graph.microsoft.com/v1.0/users",
                params={
                    "$select": "displayName,mail,userPrincipalName",
                    "$filter": (
                        f"startswith(mail,'{prefix}') or "
                        f"startswith(userPrincipalName,'{prefix}') or "
                        f"startswith(displayName,'{prefix}')"
                    ),
                    "$top": "8",
                },
                headers={"Authorization": f"Bearer {token}"},
            )
        if response.status_code == 403:
            logger.warning(
                "Graph rechazó la búsqueda del directorio por falta de permisos."
            )
            raise HTTPException(
                status_code=503,
                detail=(
                    "La aplicación necesita el permiso de Microsoft Graph "
                    "User.Read.All con consentimiento de administrador."
                ),
            )
        if response.status_code != 200:
            logger.warning(
                "Graph rechazó la búsqueda del directorio (%s): %s",
                response.status_code,
                response.text[:300],
            )
            raise HTTPException(
                status_code=502,
                detail="Microsoft Graph no pudo buscar en el directorio.",
            )
    except httpx.HTTPError as error:
        logger.exception("Falló la conexión con Microsoft Graph para el directorio.")
        raise HTTPException(
            status_code=502,
            detail="No fue posible consultar el directorio de Microsoft 365.",
        ) from error

    items = []
    for user in response.json().get("value", []):
        email = (user.get("mail") or user.get("userPrincipalName") or "").strip()
        if email:
            items.append({
                "correo": email,
                "nombre": (user.get("displayName") or "").strip(),
            })
    return {"items": items}


@router.post("/usuarios")
def create_user(
    request: Request,
    correo: str = Form(...),
    nombre_completo: str = Form(""),
    roles: list[str] = Form([]),
    db: Session = Depends(get_db),
):
    administrator = permissions.require_admin(request, db)
    email = correo.strip().lower()
    name = nombre_completo.strip() or None
    local_part, _, domain = email.partition("@")

    if (
        len(email) > 256
        or email.count("@") != 1
        or not local_part
        or not domain
        or any(character.isspace() for character in email)
        or "." not in domain
        or domain.startswith(".")
        or domain.endswith(".")
    ):
        flash(request, "Ingrese un correo electrónico válido.", "warning")
        return RedirectResponse("/admin/usuarios", status_code=303)
    if name and len(name) > 250:
        flash(request, "El nombre no puede superar los 250 caracteres.", "warning")
        return RedirectResponse("/admin/usuarios", status_code=303)

    new_roles = {role.strip().upper() for role in roles if role.strip()}
    new_roles.discard(permissions.USUARIO)
    if permissions.ADMIN in new_roles:
        raise HTTPException(
            status_code=400,
            detail="El rol Administrador se asigna únicamente en Microsoft Entra ID.",
        )
    if not new_roles:
        flash(request, "Seleccione al menos un rol distinto de Área usuaria.", "warning")
        return RedirectResponse("/admin/usuarios", status_code=303)
    available_roles = set(db.scalars(
        select(Rol.codigo).where(Rol.activo == True, Rol.codigo.in_(MANUALLY_ASSIGNABLE_ROLES))
    ))
    if new_roles - available_roles:
        raise HTTPException(status_code=400, detail="Rol no permitido.")
    if permissions.ADMIN in new_roles and new_roles & permissions.OPERATIONAL_ROLES:
        flash(
            request,
            "El rol Administrador no se puede combinar con roles operativos.",
            "warning",
        )
        return RedirectResponse("/admin/usuarios", status_code=303)

    user = db.scalar(select(Usuario).where(func.lower(Usuario.correo) == email))
    if user is not None:
        current_roles = permissions.get_role_codes(user)
        if current_roles - {permissions.USUARIO}:
            flash(request, f"El usuario {email} ya tiene roles asignados.", "warning")
            return RedirectResponse(f"/admin/usuarios#usuario-{user.id}", status_code=303)
        if name:
            user.nombre_completo = name
        existing_codes = {role.rol for role in user.roles}
        for role in ({permissions.USUARIO} | new_roles) - existing_codes:
            user.roles.append(UsuarioRol(rol=role))
        action = "USUARIO_ROLES_ASIGNADOS"
        message = f"Roles asignados a {email}: "
    else:
        user = Usuario(
            correo=email,
            nombre_completo=name,
            activo=True,
            roles=[UsuarioRol(rol=role) for role in ({permissions.USUARIO} | new_roles)],
        )
        db.add(user)
        db.flush()
        action = "USUARIO_PRE_REGISTRADO"
        message = f"Usuario {email} registrado con roles: "

    user.fecha_modificacion = datetime.now()
    db.add(_audit(
        request,
        administrator,
        action,
        "USUARIO",
        str(user.id),
        f"Roles asignados a {email}: {sorted(new_roles)}.",
    ))
    db.commit()
    flash(
        request,
        message
        + ", ".join(permissions.role_label(role) for role in permissions.sorted_roles(user))
        + ".",
    )
    return RedirectResponse(f"/admin/usuarios#usuario-{user.id}", status_code=303)


@router.post("/usuarios/{uid}/rol")
def update_role(
    uid: int,
    request: Request,
    # Form([]): sin ninguna casilla marcada el navegador no envía "roles";
    # se acepta vacío para responder con el aviso en lugar de un 422.
    roles: list[str] = Form([]),
    db: Session = Depends(get_db),
):
    administrator = permissions.require_admin(request, db)
    user = db.get(Usuario, uid)
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado.")

    new_roles = {r.strip().upper() for r in roles if r.strip()}
    if permissions.ADMIN in new_roles:
        raise HTTPException(
            status_code=400,
            detail="El rol Administrador se asigna únicamente en Microsoft Entra ID.",
        )
    if not new_roles:
        flash(request, f"Debe seleccionar al menos un rol para {user.correo}.", "warning")
        return RedirectResponse("/admin/usuarios", status_code=303)
    available_roles = set(db.scalars(
        select(Rol.codigo).where(Rol.activo == True, Rol.codigo.in_(MANUALLY_ASSIGNABLE_ROLES))
    ))
    if new_roles - available_roles:
        raise HTTPException(status_code=400, detail="Rol no permitido.")

    # Área usuaria es el rol base de toda cuenta y se registra de forma
    # explícita en la única fuente de roles: cm.UsuarioRol.
    new_roles.add(permissions.USUARIO)

    if permissions.ADMIN in new_roles and new_roles & permissions.OPERATIONAL_ROLES:
        flash(
            request,
            "El rol Administrador no se puede combinar con roles operativos ("
            + ", ".join(
                permissions.role_label(r) for r in permissions.ROLE_PRIORITY
                if r in permissions.OPERATIONAL_ROLES
            )
            + ").",
            "warning",
        )
        return RedirectResponse("/admin/usuarios", status_code=303)

    role_rows_by_code = {r.rol: r for r in user.roles}
    previous_roles = set(role_rows_by_code)
    # Este formulario solo administra roles locales. La asignación que
    # proviene de Entra se conserva hasta el siguiente inicio de sesión,
    # donde se vuelve a conciliar con el claim `admin.cm`.
    if permissions.ADMIN in previous_roles:
        new_roles.add(permissions.ADMIN)
    if permissions.USUARIO in previous_roles:
        new_roles.add(permissions.USUARIO)
    if user.id == administrator.id and permissions.ADMIN not in new_roles:
        flash(request, "No puede quitarse su propio rol administrador.", "warning")
        return RedirectResponse("/admin/usuarios", status_code=303)

    if permissions.ANALISTA in previous_roles and permissions.ANALISTA not in new_roles:
        pending = _assigned_count(db, user.id)
        if pending:
            flash(
                request,
                f"No se puede quitar el rol {permissions.role_label(permissions.ANALISTA)} "
                f"a {user.correo}: tiene "
                f"{pending} expediente(s) asignado(s). Reasigne los expedientes "
                "antes de continuar.",
                "warning",
            )
            return RedirectResponse("/admin/usuarios", status_code=303)

    for role in previous_roles - new_roles:
        user.roles.remove(role_rows_by_code[role])
    for role in new_roles - previous_roles:
        user.roles.append(UsuarioRol(rol=role))

    user.fecha_modificacion = datetime.now()
    db.add(_audit(
        request, administrator, "ROL_USUARIO_MODIFICADO", "USUARIO", str(user.id),
        f"Roles de {user.correo}: {sorted(previous_roles)} a {sorted(new_roles)}.",
    ))
    # Retirar a una persona no equivale a completar los pasos pendientes.
    # El administrador debe cubrir explícitamente cualquier rol que quede vacío.
    db.flush()
    roles_configurados = set(db.scalars(select(ConfiguracionAprobacionPaso.rol)))
    roles_configurados.update(db.scalars(select(ConfiguracionFirmaPaso.rol)))
    roles_configurados.update(flujos.FLUJOS["TDR"]["roles"])
    roles_pendientes = (previous_roles - new_roles) & roles_configurados
    sin_responsables = [
        rol for rol in sorted(roles_pendientes)
        if not db.scalar(
            select(UsuarioRol.usuario_id).join(Usuario, Usuario.id == UsuarioRol.usuario_id)
            .where(UsuarioRol.rol == rol, Usuario.activo == True)
        )
    ]
    db.commit()
    flash(
        request,
        f"Roles de {user.nombre_completo or user.correo} actualizados: "
        + ", ".join(permissions.role_label(r) for r in permissions.sorted_roles(user))
        + ".",
    )
    if sin_responsables:
        flash(request, "Estos pasos quedaron sin responsables: " + ", ".join(sin_responsables) + ".", "warning")
    return RedirectResponse("/admin/usuarios", status_code=303)


@router.post("/usuarios/{uid}/estado")
def update_user_status(
    uid: int,
    request: Request,
    db: Session = Depends(get_db),
):
    administrator = permissions.require_admin(request, db)
    user = db.get(Usuario, uid)
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado.")
    if user.id == administrator.id and user.activo:
        flash(request, "No puede desactivar su propia cuenta.", "warning")
        return RedirectResponse("/admin/usuarios", status_code=303)

    if user.activo:
        pending = _assigned_count(db, user.id)
        if pending:
            flash(
                request,
                f"No se puede desactivar al usuario porque tiene {pending} "
                "expediente(s) asignado(s). Reasigne o retire los expedientes "
                "antes de continuar.",
                "warning",
            )
            return RedirectResponse("/admin/usuarios", status_code=303)

    user.activo = not user.activo
    user.fecha_modificacion = datetime.now()
    event = "USUARIO_ACTIVADO" if user.activo else "USUARIO_DESACTIVADO"
    db.add(_audit(
        request, administrator, event, "USUARIO", str(user.id),
        f"Usuario {user.correo}: {'activo' if user.activo else 'inactivo'}.",
    ))
    # Un usuario desactivado se salta en el flujo TDR: puede que ya no quede
    # nadie pendiente en algún TDR.
    cerrados = (
        _cerrar_tdr_completos(request, db, administrator, f"se desactivó a {user.correo}")
        if not user.activo else 0
    )
    db.commit()
    flash(request, "Usuario activado." if user.activo else "Usuario desactivado.")
    _flash_tdr_cerrados(request, db, cerrados)
    return RedirectResponse("/admin/usuarios", status_code=303)


# ============================================================
# FLUJOS DE APROBACIÓN (secuencial, configurado por Administración)
# ============================================================

def _renumerar(db: Session, flujo: str) -> None:
    """Deja el orden del flujo como 1, 2, 3... sin huecos."""
    for i, fila in enumerate(
        db.scalars(
            select(AprobadorFlujo).where(AprobadorFlujo.flujo == flujo)
            .order_by(AprobadorFlujo.orden, AprobadorFlujo.id)
        ).all(),
        1,
    ):
        fila.orden = i


def _cerrar_tdr_completos(request: Request, db: Session, administrator: Usuario, motivo: str) -> list[TdrFirmado]:
    """Tras cambiar el flujo TDR o a sus participantes, pasa a firma los TDR
    pendientes en los que ya no queda nadie por dar conformidad (si no,
    quedarían pendientes sin que a nadie le toque). Hace flush de los
    cambios previos para que el flujo se lea actualizado; no hace commit.
    Devuelve los TDR cerrados: tras el commit, `_flash_tdr_cerrados` avisa
    por correo a quien cargó cada uno."""
    db.flush()
    cerrados = flujos.cerrar_tdr_completos(db, administrator, motivo)
    for tdr in cerrados:
        db.add(_audit(
            request, administrator, "TDR_FIRMADO_VALIDADO", "TDR_FIRMADO", str(tdr.id),
            f"{tdr.codigo} v{tdr.version} validado y enviado a firma: {flujos.CIERRE_AUTOMATICO.lower()} "
            f"({motivo}); ya no quedaba nadie del flujo por dar conformidad.",
            expediente_id=tdr.expediente_id,
        ))
    return list(cerrados)


def _flash_tdr_cerrados(request: Request, db: Session, cerrados: Any) -> None:
    """Avisa por correo a quien cargó cada TDR cerrado automáticamente (igual
    que al dar la conformidad a mano) e informa al administrador. Se llama
    después del commit. `cerrados` es la lista de `_cerrar_tdr_completos`
    (o 0 cuando no se intentó cerrar nada)."""
    if not cerrados:
        return
    # Import diferido: tdr_firmado importa web.py igual que este módulo.
    from app.routes.tdr_firmado import _avisar_verificacion

    sin_aviso = [
        tdr.codigo for tdr in cerrados
        if not _avisar_verificacion(db, tdr, "", cierre_por_flujo=True)
    ]
    n = len(cerrados)
    mensaje = (
        f"1 documento del requerimiento pendiente ({cerrados[0].codigo}) quedó validado y pasó a firma"
        if n == 1 else
        f"{n} documentos del requerimiento pendientes quedaron validados y pasaron a firma"
    ) + (
        f": con el flujo actualizado ya {'tenía' if n == 1 else 'tenían'} "
        "la conformidad de todas las personas del flujo."
    )
    if not sin_aviso:
        mensaje += " Se avisó por correo a quien " + ("lo cargó." if n == 1 else "cargó cada uno.")
        flash(request, mensaje, "success")
    else:
        mensaje += (
            " No se pudo avisar por correo a quien cargó "
            + ", ".join(sin_aviso)
            + "; comuníqueselo por otro medio."
        )
        flash(request, mensaje, "warning")


def _volver_flujos(flujo: str) -> RedirectResponse:
    return RedirectResponse(f"/admin/flujos#flujo-{flujo.lower()}", status_code=303)


@router.get("/flujos", response_class=HTMLResponse)
def approval_flows(request: Request, db: Session = Depends(get_db)):
    administrator = permissions.require_admin(request, db)
    ruta_aprobacion = flujos.ruta_aprobacion_roles(db)
    aprobadores_legacy = flujos.filas(db, "EXPEDIENTE") if not ruta_aprobacion else []
    en_curso = {
        "TDR": db.scalar(select(func.count(TdrFirmado.id)).where(TdrFirmado.estado == "PENDIENTE_VERIFICACION")) or 0,
        "EXPEDIENTE": db.scalar(select(func.count(Expediente.id)).where(Expediente.estado == "PENDIENTE_APROBACION")) or 0,
        # Flujos de firma (solo informativos).
        "FIRMA_TDR": db.scalar(select(func.count(TdrFirmado.id)).where(TdrFirmado.estado == "PENDIENTE_FIRMA")) or 0,
        "FICHA_REVISION": db.scalar(select(func.count(FichaPresupuestal.id)).where(FichaPresupuestal.estado == "REVISION")) or 0,
    }
    roles_activos = list(db.scalars(select(Rol).where(Rol.activo == True).order_by(Rol.nombre, Rol.codigo)))  # noqa: E712
    titulares_por_rol = dict(db.execute(
        select(UsuarioRol.rol, func.count(UsuarioRol.usuario_id))
        .join(Usuario, Usuario.id == UsuarioRol.usuario_id)
        .where(Usuario.activo == True)  # noqa: E712
        .group_by(UsuarioRol.rol)
    ).all())
    rutas_firma = {tipo: firma_orden.plantilla_firma(db, tipo) for tipo in firma_orden.TIPOS_FIRMA}
    return templates.TemplateResponse(
        "admin/flujos.html",
        _context(
            request, administrator, "admin_flujos",
            ruta_aprobacion=ruta_aprobacion, aprobadores_legacy=aprobadores_legacy,
            roles_aprobacion=[rol for rol in roles_activos if rol.codigo != permissions.USUARIO],
            titulares_por_rol=titulares_por_rol,
            en_curso=en_curso, niveles_expediente=None,
            revision_documentos={tipo:flujos.revision_documento(db,tipo) for tipo in ("TDR","EETT")},
            especialidades_revision=[{"rol": rol.codigo, "nombre": rol.nombre} for rol in roles_activos],
            secciones_revision=secciones_revision.panel(db),
            roles_firma=[{"rol": rol.codigo, "nombre": rol.nombre} for rol in roles_activos],
            actores_firma=firma_orden.ACTORES_ESPECIALES, rutas_firma=rutas_firma,
            configuracion_aviso_ssoma=asdict(avisos_ssoma.configuracion(db)),
            rol_revision_ficha=flujos.rol_revision_ficha(db),
            roles_revision_ficha=roles_activos,
        ),
    )


@router.post("/flujos/revision-ficha")
def configurar_revision_ficha(request: Request, rol_ficha_revision: str = Form(...),
                              db: Session = Depends(get_db)):
    from app.models import ConfiguracionRevisionPaso
    administrator = permissions.require_admin(request, db)
    rol = rol_ficha_revision.strip().upper()
    permitido = db.scalar(select(Rol.codigo).where(Rol.codigo == rol, Rol.activo == True))
    if not permitido:
        flash(request, "Seleccione un rol activo para revisar la ficha.", "warning")
        return RedirectResponse("/admin/flujos#flujo-ficha", status_code=303)
    titular = db.scalar(select(UsuarioRol.usuario_id).join(Usuario, Usuario.id == UsuarioRol.usuario_id)
        .where(UsuarioRol.rol == rol, Usuario.activo == True))
    if titular is None:
        flash(request, "Asigne primero una persona activa al rol revisor.", "warning")
        return RedirectResponse("/admin/flujos#flujo-ficha", status_code=303)
    for fila in db.scalars(select(ConfiguracionRevisionPaso).where(ConfiguracionRevisionPaso.tipo == "FICHA")).all():
        db.delete(fila)
    db.flush()
    db.add(ConfiguracionRevisionPaso(tipo="FICHA", orden=1, rol=rol, dias=2,
        modificado_por_id=administrator.id, fecha_modificacion=datetime.now()))
    db.add(_audit(request, administrator, "CONFIGURACION_REVISION_FICHA", "FLUJO", "FICHA",
                  f"Rol revisor de ficha presupuestal: {rol}."))
    db.commit()
    flash(request, "Revisor de la ficha actualizado. Se aplicará a las fichas que se envíen desde ahora.")
    return RedirectResponse("/admin/flujos#flujo-ficha", status_code=303)


@router.post("/flujos/aprobacion-roles")
def configurar_aprobacion_roles(
    request: Request,
    rol_paso: list[str] = Form([]),
    db: Session = Depends(get_db),
):
    administrator = permissions.require_admin(request, db)
    roles = [rol.strip().upper() for rol in rol_paso if rol.strip()]
    if not roles or len(roles) != len(set(roles)):
        flash(request, "Agregue al menos un rol y no repita roles en la ruta.", "warning")
        return RedirectResponse("/admin/flujos#flujo-expediente", status_code=303)
    permitidos = set(db.scalars(select(Rol.codigo).where(Rol.activo == True))) - {permissions.USUARIO}  # noqa: E712
    if any(rol not in permitidos for rol in roles):
        flash(request, "La ruta contiene un rol no disponible.", "warning")
        return RedirectResponse("/admin/flujos#flujo-expediente", status_code=303)
    titulares = set(db.scalars(
        select(UsuarioRol.rol).join(Usuario, Usuario.id == UsuarioRol.usuario_id)
        .where(Usuario.activo == True, UsuarioRol.rol.in_(roles)).distinct()  # noqa: E712
    ))
    sin_titular = [rol for rol in roles if rol not in titulares]
    if sin_titular:
        flash(request, "Asigne primero usuarios activos a estos roles: " + ", ".join(sin_titular) + ".", "warning")
        return RedirectResponse("/admin/flujos#flujo-expediente", status_code=303)
    anteriores = flujos.ruta_aprobacion_roles(db)
    for paso in anteriores:
        db.delete(paso)
    db.flush()
    for orden, rol in enumerate(roles, 1):
        db.add(ConfiguracionAprobacionPaso(
            orden=orden, rol=rol, modificado_por_id=administrator.id,
            fecha_modificacion=datetime.now(),
        ))
    db.add(_audit(request, administrator, "FLUJO_APROBACION_MODIFICADO", "FLUJO", "EXPEDIENTE",
                  "Ruta de aprobación por roles: " + " → ".join(roles) + "."))
    db.commit()
    flash(request, "Ruta de aprobación por roles guardada. Cada rol puede aprobar cuando llegue su turno.")
    return RedirectResponse("/admin/flujos#flujo-expediente", status_code=303)


@router.post("/flujos/secciones-revision")
def configurar_secciones_revision(request: Request, tipo: str = Form(...), rol: str = Form(...),
    secciones: list[str] = Form([]), todos: bool = Form(False), db: Session = Depends(get_db)):
    administrator = permissions.require_admin(request, db)
    try:
        secciones_revision.guardar(db, administrator, tipo, rol, secciones, todos)
    except ValueError as error:
        db.rollback()
        raise HTTPException(422, str(error)) from error
    flash(request, "Apartados autorizados guardados para la especialidad.", "success")
    seleccion = urlencode({"revision_tipo": tipo, "revision_rol": rol})
    return RedirectResponse(f"/admin/flujos?{seleccion}#secciones-revision", status_code=303)


@router.post("/flujos/rutas-revision")
def configurar_rutas_revision(
    request: Request,
    rol_tdr: list[str] = Form([]), dias_tdr_paso: list[int] = Form([]),
    rol_eett: list[str] = Form([]), dias_eett_paso: list[int] = Form([]),
    db: Session = Depends(get_db),
):
    from app.models import ConfiguracionRevisionPaso
    from app.services import documentos_tecnicos
    administrator = permissions.require_admin(request, db)
    rutas = {"TDR": list(zip(rol_tdr, dias_tdr_paso)), "EETT": list(zip(rol_eett, dias_eett_paso))}
    permitidos = set(db.scalars(select(Rol.codigo).where(Rol.activo == True))) | ALLOWED_ROLES  # noqa: E712
    for tipo, pasos in rutas.items():
        roles = [rol for rol, _ in pasos]
        if not pasos or len(roles) != len(set(roles)) or any(rol not in permitidos for rol in roles):
            flash(request, f"{tipo}: agregue al menos una especialidad y no la repita.", "warning")
            return RedirectResponse("/admin/flujos#reglas-documentos", status_code=303)
        if any(not 1 <= dias <= 365 for _, dias in pasos):
            flash(request, f"{tipo}: cada paso debe tener entre 1 y 365 días hábiles.", "warning")
            return RedirectResponse("/admin/flujos#reglas-documentos", status_code=303)
    filas_anteriores = list(db.scalars(
        select(ConfiguracionRevisionPaso).where(ConfiguracionRevisionPaso.tipo.in_(("TDR", "EETT"))).order_by(
            ConfiguracionRevisionPaso.tipo, ConfiguracionRevisionPaso.orden
        )
    ))
    rutas_anteriores = {
        tipo: [(fila.rol, fila.dias) for fila in filas_anteriores if fila.tipo == tipo]
        for tipo in rutas
    }
    for fila in filas_anteriores:
        db.delete(fila)
    db.flush()
    for tipo, pasos in rutas.items():
        for orden, (rol, dias) in enumerate(pasos, 1):
            db.add(ConfiguracionRevisionPaso(tipo=tipo, orden=orden, rol=rol, dias=dias,
                modificado_por_id=administrator.id, fecha_modificacion=datetime.now()))
    db.flush()
    impacto = {}
    for tipo, pasos in rutas.items():
        impacto[tipo] = (
            documentos_tecnicos.actualizar_ruta_en_revision(
                db, tipo, [{"rol": rol, "dias": dias} for rol, dias in pasos], administrator.id
            )
            if not flujos.misma_revision_paralela(rutas_anteriores[tipo], pasos)
            else {"actualizados": 0, "cerrados": 0}
        )
    detalle = "; ".join(tipo + ": " + " -> ".join(
        f"{permissions.role_label(rol)} ({dias} días)" for rol, dias in pasos
    ) for tipo, pasos in rutas.items())
    db.add(_audit(request, administrator, "CONFIGURACION_REVISION_DOCUMENTOS", "FLUJO", "TDR_EETT",
        "Rutas para próximos envíos. " + detalle))
    db.commit()
    actualizados = sum(item["actualizados"] for item in impacto.values())
    cerrados = sum(item["cerrados"] for item in impacto.values())
    mensaje = "Rutas guardadas. Se aplican a documentos nuevos"
    if actualizados:
        mensaje += f" y a {actualizados} documento(s) que estaban en revision"
    if cerrados:
        mensaje += f"; {cerrados} quedo/quedaron listos para firma"
    mensaje += ". Los documentos ya aprobados conservan su historial."
    flash(request, mensaje, "success")
    return RedirectResponse("/admin/flujos#reglas-documentos", status_code=303)


@router.post("/flujos/rutas-firma")
def configurar_rutas_firma(
    request: Request,
    rol_orden: list[str] = Form([]), rol_ficha: list[str] = Form([]),
    rol_firma_tdr: list[str] = Form([]), db: Session = Depends(get_db),
):
    administrator = permissions.require_admin(request, db)
    rutas = {"ORDEN": rol_orden, "FICHA": rol_ficha, "TDR": rol_firma_tdr}
    permitidos = set(db.scalars(select(Rol.codigo).where(Rol.activo == True))) | ALLOWED_ROLES | set(firma_orden.ACTORES_ESPECIALES)  # noqa: E712
    for tipo, roles in rutas.items():
        if not roles or len(roles) != len(set(roles)) or any(rol not in permitidos for rol in roles):
            flash(request, f"{tipo}: agregue al menos un firmante y no repita roles.", "warning")
            return RedirectResponse("/admin/flujos#rutas-firma", status_code=303)
        if tipo == "TDR" and any(rol not in firma_orden.ACTORES_ESPECIALES and rol not in set(db.scalars(select(Rol.codigo).where(Rol.activo == True))) for rol in roles):  # noqa: E712
            flash(request, "TDR/EETT: seleccione firmantes activos.", "warning")
            return RedirectResponse("/admin/flujos#rutas-firma", status_code=303)
        if tipo != "TDR" and any(rol in firma_orden.ACTORES_ESPECIALES for rol in roles):
            flash(request, f"{tipo}: los actores del área usuaria solo corresponden al TDR/EETT.", "warning")
            return RedirectResponse("/admin/flujos#rutas-firma", status_code=303)
    for fila in list(db.scalars(select(ConfiguracionFirmaPaso))):
        db.delete(fila)
    db.flush()
    for tipo, roles in rutas.items():
        for orden, rol in enumerate(roles, 1):
            db.add(ConfiguracionFirmaPaso(tipo=tipo, orden=orden, rol=rol,
                modificado_por_id=administrator.id, fecha_modificacion=datetime.now()))
    db.flush()
    tdr_actualizados = firma_orden.actualizar_pasos_tdr_sin_firmas(db)
    fichas_actualizadas = 0
    for ficha in db.scalars(select(FichaPresupuestal).where(FichaPresupuestal.estado == "PENDIENTE")).all():
        pasos = firma_orden.pasos_ficha(db, ficha.id)
        if pasos and all(p.estado == "PENDIENTE" and not p.token_hash for p in pasos):
            firma_orden.crear_pasos_ficha(db, ficha)
            fichas_actualizadas += 1
    detalle = "; ".join(tipo + ": " + " -> ".join(
        firma_orden.ACTORES_ESPECIALES.get(rol, permissions.role_label(rol)) for rol in roles
    ) for tipo, roles in rutas.items())
    db.add(_audit(request, administrator, "CONFIGURACION_RUTAS_FIRMA", "FLUJO", "FIRMAS", detalle))
    db.commit()
    flash(request, f"Rutas de firma guardadas. Se actualizaron {tdr_actualizados} TDR/EETT y {fichas_actualizadas} fichas pendientes sin firmas; los documentos ya firmados conservan su ruta.", "success")
    return RedirectResponse("/admin/flujos#rutas-firma", status_code=303)


@router.post("/flujos/cargo/{rol}")
def signing_role_title(
    rol: str, request: Request, cargo: str = Form(""),
    modo_asignacion: Optional[str] = Form(None), firmante_ids: list[str] = Form([]),
    db: Session = Depends(get_db),
):
    permissions.require_admin(request, db)
    raise HTTPException(status_code=410, detail="La asignación por cargo fue retirada. Use Usuarios y roles.")


@router.post("/flujos/sincronizar")
def sync_microsoft_365(request: Request, db: Session = Depends(get_db)):
    """Sincroniza ahora con Microsoft 365 (lo mismo que corre cada día)."""
    administrator = permissions.require_admin(request, db)
    resumen = sincronizacion_entra.sincronizar(db, autor=administrator.correo)
    if "error" in resumen:
        flash(request, resumen["error"], "warning")
    else:
        lineas = sincronizacion_entra.texto_resumen(resumen)
        flash(request, "Sincronizado con Microsoft 365. " + (" ".join(lineas) if lineas else "No hubo cambios."),
              "warning" if resumen.get("pendientes") else "success")
    return RedirectResponse(url="/admin/usuarios#personas-con-roles", status_code=303)


@router.post("/flujos/{flujo}/agregar")
def approval_flow_add(
    flujo: str,
    request: Request,
    usuario_id: int = Form(...),
    db: Session = Depends(get_db),
):
    administrator = permissions.require_admin(request, db)
    flujo = flujo.upper()
    if flujo not in flujos.FLUJOS:
        raise HTTPException(status_code=404, detail="Flujo no encontrado.")
    if flujo == "EXPEDIENTE" and flujos.ruta_aprobacion_roles(db):
        flash(request, "La aprobación del expediente se configura por roles.", "warning")
        return _volver_flujos(flujo)
    usuario = db.get(Usuario, usuario_id)
    if usuario is None or not flujos.puede_participar(usuario, flujo):
        flash(
            request,
            "Solo pueden agregarse usuarios activos al flujo.",
            "warning",
        )
        return _volver_flujos(flujo)
    if db.scalar(select(AprobadorFlujo.id).where(
        AprobadorFlujo.flujo == flujo, AprobadorFlujo.usuario_id == usuario.id
    )) is not None:
        flash(request, f"{usuario.nombre_completo or usuario.correo} ya está en este flujo.", "info")
        return _volver_flujos(flujo)

    ultimo = db.scalar(select(func.max(AprobadorFlujo.orden)).where(AprobadorFlujo.flujo == flujo)) or 0
    db.add(AprobadorFlujo(flujo=flujo, orden=ultimo + 1, usuario_id=usuario.id, creado_por_id=administrator.id))
    db.add(_audit(
        request, administrator, "FLUJO_APROBACION_MODIFICADO", "FLUJO", flujo,
        f"{flujos.FLUJOS[flujo]['nombre']}: se agregó a {usuario.correo} como paso {ultimo + 1}.",
    ))
    cerrados = _cerrar_tdr_completos(request, db, administrator, "se modificó el flujo") if flujo == "TDR" else 0
    db.commit()
    flash(request, f"{usuario.nombre_completo or usuario.correo} agregado como paso {ultimo + 1}.")
    _flash_tdr_cerrados(request, db, cerrados)
    return _volver_flujos(flujo)


@router.post("/flujos/paso/{pid}/quitar")
def approval_flow_remove(pid: int, request: Request, db: Session = Depends(get_db)):
    administrator = permissions.require_admin(request, db)
    fila = db.get(AprobadorFlujo, pid)
    if fila is None:
        raise HTTPException(status_code=404, detail="Paso no encontrado.")
    if fila.flujo == "EXPEDIENTE" and flujos.ruta_aprobacion_roles(db):
        flash(request, "La aprobación del expediente se configura por roles.", "warning")
        return _volver_flujos(fila.flujo)
    if fila.flujo == "TDR" and flujos.hay_tdr_en_revision(db):
        flash(request, "Hay TDR en revisión. Complete sus pasos pendientes antes de quitar este paso del flujo.", "warning")
        return _volver_flujos(fila.flujo)
    flujo, correo = fila.flujo, fila.usuario.correo if fila.usuario else str(fila.usuario_id)
    db.delete(fila)
    db.flush()
    _renumerar(db, flujo)
    db.add(_audit(
        request, administrator, "FLUJO_APROBACION_MODIFICADO", "FLUJO", flujo,
        f"{flujos.FLUJOS[flujo]['nombre']}: se quitó a {correo}.",
    ))
    cerrados = (
        _cerrar_tdr_completos(request, db, administrator, f"se quitó a {correo} del flujo")
        if flujo == "TDR" else 0
    )
    db.commit()
    flash(request, f"Se quitó a {correo} del flujo.")
    _flash_tdr_cerrados(request, db, cerrados)
    return _volver_flujos(flujo)


@router.post("/flujos/paso/{pid}/mover")
def approval_flow_move(
    pid: int,
    request: Request,
    direccion: str = Form(...),
    db: Session = Depends(get_db),
):
    administrator = permissions.require_admin(request, db)
    fila = db.get(AprobadorFlujo, pid)
    if fila is None:
        raise HTTPException(status_code=404, detail="Paso no encontrado.")
    if fila.flujo == "EXPEDIENTE" and flujos.ruta_aprobacion_roles(db):
        flash(request, "La aprobación del expediente se configura por roles.", "warning")
        return _volver_flujos(fila.flujo)
    filas = db.scalars(
        select(AprobadorFlujo).where(AprobadorFlujo.flujo == fila.flujo)
        .order_by(AprobadorFlujo.orden, AprobadorFlujo.id)
    ).all()
    i = next(n for n, f in enumerate(filas) if f.id == fila.id)
    j = i - 1 if direccion == "subir" else i + 1
    if 0 <= j < len(filas):
        filas[i], filas[j] = filas[j], filas[i]
        for n, f in enumerate(filas, 1):
            f.orden = n
        db.add(_audit(
            request, administrator, "FLUJO_APROBACION_MODIFICADO", "FLUJO", fila.flujo,
            f"{flujos.FLUJOS[fila.flujo]['nombre']}: nuevo orden "
            + ", ".join(f"{n}. {f.usuario.correo}" for n, f in enumerate(filas, 1)) + ".",
        ))
        cerrados = (
            _cerrar_tdr_completos(request, db, administrator, "se reordenó el flujo")
            if fila.flujo == "TDR" else 0
        )
        db.commit()
        flash(
            request,
            "Orden actualizado: "
            + ", ".join(
                f"{n}. {f.usuario.nombre_completo or f.usuario.correo}" for n, f in enumerate(filas, 1)
            )
            + ".",
        )
        _flash_tdr_cerrados(request, db, cerrados)
    else:
        flash(request, "El paso ya está en el extremo de la lista: el orden no cambió.", "info")
    # Vuelve a la fila movida (no al inicio del flujo).
    return RedirectResponse(f"/admin/flujos#paso-{fila.id}", status_code=303)



@router.post("/asignaciones/analista-predeterminado")
def configurar_analista_predeterminado(request: Request, analista_id: str = Form(""),
                                      version: int = Form(...), db: Session = Depends(get_db)):
    from app.services import analista_predeterminado
    actor = permissions.require_admin(request, db)
    try:
        identificador = int(analista_id) if analista_id.strip() else None
        analista_predeterminado.guardar(db, actor, identificador, version)
    except (ValueError, PermissionError) as error:
        flash(request, str(error), "warning")
    else:
        flash(request, "Analista por defecto actualizado para expedientes nuevos.", "success")
    return RedirectResponse("/admin/asignaciones#asignacion-expedientes", status_code=303)
