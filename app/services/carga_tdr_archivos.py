"""Validación compartida del PDF antes de persistirlo."""
from pathlib import Path
import fitz
from fastapi import UploadFile
from app.config import cfg
from app.services import firma_digital

def leer_pdf(file: UploadFile) -> bytes:
    """Comprueba que el archivo sea un PDF dentro del límite de tamaño y
    devuelve su contenido. Son las mismas reglas que aplica `save_pdf` al
    guardar, pero antes y con un mensaje que dice qué hacer: la usan la carga
    y la validación previa al elegir cada archivo (`validar_archivo`)."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise ValueError("Solo se permiten archivos PDF. Elija el documento en formato PDF.")
    file.file.seek(0)
    limite = cfg().max_pdf_mb * 1024 * 1024
    # Mantener la cabecera completa incluso cuando el límite configurado es cero.
    raw = file.file.read(max(4, limite + 1))
    file.file.seek(0)
    if not raw.startswith(b"%PDF"):
        raise ValueError(
            "El archivo no es un PDF válido (puede estar dañado o ser otro formato "
            "renombrado). Vuelva a exportarlo a PDF y elíjalo de nuevo."
        )
    if len(raw) > limite:
        raise ValueError(
            f"El PDF pesa {len(raw) / (1024 * 1024):.1f} MB y el máximo es "
            f"{cfg().max_pdf_mb} MB. Redúzcalo (p. ej. escaneando a menor resolución) "
            "y elíjalo de nuevo."
        )
    # `save_pdf` abre el PDF para contar sus páginas: uno dañado fallaría
    # recién al guardar (con un error genérico), por eso se prueba aquí.
    try:
        fitz.open(stream=raw, filetype="pdf").close()
    except Exception:
        raise ValueError(
            "El PDF está dañado y no se puede abrir. Vuelva a generarlo o exportarlo "
            "a PDF y elíjalo de nuevo."
        ) from None
    return raw


def validar_sin_firma(file: UploadFile, contenido: bytes | None = None) -> dict:
    """Revisa el PDF antes de guardarlo y devuelve el análisis de firma.

    El TDR se carga SIN FIRMAR: se firma en el aplicativo cuando ya está
    validado. Rechaza (ValueError) los archivos que no son PDF o superan el
    límite y cualquier PDF que ya tenga firma digital. También rechaza los
    archivos cuya ausencia de firmas no se pueda comprobar.
    """
    raw = contenido if contenido is not None else leer_pdf(file)

    analisis = firma_digital.validar_pdf(raw, file.filename)
    if analisis["estado"] != "SIN_FIRMA":
        if analisis["estado"] == "NO_VERIFICABLE":
            raise ValueError(
                "No se pudo comprobar que el TDR/EETT esté sin firmar. "
                "Exporte nuevamente el PDF sin firmas digitales e inténtelo de nuevo."
            )
        raise ValueError(
            "No se puede registrar un TDR/EETT que ya contiene firmas digitales. "
            "Suba el PDF sin firmar; se firmará en el aplicativo después de la validación."
        )
    return analisis



def borrar_nuevo(ruta: str) -> None:
    archivo = Path(ruta).resolve()
    if not archivo.is_relative_to(cfg().upload_dir.resolve()):
        raise ValueError("La ruta del archivo está fuera de la carpeta de cargas.")
    archivo.unlink(missing_ok=True)
