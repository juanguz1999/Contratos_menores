"""Guardado de PDFs cargados por el usuario (TDR, EETT, CV, sustentos...).

Aquí solo se valida y se guarda el archivo: la extracción de texto (con
OCR si hace falta) es costosa en CPU y se ejecuta bajo demanda, cuando el
usuario pulsa "Evaluar cumplimiento técnico con AMSAC AI" (ver
`_extraer_texto_documento` en `app/routes/web/evaluacion.py`), no en cada carga.
"""

import hashlib
from datetime import date, datetime
from pathlib import Path
from uuid import uuid4

import fitz  # PyMuPDF
from fastapi import UploadFile

from app.config import cfg
from app.services.storage_paths import carpeta_expediente, carpeta_tdr, sanitizar_nombre as _sanitizar_nombre


def save_pdf(file: UploadFile, codigo: str, tipo: str, *, fecha_expediente: date | datetime | None = None, fecha_tdr: date | datetime | None = None) -> tuple[str, str, int]:
    """Valida y guarda un PDF cargado por el usuario.

    Devuelve (ruta_archivo, hash_sha256, total_paginas).
    """
    return save_pdf_bytes(file.file.read(), codigo, tipo, fecha_expediente=fecha_expediente, fecha_tdr=fecha_tdr)


def save_pdf_bytes(raw: bytes, codigo: str, tipo: str, *, fecha_expediente: date | datetime | None = None, fecha_tdr: date | datetime | None = None) -> tuple[str, str, int]:
    """Igual que save_pdf, para un PDF ya en memoria (p. ej. la orden que
    genera el sistema). Devuelve (ruta_archivo, hash_sha256, total_paginas)."""
    settings = cfg()
    if fecha_expediente is not None and fecha_tdr is not None:
        raise ValueError("El archivo no puede ser de un expediente y un TDR a la vez.")

    if not raw.startswith(b"%PDF"):
        raise ValueError("El archivo no es un PDF válido.")
    if len(raw) > settings.max_pdf_mb * 1024 * 1024:
        raise ValueError("El PDF supera el límite permitido.")

    sha = hashlib.sha256(raw).hexdigest()
    # Un PDF dañado (cabecera %PDF pero estructura ilegible) se rechaza con
    # ValueError, como los demás archivos inválidos, y no con un error 500.
    try:
        documento = fitz.open(stream=raw, filetype="pdf")
    except Exception:
        raise ValueError("El PDF está dañado y no se puede abrir.") from None
    total_paginas = len(documento)
    documento.close()

    codigo_seguro = _sanitizar_nombre(codigo)
    tipo_seguro = _sanitizar_nombre(tipo).lower()
    if fecha_expediente is not None:
        carpeta = carpeta_expediente(codigo_seguro, fecha_expediente)
    elif fecha_tdr is not None:
        carpeta = carpeta_tdr(codigo_seguro, fecha_tdr)
    else:
        carpeta = settings.upload_dir / codigo_seguro
    carpeta.mkdir(parents=True, exist_ok=True)
    # Nombre único por carga (no solo por contenido): dos documentos con el
    # mismo PDF (p. ej. la misma cotización de dos proveedores, o una
    # cotización reemplazada por el mismo archivo) no comparten archivo, así
    # que eliminar o reemplazar uno nunca borra el del otro.
    ruta = carpeta / f"{tipo_seguro}_{sha[:10]}_{uuid4().hex[:8]}.pdf"
    try:
        ruta.write_bytes(raw)
    except OSError:
        ruta.unlink(missing_ok=True)
        raise

    return str(ruta), sha, total_paginas
