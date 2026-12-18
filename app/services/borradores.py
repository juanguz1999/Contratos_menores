"""Eliminación autorizada de borradores y recuperación de la limpieza de archivos."""
import logging
import time
from sqlalchemy.exc import IntegrityError

from app import permissions
from app.domain.borradores import BorradorEliminado, ErrorBorrador
from app.domain.word_editable import ErrorWord
from app.integrations import borrador_archivos as archivos
from app.models import Auditoria
from app.repositories import borradores as repo
from app.services import documentos_tecnicos as dt, editor_word
from app.services.storage_paths import carpeta_tdr

logger = logging.getLogger(__name__)


def _autor(actor) -> int | None:
    if not actor.activo or not (permissions.ADMIN in permissions.get_role_codes(actor) or permissions.puede_cargar_tdr(actor)):
        raise ErrorBorrador('No tiene permiso para eliminar borradores.', 403)
    return None if permissions.ADMIN in permissions.get_role_codes(actor) else actor.id


def eliminables(db, actor, ids: list[int]) -> set[int]:
    try:
        autor = _autor(actor)
    except ErrorBorrador:
        return set()
    return repo.eliminables(db, ids, autor)


def _autorizar(tdr, actor, autor: int | None) -> None:
    if tdr is None:
        raise ErrorBorrador('El borrador ya no existe.', 404)
    if autor is not None and tdr.cargado_por_id != actor.id:
        raise ErrorBorrador('Solo puede eliminar sus propios borradores.', 403)


def _comprobar_word(datos: str) -> None:
    state = dt.cargar(datos).get('_word_sesion') or {}
    if state and not state.get('cerrada') and state.get('vence', 0) > time.time():
        try:
            libre = editor_word.motor().puede_renovar(state['clave'])
        except ErrorWord as error:
            raise ErrorBorrador(str(error), error.status) from None
        if not libre:
            raise ErrorBorrador('Guarde y cierre Word antes de eliminar este borrador.')


def _referencias(tdr, versiones: list[str]) -> list[str]:
    refs = [tdr.url_archivo, tdr.proveedores_url_archivo, tdr.informe_url_archivo]
    for raw in [tdr.datos_json, *versiones]:
        data = dt.cargar(raw)
        refs.extend(data.get(key) for key in ('_docx_url', '_proveedores_url'))
        refs.extend((data.get('_word_manual') or {}).get(key) for key in ('archivo',))
        refs.append((data.get('_word_sesion') or {}).get('origen'))
    return [value for value in refs if isinstance(value, str) and value.strip()]


def eliminar(db, tid: int, actor, edicion: int) -> BorradorEliminado:
    autor = _autor(actor)
    tdr = repo.bloquear(db, tid)
    _autorizar(tdr, actor, autor)
    datos = tdr.datos_json
    db.rollback()  # No mantener bloqueos mientras se consulta el servidor Word.
    _comprobar_word(datos)
    job = None
    try:
        tdr = repo.bloquear(db, tid)
        _autorizar(tdr, actor, autor)
        if tdr.edicion != edicion or tid not in repo.eliminables(db, [tid], autor):
            raise ErrorBorrador('El documento cambió o ya tiene trámite. Actualice la lista antes de eliminarlo.')
        folder = carpeta_tdr(tdr.codigo, tdr.fecha_creacion)
        if repo.carpeta_compartida(db, tid, folder):
            raise ErrorBorrador('Otro documento utiliza archivos de este borrador. No se eliminó ningún archivo.')
        archivos.validar_referencias(folder, _referencias(tdr, repo.versiones(db, tid)))
        job = archivos.preparar(tid, folder)
        repo.borrar(db, tid)
        db.add(Auditoria(usuario_id=actor.id, evento='BORRADOR_ELIMINADO',
                         entidad='BORRADOR_ELIMINADO', entidad_id=str(tid), detalle='Borrador sin trámite eliminado.'))
        db.commit()
    except Exception as error:
        db.rollback()
        if job is not None:
            _recuperar_retiro(db, job)
        if isinstance(error, IntegrityError):
            raise ErrorBorrador('El borrador tiene una relación que impide eliminarlo. Actualice la lista.') from None
        if isinstance(error, OSError):
            raise ErrorBorrador('No se pudieron retirar los archivos. El borrador no se eliminó; vuelva a intentarlo.', 503) from None
        raise
    try:
        archivos.purgar(job)
        return BorradorEliminado(tid, False, 'Borrador y archivos asociados eliminados.')
    except OSError:
        logger.warning('Limpieza pendiente del borrador eliminado %s', tid)
        return BorradorEliminado(tid, True, 'Borrador eliminado. La limpieza de archivos se completará automáticamente.')


def _recuperar_retiro(db, job) -> None:
    try:
        if repo.bloquear(db, job.tid) is None:
            archivos.purgar(job)
        else:
            archivos.restaurar(job)
    except Exception:
        logger.warning('Retiro pendiente de recuperación para el borrador %s', job.tid)
    finally:
        db.rollback()


def procesar_limpiezas() -> None:
    from app.db import Session
    try:
        jobs = archivos.pendientes()
    except (OSError, ValueError):
        logger.warning('No se pudo consultar la cola de limpieza de borradores.')
        return
    for job in jobs:
        try:
            with Session() as db:
                existente = repo.bloquear(db, job.tid)
                if existente is None:
                    archivos.purgar(job)
                else:
                    archivos.restaurar(job)
                db.commit()
        except Exception:
            logger.warning('No se pudo completar la limpieza del borrador %s', job.tid)
