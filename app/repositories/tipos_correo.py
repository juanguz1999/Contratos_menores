"""Configuración por evento y caché acotada al catálogo de tipos."""
from threading import Lock
from time import monotonic
from datetime import datetime
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from app.domain.tipos_correo import ConfiguracionTipoCorreo, POR_CODIGO, obtener
from app.models import ConfiguracionTipoCorreoSistema as Config, VersionTipoCorreoSistema as Version
from app.models import TdrAviso
from app.repositories.correos_config import ResumenVersionCorreo

_cache: dict[str, tuple[float, ConfiguracionTipoCorreo]] = {}
_locks = {codigo: Lock() for codigo in POR_CODIGO}


def omitir(db: Session, aviso_id: int) -> None:
    db.execute(update(TdrAviso).where(TdrAviso.id == aviso_id,
        TdrAviso.estado.in_(("PENDIENTE", "ENVIANDO")), TdrAviso.proximo <= datetime.now())
        .values(estado="OMITIDO", error="Tipo de correo desactivado por Administración.")
        .execution_options(synchronize_session=False))


def leer(db: Session, codigo: str) -> ConfiguracionTipoCorreo:
    obtener(codigo)
    fila = db.get(Config, codigo)
    return ConfiguracionTipoCorreo(codigo, fila.habilitado, fila.html, fila.asunto, fila.version) if fila else ConfiguracionTipoCorreo(codigo)


def historial(db: Session, codigo: str) -> list[ResumenVersionCorreo]:
    filas = db.execute(select(Version.version, Version.habilitado, Version.motivo, Version.fecha)
        .where(Version.codigo == codigo).order_by(Version.version.desc()).limit(20)).all()
    return [ResumenVersionCorreo(*fila) for fila in filas]


def version(db: Session, codigo: str, numero: int) -> Version | None:
    return db.get(Version, (codigo, numero))


def guardar(db: Session, datos: ConfiguracionTipoCorreo, actor_id: int, motivo: str) -> bool:
    fila = db.scalar(select(Config).where(Config.codigo == datos.codigo)
        .with_hint(Config, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        .execution_options(populate_existing=True))
    if fila is None:
        db.add(Config(codigo=datos.codigo, habilitado=True, html="", asunto="__ASUNTO__", version=0))
        db.flush()
    n = db.execute(update(Config).where(Config.codigo == datos.codigo, Config.version == datos.version)
        .values(habilitado=datos.habilitado, html=datos.html, asunto=datos.asunto,
                version=datos.version+1, modificado_por_id=actor_id)).rowcount
    if n != 1:
        return False
    db.add(Version(codigo=datos.codigo, version=datos.version+1, habilitado=datos.habilitado,
        html=datos.html, asunto=datos.asunto, usuario_id=actor_id, motivo=motivo))
    return True


def publicar(datos: ConfiguracionTipoCorreo) -> None:
    with _locks[datos.codigo]:
        _cache[datos.codigo] = (monotonic()+15, datos)


def invalidar(codigo: str) -> None:
    with _locks[codigo]:
        _cache.pop(codigo, None)


def vigente(codigo: str) -> ConfiguracionTipoCorreo:
    from app.repositories.cache_correo import cargar
    obtener(codigo)
    suspendido = ConfiguracionTipoCorreo(codigo, habilitado=False, disponible=False)
    return cargar(lambda db: leer(db, codigo), lambda: _cache.get(codigo),
                  lambda dato: _cache.__setitem__(codigo, dato), _locks[codigo], suspendido)
