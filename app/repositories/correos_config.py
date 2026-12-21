"""Persistencia y lectura compartida de la política de correo."""
from threading import Lock
from time import monotonic
from dataclasses import dataclass
from datetime import datetime
import logging
from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from app.domain.plantilla_correo import ConfiguracionCorreo
from app.models import ConfiguracionCorreoSistema, VersionCorreoSistema

_cache: tuple[float, ConfiguracionCorreo] | None = None
_lock = Lock()
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ResumenVersionCorreo:
    version: int
    habilitado: bool
    motivo: str
    fecha: datetime


def leer(db: Session) -> ConfiguracionCorreo:
    fila = db.get(ConfiguracionCorreoSistema, 1)
    return ConfiguracionCorreo(fila.habilitado, fila.html, fila.version) if fila else ConfiguracionCorreo()


def historial(db: Session) -> list[ResumenVersionCorreo]:
    filas = db.execute(select(VersionCorreoSistema.version, VersionCorreoSistema.habilitado,
        VersionCorreoSistema.motivo, VersionCorreoSistema.fecha)
        .order_by(VersionCorreoSistema.version.desc()).limit(20)).all()
    return [ResumenVersionCorreo(*fila) for fila in filas]


def version(db: Session, numero: int) -> VersionCorreoSistema | None:
    return db.get(VersionCorreoSistema, numero)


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


def instantanea() -> ConfiguracionCorreo:
    """Solo memoria: nunca abre conexiones desde la generación del HTML."""
    almacenado = _cache
    return almacenado[1] if almacenado else ConfiguracionCorreo()


def publicar(datos: ConfiguracionCorreo) -> None:
    """Publica únicamente una configuración cuyo commit ya se confirmó."""
    global _cache
    with _lock:
        _cache = (monotonic()+15, datos)


def vigente() -> ConfiguracionCorreo:
    global _cache
    from app.db import Session as AppSession
    almacenado = _cache
    if almacenado and monotonic() < almacenado[0]:
        return almacenado[1]
    if not _lock.acquire(timeout=0.1):
        return ConfiguracionCorreo(habilitado=False)
    try:
        if _cache and monotonic() < _cache[0]:
            return _cache[1]
        try:
            with AppSession() as db:
                datos = leer(db)
        except SQLAlchemyError:
            logger.warning("No se pudo leer la política de correo; los envíos esperan la recuperación.")
            datos = ConfiguracionCorreo(habilitado=False)
        _cache = (monotonic()+15, datos)
        return datos
    finally:
        _lock.release()
