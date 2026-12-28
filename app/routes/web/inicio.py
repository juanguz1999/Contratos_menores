"""Dashboard e inicio de sesión."""

from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo
from app.domain.filtro_compras import FiltroCompras
from typing import Optional

from fastapi import Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app import permissions
from app.services import alertas as alertas_service
from app.services import dashboard_expedientes
from app.services import mi_trabajo as mi_trabajo_service
from app.routes.web.comun import (
    ctx,
    logger,
    _provision_session_user,
    router,
    templates,
)


@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    if not isinstance(request.session.get("user"), dict):
        return RedirectResponse(url="/login", status_code=303)

    current_user = _provision_session_user(db, request)
    if not current_user.activo:
        raise HTTPException(
            status_code=403,
            detail=(
                "Su cuenta está desactivada. Contacte a un administrador "
                "para reactivarla."
            ),
        )

    # "Mi trabajo de hoy": tareas del usuario según sus roles, ordenadas por
    # urgencia, cada una con el enlace al lugar donde se resuelve (ver
    # app/services/mi_trabajo.py). Si algo falla, se muestra lo que sí se
    # pudo armar.
    alertas = alertas_service.alertas_seguras(db, current_user)
    try:
        bandeja = mi_trabajo_service.construir(db, current_user, alertas)
    except Exception:
        logger.exception("No se pudo armar «Mi trabajo de hoy».")
        try:
            db.rollback()
        except Exception:
            pass
        bandeja = None
    datos_bandeja = bandeja or {}
    vue_state = {
        "tasks": [{key: tarea.get(key) for key in ("accion", "urgencia", "tipo", "grupo", "urgente",
                    "etiqueta", "etiqueta_clase", "codigo", "objeto", "detalle", "url", "boton")}
                  for tarea in (datos_bandeja.get("tareas") or [])],
        "counts": datos_bandeja.get("conteos") or {"todas": 0, "urgentes": 0, "expedientes": 0, "documentos": 0},
        "summary": datos_bandeja.get("resumen") or {},
        "deadlines": [{key: alerta.get(key) for key in ("dias_texto", "gravedad", "url", "titulo", "detalle")}
                      for alerta in alertas],
        "deadlineCounts": datos_bandeja.get("plazos") or {},
        "orientation": datos_bandeja.get("orientacion_inicio"),
        "incomplete": bandeja is None or bool(datos_bandeja.get("incompleto")),
        "erpAvailable": bool(datos_bandeja.get("erp_disponible", True)),
        "approverOnly": bool(datos_bandeja.get("es_aprobador") and not datos_bandeja.get("es_analista") and not datos_bandeja.get("es_admin")),
    }
    return templates.TemplateResponse(
        "dashboard.html",
        ctx(
            request, "dashboard",
            bandeja=bandeja,
            alertas=alertas,
            hoy_texto=mi_trabajo_service.fecha_larga(datetime.now()),
            vue_state=vue_state,
        ),
    )


@router.get("/dashboard", response_class=HTMLResponse)
def panel_expedientes(request: Request, db: Session = Depends(get_db), desde: str = "",
                      hasta: str = "", estado: str = "", clase: str = "", moneda: str = "",
                      minimo: str = "", maximo: str = "", pagina: int = 1):
    usuario = permissions.require_dashboard(request, db)
    administrador = (permissions.ADMIN in permissions.get_role_codes(usuario)
                     and permissions.has_entra_admin_role(request))
    if administrador:
        permissions.require_admin(request, db)
    filtro = compras = mensaje = None
    if administrador or permissions.DASHBOARD in permissions.get_role_codes(usuario):
        hoy = datetime.now(ZoneInfo("America/Lima")).date()
        try:
            inicio = date.fromisoformat(desde) if desde else hoy.replace(month=1, day=1)
            fin = date.fromisoformat(hasta) if hasta else hoy
            filtro = FiltroCompras(inicio, fin, estado,
                                  clase, moneda, Decimal(minimo) if minimo else None,
                                  Decimal(maximo) if maximo else None, pagina)
        except (ValueError, ArithmeticError) as exc:
            mensaje = str(exc) if isinstance(exc, ValueError) else "Ingrese importes numéricos válidos."
        if filtro:
            compras = dashboard_expedientes.consultar_compras(filtro)
    panel = dashboard_expedientes.construir(db, usuario)
    return templates.TemplateResponse(
        "dashboard_expedientes.html", ctx(request, "dashboard_expedientes", panel=panel, filtro=filtro,
                                        compras=compras, mensaje=mensaje)
    )


@router.get("/login", response_class=HTMLResponse)
def login(request: Request, next: Optional[str] = None, db: Session = Depends(get_db)):
    if request.session.get("user"):
        try:
            permissions.require_login(request, db)
        except HTTPException:
            request.session.clear()
        else:
            from app.routes.auth import safe_next_path

            return RedirectResponse(safe_next_path(next) or "/", status_code=303)
        # Con sesión ya iniciada se vuelve a la página pedida (solo rutas
        # internas: safe_next_path rechaza destinos externos).

    import re
    from app.routes.auth import safe_next_path

    errores = {
        "entra_disabled": "El inicio de sesión con Microsoft 365 no está habilitado en este servidor. Comuníquese con el administrador del sistema.",
        "auth_configuration": "No fue posible iniciar la autenticación por un problema de configuración del sistema. Comuníquese con el administrador del sistema.",
        "microsoft": "Microsoft no pudo completar la autenticación. Intente ingresar nuevamente.",
        "missing_code": "Microsoft no devolvió la autorización esperada. Intente ingresar nuevamente.",
        "missing_state": "La solicitud de inicio de sesión expiró o se inició en otra pestaña. Intente ingresar nuevamente.",
        "invalid_state": "La solicitud de inicio de sesión no es válida o ya fue utilizada. Intente ingresar nuevamente.",
        "callback_error": "Ocurrió un problema al validar su cuenta con Microsoft. Intente nuevamente en unos minutos.",
        "token": "No se pudo validar su cuenta corporativa. Intente ingresar nuevamente.",
        "invalid_tenant": "La cuenta con la que ingresó no pertenece a AMSAC. Ingrese con su cuenta corporativa @amsac.pe.",
        "email_not_found": "Su cuenta de Microsoft no tiene un correo asociado. Comuníquese con el administrador del sistema.",
        "access_denied": "Su cuenta aún no tiene acceso a Contratos Menores. Solicite al administrador el rol de aplicación Usuario (users.cm) o un rol operativo en el sistema.",
    }
    error = request.query_params.get("error")
    match = re.search(r"AADSTS\d+", (request.query_params.get("message") or "")[:2000])
    flashes = ctx(request, "login").get("flashes", [])
    vue_state = {
        "error": errores.get(error, "No fue posible iniciar sesión. Intente ingresar nuevamente.") if error else "",
        "supportCode": match.group(0) if match and error in {"microsoft", "token"} else "",
        "next": safe_next_path(next) if next else "",
        "flashes": [{"message": item.get("message", ""), "level": item.get("level", "info")} for item in flashes],
    }
    return templates.TemplateResponse("login.html", {"request": request, "vue_state": vue_state})
