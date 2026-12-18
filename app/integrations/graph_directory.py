"""Autenticación de Microsoft Graph para consultas del directorio Entra ID."""

import logging
import threading
from typing import Optional

import msal
from starlette.concurrency import run_in_threadpool

from app.config import cfg

logger = logging.getLogger(__name__)

_GRAPH_SCOPE = ["https://graph.microsoft.com/.default"]
_msal_app: Optional[msal.ConfidentialClientApplication] = None
_msal_key: Optional[tuple[str, str, str]] = None
_msal_lock = threading.Lock()


def _get_msal_app() -> Optional[msal.ConfidentialClientApplication]:
    global _msal_app, _msal_key
    settings = cfg()
    if not (
        settings.entra_tenant_id
        and settings.entra_client_id
        and settings.entra_client_secret
    ):
        return None

    key = (
        settings.entra_tenant_id,
        settings.entra_client_id,
        settings.entra_client_secret,
    )
    with _msal_lock:
        if _msal_app is None or _msal_key != key:
            _msal_app = msal.ConfidentialClientApplication(
                client_id=settings.entra_client_id,
                client_credential=settings.entra_client_secret,
                authority=(
                    f"https://login.microsoftonline.com/"
                    f"{settings.entra_tenant_id}"
                ),
                timeout=15,  # segundos por llamada HTTP a Entra ID
            )
            _msal_key = key
        return _msal_app


def _acquire_app_token_sync() -> Optional[str]:
    app = _get_msal_app()
    if app is None:
        logger.error(
            "Graph directorio: faltan credenciales de la aplicación ENTRA_*."
        )
        return None

    result = app.acquire_token_for_client(scopes=_GRAPH_SCOPE)
    token = result.get("access_token")
    if not token:
        logger.warning(
            "Graph directorio: Entra ID no otorgó token (%s).",
            result.get("error", "error sin código"),
        )
    return token


async def acquire_app_token() -> Optional[str]:
    """Obtiene un token de aplicación usando la aplicación de inicio de sesión."""
    try:
        return await run_in_threadpool(_acquire_app_token_sync)
    except Exception:
        logger.exception("Graph directorio: no se pudo obtener el token.")
        return None


# Jefe (manager) de cada usuario en Entra ID: {correo: (momento, datos o None)}.
_JEFES: dict[str, tuple[float, Optional[dict]]] = {}
_JEFES_TTL = 3600

# Perfil corporativo del usuario: departamento y puesto usados para proponer
# datos del TDR/EETT sin pedirlos otra vez al elaborador.
_PERFILES: dict[str, tuple[float, Optional[dict]]] = {}
# Department también autoriza lectura: acotar la vigencia después de un traslado.
_PERFILES_TTL = 60


def perfil_de(correo: str) -> Optional[dict]:
    """Perfil corporativo: department = área; officeLocation = gerencia.

    En AD, officeLocation corresponde a physicalDeliveryOfficeName (Office).
    La gerencia no es un rol ni amplía los permisos sobre otras áreas.
    """
    import time

    import httpx

    clave = (correo or "").strip().lower()
    if not clave:
        return None
    guardado = _PERFILES.get(clave)
    if guardado and time.monotonic() - guardado[0] < _PERFILES_TTL:
        return guardado[1]
    token = _acquire_app_token_sync()
    if not token:
        return None
    try:
        respuesta = httpx.get(
            f"https://graph.microsoft.com/v1.0/users/{clave}",
            params={"$select": "id,displayName,mail,userPrincipalName,department,jobTitle,officeLocation,postalCode"},
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )
    except httpx.HTTPError:
        logger.warning("Graph directorio: no se pudo consultar un perfil.")
        return None
    if respuesta.status_code == 404:
        datos = None
    elif respuesta.status_code != 200:
        logger.warning("Graph directorio: consulta de perfil rechazada; estado=%s", respuesta.status_code)
        return None
    else:
        usuario = respuesta.json()
        upn = (usuario.get("userPrincipalName") or "").strip().lower()
        mail = (usuario.get("mail") or "").strip().lower()
        datos = {
            "id": usuario.get("id"),
            "nombre": (usuario.get("displayName") or "").strip(),
            "correo": mail or upn,
            "upn": upn,
            "departamento": (usuario.get("department") or "").strip(),
            "gerencia": (usuario.get("officeLocation") or "").strip(),
            "puesto": (usuario.get("jobTitle") or "").strip(),
            "ubicacion_oficina": (usuario.get("officeLocation") or "").strip(),
            "dni": "".join(ch for ch in str(usuario.get("postalCode") or "") if ch.isdigit()),
        }
    _PERFILES[clave] = (time.monotonic(), datos)
    return datos


def jefe_de(correo: str) -> Optional[dict]:
    """Jefe del usuario según Entra ID: {"id", "nombre", "correo", "upn"},
    o None si no tiene jefe asignado o Graph no responde. Se guarda una hora
    en memoria (la pantalla de carga lo consulta cada vez)."""
    import time

    import httpx

    clave = (correo or "").strip().lower()
    if not clave:
        return None
    guardado = _JEFES.get(clave)
    if guardado and time.monotonic() - guardado[0] < _JEFES_TTL:
        return guardado[1]
    token = _acquire_app_token_sync()
    if not token:
        return None
    try:
        respuesta = httpx.get(
            f"https://graph.microsoft.com/v1.0/users/{clave}/manager",
            params={"$select": "id,displayName,mail,userPrincipalName,jobTitle"},
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )
    except httpx.HTTPError:
        logger.warning("Graph directorio: no se pudo consultar un jefe.")
        return None
    if respuesta.status_code == 404:
        datos = None  # sin jefe asignado en Entra ID
    elif respuesta.status_code != 200:
        logger.warning("Graph directorio: consulta de jefe rechazada; estado=%s", respuesta.status_code)
        return None
    else:
        j = respuesta.json()
        upn = (j.get("userPrincipalName") or "").strip().lower()
        mail = (j.get("mail") or "").strip().lower()
        datos = {
            "id": j.get("id"),
            "nombre": j.get("displayName") or "",
            "correo": mail or upn,
            "upn": upn,
            "puesto": (j.get("jobTitle") or "").strip(),
        }
    _JEFES[clave] = (time.monotonic(), datos)
    return datos
