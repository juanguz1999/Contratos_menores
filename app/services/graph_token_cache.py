"""Caché de tokens de Microsoft Graph del usuario que inició sesión.

La cookie de sesión (ver `SessionMiddleware` en `app/main.py`) solo lleva
datos ya públicos del usuario (nombre, correo, id de objeto): nunca debe
llevar el access token ni el refresh token de Graph, porque esa cookie
viaja al navegador. Este módulo guarda en su lugar el cache serializable
de MSAL en memoria del proceso, indexado por el `oid` (id de objeto en
Entra ID) del usuario, para poder pedir tokens de Graph en su nombre
(p. ej. su foto de perfil) sin que el usuario tenga que volver a iniciar
sesión en cada solicitud.

Vive solo en memoria: un reinicio del proceso lo vacía y el usuario
simplemente necesita volver a iniciar sesión para que se repueble. La
aplicación corre como un único proceso (ver `run.py`), así que no hay
necesidad de compartir este estado entre procesos.
"""

import msal

_caches: dict[str, str] = {}


def tiene_cache(object_id: str) -> bool:
    """True si hay tokens guardados para este usuario (sin crear MSAL)."""
    return bool(_caches.get(object_id))


def load(object_id: str) -> msal.SerializableTokenCache:
    """Reconstruye el cache de MSAL guardado para este usuario, si existe."""
    cache = msal.SerializableTokenCache()
    serialized = _caches.get(object_id)
    if serialized:
        cache.deserialize(serialized)
    return cache


def save(object_id: str, cache: msal.SerializableTokenCache) -> None:
    """Persiste el cache en memoria solo si MSAL cambió su estado."""
    if cache.has_state_changed:
        _caches[object_id] = cache.serialize()
