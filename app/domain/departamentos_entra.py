"""Identidad y departamento corporativo usados para elegir firmantes."""
from dataclasses import dataclass


@dataclass(frozen=True)
class IntegranteEntra:
    id: str
    nombre: str
    correo: str
    upn: str
    departamento: str
    activo: bool


@dataclass(frozen=True)
class DepartamentoEntra:
    estado: str
    departamento: str = ""
    integrantes: tuple[IntegranteEntra, ...] = ()
