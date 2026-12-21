"""Persistencia y lectura compartida de la política de correo."""
from threading import Lock
from time import monotonic
from dataclasses import dataclass
from datetime import datetime
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from app.domain.plantilla_correo import ConfiguracionCorreo
from app.models import ConfiguracionCorreoSistema, VersionCorreoSistema

_cache: tuple[float, ConfiguracionCorreo] | None = None
_lock = Lock()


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


def _almacenar(dato: tuple[float, ConfiguracionCorreo]) -> None:
    global _cache
    _cache = dato


def vigente() -> ConfiguracionCorreo:
    from app.repositories.cache_correo import cargar
    return cargar(leer, lambda: _cache, _almacenar, _lock, ConfiguracionCorreo(habilitado=False))
