"""Rutas estables para archivos de expedientes y documentos independientes."""

from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path

from app.config import cfg

_NOMBRE_INVALIDO = re.compile(r"[^A-Za-z0-9_.-]+")


def sanitizar_nombre(nombre: str) -> str:
    """Impide atravesar directorios al usar códigos y tipos en rutas."""
    base = Path(nombre or "").name
    limpio = _NOMBRE_INVALIDO.sub("_", base)
    return "documento.pdf" if limpio in {"", ".", ".."} else limpio


def carpeta_expediente(codigo: str, fecha_creacion: date | datetime) -> Path:
    """Organiza por fecha de creación: uploads/AAAA/MM/expedientes/EXP-..."""
    return _carpeta_documento("expedientes", codigo, fecha_creacion)


def carpeta_tdr(codigo: str, fecha_creacion: date | datetime) -> Path:
    """Organiza TDR y EETT: uploads/AAAA/MM/tdr-eett/TDR-..."""
    return _carpeta_documento("tdr-eett", codigo, fecha_creacion)


def _carpeta_documento(categoria: str, codigo: str, fecha_creacion: date | datetime) -> Path:
    if not isinstance(fecha_creacion, date):
        raise ValueError("La fecha de creación del documento es obligatoria.")
    return (
        cfg().upload_dir
        / f"{fecha_creacion.year:04d}"
        / f"{fecha_creacion.month:02d}"
        / categoria
        / sanitizar_nombre(codigo)
    )
