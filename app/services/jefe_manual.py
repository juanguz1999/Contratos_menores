"""Excepción administrativa explícita y auditada para designar al jefe firmante."""
from dataclasses import dataclass
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from app import permissions
from app.models import Auditoria, TdrFirmado, TdrFirmadoRevision, Usuario
from app.repositories import jefe_manual as repo
from app.services import documentos_tecnicos as dt, firma_orden as fo, jefes_departamento


class ErrorDesignacion(ValueError):
    def __init__(self, mensaje: str, status: int = 409):
        super().__init__(mensaje)
        self.status = status


@dataclass(frozen=True)
class PanelDesignacion:
    id: int
    edicion: int
    jefe: int | None
    opciones: tuple[jefes_departamento.OpcionJefe, ...]


def permitido(tdr: TdrFirmado, firmas: list) -> bool:
    if tdr.estado not in ("BORRADOR", "OBSERVADO", "PENDIENTE_VERIFICACION", "PENDIENTE_FIRMA"):
        return False
    if tdr.expediente_id is not None:
        return False
    pasos_jefe = [p for p in firmas if p.rol == fo.FIRMA_JEFE_AREA]
    return not any(p.estado == "FIRMADA" and p.paso >= j.paso for p in firmas for j in pasos_jefe)


def panel(db: Session, usuario: Usuario, tdr: TdrFirmado, autorizado: bool) -> PanelDesignacion | None:
    if not autorizado or permissions.ADMIN not in permissions.get_role_codes(usuario):
        return None
    if not permitido(tdr, repo.firmas(db, tdr.id)):
        return None
    return PanelDesignacion(tdr.id, tdr.edicion, tdr.jefe_area_id, tuple(
        jefes_departamento.OpcionJefe(u.id, u.nombre_completo or u.correo, u.correo)
        for u in repo.activos(db, tdr.cargado_por_id)))


def asignado(db: Session, tdr: TdrFirmado | None, seleccion: str) -> Usuario | None:
    if tdr is None or not tdr.jefe_area_id or str(tdr.jefe_area_id) != seleccion:
        return None
    if dt.cargar(tdr.datos_json).get("_jefe_designado_admin") != tdr.jefe_area_id:
        return None
    jefe = db.get(Usuario, tdr.jefe_area_id)
    return jefe if jefe and jefe.activo and jefe.id != tdr.cargado_por_id else None


def _actualizar(db: Session, tdr: TdrFirmado, admin: Usuario, jefe: Usuario, motivo: str, firmas: list) -> None:
    anterior = tdr.jefe_area_id
    tdr.jefe_area_id = jefe.id
    tdr.edicion += 1
    antes = dt.cargar(tdr.datos_json)
    if antes:
        datos = dict(antes, jefe_area_id=jefe.id, _jefe_designado_admin=jefe.id)
        tdr.datos_json = dt.serializar(datos)
        dt.guardar_version_datos(db, tdr, admin, antes, datos)
    for paso in firmas:
        if paso.rol == fo.FIRMA_JEFE_AREA:
            paso.token_hash = paso.token_usuario_id = paso.token_expira = None
    db.add(Auditoria(usuario_id=admin.id, evento="TDR_JEFE_DESIGNADO_ADMIN", entidad="TDR_FIRMADO",
        entidad_id=str(tdr.id), resultado="EXITOSO",
        detalle=f"Jefe anterior ID {anterior}; nuevo ID {jefe.id}. Motivo: {motivo}"))
    db.add(TdrFirmadoRevision(tdr_id=tdr.id, version=tdr.version, accion="RUTA_ACTUALIZADA",
        usuario_id=admin.id, comentario=f"Designación administrativa del jefe firmante. Motivo: {motivo}"))
    url = f"/documentos-tecnicos/{tdr.id}" if antes else f"/tdr-eett/{tdr.id}"
    for uid in {tdr.cargado_por_id, jefe.id}:
        dt.encolar_aviso(db, tdr, f"jefe-admin-{tdr.edicion}-{uid}",
            "Administración actualizó al jefe que firmará el documento.", usuario_id=uid, url=url)


def cambiar(db: Session, admin: Usuario, tid: int, jefe_id: int, edicion: int,
            anterior_id: int | None, motivo: str) -> str:
    if not admin.activo or permissions.ADMIN not in permissions.get_role_codes(admin):
        raise ErrorDesignacion("Solo Administración puede realizar esta designación.", 403)
    motivo = motivo.strip()
    if not 10 <= len(motivo) <= 500 or "\x00" in motivo:
        raise ErrorDesignacion("Indique un motivo de entre 10 y 500 caracteres.", 422)
    tdr = repo.documento(db, tid)
    if tdr is None:
        raise ErrorDesignacion("Documento no encontrado.", 404)
    firmas = repo.firmas(db, tid, bloquear=True)
    if not permitido(tdr, firmas):
        raise ErrorDesignacion("El documento ya no permite cambiar al jefe firmante.")
    if tdr.edicion != edicion or tdr.jefe_area_id != anterior_id:
        raise ErrorDesignacion("El documento cambió. Actualice la página antes de designar al jefe.")
    jefe = db.get(Usuario, jefe_id)
    if not jefe or not jefe.activo or jefe.id == tdr.cargado_por_id:
        raise ErrorDesignacion("Seleccione un usuario activo distinto del elaborador.", 422)
    if jefe.id != tdr.jefe_area_id:
        _actualizar(db, tdr, admin, jefe, motivo, firmas)
    try:
        db.commit()
    except SQLAlchemyError as error:
        db.rollback()
        raise ErrorDesignacion("No se pudo confirmar la designación. Actualice la página antes de reintentar.", 503) from error
    return f"/documentos-tecnicos/{tid}" if tdr.datos_json else f"/tdr-eett/{tid}"
