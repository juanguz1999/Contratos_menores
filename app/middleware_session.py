"""Cookies firmadas con caducidad absoluta e inactividad verificadas en servidor."""
import time
from starlette.middleware.sessions import SessionMiddleware as StarletteSessionMiddleware
from app.domain import politica_sesion

class SessionMiddleware(StarletteSessionMiddleware):
    def __init__(self, app, secret_key, max_age=28800, **kwargs):
        self.absolute_age = politica_sesion.duracion(max_age)
        super().__init__(self._con_tiempo(app), secret_key=secret_key,
                         max_age=self.absolute_age, **kwargs)

    def _con_tiempo(self, app):
        async def comprobar(scope, receive, send):
            if scope["type"] not in {"http", "websocket"}:
                await app(scope, receive, send)
                return
            sesion = scope["session"]
            ahora = int(time.time())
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
        return politica_sesion.vigente(inicio, actividad, ahora, self.absolute_age)
