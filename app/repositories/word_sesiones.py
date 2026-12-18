"""Persistencia concurrente de metadatos de sesión sin crear ediciones ficticias."""
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import TdrFirmado


def cerrar(db: Session, tid: int, edicion: int, anterior: str, siguiente: str) -> bool:
    result = db.execute(update(TdrFirmado).where(
        TdrFirmado.id == tid,
        TdrFirmado.edicion == edicion,
        TdrFirmado.datos_json == anterior,
        TdrFirmado.estado.in_(("BORRADOR", "OBSERVADO")),
        TdrFirmado.expediente_id.is_(None),
    ).values(datos_json=siguiente).execution_options(synchronize_session=False))
    return result.rowcount == 1
