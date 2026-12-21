"""
Aplicación web de Contratos Menores AMSAC.

La aplicación utiliza:

- Microsoft Entra ID para autenticación.
- BD_SPRING como fuente ERP de solo lectura.
- BD_CONTRATOS_MENORES para almacenar la gestión propia.
- El almacén nativo de certificados de Windows mediante truststore.
"""

import logging
import mimetypes
from pathlib import Path
import secrets
import sys
from urllib.parse import quote, urlsplit


def configure_windows_truststore() -> None:
    """
    Activa el almacén nativo de certificados de Windows.

    Debe ejecutarse antes de importar FastAPI, MSAL, HTTPX u otras
    librerías que realicen conexiones HTTPS.
    """

    if sys.platform != "win32":
        return

    try:
        import truststore

        truststore.inject_into_ssl()

    except ImportError:
        print(
            "[SSL] ADVERTENCIA: truststore no está instalado."
        )

    except Exception as error:
        print(
            "[SSL] No fue posible activar el almacén de Windows:",
            type(error).__name__,
            str(error),
        )


configure_windows_truststore()


from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler as default_http_exception_handler
from fastapi.exception_handlers import (
    request_validation_exception_handler as default_request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.middleware_session import SessionMiddleware

from app import template_filters
from app.config import cfg
from app.flash import flash
from app.routes import admin as admin_routes
from app.routes import ayuda as ayuda_routes
from app.routes import cmn as cmn_routes
from app.routes import tdr as tdr_routes
from app.routes import tdr_firmado as tdr_firmado_routes
from app.routes import web as web_routes
from app.routes import notificaciones as notificaciones_routes
from app.routes import portal as portal_routes
from app.routes import presupuesto as presupuesto_routes
from app.middleware_csrf import CsrfMiddleware
from app.middleware_ui import UiMiddleware
from app.routes.auth import router as auth_router, safe_next_path

admin_router = admin_routes.router
cmn_router = cmn_routes.router
tdr_router = tdr_routes.router
tdr_firmado_router = tdr_firmado_routes.router
web_router = web_routes.router


settings = cfg()


# ============================================================
# DIRECTORIOS
# ============================================================

settings.upload_dir.mkdir(
    parents=True,
    exist_ok=True,
)


# ============================================================
# APLICACIÓN FASTAPI
# ============================================================

app = FastAPI(
    title="Contratos Menores AMSAC",
    description=(
        "Gestión de expedientes, proveedores, debida diligencia "
        "y evaluación de contratos menores."
    ),
    version="0.4.0",
)


# ============================================================
# MIGRACIONES AUTOMÁTICAS DE LA BASE PROPIA
# ============================================================

@app.on_event("startup")
def aplicar_migraciones() -> None:
    """No se abre el servicio con una migración obligatoria fallida."""
    if not settings.auto_migrar or not settings.app_database_enabled:
        return
    from app.db import create_database_engine
    from app.migraciones import aplicar_pendientes

    from app.services.disponibilidad import preparar_esquema
    engine = create_database_engine()
    try:
        preparar_esquema(engine, aplicar_pendientes)
    finally:
        engine.dispose()


@app.on_event("startup")
def asegurar_catalogos_documentales() -> None:
    """Mantiene los tipos documentales requeridos aun tras vaciar datos."""
    if not settings.app_database_enabled:
        return
    try:
        from app.seed import seed
        creados = seed()
        if creados:
            logging.getLogger("app.seed").info("Se repusieron %s tipos documentales.", creados)
    except Exception:
        logging.getLogger("app.seed").exception("No se pudieron inicializar los tipos documentales.")


# Resumen semanal de alertas por correo (app/services/alertas.py). Se
# registra después de las migraciones: la tabla de control ya existe cuando
# corre el primer ciclo. Solo arranca con RESUMEN_SEMANAL_ACTIVO=true.
_tareas_fondo: set = set()


@app.on_event("startup")
async def iniciar_resumen_semanal() -> None:
    if not settings.resumen_semanal_activo or not settings.app_database_enabled:
        return
    import asyncio

    from app.services.alertas import bucle_resumen_semanal

    tarea = asyncio.create_task(bucle_resumen_semanal())
    _tareas_fondo.add(tarea)
    tarea.add_done_callback(_tareas_fondo.discard)
    logging.getLogger("app.alertas").warning(
        "[RESUMEN SEMANAL] Activo: los lunes desde las %s:00.", settings.resumen_semanal_hora
    )


@app.on_event("startup")
async def iniciar_sincronizacion_entra() -> None:
    # Rotación de personal: una vez al día se sincroniza con Microsoft 365
    # (cuentas desactivadas, roles de firma por cargo, jefes de los TDR).
    if not (settings.entra_sync_activo and settings.entra_enabled and settings.app_database_enabled):
        return
    import asyncio

    from app.services.sincronizacion_entra import bucle_sincronizacion

    tarea = asyncio.create_task(bucle_sincronizacion())
    _tareas_fondo.add(tarea)
    tarea.add_done_callback(_tareas_fondo.discard)
    logging.getLogger("app.sincronizacion_entra").warning(
        "[SINCRONIZACIÓN M365] Activa: cada día desde las %s:00.", settings.entra_sync_hora
    )


@app.on_event("startup")
async def registrar_loop_sugerencias_seace() -> None:
    # Las búsquedas de proveedores en el SEACE corren en segundo plano y
    # algunas se lanzan desde rutas síncronas (otro hilo).
    import asyncio

    from app.services import sugerencias_seace

    sugerencias_seace.registrar_loop(asyncio.get_running_loop())


@app.on_event("shutdown")
async def detener_tareas_fondo() -> None:
    from app.services import sugerencias_seace

    sugerencias_seace.cancelar_todas()
    for tarea in list(_tareas_fondo):
        tarea.cancel()


# ============================================================
# SESIONES
# ============================================================

app.add_middleware(
    SessionMiddleware,
    secret_key=settings.app_secret_key,
    session_cookie="contratos_menores_session",
    max_age=settings.session_max_age_seconds,
    persistent=settings.session_keep_signed_in,
    same_site="lax",
    https_only=settings.app_env == "production",
)


# ============================================================
# ARCHIVOS ESTÁTICOS
# ============================================================

static_directory = Path(__file__).parent / "static"
mimetypes.add_type("text/javascript", ".mjs")

if not static_directory.exists():
    static_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

app.mount(
    "/static",
    StaticFiles(directory=str(static_directory)),
    name="static",
)


@app.get("/service-worker.js", include_in_schema=False)
def service_worker():
    return FileResponse(
        static_directory / "service-worker.js",
        media_type="application/javascript",
        headers={"Service-Worker-Allowed": "/"},
    )


def _static_version(filename: str) -> str:
    """Sello de caché basado en mtime: evita servir CSS/JS viejos desde el
    navegador cuando se edita un archivo estático en desarrollo."""
    try:
        return str(int((static_directory / filename).stat().st_mtime))
    except OSError:
        return "0"


for _modulo in (web_routes, admin_routes, tdr_routes, tdr_firmado_routes, cmn_routes, portal_routes):
    _modulo.templates.env.globals["static_version"] = _static_version
    # Duración de la sesión (max_age de SessionMiddleware) para el aviso de vencimiento.
    _modulo.templates.env.globals["sesion_segundos"] = settings.session_max_age_seconds
    # Formatos comunes (estado, moneda, fecha): ver app/template_filters.py.
    template_filters.registrar(_modulo.templates.env)


# ============================================================
# RUTAS
# ============================================================

app.include_router(auth_router)
app.include_router(admin_router)
from app.routes import correos_admin
app.include_router(correos_admin.router)
from app.routes import plantillas_admin
app.include_router(plantillas_admin.router)
from app.routes import tipos_correo_admin
app.include_router(tipos_correo_admin.router)
from app.routes import avisos_ssoma as avisos_ssoma_routes
app.include_router(avisos_ssoma_routes.router)
app.include_router(ayuda_routes.router)
app.include_router(cmn_router)
app.include_router(tdr_router)
app.include_router(tdr_firmado_router)
from app.routes import documentos_tecnicos, directorio_proveedores
app.include_router(documentos_tecnicos.router)
from app.routes import editor_word
app.include_router(editor_word.router)
from app.routes import borradores as borradores_routes
app.include_router(borradores_routes.router)
app.include_router(directorio_proveedores.router)
app.include_router(notificaciones_routes.router)
# Portal del postor (acceso externo por enlace: /postor/<token>).
app.include_router(portal_routes.router)
app.include_router(presupuesto_routes.router)
# Firma digital de la orden de servicio (Firma Perú): /firmas y /firmaperu/orden/...
from app.routes import firma_orden as firma_orden_routes  # noqa: E402

app.include_router(firma_orden_routes.router)
from app.routes import firma_proveedores_tdr  # noqa: E402
app.include_router(firma_proveedores_tdr.router)
app.include_router(web_router)
# Exportación a Excel de los listados (/exportar/...).
from app.routes import exportar as exportar_routes  # noqa: E402

app.include_router(exportar_routes.router)


# ============================================================
# PÁGINAS DE ERROR
# ============================================================

logger = logging.getLogger("contratos_menores")

_ERROR_TITLES = {
    401: "Inicie sesión",
    400: "Solicitud no válida",
    403: "Acceso no autorizado",
    404: "No encontrado",
    500: "Ocurrió un problema",
}

_ERROR_MESSAGES = {
    401: "Debe iniciar sesión con su cuenta corporativa para acceder a este contenido.",
    403: "No tiene permisos para ver o realizar esta acción sobre este contenido.",
    404: "El contenido solicitado no existe o fue movido.",
    405: "La acción solicitada no está disponible de esta forma.",
}

_SESION_EXPIRADA = "Su sesión expiró. Ingrese nuevamente para continuar."

# Detalles genéricos en inglés que Starlette agrega cuando la ruta no
# coincide con ningún endpoint (no provienen de un `raise` propio).
_DETALLES_GENERICOS = {"Not Found", "Method Not Allowed", "Internal Server Error"}

# Rutas que no son /api/ pero se consumen con fetch() y esperan JSON.
_RUTAS_JSON = {"/tdr/generar"}


def _wants_json(request: Request) -> bool:
    """True si quien llama es JavaScript (API o fetch), no una página."""
    path = request.url.path
    if path.startswith("/api/") or path in _RUTAS_JSON:
        return True
    return "application/json" in request.headers.get("accept", "").lower()


def _session(request: Request) -> dict:
    """Sesión de la petición, o {} si SessionMiddleware no llegó a correr
    (p. ej. en un error capturado por el middleware más externo)."""
    session = request.scope.get("session")
    return session if isinstance(session, dict) else {}


def _referencia_error() -> str:
    """Código corto para que el usuario lo informe y se ubique en el log."""
    return secrets.token_hex(4).upper()


def _ruta_retorno(request: Request) -> str | None:
    """Ruta interna a la que volver tras iniciar sesión.

    En GET es la propia página pedida; en POST (formularios) no se puede
    repetir la acción, así que se vuelve a la página desde la que se envió
    (Referer), solo si es del mismo sitio.
    """
    if request.method in {"GET", "HEAD"}:
        ruta = request.url.path
        if request.url.query:
            ruta += f"?{request.url.query}"
        return safe_next_path(ruta)

    referer = request.headers.get("referer")
    if not referer:
        return None
    partes = urlsplit(referer)
    if partes.netloc and partes.netloc != request.url.netloc:
        return None
    ruta = partes.path or "/"
    if partes.query:
        ruta += f"?{partes.query}"
    return safe_next_path(ruta)


def _login_url(next_url: str | None) -> str:
    if next_url and next_url != "/":
        return f"/login?next={quote(next_url, safe='')}"
    return "/login"


def _error_page(
    request: Request,
    status_code: int,
    message: str,
    referencia: str | None = None,
    user: dict | None = None,
):
    cuenta_desactivada = status_code == 403 and any(
        palabra in message.lower() for palabra in ("desactivad", "inactivo")
    )
    return web_routes.templates.TemplateResponse(
        "error.html",
        {
            "request": request,
            "user": user,
            "status_code": status_code,
            "title": (
                "Cuenta desactivada" if cuenta_desactivada
                else _ERROR_TITLES.get(status_code, "Ocurrió un problema")
            ),
            "message": message,
            "cuenta_desactivada": cuenta_desactivada,
            "referencia": referencia,
        },
        status_code=status_code,
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Muestra una vista amigable para errores en páginas web.

    - Las peticiones de JavaScript (/api/, /tdr/generar o Accept JSON)
      reciben JSON {"detail": "..."}.
    - Un 401 en una página web redirige a /login conservando la ruta en
      `next`, para volver a ella tras ingresar.
    """

    status_code = exc.status_code
    detail = exc.detail if isinstance(exc.detail, str) else None
    if detail in _DETALLES_GENERICOS:
        detail = None

    if _wants_json(request):
        if request.url.path.startswith("/api/") and status_code != 401:
            return await default_http_exception_handler(request, exc)
        return JSONResponse(
            {
                "detail": (
                    _SESION_EXPIRADA if status_code == 401
                    else detail or _ERROR_MESSAGES.get(
                        status_code, "No fue posible completar la solicitud."
                    )
                )
            },
            status_code=status_code,
            headers=getattr(exc, "headers", None),
        )

    if status_code == 401:
        if "session" in request.scope:
            flash(request, _SESION_EXPIRADA, "warning")
        return RedirectResponse(_login_url(_ruta_retorno(request)), status_code=303)

    referencia = None
    if status_code >= 500:
        referencia = _referencia_error()
        logger.error(
            "[%s] Error %s en %s %s: %s",
            referencia, status_code, request.method, request.url.path, exc.detail,
        )

    return _error_page(
        request,
        status_code,
        detail or _ERROR_MESSAGES.get(
            status_code, "No fue posible completar la solicitud."
        ),
        referencia=referencia,
        user=_session(request).get("user"),
    )


_DATOS_INVALIDOS = (
    "Faltan datos obligatorios o algún valor no tiene el formato esperado. "
    "Revise el formulario e intente nuevamente."
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Datos de formulario o de la URL inválidos (campo obligatorio vacío,
    número con texto, etc.).

    - Las peticiones de JavaScript siguen recibiendo el 422 en JSON.
    - Un formulario (POST) vuelve a la página de origen con un mensaje.
    - Una página (GET) muestra la vista de error en español.
    """

    if _wants_json(request):
        return await default_request_validation_exception_handler(request, exc)

    campos = []
    for error in exc.errors():
        loc = [str(parte) for parte in error.get("loc", ()) if parte not in ("body", "query", "path")]
        if loc and loc[-1] not in campos:
            campos.append(loc[-1])
    logger.info(
        "Datos inválidos en %s %s (campos: %s)",
        request.method, request.url.path, ", ".join(campos) or "-",
    )

    if request.method not in {"GET", "HEAD"}:
        if "session" in request.scope:
            flash(request, _DATOS_INVALIDOS, "error")
        destino = _ruta_retorno(request) or "/"
        return RedirectResponse(destino, status_code=303)

    return _error_page(
        request,
        400,
        "La dirección contiene un valor no válido (por ejemplo, un filtro vacío "
        "o con texto donde se esperaba un número). Vuelva a la página anterior "
        "y revise los filtros.",
        user=_session(request).get("user"),
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Errores no controlados (500): nunca muestra la traza al usuario.

    Registra la excepción completa en el log con un código de referencia y
    muestra ese código para que el usuario pueda informarlo.
    """

    referencia = _referencia_error()
    logger.exception(
        "[%s] Error no controlado en %s %s", referencia, request.method, request.url.path
    )
    mensaje = (
        "Ocurrió un error inesperado y no fue posible completar la solicitud. "
        "Intente nuevamente; si el problema persiste, comuníquese con el "
        f"administrador del sistema e indique el código de referencia {referencia}."
    )

    if _wants_json(request):
        return JSONResponse(
            {"detail": mensaje, "referencia": referencia}, status_code=500
        )

    session_user = _session(request).get("user")
    return _error_page(
        request,
        500,
        mensaje,
        referencia=referencia,
        user=session_user if isinstance(session_user, dict) else None,
    )


class LoginNextMiddleware:
    """Completa con `?next=` las redirecciones a /login de páginas GET.

    Muchas rutas, al no encontrar sesión, responden `RedirectResponse("/login")`
    sin indicar adónde volver. Este middleware ASGI agrega la ruta pedida
    para que, tras ingresar, el usuario regrese a la página que quería ver
    (p. ej. el enlace de un correo de aviso).
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") not in {"GET", "HEAD"}:
            await self.app(scope, receive, send)
            return

        ruta = scope.get("path", "")
        query = scope.get("query_string", b"").decode("latin-1")
        if query:
            ruta += f"?{query}"
        next_url = safe_next_path(ruta)

        async def send_wrapper(message):
            if (
                next_url
                and next_url != "/"
                and message["type"] == "http.response.start"
                and message["status"] in {301, 302, 303, 307, 308}
            ):
                headers = []
                for name, value in message.get("headers", []):
                    if name.lower() == b"location" and value == b"/login":
                        value = _login_url(next_url).encode("latin-1")
                    headers.append((name, value))
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_wrapper)


# Rechaza acciones (POST...) enviadas desde otro sitio (ver app/middleware_csrf.py).
app.add_middleware(
    CsrfMiddleware,
    base_url=settings.app_base_url,
    session_cookie="contratos_menores_session",
)
app.add_middleware(LoginNextMiddleware)
# Más externo: ve el Set-Cookie de la sesión (ver app/middleware_ui.py).
app.add_middleware(UiMiddleware, session_cookie="contratos_menores_session")


class PortalPrivateHeadersMiddleware:
    """Evita guardar respuestas y divulgar el token del portal como Referer."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope.get("path", "").startswith(("/postor/", "/orden-proveedor/")):
            await self.app(scope, receive, send)
            return

        async def send_private(message):
            if message["type"] == "http.response.start":
                headers = [(key, value) for key, value in message.get("headers", [])
                           if key.lower() not in {b"cache-control", b"referrer-policy", b"x-content-type-options", b"x-frame-options"}]
                headers.extend([
                    (b"cache-control", b"private, no-store"),
                    # El middleware CSRF necesita el origen si el navegador manda
                    # Origin: null. `origin` nunca incluye la ruta ni el token.
                    (b"referrer-policy", b"origin"),
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                ])
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_private)


app.add_middleware(PortalPrivateHeadersMiddleware)


# ============================================================
# ESTADO DE LA APLICACIÓN
# ============================================================

@app.get("/api/ready")
def ready():
    from app.services.disponibilidad import comprobar
    from app.migraciones import CARPETA
    resultado = comprobar(settings.upload_dir, CARPETA)
    return JSONResponse({"ready": resultado.ready, "checks": {
        "database": resultado.database, "migrations": resultado.migrations,
        "storage": resultado.storage,
    }}, status_code=200 if resultado.ready else 503)


@app.get("/api/health")
def health() -> dict[str, object]:
    """
    Devuelve el estado básico de la aplicación.

    Esta ruta no expone credenciales ni información sensible.
    """

    return {
        "status": "ok",
        "application": "Contratos Menores AMSAC",
        "version": "0.4.0",
        "environment": settings.app_env,
        "authentication": (
            "microsoft_entra"
            if settings.entra_enabled
            else "disabled"
        ),
        "erp_enabled": settings.erp_enabled,
        "application_database_enabled": (
            settings.app_database_enabled
        ),
    }

@app.on_event("startup")
async def iniciar_avisos_documentos_tecnicos():
    import asyncio
    from fastapi.concurrency import run_in_threadpool
    from app.services.documentos_tecnicos import procesar_avisos
    from app.services.borradores import procesar_limpiezas

    async def atender():
        while True:
            try:
                await run_in_threadpool(procesar_limpiezas)
                await run_in_threadpool(procesar_avisos)
            except Exception:
                logging.getLogger(__name__).exception("No se pudo procesar la cola de documentos técnicos")
            await asyncio.sleep(60)
    app.state.avisos_documentos_task = asyncio.create_task(atender())


@app.on_event("shutdown")
async def detener_avisos_documentos_tecnicos():
    import asyncio
    from contextlib import suppress
    tarea = getattr(app.state, "avisos_documentos_task", None)
    if tarea:
        tarea.cancel()
        with suppress(asyncio.CancelledError):
            await tarea
