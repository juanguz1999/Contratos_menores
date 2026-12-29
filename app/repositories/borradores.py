"""Selección y eliminación transaccional de borradores sin uso."""
import json
from sqlalchemy import delete, exists, func, or_, select
from sqlalchemy.orm import aliased

from app.models import (Auditoria, FirmaOrden, Notificacion, TdrAviso, TdrDatosVersion,
                        TdrFirmado, TdrFirmadoRevision, TdrRevisionPaso,
                        TdrPropuestaProveedores, TdrProveedorPropuesto)


def sin_tramite():
    hijo = aliased(TdrFirmado)
    return (
        TdrFirmado.estado == 'BORRADOR', TdrFirmado.expediente_id.is_(None),
        TdrFirmado.correccion_de_id.is_(None), TdrFirmado.version == 1,
        TdrFirmado.verificado_por_id.is_(None), TdrFirmado.fecha_verificacion.is_(None),
        ~exists(select(hijo.id).where(hijo.correccion_de_id == TdrFirmado.id)),
        ~exists(select(FirmaOrden.id).where(FirmaOrden.tdr_id == TdrFirmado.id)),
        ~exists(select(TdrRevisionPaso.id).where(TdrRevisionPaso.tdr_id == TdrFirmado.id)),
        ~exists(select(TdrFirmadoRevision.id).where(TdrFirmadoRevision.tdr_id == TdrFirmado.id,
                                                  TdrFirmadoRevision.accion != 'WORD_EDITADO')),
        ~exists(select(TdrDatosVersion.id).where(TdrDatosVersion.tdr_id == TdrFirmado.id,
                                                func.json_value(TdrDatosVersion.datos_json, '$._envio') == 'true')),
    )


def eliminables(db, ids: list[int], autor: int | None) -> set[int]:
    resultado = set()
    for inicio in range(0, len(ids), 500):
        query = select(TdrFirmado.id).where(TdrFirmado.id.in_(ids[inicio:inicio + 500]), *sin_tramite())
        if autor is not None:
            query = query.where(TdrFirmado.cargado_por_id == autor)
        resultado.update(db.scalars(query))
    return resultado


def bloquear(db, tid: int) -> TdrFirmado | None:
    query = select(TdrFirmado).where(TdrFirmado.id == tid).with_hint(
        TdrFirmado, 'WITH (UPDLOCK, HOLDLOCK)', dialect_name='mssql')
    return db.scalar(query.execution_options(populate_existing=True))


def versiones(db, tid: int) -> list[str]:
    return list(db.scalars(select(TdrDatosVersion.datos_json).where(TdrDatosVersion.tdr_id == tid)))


def carpeta_compartida(db, tid: int, folder) -> bool:
    prefixes = {str(folder) + '\\', folder.as_posix() + '/'}
    file_refs = [column.startswith(prefix, autoescape=True) for prefix in prefixes
                 for column in (TdrFirmado.url_archivo, TdrFirmado.proveedores_url_archivo, TdrFirmado.informe_url_archivo)]
    json_refs = [TdrFirmado.datos_json.contains(json.dumps(prefix)[1:-1], autoescape=True) for prefix in prefixes]
    if db.scalar(select(TdrFirmado.id).where(TdrFirmado.id != tid, or_(*file_refs, *json_refs)).limit(1)):
        return True
    refs = [TdrDatosVersion.datos_json.contains(json.dumps(prefix)[1:-1], autoescape=True) for prefix in prefixes]
    return db.scalar(select(TdrDatosVersion.id).where(TdrDatosVersion.tdr_id != tid, or_(*refs)).limit(1)) is not None


def borrar(db, tid: int) -> None:
    propuestas = select(TdrPropuestaProveedores.id).where(TdrPropuestaProveedores.tdr_id == tid)
    db.execute(delete(TdrProveedorPropuesto).where(TdrProveedorPropuesto.propuesta_id.in_(propuestas)))
    db.execute(delete(TdrPropuestaProveedores).where(TdrPropuestaProveedores.tdr_id == tid))
    for model in (TdrAviso, TdrDatosVersion, TdrRevisionPaso, TdrFirmadoRevision):
        db.execute(delete(model).where(model.tdr_id == tid).execution_options(synchronize_session=False))
    db.execute(delete(Auditoria).where(Auditoria.entidad == 'TDR_FIRMADO',
                                     Auditoria.entidad_id == str(tid)))
    urls = [f'/tdr-eett/{tid}', f'/documentos-tecnicos/{tid}']
    matches = [condition for url in urls for condition in (
        Notificacion.url == url, Notificacion.url.like(url + '#%'),
        Notificacion.url.like(url + '?%'), Notificacion.url.like(url + '/%'))]
    db.execute(delete(Notificacion).where(or_(*matches)))
    db.execute(delete(TdrFirmado).where(TdrFirmado.id == tid).execution_options(synchronize_session=False))
