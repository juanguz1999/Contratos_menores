"""Permanencia o plazos comunes a todas las cuentas; sin distinción por rol."""

from dataclasses import dataclass

MAXIMO_ABSOLUTO = 8 * 60 * 60
INACTIVIDAD = 30 * 60
COOKIE_PERSISTENTE = 365 * 24 * 60 * 60


def duracion(configurada: int | None) -> int:
    return min(configurada or MAXIMO_ABSOLUTO, MAXIMO_ABSOLUTO)


def vigente(inicio: object, actividad: object, ahora: int, absoluta: int, persistente: bool = False) -> bool:
    if type(inicio) is not int or type(actividad) is not int:
        return False
    if persistente:
        return 0 <= ahora - inicio and 0 <= ahora - actividad
    return 0 <= ahora - inicio < absoluta and 0 <= ahora - actividad < INACTIVIDAD


@dataclass(frozen=True)
class PlazosSesion:
    usuario: int
    inicio: int
    ahora: int
    absoluta: int
    inactividad: int
    persistente: bool = False
