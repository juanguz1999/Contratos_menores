"""Deshace solo el código que no llegó a entregarse, sin invalidar uno posterior."""
from sqlalchemy import update
from sqlalchemy.orm import Session
from app.models import ParticipanteExpediente


def descartar_codigo(db: Session, participacion_id: int, huella: str) -> bool:
    return db.execute(update(ParticipanteExpediente).where(ParticipanteExpediente.id == participacion_id,
        ParticipanteExpediente.codigo_portal_hash == huella).values(codigo_portal_hash=None,
        codigo_portal_expira=None, codigo_portal_enviado_en=None)
        .execution_options(synchronize_session=False)).rowcount == 1
