"""Serialización OPC localizada para las versiones fijadas de python-docx/docxtpl.

Mantiene todos los miembros y sus bytes. Reduce el nivel de compresión ZIP,
sin modificar fuentes, imágenes, XML ni el estado global de las bibliotecas.
"""
from io import BytesIO
from copy import deepcopy
from functools import lru_cache
from threading import RLock
from zipfile import ZIP_DEFLATED, ZipFile

from docx.document import Document
from docx import Document as abrir_documento
from docx.opc.pkgwriter import PackageWriter
from docxtpl import DocxTemplate

_parse_lock = RLock()


@lru_cache(maxsize=4)
def _plantilla_publica(raw: bytes) -> Document:
    return abrir_documento(BytesIO(raw))


def clonar_plantilla_publica(raw: bytes) -> Document:
    """Solo para bytes de plantillas institucionales, nunca documentos de usuarios."""
    with _parse_lock:
        return deepcopy(_plantilla_publica(raw))


class _Writer:
    def __init__(self, target: BytesIO):
        self.archive = ZipFile(target, 'w', compression=ZIP_DEFLATED, compresslevel=1)

    def write(self, uri, blob: bytes) -> None:
        self.archive.writestr(uri.membername, blob)

    def close(self) -> None:
        self.archive.close()


def guardar_documento(document: Document, target: BytesIO) -> None:
    package = document.part.package
    parts = package.parts
    for part in parts:
        part.before_marshal()
    writer = _Writer(target)
    try:
        # API interna acotada a este adaptador y cubierta por equivalencia ZIP.
        PackageWriter._write_content_types_stream(writer, parts)
        PackageWriter._write_pkg_rels(writer, package.rels)
        PackageWriter._write_parts(writer, parts)
    finally:
        writer.close()


def guardar_plantilla(template: DocxTemplate, target: BytesIO) -> None:
    template.pre_processing()
    guardar_documento(template.docx, target)
    template.post_processing(target)
    template.is_saved = True
