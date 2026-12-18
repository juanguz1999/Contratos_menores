"""Avisos dentro del sistema: campana de la cabecera y página /notificaciones.

Las notificaciones las crea `app.services.notificaciones` junto a cada correo
de aviso. Aquí solo se consultan y se marcan como leídas. Si la tabla aún no
existe (migración 2026-10-09_notificaciones.sql sin aplicar), las rutas
responden vacío y lo registran en el log, sin error para el usuario.

También está aquí `/sesion/renovar`, la petición ligera del botón "Seguir
conectado" del aviso de vencimiento de sesión (base.html).
"""

import asyncio
import json
import logging
import math
from dataclasses import asdict
from datetime import datetime, timedelta
from typing import Any, Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app import permissions
from app.db import Session as DatabaseSession, get_db
from app.flash import flash
from app.models import Notificacion, Usuario
from app.routes.web import ctx, templates

router = APIRouter(tags=["Notificaciones"])
logger = logging.getLogger(__name__)

POR_PAGINA = 20
RECIENTES = 10


def _usuario(request: Request, db: Session) -> Optional[Usuario]:
    """Usuario activo de la sesión, o None (sin sesión o desactivado)."""
    if not isinstance(request.session.get("user"), dict):
        return None
    try:
        usuario = permissions.resolve_session_user(request, db)
    except Exception:
        logger.exception("No se pudo identificar al usuario para sus avisos.")
        return None
    return usuario if usuario and usuario.activo else None


def _sin_sesion() -> JSONResponse:
    return JSONResponse(
        {"detail": "Su sesión expiró. Ingrese nuevamente para continuar."}, status_code=401
    )


def _hace(fecha: Optional[datetime]) -> str:
    """"hace 5 min", "hace 3 h", "ayer", "12/10/2026"."""
    if not fecha:
        return ""
    segundos = max(0, int((datetime.now() - fecha).total_seconds()))
    if segundos < 60:
        return "hace un momento"
    minutos = segundos // 60
    if minutos < 60:
        return f"hace {minutos} min"
    horas = minutos // 60
    if horas < 24:
        return f"hace {horas} h"
    dias = horas // 24
    if dias == 1:
        return "ayer"
    if dias < 7:
        return f"hace {dias} días"
    return fecha.strftime("%d/%m/%Y")


def _a_dict(n: Notificacion) -> dict[str, Any]:
    return {
        "id": n.id,
        "titulo": n.titulo,
        "mensaje": n.mensaje or "",
        "tipo": n.tipo or "info",
        "leida": bool(n.leida),
        "hace": _hace(n.fecha_creacion),
        "fecha": n.fecha_creacion.strftime("%d/%m/%Y %H:%M") if n.fecha_creacion else "",
        "abrir": f"/notificaciones/{n.id}/abrir",
        "tiene_enlace": bool(n.url),
    }


def _contar_no_leidas(db: Session, usuario_id: int) -> int:
    return db.scalar(
        select(func.count(Notificacion.id)).where(
            Notificacion.usuario_id == usuario_id,
            Notificacion.leida == False,  # noqa: E712
        )
    ) or 0


def _tabla_no_disponible(db: Session, accion: str) -> None:
    """La tabla puede no existir todavía: se registra y se responde vacío."""
    db.rollback()
    logger.warning(
        "[NOTIFICACIONES] No se pudo %s (¿falta aplicar la migración "
        "2026-10-09_notificaciones.sql?).", accion, exc_info=True,
    )


