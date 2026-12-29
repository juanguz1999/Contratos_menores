"""Resultados de la comprobación de identidad por RUC."""
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class ConsultaProveedor:
    ruc: str


@dataclass(frozen=True)
class CoincidenciaProveedor:
    estado: Literal['NUEVO', 'DIRECTORIO', 'EXPEDIENTE']
    razon_social: str = ''
    participante_id: int | None = None
    activo: bool = True


class ErrorConsultaProveedor(ValueError):
    def __init__(self, mensaje: str, status: int):
        super().__init__(mensaje)
        self.status = status
