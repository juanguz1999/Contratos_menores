"""Identidad del último envío registrado a aprobación."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import HistorialEstado, Usuario


def ultimo(db: Session, expediente_id: int) -> Usuario | None:
    return db.scalar(select(Usuario).join(
        HistorialEstado, HistorialEstado.usuario_id == Usuario.id,
    ).where(
        HistorialEstado.expediente_id == expediente_id,
        HistorialEstado.estado_nuevo == "PENDIENTE_APROBACION",
        HistorialEstado.estado_anterior == "PENDIENTE_ENVIO_APROBACION",
    ).order_by(HistorialEstado.fecha_cambio.desc(), HistorialEstado.id.desc()).limit(1))
