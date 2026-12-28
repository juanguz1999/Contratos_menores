"""Pendientes TDR/EETT para la bandeja general de firmas."""
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models import Usuario
from app.services import firma_orden as firmas


@dataclass(frozen=True)
class PendienteTdr:
    id: int
    code: str
    title: str
    area: str
    role: str
    url: str


def pendientes(db: Session, usuario: Usuario) -> list[PendienteTdr]:
    resultado = []
    for tdr in firmas.tdr_por_firmar(db, usuario):
        paso = firmas.paso_actual(firmas.pasos_tdr(db, tdr.id))
        resultado.append(PendienteTdr(
            tdr.id, tdr.codigo, tdr.denominacion, tdr.area_usuaria or "",
            firmas.etiquetas(False, es_tdr=True).get(paso.paso, "Firmante"),
            f"/tdr-eett/{tdr.id}#firma-tdr",
        ))
    return resultado
