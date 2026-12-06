"""Protección CSRF: solo se aceptan acciones enviadas desde la propia aplicación.

Un sitio ajeno podría hacer que el navegador de un usuario con sesión iniciada
envíe un formulario a esta aplicación (aprobar, firmar, registrar una orden...).
La cookie de sesión ya es SameSite=Lax, y además aquí se verifica el origen de
toda solicitud que modifica datos (POST, PUT, PATCH, DELETE):

- Los navegadores envían la cabecera `Origin` en todo POST (y `Referer` como
  respaldo). Si ninguna coincide con la dirección de la aplicación
  (APP_BASE_URL o el Host al que llegó la solicitud), se responde 403.
- Sin `Origin` ni `Referer`: se rechaza si la solicitud trae la cookie de
  sesión (un navegador moderno siempre envía `Origin`); sin cookie no hay
  sesión que suplantar.
- Exentas: las rutas que consume el firmador (Firma Perú / ReFirma) desde la
  PC del usuario: no usan la sesión, se autentican con un token de un solo uso.

Es la verificación de origen recomendada por OWASP («Verifying Origin with
standard headers»); no requiere tokens en cada formulario.
"""

from __future__ import annotations

import logging
from urllib.parse import urlsplit

from starlette.responses import HTMLResponse

logger = logging.getLogger("app.csrf")

_METODOS_PROTEGIDOS = {"POST", "PUT", "PATCH", "DELETE"}
_RUTAS_EXENTAS = ("/firmaperu/", "/refirma/")

_PAGINA_RECHAZO = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<title>Solicitud bloqueada | Contratos Menores AMSAC</title></head>
<body style="font-family:system-ui,sans-serif;max-width:560px;margin:60px auto;padding:0 16px">
<h1 style="font-size:20px">Solicitud bloqueada por seguridad</h1>
<p>La acción no se envió desde Contratos Menores, así que no se realizó.</p>
<p>Vuelva a la aplicación, recargue la página e inténtelo de nuevo.</p>
<p><a href="/">Ir al inicio</a></p></body></html>"""


def _origen(url: str) -> str:
    """'https://cm.amsac.pe:443/x' -> 'https://cm.amsac.pe' (sin puerto por defecto)."""
    partes = urlsplit(url)
    if not partes.scheme or not partes.hostname:
        return ""
    puerto = partes.port
    por_defecto = {"https": 443, "http": 80}.get(partes.scheme)
    host = partes.hostname if puerto in (None, por_defecto) else f"{partes.hostname}:{puerto}"
    return f"{partes.scheme}://{host}".lower()


def _cabecera(scope, nombre: bytes) -> str:
    for clave, valor in scope.get("headers") or []:
        if clave.lower() == nombre:
            return valor.decode("latin-1")
    return ""


class CsrfMiddleware:
    def __init__(self, app, base_url: str, session_cookie: str):
        self.app = app
        self.origen_app = _origen(base_url)
        self.cookie_sesion = session_cookie

    def _origenes_validos(self, scope) -> set[str]:
        validos = {self.origen_app} if self.origen_app else set()
        host = _cabecera(scope, b"host")
        if host:
            # El mismo Host al que llegó la solicitud (IIS lo reenvía tal cual).
            for esquema in ("https", "http"):
                validos.add(_origen(f"{esquema}://{host}"))
        return validos

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or scope["method"] not in _METODOS_PROTEGIDOS
            or scope["path"].startswith(_RUTAS_EXENTAS)
        ):
            await self.app(scope, receive, send)
            return

        origen = _cabecera(scope, b"origin")
        if not origen or origen == "null":
            origen = _origen(_cabecera(scope, b"referer")) if _cabecera(scope, b"referer") else origen

        if origen and origen != "null":
            if _origen(origen) in self._origenes_validos(scope):
                await self.app(scope, receive, send)
                return
        elif f"{self.cookie_sesion}=" not in _cabecera(scope, b"cookie"):
            # Sin Origin/Referer y sin sesión: nada que suplantar.
            await self.app(scope, receive, send)
            return

        ruta_log = "/portal/[enlace]" if scope["path"].startswith(("/postor/", "/orden-proveedor/")) else scope["path"]
        logger.warning(
            "CSRF: %s %s rechazado (origen %r, host %r).",
            scope["method"], ruta_log, origen or "sin origen", _cabecera(scope, b"host"),
        )
        await HTMLResponse(_PAGINA_RECHAZO, status_code=403)(scope, receive, send)
