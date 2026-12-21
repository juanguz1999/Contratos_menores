"""SSOMA decide durante su conformidad; el administrador controla su disponibilidad."""
from dataclasses import dataclass
import html
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import permissions
from app.models import Auditoria, Expediente, Notificacion, OrdenExpediente, SolicitudAvisoSSOMA, TdrAviso, TdrFirmado, Usuario
from app.repositories import avisos_ssoma as repo
from app.services import documentos_tecnicos as dt


@dataclass(frozen=True)
class ConfiguracionAviso:
    habilitado: bool
    version: int


class ConfiguracionDesactualizada(Exception):
    pass


def configuracion(db: Session) -> ConfiguracionAviso:
    return ConfiguracionAviso(*repo.configuracion(db))


def cambiar(db: Session, habilitado: bool, version: int, actor_id: int) -> ConfiguracionAviso:
    try:
        if not repo.cambiar(db, habilitado, version, actor_id):
            raise ConfiguracionDesactualizada("Otro administrador cambió esta opción. Recargue la página.")
        db.add(Auditoria(usuario_id=actor_id, evento="CONFIGURACION_AVISO_SSOMA", entidad="CONFIGURACION",
            entidad_id="AVISO_SSOMA", detalle=json.dumps({"habilitado": habilitado, "version": version + 1}), resultado="EXITOSO"))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return ConfiguracionAviso(habilitado, version + 1)


def _es_ssoma(db: Session, tdr: TdrFirmado, usuario: Usuario) -> bool:
    if tdr.tipo_documento != "TDR":
        return False
    paso = dt.paso_para_usuario(tdr, usuario)
    if paso:
        return paso.rol == permissions.SSOMA
    if dt.pasos_vigentes(tdr) or permissions.SSOMA not in permissions.get_role_codes(usuario):
        return False
    from app.services import flujos
    return flujos.le_toca_verificar(tdr, usuario, flujos.pasos(db, "TDR"))


def mostrar_opcion(db: Session, tdr: TdrFirmado, usuario: Usuario) -> bool:
    return _es_ssoma(db, tdr, usuario) and configuracion(db).habilitado


def registrar(db: Session, tdr: TdrFirmado, usuario: Usuario, decision: str, recibir: bool) -> None:
    permitido = _es_ssoma(db, tdr, usuario)
    if recibir and (not permitido or decision != "CONFORME" or not configuracion(db).habilitado):
        raise dt.ErrorDocumento("Solo quien revisa como SSOMA puede solicitar el aviso al dar conformidad, si está habilitado.")
    if permitido and decision == "CONFORME":
        db.add(SolicitudAvisoSSOMA(tdr_id=tdr.id, version=tdr.version, ruta_version=repo.ruta_actual(tdr),
            usuario_id=usuario.id, recibir=recibir))


def conservar_ruta(db: Session, tdr: TdrFirmado, ruta_anterior: int, ruta_nueva: int) -> None:
    paso = next((p for p in dt.pasos_vigentes(tdr) if p.rol == permissions.SSOMA and p.estado == "CONFORME"), None)
    if not paso:
        return
    anterior = db.get(SolicitudAvisoSSOMA, (tdr.id, tdr.version, ruta_anterior))
    if anterior and paso.usuario_id == anterior.usuario_id:
        db.add(SolicitudAvisoSSOMA(tdr_id=tdr.id, version=tdr.version, ruta_version=ruta_nueva,
            usuario_id=anterior.usuario_id, recibir=anterior.recibir, fecha=anterior.fecha))


def _destinatario(db: Session, tdr: TdrFirmado) -> SolicitudAvisoSSOMA | None:
    if tdr.tipo_documento != "TDR" or not configuracion(db).habilitado:
        return None
    solicitud = repo.solicitud(db, tdr)
    if not solicitud or not solicitud.recibir or not repo.destinatario_activo(db, solicitud.usuario_id):
        return None
    return solicitud


def encolar_orden(db: Session, expediente: Expediente, orden: OrdenExpediente) -> bool:
    if orden.tipo_orden != "ORDEN_DE_SERVICIO" or not expediente.tdr_firmado:
        return False
    tdr = expediente.tdr_firmado
    solicitud = _destinatario(db, tdr)
    clave = f"ssoma:os:{orden.id}"
    if not solicitud or not repo.reservar_orden(db, orden.id):
        return False
    if db.scalar(select(TdrAviso.id).where(TdrAviso.clave == clave)):
        return False
    titulo = f"Orden de servicio {orden.numero_orden} enviada · {expediente.codigo}"
    url = f"/expedientes/{expediente.id}#seccion-orden"
    destino = {"usuario_ids": [solicitud.usuario_id], "url": url, "notificacion_creada": True,
               "orden_id": orden.id, "version": tdr.version, "ruta_version": solicitud.ruta_version,
               "tipo_correo": "orden_ssoma"}
    db.add(Notificacion(usuario_id=solicitud.usuario_id, titulo=titulo[:200], mensaje=tdr.denominacion[:1000],
        url=url, tipo="info", leida=False))
    db.add(TdrAviso(clave=clave, tdr_id=tdr.id, destinatarios=json.dumps(destino), asunto=titulo[:300],
        cuerpo=f"<p>La orden de servicio <b>{html.escape(orden.numero_orden)}</b> fue enviada al proveedor.</p>"
               f"<p>{html.escape(expediente.codigo)} · {html.escape(tdr.denominacion)}</p>",
        estado="PENDIENTE", intentos=0, proximo=dt.ahora()))
    return True


def autorizar_aviso(db: Session, aviso: TdrAviso) -> bool:
    destino = dt.cargar(aviso.destinatarios)
    if not isinstance(destino.get("orden_id"), int):
        return False
    orden = db.get(OrdenExpediente, destino["orden_id"])
    if not orden or orden.tipo_orden != "ORDEN_DE_SERVICIO":
        return False
    expediente = db.get(Expediente, orden.expediente_id)
    tdr = expediente.tdr_firmado if expediente and expediente.estado in ("ORDEN_NOTIFICADA", "CULMINADO") else None
    if not tdr or tdr.id != aviso.tdr_id or tdr.version != destino.get("version"):
        return False
    solicitud = _destinatario(db, tdr)
    return bool(solicitud and solicitud.ruta_version == destino.get("ruta_version")
        and destino.get("usuario_ids") == [solicitud.usuario_id])
