"""Un mismo alcance SQL para listado, conteos, búsqueda, exportación y vínculos."""

from dataclasses import dataclass

from sqlalchemy import case, false, func, literal, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.domain.acceso_expedientes import AlcanceLectura
from app.models import Expediente, TdrFirmado


def condicion(alcance: AlcanceLectura) -> ColumnElement[bool] | None:
    if alcance.todos:
        return None
    condiciones = []
    if alcance.analista_id:
        condiciones.append(Expediente.analista_responsable_id == alcance.analista_id)
    if alcance.areas_spring:
        condiciones.append(Expediente.id.in_(select(TdrFirmado.expediente_id).where(
            TdrFirmado.area_usuaria.in_(alcance.areas_spring),
            TdrFirmado.expediente_id.is_not(None),
        )))
    if alcance.area_creador:
        area = func.upper(func.ltrim(func.rtrim(Expediente.creador_area)))
        condiciones.append(area.collate("Latin1_General_100_BIN2") == alcance.area_creador)
    return or_(*condiciones) if condiciones else false()


@dataclass(frozen=True)
class VinculoExpediente:
    id: int
    codigo: str
    accesible: bool


def conteos_por_estado(db: Session, alcance: AlcanceLectura) -> dict[str, int]:
    consulta = select(Expediente.estado, func.count()).group_by(Expediente.estado)
    filtro = condicion(alcance)
    if filtro is not None:
        consulta = consulta.where(filtro)
    return {estado: cantidad for estado, cantidad in db.execute(consulta)}


def vinculos(db: Session, alcance: AlcanceLectura) -> dict[tuple[str, str], VinculoExpediente]:
    filtro = condicion(alcance)
    acceso = (literal(alcance.todos) if filtro is None or not alcance.permitido
              else case((filtro, True), else_=False))
    filas = db.execute(select(
        Expediente.compania_socio, Expediente.requisicion_numero,
        Expediente.id, Expediente.codigo, acceso,
    ).where(Expediente.estado != "CANCELADO")).all()
    return {
        (compania.strip(), numero.strip()): VinculoExpediente(eid, codigo, bool(visible))
        for compania, numero, eid, codigo, visible in filas
    }
