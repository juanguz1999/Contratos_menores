"""Lectura de configuración compartida: TTL, exclusión de refrescos y suspensión ante fallo SQL."""
from collections.abc import Callable
from _thread import LockType
from time import monotonic
from typing import TypeVar
import logging
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

T = TypeVar("T")
logger = logging.getLogger(__name__)


def cargar(consultar: Callable[[Session], T], instantanea: Callable[[], tuple[float, T] | None],
           almacenar: Callable[[tuple[float, T]], None], bloqueo: LockType, suspendido: T) -> T:
    from app.db import Session as AppSession
    dato = instantanea()
    if dato and monotonic() < dato[0]:
        return dato[1]
    if not bloqueo.acquire(timeout=.1):
        return suspendido
    try:
        dato = instantanea()
        if dato and monotonic() < dato[0]:
            return dato[1]
        try:
            with AppSession() as db:
                config = consultar(db)
        except SQLAlchemyError:
            logger.warning("No se pudo leer la configuración de correo; se aplaza el envío.")
            config = suspendido
        almacenar((monotonic()+15, config))
        return config
    finally:
        bloqueo.release()
