"""Exporta el DOCX completo con Writer: respeta su maquetación y no lo redibuja."""
from __future__ import annotations

import logging
import os
import shutil
import signal
import subprocess
import tempfile
import threading
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

import fitz
from app.config import cfg

logger = logging.getLogger(__name__)
_RAIZ = Path(__file__).resolve().parents[2]
_PLAZAS = threading.BoundedSemaphore(2)


class ErrorConversionDocumento(ValueError):
    pass


@contextmanager
def _plaza_conversion():
    if not _PLAZAS.acquire(timeout=2):
        raise ErrorConversionDocumento("El conversor está ocupado. Vuelva a intentarlo en unos segundos.")
    try:
        yield
    finally:
        _PLAZAS.release()


def ejecutable_libreoffice() -> Path:
    configurado = str(cfg().libreoffice_path or "").strip()
    if configurado:
        ruta = Path(configurado).expanduser()
        if ruta.is_file():
            return ruta.resolve()
        raise ErrorConversionDocumento("El servicio de conversión de documentos no está disponible. Comuníquese con TI.")
    candidatos = [
        _RAIZ / "data/libreoffice/LibreOffice/program/soffice.com",
        _RAIZ / "data/libreoffice/program/soffice.com",
        Path("C:/Program Files/LibreOffice/program/soffice.com"),
        Path("C:/Program Files (x86)/LibreOffice/program/soffice.com"),
        Path("/Applications/LibreOffice.app/Contents/MacOS/soffice"),
    ]
    encontrados = shutil.which("soffice") or shutil.which("libreoffice")
    if encontrados:
        candidatos.insert(0, Path(encontrados))
    for ruta in candidatos:
        if ruta.is_file():
            return ruta.resolve()
    raise ErrorConversionDocumento("El servicio de conversión de documentos no está disponible. Comuníquese con TI.")


def _ejecutar(args: list[str], timeout: int):
    opciones = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {"start_new_session": True}
    proceso = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **opciones)
    try:
        salida, _ = proceso.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(proceso.pid), "/T", "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW, timeout=15, check=False)
        else:
            try:
                os.killpg(proceso.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        proceso.kill()
        proceso.communicate()
        raise ErrorConversionDocumento("La generación del PDF tardó demasiado. Vuelva a intentarlo o comuníquese con TI.") from None
    return proceso.returncode, salida


@lru_cache(maxsize=8)
def _convertir(raw: bytes, ejecutable: str, timeout: int, version_motor: int) -> bytes:
    # Perfil exclusivo por conversión: no comparte sesiones ni bloqueos de Office.
    with _plaza_conversion(), tempfile.TemporaryDirectory(prefix="cm_docx_pdf_") as temporal:
        carpeta = Path(temporal)
        entrada = carpeta / "documento.docx"
        entrada.write_bytes(raw)
        perfil = carpeta / "perfil"
        args = [ejecutable, "-env:UserInstallation=" + perfil.as_uri(), "--headless", "--nologo", "--nodefault", "--norestore", "--convert-to", "pdf:writer_pdf_Export", "--outdir", str(carpeta), str(entrada)]
        try:
            codigo, salida = _ejecutar(args, timeout)
        except OSError as error:
            logger.exception("No se pudo ejecutar el conversor de documentos")
            raise ErrorConversionDocumento("No se pudo generar el PDF con el formato original. Comuníquese con TI.") from error
        destino = carpeta / "documento.pdf"
        if codigo != 0 or not destino.is_file():
            logger.error("Writer no generó el PDF: código=%s", codigo)
            raise ErrorConversionDocumento("No se pudo generar el PDF con el formato original. Revise el documento o comuníquese con TI.")
        resultado = destino.read_bytes()
        try:
            with fitz.open(stream=resultado, filetype="pdf") as pdf:
                if pdf.page_count < 1 or pdf.page_count > 250 or pdf.needs_pass:
                    raise ValueError("Número de páginas o protección no admitidos")
        except (RuntimeError, ValueError) as error:
            raise ErrorConversionDocumento("El documento generado no es un PDF válido o supera las 250 páginas.") from error
        return resultado


def convertir_docx_a_pdf(raw: bytes) -> bytes:
    ejecutable = ejecutable_libreoffice()
    timeout = max(15, min(int(cfg().docx_pdf_timeout_seconds), 300))
    return _convertir(raw, str(ejecutable), timeout, ejecutable.stat().st_mtime_ns)