@router.get("/notificaciones/contador")
def contador(request: Request, desde: int = 0, db: Session = Depends(get_db)):
    """Número de avisos sin leer (consulta AJAX de la campana).
    `ultima_id`: el aviso más reciente del usuario. Con `desde`, también los
    avisos sin leer posteriores a ese id (`nuevas`), para las notificaciones
    del navegador (ui.js)."""
    usuario = _usuario(request, db)
    if usuario is None:
        return _sin_sesion()
    nuevas: list[Notificacion] = []
    try:
        total = _contar_no_leidas(db, usuario.id)
        ultima_id = db.scalar(
            select(func.max(Notificacion.id)).where(Notificacion.usuario_id == usuario.id)
        ) or 0
        if ultima_id > desde:
            # Al abrir la aplicación, recuperar solo avisos recientes para
            # no inundar el escritorio con toda la bandeja sin leer.
            limite_inicial = datetime.now() - timedelta(minutes=10) if desde == 0 else None
            nuevas = db.scalars(
                select(Notificacion)
                .where(
                    Notificacion.usuario_id == usuario.id,
                    Notificacion.id > desde,
                    Notificacion.leida == False,  # noqa: E712
                    *([Notificacion.fecha_creacion >= limite_inicial] if limite_inicial else []),
                )
                .order_by(Notificacion.id.desc())
                .limit(5)
            ).all()
    except Exception:
        _tabla_no_disponible(db, "contar los avisos sin leer")
        total, ultima_id = 0, 0
    return JSONResponse(
        {"no_leidas": total, "ultima_id": ultima_id, "nuevas": [_a_dict(n) for n in nuevas]},
        headers={"Cache-Control": "no-store"},
    )


