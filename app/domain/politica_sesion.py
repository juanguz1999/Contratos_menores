"""Plazos de sesión comunes a todas las cuentas; los roles no acortan la redacción."""

from dataclasses import dataclass

MAXIMO_ABSOLUTO = 8 * 60 * 60
INACTIVIDAD = 30 * 60


def duracion(configurada: int | None) -> int:
    return min(configurada or MAXIMO_ABSOLUTO, MAXIMO_ABSOLUTO)


def vigente(inicio: object, actividad: object, ahora: int, absoluta: int) -> bool:
    if type(inicio) is not int or type(actividad) is not int:
        return False
    return 0 <= ahora - inicio < absoluta and 0 <= ahora - actividad < INACTIVIDAD


@dataclass(frozen=True)
class PlazosSesion:
    usuario: int
    inicio: int
    ahora: int
    absoluta: int
    inactividad: int
