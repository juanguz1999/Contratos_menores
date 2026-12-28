"""Persistencia del calendario institucional; no contiene reglas de cómputo."""
from datetime import date

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.domain.calendario_laboral import DiaNoLaborable
from app.models import CalendarioExcepcion


def adicionales(db: Session, desde: date, hasta: date) -> tuple[DiaNoLaborable, ...]:
    filas = db.scalars(select(CalendarioExcepcion).where(
        CalendarioExcepcion.fecha.between(desde, hasta), CalendarioExcepcion.activo == True
    ).order_by(CalendarioExcepcion.fecha))
    return tuple(DiaNoLaborable(f.fecha, f.motivo, f.fuente) for f in filas)


def guardar(db: Session, dia: DiaNoLaborable, activo: bool, version: int, actor_id: int) -> bool:
    fila = db.get(CalendarioExcepcion, dia.fecha)
    if fila is None:
        if version != 0:
            return False
        db.add(CalendarioExcepcion(fecha=dia.fecha, motivo=dia.nombre, fuente=dia.fuente,
                                  activo=activo, version=1, modificado_por_id=actor_id))
        db.flush()
        return True
    return db.execute(update(CalendarioExcepcion).where(
        CalendarioExcepcion.fecha == dia.fecha, CalendarioExcepcion.version == version
    ).values(motivo=dia.nombre, fuente=dia.fuente, activo=activo,
             version=version + 1, modificado_por_id=actor_id)).rowcount == 1


def excepciones(db: Session, anio: int) -> tuple[CalendarioExcepcion, ...]:
    return tuple(db.scalars(select(CalendarioExcepcion).where(
        CalendarioExcepcion.fecha.between(date(anio, 1, 1), date(anio, 12, 31))
    ).order_by(CalendarioExcepcion.fecha)))
