"""Aviso al analista cuando el proveedor devuelve la orden firmada."""

import html
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Documento, Expediente, Notificacion, OrdenExpediente, TdrAviso
from app.services import documentos_tecnicos


def encolar(db: Session, expediente: Expediente, orden: OrdenExpediente,
            documento: Documento) -> bool:
    """Registra campana y correo pendiente en la transacción del documento."""
    analista = expediente.analista_responsable
    if analista is None:
        return False
    clave = f"orden:devuelta:{documento.id}"
    if db.scalar(select(TdrAviso.id).where(TdrAviso.clave == clave)):
        return False
    titulo = f"Orden {orden.numero_orden} devuelta por el proveedor · {expediente.codigo}"
    ruta = f"/expedientes/{expediente.id}#seccion-orden"
    db.add(Notificacion(
        usuario_id=analista.id, titulo=titulo[:200],
        mensaje="El proveedor devolvió el PDF firmado. Revise la orden y confirme la culminación.",
        url=ruta, tipo="success", leida=False,
    ))
    tdr = expediente.tdr_firmado
    if tdr is None or not analista.correo:
        return True
    cuerpo = (
        f"<p>El proveedor devolvió la orden <b>{html.escape(orden.numero_orden or '')}</b> "
        f"del expediente <b>{html.escape(expediente.codigo)}</b>.</p>"
        "<p>Revise el PDF firmado y confirme la culminación del expediente.</p>"
    )
    db.add(TdrAviso(
        clave=clave, tdr_id=tdr.id,
        destinatarios=json.dumps({"usuario_ids": [analista.id], "url": ruta,
                                  "notificacion_creada": True, "tipo_correo": "orden_devuelta"}),
        asunto=titulo[:300], cuerpo=cuerpo,
        estado="PENDIENTE", intentos=0, proximo=documentos_tecnicos.ahora(),
    ))
    return True
