"""Cookies firmadas: permanencia renovable o plazos acotados según la política."""
import time
from starlette.requests import HTTPConnection
from itsdangerous import BadSignature
from starlette.middleware.sessions import SessionMiddleware as StarletteSessionMiddleware
from app.domain import politica_sesion

class SessionMiddleware(StarletteSessionMiddleware):
    def __init__(self, app, secret_key, max_age=28800, persistent=False, **kwargs):
        self.persistent = persistent
        self.absolute_age = politica_sesion.duracion(max_age)
        super().__init__(self._con_tiempo(app), secret_key=secret_key,
                         max_age=politica_sesion.COOKIE_PERSISTENTE if persistent else self.absolute_age, **kwargs)

    def _con_tiempo(self, app):
        async def comprobar(scope, receive, send):
            if scope["type"] not in {"http", "websocket"}:
                await app(scope, receive, send)
                return
            sesion = scope["session"]
            ahora = int(time.time())
            if self.persistent and sesion and not sesion.get('user'):
                # El estado temporal de inicio de sesión conserva su límite anterior.
                cookie = HTTPConnection(scope).cookies.get(self.session_cookie, '')
                try:
                    self.signer.unsign(cookie.encode('utf-8'), max_age=self.absolute_age)
                except BadSignature:
                    sesion.clear()
            if sesion.get("user"):
                if not self._vigente(sesion, ahora):
                    sesion.clear()
                else:
                    sesion["_last_seen"] = ahora
            async def responder(message):
                if message["type"] == "http.response.start" and sesion.get("user"):
                    sesion.setdefault("_started_at", ahora)
                    sesion.setdefault("_last_seen", ahora)
                await send(message)
            await app(scope, receive, responder)
        return comprobar

    def _vigente(self, sesion, ahora):
        if not isinstance(sesion.get("user"), dict):
            return False
        inicio, actividad = sesion.get("_started_at"), sesion.get("_last_seen")
        if not isinstance(inicio, int) or not isinstance(actividad, int):
            return False
        roles = sesion["user"].get("app_roles", [])
        if not isinstance(roles, list):
            return False
        return politica_sesion.vigente(inicio, actividad, ahora, self.absolute_age, self.persistent)
