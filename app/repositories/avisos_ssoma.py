"""Consultas acotadas por clave; no se consulta el directorio corporativo."""
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import ConfiguracionAvisoSSOMA, OrdenExpediente, SolicitudAvisoSSOMA, TdrFirmado, TdrRevisionPaso, Usuario, UsuarioRol
from app import permissions


def configuracion(db: Session) -> tuple[bool, int]:
    return tuple(db.execute(select(ConfiguracionAvisoSSOMA.habilitado, ConfiguracionAvisoSSOMA.version)
        .where(ConfiguracionAvisoSSOMA.id == 1)).one())


def cambiar(db: Session, habilitado: bool, version: int, actor_id: int) -> bool:
    return db.execute(update(ConfiguracionAvisoSSOMA).where(ConfiguracionAvisoSSOMA.id == 1,
        ConfiguracionAvisoSSOMA.version == version).values(habilitado=habilitado, version=version + 1,
        modificado_por_id=actor_id, fecha_modificacion=datetime.now())).rowcount == 1


def ruta_actual(tdr: TdrFirmado) -> int:
    return max((p.ruta_version or 1 for p in tdr.revision_pasos if p.version == tdr.version), default=0)


def solicitud(db: Session, tdr: TdrFirmado) -> SolicitudAvisoSSOMA | None:
    ruta = select(func.coalesce(func.max(TdrRevisionPaso.ruta_version), 0)).where(
        TdrRevisionPaso.tdr_id == tdr.id, TdrRevisionPaso.version == tdr.version).scalar_subquery()
    return db.scalar(select(SolicitudAvisoSSOMA).where(SolicitudAvisoSSOMA.tdr_id == tdr.id,
        SolicitudAvisoSSOMA.version == tdr.version, SolicitudAvisoSSOMA.ruta_version == ruta))


def destinatario_activo(db: Session, usuario_id: int) -> bool:
    return db.scalar(select(Usuario.id).where(Usuario.id == usuario_id, Usuario.activo == True,
        Usuario.id.in_(select(UsuarioRol.usuario_id).where(UsuarioRol.rol == permissions.SSOMA)))) is not None


def reservar_orden(db: Session, orden_id: int) -> bool:
    """Serializa la comprobación y creación del aviso hasta confirmar la transacción."""
    return db.scalar(select(OrdenExpediente.id).where(OrdenExpediente.id == orden_id)
        .with_hint(OrdenExpediente, "WITH (UPDLOCK, ROWLOCK)", dialect_name="mssql")) is not None
