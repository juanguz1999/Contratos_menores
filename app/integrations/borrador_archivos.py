"""Retiro reversible de la carpeta propia y limpieza recuperable tras un reinicio."""
import json
import logging
import re
import shutil
import time
from pathlib import Path
from uuid import uuid4

from app.config import cfg
from app.domain.borradores import ErrorBorrador, RetiroArchivos

logger = logging.getLogger(__name__)


def _enlace(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


def _raiz() -> Path:
    return cfg().upload_dir.resolve()


def _validar_origen(folder: Path) -> Path:
    root = _raiz()
    resolved = folder.resolve()
    if not resolved.is_relative_to(root):
        raise ErrorBorrador('No se pudo verificar la carpeta del borrador.')
    parts = resolved.relative_to(root).parts
    if len(parts) != 4 or not re.fullmatch(r'\d{4}', parts[0]) or parts[2] != 'tdr-eett':
        raise ErrorBorrador('La carpeta no pertenece a un borrador independiente.')
    if not re.fullmatch(r'0[1-9]|1[0-2]', parts[1]) or parts[3] in ('.', '..'):
        raise ErrorBorrador('La carpeta del borrador no es válida.')
    for path in (folder, *folder.parents):
        if _enlace(path):
            raise ErrorBorrador('No se permite eliminar carpetas enlazadas.')
        if path == root:
            break
    return resolved


def validar_referencias(folder: Path, referencias: list[str]) -> None:
    folder = _validar_origen(folder)
    for value in referencias:
        path = Path(value)
        if path.exists() and (not path.resolve().is_relative_to(folder) or _enlace(path)):
            raise ErrorBorrador('Hay un archivo fuera de la carpeta propia. No se eliminó el borrador.')
    if folder.exists() and any(_enlace(path) for path in folder.rglob('*')):
        raise ErrorBorrador('La carpeta contiene enlaces. No se eliminó el borrador.')


def _cola() -> Path:
    queue = _raiz() / '.draft-delete'
    if _enlace(queue) or not queue.resolve().is_relative_to(_raiz()):
        raise ErrorBorrador('La carpeta de limpieza no es válida.')
    return queue


def _validar_trabajo(job: RetiroArchivos) -> None:
    if job.trabajo.parent != _cola() or not re.fullmatch('[a-f0-9]{32}', job.trabajo.name) or _enlace(job.trabajo):
        raise ErrorBorrador('El trabajo de limpieza no es válido.')
    _validar_origen(job.origen)
    if _enlace(job.trabajo / 'archivos'):
        raise ErrorBorrador('El trabajo contiene una carpeta enlazada.')


def preparar(tid: int, folder: Path) -> RetiroArchivos:
    source = _validar_origen(folder)
    queue = _cola()
    queue.mkdir(parents=True, exist_ok=True)
    job = RetiroArchivos(tid, queue / uuid4().hex, source)
    job.trabajo.mkdir()
    try:
        (job.trabajo / 'manifest.json').write_text(json.dumps({
            'tid': tid, 'source': source.relative_to(_raiz()).as_posix()}), encoding='utf-8')
        if source.exists():
            source.rename(job.trabajo / 'archivos')
    except Exception:
        restaurar(job)
        raise
    return job


def restaurar(job: RetiroArchivos) -> None:
    _validar_trabajo(job)
    staged = job.trabajo / 'archivos'
    if staged.exists():
        if job.origen.exists():
            raise ErrorBorrador('No se pudo restaurar la carpeta sin sobrescribir archivos.')
        job.origen.parent.mkdir(parents=True, exist_ok=True)
        staged.rename(job.origen)
    purgar(job)


def purgar(job: RetiroArchivos) -> None:
    _validar_trabajo(job)
    staged = job.trabajo / 'archivos'
    if staged.exists():
        shutil.rmtree(staged)
    if job.trabajo.exists():
        (job.trabajo / 'manifest.json').unlink(missing_ok=True)
        job.trabajo.rmdir()


def pendientes(limite: int = 20) -> list[RetiroArchivos]:
    queue = _cola()
    if not queue.exists():
        return []
    jobs = []
    for folder in queue.iterdir():
        if len(jobs) >= limite:
            break
        if not folder.is_dir() or _enlace(folder) or not re.fullmatch('[a-f0-9]{32}', folder.name):
            continue
        try:
            manifest = folder / 'manifest.json'
            if not manifest.is_file() or _enlace(manifest) or manifest.stat().st_size > 4096:
                continue
            if time.time() - manifest.stat().st_mtime < 60:
                continue
            data = json.loads(manifest.read_text(encoding='utf-8'))
            job = RetiroArchivos(int(data['tid']), folder, _raiz() / data['source'])
            _validar_trabajo(job)
            if job.tid < 1:
                raise ValueError('Identificador no válido')
            jobs.append(job)
        except (OSError, ValueError, KeyError, TypeError):
            logger.warning('Manifiesto no válido en la cola de limpieza de borradores.')
    return jobs
