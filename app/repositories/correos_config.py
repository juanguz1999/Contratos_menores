"""Persistencia y lectura compartida de la política de correo."""
from threading import Lock
from time import monotonic
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from app.domain.plantilla_correo import ConfiguracionCorreo
from app.models import ConfiguracionCorreoSistema, VersionCorreoSistema

_cache: tuple[float, ConfiguracionCorreo] | None = None
_lock = Lock()


def leer(db: Session) -> ConfiguracionCorreo:
    fila = db.get(ConfiguracionCorreoSistema, 1)
    return ConfiguracionCorreo(fila.habilitado, fila.html, fila.version) if fila else ConfiguracionCorreo()


def historial(db: Session) -> list[VersionCorreoSistema]:
    return list(db.scalars(select(VersionCorreoSistema).order_by(VersionCorreoSistema.version.desc()).limit(20)))


def guardar(db: Session, datos: ConfiguracionCorreo, actor_id: int, motivo: str) -> bool:
    if db.get(ConfiguracionCorreoSistema, 1) is None:
        db.add(ConfiguracionCorreoSistema(id=1, habilitado=True, html="", version=0))
        db.flush()
    n = db.execute(update(ConfiguracionCorreoSistema).where(
        ConfiguracionCorreoSistema.id == 1, ConfiguracionCorreoSistema.version == datos.version)
        .values(habilitado=datos.habilitado, html=datos.html, version=datos.version+1,
                modificado_por_id=actor_id)).rowcount
    if n != 1:
        return False
    db.add(VersionCorreoSistema(version=datos.version+1, habilitado=datos.habilitado,
        html=datos.html, usuario_id=actor_id, motivo=motivo))
    return True


def invalidar() -> None:
    global _cache
    with _lock:
        _cache = None


def vigente() -> ConfiguracionCorreo:
    global _cache
    from app.db import Session as AppSession
    with _lock:
        if _cache and monotonic() < _cache[0]:
            return _cache[1]
        with AppSession() as db:
            datos = leer(db)
        _cache = (monotonic()+15, datos)
        return datos
