"""Lecturas con bloqueo para la designación administrativa del firmante."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import FirmaOrden, TdrFirmado, Usuario


def documento(db: Session, tid: int) -> TdrFirmado | None:
    return db.scalar(select(TdrFirmado).where(TdrFirmado.id == tid)
        .with_hint(TdrFirmado, "WITH (UPDLOCK, ROWLOCK)", dialect_name="mssql")
        .execution_options(populate_existing=True))


def firmas(db: Session, tid: int, *, bloquear: bool = False) -> list[FirmaOrden]:
    consulta = select(FirmaOrden).where(FirmaOrden.tdr_id == tid)
    if bloquear:
        consulta = consulta.with_hint(FirmaOrden, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    return list(db.scalars(consulta.execution_options(populate_existing=True)))


def activos(db: Session, autor_id: int) -> list[Usuario]:
    return list(db.scalars(select(Usuario).where(Usuario.activo == True, Usuario.id != autor_id)
                          .order_by(Usuario.nombre_completo, Usuario.correo)))
