"""Transición transaccional de la ficha firmada a la etapa de orden."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Auditoria, FichaPresupuestal, HistorialEstado, Usuario


def marcar_lista_para_orden(
    db: Session, ficha: FichaPresupuestal, firmante: Usuario,
    direccion_ip: str | None, user_agent: str | None,
) -> None:
    """Registra estado e historial; el llamador hace un solo commit con la firma."""
    expediente = ficha.expediente
    anterior = expediente.estado
    ficha.estado = "APROBADA"
    expediente.estado = "PENDIENTE_ORDEN"
    expediente.modificado_por_id = firmante.id
    expediente.fecha_modificacion = datetime.now()
    db.add(HistorialEstado(
        expediente_id=expediente.id, estado_anterior=anterior,
        estado_nuevo=expediente.estado,
        comentario="Ficha presupuestal conforme por Presupuesto y con todas sus firmas; puede registrarse la orden.",
        usuario_id=firmante.id,
    ))
    db.add(Auditoria(
        usuario_id=firmante.id, usuario_correo=firmante.correo,
        expediente_id=expediente.id, evento="FICHA_PRESUPUESTAL_FIRMAS_COMPLETAS",
        entidad="FICHA_PRESUPUESTAL", entidad_id=str(ficha.id),
        detalle="Ruta de firmas completa tras conformidad presupuestal.",
        direccion_ip=direccion_ip, user_agent=user_agent, resultado="EXITOSO",
    ))
