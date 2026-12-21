"""Registro de un código de acceso no entregado por la configuración o el transporte."""
from sqlalchemy.orm import Session
from app.models import Auditoria
from app.repositories import correo_portal as repo


def fallo(db: Session, participacion_id: int, huella: str) -> None:
    repo.descartar_codigo(db, participacion_id, huella)
    db.add(Auditoria(evento="PORTAL_CODIGO_FALLIDO", entidad="PARTICIPANTE_EXPEDIENTE",
        entidad_id=str(participacion_id), resultado="ERROR",
        detalle="El correo con el código de acceso no fue entregado. Puede solicitarse otro código."))
    db.commit()
