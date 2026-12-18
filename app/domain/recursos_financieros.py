"""Combinaciones presupuestarias disponibles para documentos técnicos."""
from dataclasses import dataclass


@dataclass(frozen=True)
class RecursoFinanciero:
    centro_costo: str
    centro_nombre: str
    clasificador: str
    clasificador_nombre: str
    fuente_financiamiento: str
    fuente_nombre: str
    cuenta_contable: str
    cuenta_nombre: str
    cod_proyecto: str = ''
    proyecto_nombre: str = ''
    componente: str = ''
    componente_nombre: str = ''


@dataclass(frozen=True)
class CatalogoFinanciero:
    anio: int
    recursos: tuple[RecursoFinanciero, ...]
