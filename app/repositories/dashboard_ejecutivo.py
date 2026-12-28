from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session

from app.domain.acceso_expedientes import AlcanceLectura
from app.models import Expediente, SeleccionProveedor
from app.repositories.expedientes_visibles import condicion


@dataclass(frozen=True)
class MontoSeleccion:
    moneda: str
    monto: Decimal
    expedientes: int


def actividad(db: Session, alcance: AlcanceLectura, desde: date, hasta: date,
              *, cierres: bool) -> dict[tuple[int, int], int]:
    fecha = Expediente.fecha_cierre if cierres else Expediente.fecha_inicio
    anio, mes = extract("year", fecha), extract("month", fecha)
    consulta = select(anio, mes, func.count()).where(fecha >= desde, fecha < hasta)
    filtro = condicion(alcance)
    if filtro is not None:
        consulta = consulta.where(filtro)
    return {(a, m): n for a, m, n in db.execute(consulta.group_by(anio, mes))}


def montos(db: Session, alcance: AlcanceLectura) -> tuple[MontoSeleccion, ...]:
    sel = SeleccionProveedor
    moneda = func.nullif(func.upper(func.trim(sel.moneda)), "")
    consulta = select(moneda, func.sum(sel.monto_seleccionado), func.count()).select_from(
        Expediente).join(sel, sel.expediente_id == Expediente.id)
    filtro = condicion(alcance)
    if filtro is not None:
        consulta = consulta.where(filtro)
    return tuple(MontoSeleccion(m or "Sin moneda registrada", valor, n)
                 for m, valor, n in db.execute(consulta.group_by(moneda).order_by(moneda)))


def principales_areas(db: Session, alcance: AlcanceLectura) -> tuple[tuple[str, int], ...]:
    area = func.coalesce(func.nullif(func.trim(Expediente.creador_area), ""), "Sin área registrada")
    consulta = select(area, func.count()).group_by(area).order_by(func.count().desc(), area).limit(5)
    filtro = condicion(alcance)
    if filtro is not None:
        consulta = consulta.where(filtro)
    return tuple((nombre, cantidad) for nombre, cantidad in db.execute(consulta))


def altas_requerimientos(db: Session, alcance: AlcanceLectura) -> dict[tuple[int, int], int]:
    consulta = select(func.min(Expediente.fecha_inicio).label("primera")).group_by(
        Expediente.compania_socio, Expediente.requisicion_numero)
    filtro = condicion(alcance)
    if filtro is not None:
        consulta = consulta.where(filtro)
    origen = consulta.subquery()
    anio, mes = extract("year", origen.c.primera), extract("month", origen.c.primera)
    filas = db.execute(select(anio, mes, func.count()).group_by(anio, mes))
    return {(a, m): n for a, m, n in filas}
