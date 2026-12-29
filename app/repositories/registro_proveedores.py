"""Consultas de identidad existentes, sin modificar el directorio."""
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.domain.registro_proveedores import CoincidenciaProveedor
from app.models import Expediente, ParticipanteExpediente, Proveedor


def expediente(db: Session, eid: int) -> Expediente | None:
    return db.get(Expediente, eid)


def coincidencia(db: Session, eid: int, ruc: str) -> CoincidenciaProveedor:
    fila = db.execute(select(Proveedor.razon_social, Proveedor.activo,
        ParticipanteExpediente.id.label('participante_id')).outerjoin(
            ParticipanteExpediente, and_(ParticipanteExpediente.proveedor_id == Proveedor.id,
                                        ParticipanteExpediente.expediente_id == eid))
        .where(Proveedor.numero_documento == ruc)).one_or_none()
    if fila is None:
        return CoincidenciaProveedor('NUEVO')
    return CoincidenciaProveedor('EXPEDIENTE' if fila.participante_id else 'DIRECTORIO',
        fila.razon_social, fila.participante_id, fila.activo)
