"""Caché acotada de metadatos de plantilla, sin datos de documentos de usuarios."""
from collections import OrderedDict
from copy import deepcopy
from functools import wraps
from inspect import signature
from threading import RLock
from typing import Callable, ParamSpec, TypeVar, cast

P = ParamSpec('P')
T = TypeVar('T')
_lock = RLock()
_cache: OrderedDict[tuple, object] = OrderedDict()
_LIMIT = 64


def metadatos_plantilla(function: Callable[P, T]) -> Callable[P, T]:
    parameters = signature(function)

    @wraps(function)
    def cached(*args: P.args, **kwargs: P.kwargs) -> T:
        from app.services import plantillas_tecnicas as pt
        bound = parameters.bind(*args, **kwargs)
        tipo = bound.arguments['tipo']
        path = pt.ruta_plantilla(tipo)
        stat = path.stat()
        # El esquema también cambia durante la actualización de una plantilla.
        schema = tuple(repr(getattr(pt, name, None)) for name in (
            'SECCIONES', 'TABLAS', 'MARCADORES', 'MARCADORES_EQUIVALENTES',
            'MARCADORES_CON_ESPACIO', 'CLAVES_POR_TIPO'))
        key = (function, str(path), stat.st_mtime_ns, stat.st_size,
               tuple(bound.arguments.items()), schema)
        with _lock:
            if key not in _cache:
                _cache[key] = function(*args, **kwargs)
                while len(_cache) > _LIMIT:
                    _cache.popitem(last=False)
            _cache.move_to_end(key)
            # Los consumidores no pueden modificar el resultado compartido.
            return cast(T, deepcopy(_cache[key]))

    return cached
