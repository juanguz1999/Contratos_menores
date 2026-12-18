"""Persistencia compartida y actualización optimista del interruptor de completado."""

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import ConfiguracionCompletadoIA


def leer(db: Session) -> tuple[bool, int]:
    return tuple(db.execute(select(
        ConfiguracionCompletadoIA.habilitado, ConfiguracionCompletadoIA.version,
    ).where(ConfiguracionCompletadoIA.id == 1)).one())


def actualizar(db: Session, habilitado: bool, version: int, usuario_id: int) -> bool:
    resultado = db.execute(update(ConfiguracionCompletadoIA).where(
        ConfiguracionCompletadoIA.id == 1,
        ConfiguracionCompletadoIA.version == version,
    ).values(
        habilitado=habilitado, version=version + 1,
        modificado_por_id=usuario_id, fecha_modificacion=datetime.now(),
    ))
    return resultado.rowcount == 1
