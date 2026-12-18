"""Adaptador ONLYOFFICE: JWT, comandos y descarga acotada del DOCX guardado."""
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import httpx
import jwt

from app.domain.word_editable import ErrorWord


@dataclass(frozen=True)
class Onlyoffice:
    public_url: str
    internal_url: str
    secret: str = field(repr=False)
    max_bytes: int = 25 * 1024 * 1024

    def firmar(self, payload: dict) -> str:
        if len(self.secret) < 32:
            raise ErrorWord("El editor de Word aún no está configurado.", 503)
        return jwt.encode(payload, self.secret, algorithm="HS256")

    def verificar_callback(self, token: str, body: dict) -> None:
        try:
            signed = jwt.decode(token, self.secret, algorithms=["HS256"])
            signed = signed.get("payload", signed)
            for key in ("key", "status", "url"):
                if signed.get(key) != body.get(key):
                    raise ValueError("Callback distinto de su firma")
        except (jwt.PyJWTError, ValueError, TypeError, AttributeError):
            raise ErrorWord("No se pudo autenticar el guardado de Word.", 403) from None

    def guardar(self, key: str) -> bool:
        payload = {"c": "forcesave", "key": key}
        try:
            with httpx.Client(timeout=20, trust_env=False) as client:
                response = client.post(self.internal_url + "/command", json={**payload, "token": self.firmar(payload)})
                response.raise_for_status()
                error = response.json().get("error")
                if error not in (0, 4):
                    raise ValueError("Comando rechazado")
                return error == 0
        except (httpx.HTTPError, ValueError):
            raise ErrorWord("No se pudo solicitar el guardado de Word. Mantenga el editor abierto e inténtelo de nuevo.", 503) from None

    def puede_renovar(self, key: str) -> bool:
        """Solo renovar una copia heredada si no tiene editores ni guardados pendientes."""
        payload = {"c": "info", "key": key}
        try:
            with httpx.Client(timeout=20, trust_env=False) as client:
                response = client.post(self.internal_url + "/command", json={**payload, "token": self.firmar(payload)})
                response.raise_for_status()
                result = response.json()
                if result.get("error") == 1:
                    return True  # El motor ya no conserva esta clave.
                if result.get("error") != 0 or not isinstance(result.get("users"), list):
                    raise ValueError("Estado no confirmado")
                if result["users"]:
                    return False
            return not self.guardar(key)
        except (httpx.HTTPError, ValueError):
            raise ErrorWord("No se pudo comprobar el cierre de Word. Mantenga sus cambios guardados e inténtelo de nuevo.", 503) from None

    def descargar(self, url: str) -> bytes:
        parsed = urlsplit(url)
        allowed = {urlsplit(value).netloc.lower() for value in (self.public_url, self.internal_url)}
        if parsed.scheme not in ("https", "http") or parsed.netloc.lower() not in allowed or parsed.username or parsed.password or parsed.fragment:
            raise ErrorWord("El archivo no procede del servidor de Word autorizado.", 403)
        # No seguir redirecciones: la respuesta no puede convertir el callback en un proxy.
        try:
            with httpx.Client(timeout=45, follow_redirects=False, trust_env=False) as client:
                with client.stream("GET", url) as response:
                    if response.status_code != 200:
                        raise ValueError("Descarga rechazada")
                    result = bytearray()
                    for chunk in response.iter_bytes():
                        result.extend(chunk)
                        if len(result) > self.max_bytes:
                            raise ValueError("Archivo demasiado grande")
            return bytes(result)
        except (httpx.HTTPError, ValueError):
            raise ErrorWord("No se pudo recuperar el Word guardado. Mantenga el editor abierto e inténtelo de nuevo.", 503) from None