@router.get("/notificaciones/eventos")
def eventos(request: Request, db: Session = Depends(get_db)):
    """Canal SSE de la campana.

    Solo comunica que el contador cambió. El navegador obtiene después el
    detalle mediante los endpoints JSON existentes, por lo que el AJAX queda
    como respaldo y como única fuente de datos. Cada comprobación abre y
    cierra su propia sesión para no retener una conexión SQL durante toda la
    vida del canal.
    """
    usuario = _usuario(request, db)
    if usuario is None:
        return _sin_sesion()
    usuario_id = usuario.id

    async def transmitir():
        firma_anterior: tuple[int, int] | None = None
        latidos = 0
        while True:
            try:
                if await request.is_disconnected():
                    break
                with DatabaseSession() as sesion:
                    total = _contar_no_leidas(sesion, usuario_id)
                    ultima_id = sesion.scalar(
                        select(func.max(Notificacion.id)).where(
                            Notificacion.usuario_id == usuario_id
                        )
                    ) or 0
                firma = (int(total), int(ultima_id))
                if firma != firma_anterior:
                    firma_anterior = firma
                    payload = json.dumps(
                        {"no_leidas": firma[0], "ultima_id": firma[1]},
                        separators=(",", ":"),
                    )
                    yield f"event: notificaciones\ndata: {payload}\n\n"
                elif latidos >= 5:
                    # Evita que proxies y navegadores cierren un canal quieto.
                    yield ": conectado\n\n"
                    latidos = 0
                latidos += 1
                await asyncio.sleep(3)
            except asyncio.CancelledError:
                break
            except Exception:
                logger.exception("No se pudo consultar el canal de notificaciones.")
                yield "event: error-servidor\ndata: {}\n\n"
                await asyncio.sleep(10)

    return StreamingResponse(
        transmitir(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-store",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.get("/notificaciones/recientes")
def recientes(request: Request, db: Session = Depends(get_db)):
    """Últimos avisos para el desplegable de la campana."""
    usuario = _usuario(request, db)
    if usuario is None:
        return _sin_sesion()
    try:
        filas = db.scalars(
            select(Notificacion)
            .where(Notificacion.usuario_id == usuario.id)
            .order_by(Notificacion.fecha_creacion.desc(), Notificacion.id.desc())
            .limit(RECIENTES)
        ).all()
        total = _contar_no_leidas(db, usuario.id)
    except Exception:
        _tabla_no_disponible(db, "leer los últimos avisos")
        filas, total = [], 0
    return JSONResponse(
        {"no_leidas": total, "items": [_a_dict(n) for n in filas]},
        headers={"Cache-Control": "no-store"},
    )


@router.get("/notificaciones", response_class=HTMLResponse)
def listado(
    request: Request,
    page: int = 1,
    filtro: str = "",
    db: Session = Depends(get_db),
):
    """Todos los avisos del usuario, paginados; `filtro=no_leidas` deja solo
    los pendientes de leer."""
    usuario = _usuario(request, db)
    if usuario is None:
        return RedirectResponse(url="/login", status_code=303)

    solo_no_leidas = filtro == "no_leidas"
    page = max(1, page)
    filas: list[Notificacion] = []
    total = no_leidas = 0
    disponible = True
    try:
        condicion = [Notificacion.usuario_id == usuario.id]
        if solo_no_leidas:
            condicion.append(Notificacion.leida == False)  # noqa: E712
        total = db.scalar(select(func.count(Notificacion.id)).where(*condicion)) or 0
        paginas = max(1, math.ceil(total / POR_PAGINA))
        page = min(page, paginas)
        filas = db.scalars(
            select(Notificacion)
            .where(*condicion)
            .order_by(Notificacion.fecha_creacion.desc(), Notificacion.id.desc())
            .offset((page - 1) * POR_PAGINA)
            .limit(POR_PAGINA)
        ).all()
        no_leidas = total if solo_no_leidas else _contar_no_leidas(db, usuario.id)
    except Exception:
        _tabla_no_disponible(db, "listar los avisos")
        filas, total, no_leidas, disponible = [], 0, 0, False

    paginas = max(1, math.ceil(total / POR_PAGINA))
    contexto = ctx(request, "notificaciones")
    contexto.update(
        avisos=[_a_dict(n) for n in filas],
        no_leidas=no_leidas,
        solo_no_leidas=solo_no_leidas,
        disponible=disponible,
        pagination={
            "page": page,
            "total_pages": paginas,
            "total_items": total,
            "per_page": POR_PAGINA,
            "has_prev": page > 1,
            "has_next": page < paginas,
        },
        params={"filtro": "no_leidas"} if solo_no_leidas else {},
    )
    return templates.TemplateResponse("notificaciones.html", contexto)


@router.get("/notificaciones/{nid}/abrir")
def abrir(nid: int, request: Request, db: Session = Depends(get_db)):
    """Marca el aviso como leído y lleva a su enlace (o a la lista)."""
    usuario = _usuario(request, db)
    if usuario is None:
        return RedirectResponse(url="/login", status_code=303)
    destino = "/notificaciones"
    try:
        aviso = db.get(Notificacion, nid)
        if aviso is not None and aviso.usuario_id == usuario.id:
            if not aviso.leida:
                aviso.leida = True
                aviso.fecha_lectura = datetime.now()
                db.commit()
            if aviso.url and aviso.url.startswith("/") and not aviso.url.startswith("//"):
                destino = aviso.url
    except Exception:
        _tabla_no_disponible(db, "abrir el aviso")
    return RedirectResponse(url=destino, status_code=303)


@router.post("/notificaciones/marcar-todas")
def marcar_todas(request: Request, db: Session = Depends(get_db)):
    """Marca como leídos todos los avisos del usuario. Responde JSON a la
    campana (fetch) y redirige con mensaje desde la página /notificaciones."""
    quiere_json = "application/json" in request.headers.get("accept", "").lower()
    usuario = _usuario(request, db)
    if usuario is None:
        return _sin_sesion() if quiere_json else RedirectResponse(url="/login", status_code=303)
    marcadas = 0
    try:
        resultado = db.execute(
            update(Notificacion)
            .where(
                Notificacion.usuario_id == usuario.id,
                Notificacion.leida == False,  # noqa: E712
            )
            .values(leida=True, fecha_lectura=datetime.now())
        )
        db.commit()
        marcadas = resultado.rowcount or 0
    except Exception:
        _tabla_no_disponible(db, "marcar los avisos como leídos")
    if quiere_json:
        return JSONResponse({"ok": True, "marcadas": marcadas, "no_leidas": 0})
    if marcadas:
        flash(request, "Todos los avisos quedaron marcados como leídos.")
    else:
        flash(request, "No tenía avisos sin leer.", "info")
    return RedirectResponse(url="/notificaciones", status_code=303)


@router.get("/sesion/renovar")
def renovar_sesion(request: Request, db: Session = Depends(get_db)):
    """Petición ligera del botón "Seguir conectado": al responder con la
    sesión activa, SessionMiddleware vuelve a emitir la cookie y el plazo de
    inactividad empieza de nuevo."""
    from app.services import sesiones
    usuario = permissions.require_login(request, db)
    estado = sesiones.plazos(db, request.session["_sid"], usuario,
                            request.session["_started_at"], request.session["_last_seen"])
    return JSONResponse(asdict(estado), headers={"Cache-Control": "no-store"})
