"""Guardado de archivos de distintos formatos cargados por el usuario
(documentos del postor: CV, experiencia, certificados, brochure...).

A diferencia de `save_pdf`, acepta PDF, Word, Excel, PowerPoint, imágenes y
ZIP. Se valida la extensión y la firma binaria del contenido (no basta con el
nombre), y el tamaño máximo es el mismo que el de los PDF (max_pdf_mb).
"""

from __future__ import annotations

import hashlib
import mimetypes
from datetime import date, datetime
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from app.config import cfg
from app.services.pdf import _sanitizar_nombre
from app.services.storage_paths import carpeta_expediente

# Extensión -> (firmas binarias válidas, tipo MIME, etiqueta corta para la vista)
FORMATOS_POSTOR: dict[str, tuple[tuple[bytes, ...], str, str]] = {
    ".pdf": ((b"%PDF",), "application/pdf", "PDF"),
    ".docx": ((b"PK\x03\x04",), "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "DOCX"),
    ".doc": ((b"\xd0\xcf\x11\xe0",), "application/msword", "DOC"),
    ".xlsx": ((b"PK\x03\x04",), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "XLSX"),
    ".xls": ((b"\xd0\xcf\x11\xe0",), "application/vnd.ms-excel", "XLS"),
    ".pptx": ((b"PK\x03\x04",), "application/vnd.openxmlformats-officedocument.presentationml.presentation", "PPTX"),
    ".ppt": ((b"\xd0\xcf\x11\xe0",), "application/vnd.ms-powerpoint", "PPT"),
    ".jpg": ((b"\xff\xd8\xff",), "image/jpeg", "JPG"),
    ".jpeg": ((b"\xff\xd8\xff",), "image/jpeg", "JPG"),
    ".png": ((b"\x89PNG",), "image/png", "PNG"),
    ".zip": ((b"PK\x03\x04", b"PK\x05\x06"), "application/zip", "ZIP"),
}
EXTENSIONES_POSTOR = ", ".join(sorted({e.lstrip(".").upper() for e in FORMATOS_POSTOR}))


def extension_de(nombre: str) -> str:
    return Path(nombre or "").suffix.lower()


def etiqueta_formato(nombre: str) -> str:
    """"informe.docx" -> "DOCX" (para la insignia de la vista)."""
    datos = FORMATOS_POSTOR.get(extension_de(nombre))
    return datos[2] if datos else (extension_de(nombre).lstrip(".").upper() or "ARCHIVO")


def tipo_mime(nombre: str) -> str:
    datos = FORMATOS_POSTOR.get(extension_de(nombre))
    if datos:
        return datos[1]
    return mimetypes.guess_type(nombre or "")[0] or "application/octet-stream"


def save_archivo(file: UploadFile, codigo: str, tipo: str, *, fecha_expediente: date | datetime | None = None) -> tuple[str, str, int]:
    """Valida y guarda un archivo del postor. Devuelve (ruta, sha256, bytes).
    Lanza ValueError con un mensaje para el usuario si no es válido."""
    settings = cfg()
    extension = extension_de(file.filename or "")
    datos = FORMATOS_POSTOR.get(extension)
    if datos is None:
        raise ValueError(
            f"El formato de «{Path(file.filename or '').name}» no está permitido. "
            f"Formatos admitidos: {EXTENSIONES_POSTOR}."
        )
    raw = file.file.read()
    if not raw:
        raise ValueError(f"El archivo «{Path(file.filename or '').name}» está vacío.")
    if len(raw) > settings.max_pdf_mb * 1024 * 1024:
        raise ValueError(
            f"El archivo «{Path(file.filename or '').name}» supera el tamaño máximo "
            f"permitido ({settings.max_pdf_mb} MB)."
        )
    if not any(raw.startswith(firma) for firma in datos[0]):
        raise ValueError(
            f"El contenido de «{Path(file.filename or '').name}» no corresponde a un "
            f"archivo {extension.lstrip('.').upper()} válido."
        )

    sha = hashlib.sha256(raw).hexdigest()
    carpeta = carpeta_expediente(codigo, fecha_expediente) if fecha_expediente else settings.upload_dir / _sanitizar_nombre(codigo)
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{_sanitizar_nombre(tipo).lower()}_{sha[:10]}_{uuid4().hex[:8]}{extension}"
    ruta.write_bytes(raw)
    return str(ruta), sha, len(raw)
