"""Reservas transaccionales y consultas para registrar PDF técnicos."""
from datetime import datetime
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from app.models import TdrFirmado, TipoDocumento


class ReservaOcupada(ValueError):
    pass


def reservar(db: Session, recurso: str) -> None:
    resultado = db.execute(text(
        "DECLARE @r int; EXEC @r = sp_getapplock @Resource = :recurso, "
        "@LockMode = 'Exclusive', @LockOwner = 'Transaction', @LockTimeout = 30000; SELECT @r"),
        {"recurso": f"cm.correlativo.{recurso}"}).scalar()
    if resultado is None or resultado < 0:
        raise ReservaOcupada("El sistema está ocupado. Vuelva a intentar en unos segundos.")


def siguiente_codigo(db: Session, tipo: str) -> str:
    reservar(db, f"tdr.{tipo}")
    prefijo = f"{tipo}-{datetime.now().year}-"
    ultimo = db.scalar(select(TdrFirmado.codigo).where(TdrFirmado.codigo.like(prefijo+"%"))
                       .order_by(TdrFirmado.codigo.desc()).limit(1))
    numero = 1
    if ultimo:
        try:
            numero = int(ultimo.rsplit("-", 1)[1]) + 1
        except (ValueError, IndexError):
            numero = 1
    return f"{prefijo}{numero:06d}"


def por_clave(db: Session, clave: str, usuario_id: int) -> TdrFirmado | None:
    return db.scalar(select(TdrFirmado).where(TdrFirmado.clave_creacion == clave,
                                             TdrFirmado.cargado_por_id == usuario_id))


def tipo_activo(db: Session, tipo: str) -> bool:
    return db.scalar(select(TipoDocumento.codigo).where(TipoDocumento.codigo == tipo,
        TipoDocumento.activo == True, TipoDocumento.permite_tdr_firmado == True)) is not None
