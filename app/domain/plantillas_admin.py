"""Contratos de versiones institucionales; no incluyen contenido de usuarios."""
from dataclasses import dataclass


@dataclass(frozen=True)
class VersionPlantilla:
    identificador: str
    tipo: str
    nombre: str
    sha256: str
    creada: str
    autor: int
    motivo: str
    marcadores: tuple[str, ...]
    niveles: tuple[int, int, int]


@dataclass(frozen=True)
class ActivacionPlantilla:
    tipo: str
    identificador: str
    fecha: str
    autor: int
    motivo: str


@dataclass(frozen=True)
class EstadoPlantillas:
    versiones: tuple[VersionPlantilla, ...] = ()
    activaciones: tuple[ActivacionPlantilla, ...] = ()


class ConflictoPlantilla(ValueError):
    pass
