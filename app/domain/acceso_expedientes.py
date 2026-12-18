"""Alcance de lectura; compartir un departamento no autoriza modificaciones."""

from dataclasses import dataclass


def clave_departamento(area: str | None) -> str:
    """Comparación completa, sin alias de Spring ni coincidencias parciales."""
    return (area or "").strip(" ").upper()


def mismo_departamento(actual: str | None, origen: str | None) -> bool:
    clave = clave_departamento(actual)
    return bool(clave and clave == clave_departamento(origen))


@dataclass(frozen=True)
class AlcanceLectura:
    todos: bool = False
    analista_id: int | None = None
    areas_spring: tuple[str, ...] = ()
    area_creador: str = ""

    @property
    def permitido(self) -> bool:
        return bool(self.todos or self.analista_id or self.areas_spring or self.area_creador)
