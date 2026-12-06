"""Ajustes de la capa HTTP que necesita el JavaScript común (app/static/ui.js).

1. Peticiones "pasivas" (cabecera `X-Sesion-Pasiva: 1`): el contador de
   avisos se consulta cada 2 minutos y no debe mantener viva la sesión por
   sí solo. SessionMiddleware vuelve a emitir la cookie (renovando las 8 h de
   inactividad) en cada respuesta; aquí se quita ese Set-Cookie para que solo
   las acciones del usuario renueven la sesión.

2. Subidas con barra de progreso (cabecera `X-Amsac-Subida: 1`): el
   formulario se envía con XMLHttpRequest. Si la respuesta es una
   redirección, en lugar de que el XHR la siga (y consuma los mensajes flash
   de la página destino), se responde 200 con JSON {"redirect": "<destino>"}
   conservando las cookies; el navegador navega luego a ese destino, con su
   ancla (#seccion-…) y sus mensajes intactos.

Debe registrarse como el middleware más externo (después de SessionMiddleware)
para ver el Set-Cookie de la sesión.
"""

import json

_REDIRECCIONES = {301, 302, 303, 307, 308}


def _cabecera(scope, nombre: bytes) -> bytes:
    for clave, valor in scope.get("headers") or []:
        if clave.lower() == nombre:
            return valor
    return b""


class UiMiddleware:
    def __init__(self, app, session_cookie: str):
        self.app = app
        self.prefijo_cookie = session_cookie.encode("latin-1") + b"="

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        pasiva = _cabecera(scope, b"x-sesion-pasiva") == b"1"
        subida = _cabecera(scope, b"x-amsac-subida") == b"1"
        if not pasiva and not subida:
            await self.app(scope, receive, send)
            return

        estado = {"redirigir": None}

        async def enviar(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                if pasiva:
                    headers = [
                        (k, v) for k, v in headers
                        if not (k.lower() == b"set-cookie" and v.startswith(self.prefijo_cookie))
                    ]
                if subida and message["status"] in _REDIRECCIONES:
                    destino = next((v for k, v in headers if k.lower() == b"location"), b"")
                    cuerpo = json.dumps({"redirect": destino.decode("latin-1")}).encode("utf-8")
                    headers = [
                        (k, v) for k, v in headers
                        if k.lower() not in {b"location", b"content-length", b"content-type"}
                    ]
                    headers += [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(cuerpo)).encode("latin-1")),
                        (b"cache-control", b"no-store"),
                    ]
                    estado["redirigir"] = cuerpo
                    await send({"type": "http.response.start", "status": 200, "headers": headers})
                    return
                message = {**message, "headers": headers}
                await send(message)
                return

            if message["type"] == "http.response.body" and estado["redirigir"] is not None:
                # Se descarta el cuerpo de la redirección; se envía el JSON
                # una sola vez, al terminar.
                if not message.get("more_body", False):
                    cuerpo, estado["redirigir"] = estado["redirigir"], b""
                    await send({"type": "http.response.body", "body": cuerpo, "more_body": False})
                return
            await send(message)

        await self.app(scope, receive, enviar)
