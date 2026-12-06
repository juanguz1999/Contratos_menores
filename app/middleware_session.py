"""Sesión firmada sin caducidad de aplicación cuando max_age es cero.

Se mantiene la validación de firma de Starlette. La conservación física de
la cookie depende del navegador: se solicita persistencia y se renueva en
cada respuesta activa. El cierre de sesión conserva la eliminación normal.
"""
from starlette.middleware.sessions import SessionMiddleware as StarletteSessionMiddleware

class SessionMiddleware(StarletteSessionMiddleware):
    def __init__(self, app, secret_key, max_age=0, **kwargs):
        self.persistente = max_age == 0
        super().__init__(app, secret_key=secret_key, max_age=None if self.persistente else max_age, **kwargs)

    async def __call__(self, scope, receive, send):
        if not self.persistente:
            return await super().__call__(scope, receive, send)
        async def persistir(message):
            if message["type"] == "http.response.start":
                prefix = self.session_cookie.encode("latin-1") + b"="
                headers = []
                for key, value in message.get("headers", []):
                    if key.lower() == b"set-cookie" and value.startswith(prefix) and not value.startswith(prefix + b"null;"):
                        value += b"; Max-Age=34560000"
                    headers.append((key, value))
                message = {**message, "headers": headers}
            await send(message)
        await super().__call__(scope, receive, persistir)