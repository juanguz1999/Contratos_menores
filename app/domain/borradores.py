"""Resultados y errores de eliminación de documentos sin trámite."""
from dataclasses import dataclass
from pathlib import Path


class ErrorBorrador(ValueError):
    def __init__(self, mensaje: str, status: int = 409):
        super().__init__(mensaje)
        self.status = status


@dataclass(frozen=True)
class RetiroArchivos:
    tid: int
    trabajo: Path
    origen: Path


@dataclass(frozen=True)
class BorradorEliminado:
    id: int
    limpieza_pendiente: bool
    mensaje: str
