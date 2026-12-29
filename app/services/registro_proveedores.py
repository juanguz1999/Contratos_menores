"""Avisos previos al registro, sujetos a rol y asignación del expediente."""
from sqlalchemy.orm import Session

from app.domain.registro_proveedores import CoincidenciaProveedor, ErrorConsultaProveedor
from app.models import Usuario
from app.repositories import registro_proveedores as repo
from app.services import expedientes_area


def consultar(db: Session, usuario: Usuario, eid: int, ruc: str) -> CoincidenciaProveedor:
    if len(ruc) != 11 or not ruc.isascii() or not ruc.isdigit():
        raise ErrorConsultaProveedor('Ingrese un RUC de 11 dígitos.', 422)
    expediente = repo.expediente(db, eid)
    if expediente is None:
        raise ErrorConsultaProveedor('Expediente no encontrado.', 404)
    if not expedientes_area.puede_gestionar_proveedores(usuario, expediente):
        raise ErrorConsultaProveedor('No tiene acceso a los proveedores de este expediente.', 403)
    return repo.coincidencia(db, eid, ruc)
