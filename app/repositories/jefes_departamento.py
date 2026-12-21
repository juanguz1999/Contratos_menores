"""Identidades locales correspondientes a integrantes de un departamento."""
from uuid import UUID
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from app.models import Usuario
from app.domain.departamentos_entra import IntegranteEntra


def personas(db: Session, integrantes: tuple[IntegranteEntra, ...]) -> list[Usuario]:
    if not integrantes:
        return []
    correos = {correo.lower() for p in integrantes for correo in (p.correo, p.upn) if correo}
    ids = [UUID(p.id) for p in integrantes]
    return list(db.scalars(select(Usuario).where(or_(
        func.lower(Usuario.correo).in_(correos), Usuario.entra_object_id.in_(ids)))))
