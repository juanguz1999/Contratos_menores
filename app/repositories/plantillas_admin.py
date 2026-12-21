"""Versiones inmutables y manifiesto atómico en almacenamiento compartido."""
from contextlib import contextmanager
from dataclasses import asdict
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import re
import time
from uuid import uuid4

from app.config import cfg
from app.domain.plantillas_admin import ActivacionPlantilla, EstadoPlantillas, VersionPlantilla


def raiz() -> Path:
    return cfg().upload_dir.resolve() / 'plantillas_institucionales'


def _ruta(identificador: str, extension: str) -> Path:
    if not re.fullmatch(r'[a-f0-9]{32}', identificador) or extension not in {'docx', 'pdf'}:
        raise ValueError('Identificador de plantilla no válido.')
    return raiz() / (identificador + '.' + extension)


@lru_cache(maxsize=8)
def _leer(path: str, mtime: int, size: int) -> EstadoPlantillas:
    raw = json.loads(Path(path).read_text(encoding='utf-8'))
    if raw.get('schema') != 1:
        raise ValueError('No se reconoce el registro de plantillas; no se sustituirá la plantilla vigente.')
    versions = tuple(VersionPlantilla(**{**v, 'marcadores': tuple(v['marcadores']), 'niveles': tuple(v['niveles'])})
                     for v in raw['versiones'])
    activations = tuple(ActivacionPlantilla(**v) for v in raw['activaciones'])
    return EstadoPlantillas(versions, activations)


def leer() -> EstadoPlantillas:
    path = raiz() / 'manifest.json'
    try:
        stat = path.stat()
    except FileNotFoundError:
        return EstadoPlantillas()
    return _leer(str(path), stat.st_mtime_ns, stat.st_size)


def guardar(estado: EstadoPlantillas) -> None:
    path = raiz() / 'manifest.json'
    temporary = path.with_name(uuid4().hex + '.pending')
    payload = {'schema': 1, **asdict(estado)}
    with temporary.open('x', encoding='utf-8') as output:
        json.dump(payload, output, ensure_ascii=False)
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, path)
    _leer.cache_clear()


@contextmanager
def bloqueo():
    folder = raiz()
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / 'publication.lock').open('a+b') as lock:
        lock.seek(0, os.SEEK_END)
        if lock.tell() == 0:
            lock.write(b'0')
            lock.flush()
        lock.seek(0)
        locked = False
        deadline = time.monotonic() + 5
        while not locked:
            try:
                if os.name == 'nt':
                    import msvcrt
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked = True
            except OSError:
                if time.monotonic() >= deadline:
                    raise ValueError('Otra publicación está en curso. Espere y vuelva a intentar.') from None
                time.sleep(.05)
        try:
            yield
        finally:
            if os.name == 'nt':
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock, fcntl.LOCK_UN)


def conservar(version: VersionPlantilla, word: bytes, pdf: bytes) -> None:
    for extension, content in (('docx', word), ('pdf', pdf)):
        path = _ruta(version.identificador, extension)
        with path.open('xb') as output:
            output.write(content)
            output.flush()
            os.fsync(output.fileno())


def archivo(version: VersionPlantilla, extension: str) -> Path:
    path = _ruta(version.identificador, extension)
    if not path.is_file():
        raise LookupError('No se encontró el archivo de esta versión conservada.')
    if path.stat().st_size > (25 if extension == 'docx' else 100) * 1024 * 1024:
        raise ValueError('El archivo conservado supera el tamaño permitido; no se publicará.')
    if extension == 'docx' and hashlib.sha256(path.read_bytes()).hexdigest() != version.sha256:
        raise ValueError('La plantilla conservada no supera la comprobación de integridad.')
    return path


def activa(tipo: str) -> Path | None:
    estado = leer()
    activation = next((a for a in reversed(estado.activaciones) if a.tipo == tipo), None)
    if activation is None:
        return None
    version = next((v for v in estado.versiones if v.identificador == activation.identificador and v.tipo == tipo), None)
    if version is None:
        raise ValueError('No se encontró la versión institucional activa; no se usará una distinta.')
    # El path es inmutable. La validación completa de bytes se hace al activar/descargar.
    path = _ruta(version.identificador, 'docx')
    if not path.is_file():
        raise ValueError('No se encontró el archivo de la plantilla activa.')
    return path
