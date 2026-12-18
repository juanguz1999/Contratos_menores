"""Acota el trabajo CPU/memoria de DOCX por proceso, sin rechazar solicitudes."""
from functools import wraps
from threading import BoundedSemaphore
from typing import Callable, ParamSpec, TypeVar

P = ParamSpec('P')
T = TypeVar('T')
_slots = BoundedSemaphore(2)


def limitar_generacion(function: Callable[P, T]) -> Callable[P, T]:
    @wraps(function)
    def bounded(*args: P.args, **kwargs: P.kwargs) -> T:
        with _slots:
            return function(*args, **kwargs)
    return bounded
