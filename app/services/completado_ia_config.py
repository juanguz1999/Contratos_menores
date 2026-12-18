"""Administración del completado de campos TDR/EETT, sin afectar otras IA."""

from dataclasses import dataclass
import json

from sqlalchemy.orm import Session

from app.models import Auditoria
from app.repositories import completado_ia

MENSAJE_DESHABILITADO = (
    "El administrador ha deshabilitado el completado con IA. "
    "Puede seguir elaborando el documento manualmente."
)


@dataclass(frozen=True)
class EstadoCompletadoIA:
    habilitado: bool
    version: int


class ConfiguracionDesactualizada(Exception):
    """Otro administrador guardó cambios desde que se abrió la pantalla."""


def estado(db: Session) -> EstadoCompletadoIA:
    return EstadoCompletadoIA(*completado_ia.leer(db))


def cambiar(db: Session, habilitado: bool, version: int, usuario_id: int) -> EstadoCompletadoIA:
    try:
        anterior = estado(db)
        if anterior.version != version:
            raise ConfiguracionDesactualizada()
        if anterior.habilitado == habilitado:
            return anterior
        if not completado_ia.actualizar(db, habilitado, version, usuario_id):
            raise ConfiguracionDesactualizada()
        db.add(Auditoria(
            usuario_id=usuario_id, evento="CONFIGURACION_COMPLETADO_IA",
            entidad="CONFIGURACION", entidad_id="COMPLETADO_IA",
            detalle=json.dumps({"anterior": anterior.habilitado, "habilitado": habilitado}),
            resultado="EXITOSO",
        ))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return EstadoCompletadoIA(habilitado, version + 1)
