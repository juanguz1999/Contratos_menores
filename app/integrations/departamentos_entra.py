"""Directorio Entra con caché compartida para evitar consultas por persona."""
import logging
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from app.domain.departamentos_entra import DepartamentoEntra, IntegranteEntra
from app.integrations.graph_directory import _acquire_app_token_sync

logger = logging.getLogger(__name__)
_lock = Lock()
_cache: tuple[float, tuple[IntegranteEntra, ...] | None] | None = None


def _persona(data) -> IntegranteEntra | None:
    if not isinstance(data, dict):
        return None
    try:
        oid = str(UUID(str(data.get("id") or "")))
    except ValueError:
        return None
    upn = str(data.get("userPrincipalName") or "").strip().lower()
    correo = str(data.get("mail") or upn).strip().lower()
    if not correo:
        return None
    return IntegranteEntra(oid, str(data.get("displayName") or correo), correo, upn,
                           str(data.get("department") or "").strip(), data.get("accountEnabled") is True)


def _consultar() -> tuple[IntegranteEntra, ...] | None:
    try:
        token = _acquire_app_token_sync()
    except Exception:
        logger.warning("No se pudo autenticar la consulta de departamentos de Entra.")
        return None
    if not token:
        return None
    url = "https://graph.microsoft.com/v1.0/users"
    params = {"$select": "id,displayName,mail,userPrincipalName,department,accountEnabled", "$top": "999"}
    personas = []
    try:
        while url:
            destino = urlsplit(url)
            if destino.scheme != "https" or destino.hostname != "graph.microsoft.com":
                return None
            response = httpx.get(url, params=params, timeout=10,
                                 headers={"Authorization": f"Bearer {token}"})
            if response.status_code != 200:
                return None
            data = response.json()
            if not isinstance(data.get("value"), list):
                return None
            personas.extend(p for fila in data["value"] if (p := _persona(fila)) is not None)
            url, params = data.get("@odata.nextLink"), None
        return tuple(personas)
    except (httpx.HTTPError, ValueError, TypeError, AttributeError):
        logger.warning("No se pudo consultar el directorio de departamentos de Entra.")
        return None


def directorio() -> tuple[IntegranteEntra, ...] | None:
    global _cache
    with _lock:
        if _cache and monotonic() < _cache[0]:
            return _cache[1]
        personas = _consultar()
        _cache = (monotonic() + (300 if personas is not None else 15), personas)
        return personas


def departamento_de(correo: str, oid: str = "") -> DepartamentoEntra:
    personas = directorio()
    if personas is None:
        return DepartamentoEntra("no_disponible")
    correo = correo.strip().casefold()
    autor = next((p for p in personas if (oid and p.id.casefold() == oid.casefold())
                  or correo in (p.correo.casefold(), p.upn.casefold())), None)
    if not autor or not autor.activo or not autor.departamento:
        return DepartamentoEntra("sin_departamento")
    miembros = tuple(p for p in personas if p.activo and
                     p.departamento.strip().casefold() == autor.departamento.strip().casefold())
    return DepartamentoEntra("ok", autor.departamento, miembros)
