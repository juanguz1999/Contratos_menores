"""La observación vuelve al usuario que realizó el último envío."""
from sqlalchemy.orm import Session

from app.models import Usuario, Expediente
from app.repositories import remitente_aprobacion


def destinatario(db: Session, expediente_id: int) -> Usuario | None:
    return remitente_aprobacion.ultimo(db, expediente_id)


def puede_atender(db: Session, expediente: Expediente, usuario: Usuario) -> bool:
    from app.services import expedientes_area
    remitente = destinatario(db, expediente.id)
    return bool(usuario.activo and remitente and remitente.id == usuario.id
                and expedientes_area.puede_ver(usuario, expediente))
