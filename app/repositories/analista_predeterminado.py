"""Persistencia de la asignaci?n por defecto de expedientes nuevos."""
from sqlalchemy import update
from sqlalchemy.orm import Session
from app.models import ConfiguracionAnalistaPredeterminado as Config


def leer(db: Session) -> tuple[int | None, int]:
    fila = db.get(Config, 1)
    return (fila.analista_id, fila.version) if fila else (None, 0)


def guardar(db: Session, analista_id: int | None, version: int) -> bool:
    if db.get(Config, 1) is None:
        db.add(Config(id=1, analista_id=None, version=0))
        db.flush()
    return db.execute(update(Config).where(Config.id == 1, Config.version == version)
        .values(analista_id=analista_id, version=version+1)).rowcount == 1
