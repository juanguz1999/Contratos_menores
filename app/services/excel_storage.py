"""Guardado del Excel original del Cuadro Multianual de Necesidades.

Igual que `app.services.pdf.save_pdf`, pero para .xlsx: se conserva el
archivo tal como se subió (para poder descargarlo después o auditar de
dónde salieron los datos), además de los ítems ya parseados en la base.
"""

import hashlib
import re
from pathlib import Path

from fastapi import UploadFile

from app.config import cfg

_NOMBRE_INVALIDO = re.compile(r"[^A-Za-z0-9_.-]+")


def _sanitizar_nombre(nombre: str) -> str:
    base = Path(nombre or "").name
    base = _NOMBRE_INVALIDO.sub("_", base)
    return base or "cuadro.xlsx"


def save_excel(file: UploadFile, periodo: int) -> tuple[bytes, str, str]:
    """Valida y guarda el Excel del CMN.

    Devuelve (bytes_originales, ruta_guardada, hash_sha256). Lanza
    ValueError si el archivo no es un .xlsx válido o supera el límite.
    """
    settings = cfg()
    raw = file.file.read()

    if not raw.startswith(b"PK"):
        raise ValueError("El archivo no parece ser un Excel (.xlsx) válido.")
    if len(raw) > settings.max_excel_mb * 1024 * 1024:
        raise ValueError(
            f"El Excel supera el límite permitido ({settings.max_excel_mb} MB)."
        )

    sha = hashlib.sha256(raw).hexdigest()
    carpeta = settings.upload_dir / "cmn" / str(periodo)
    carpeta.mkdir(parents=True, exist_ok=True)
    nombre_seguro = _sanitizar_nombre(file.filename or "cuadro.xlsx")
    ruta = carpeta / f"{sha[:10]}_{nombre_seguro}"
    ruta.write_bytes(raw)

    return raw, str(ruta), sha
