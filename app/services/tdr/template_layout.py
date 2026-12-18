"""Compatibilidad del flujo de la plantilla institucional en Word y ONLYOFFICE."""
from io import BytesIO
from copy import deepcopy
import unicodedata

from docx import Document
from docx.document import Document as WordDocument
from docx.oxml.ns import qn
from app.integrations.docx_serialization import guardar_documento


def restaurar_grids(reference: WordDocument, target: WordDocument) -> None:
    """docxtpl puede ampliar el grid al contar celdas de tablas anidadas."""
    restaurar_grids_xml(reference.element.body, target)


def restaurar_grids_xml(reference, target: WordDocument) -> None:
    """Usa el XML original ya leído, sin volver a cargar fuentes e imágenes."""
    for source, destination in zip(reference.iter(qn("w:tbl")), target.element.body.iter(qn("w:tbl"))):
        original, rendered = source.find(qn("w:tblGrid")), destination.find(qn("w:tblGrid"))
        if original is not None and rendered is not None:
            destination.replace(rendered, deepcopy(original))


def _cuadro_general(table) -> bool:
    text = " ".join(node.text or "" for node in table.iter(qn("w:t")))
    text = "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c))
    text = " ".join(text.split())
    return "area usuaria" in text and "denominacion" in text and "actividad del poi" in text


def _numero_vacio(paragraph) -> bool:
    if any(node.text and node.text.strip() for node in paragraph.iter(qn("w:t"))):
        return False
    if any(node.tag in {qn("w:drawing"), qn("w:pict"), qn("w:object"), qn("w:sectPr")} for node in paragraph.iter()):
        return False
    properties = paragraph.find(qn("w:pPr"))
    return properties is not None and properties.find(qn("w:numPr")) is not None


def _oculto(paragraph) -> bool:
    properties = paragraph.find(qn("w:pPr"))
    hidden = properties.find("w:rPr/w:vanish", paragraph.nsmap)
    return hidden is not None and hidden.get(qn("w:val"), "1") not in {"0", "false", "off"}


def normalizar_disposicion(document: WordDocument) -> bool:
    """Mantiene texto, estilos, encabezados y tablas; corrige dos defectos heredados."""
    changed = False
    from app.services.tdr.template_numbering import conservar_contadores
    conservar_contadores(document, _numero_vacio)
    first = document.element.body.find(qn("w:tbl"))
    if first is not None and _cuadro_general(first):
        floating = first.find("w:tblPr/w:tblpPr", first.nsmap)
        if floating is not None:
            floating.getparent().remove(floating)
            changed = True
    for paragraph in list(document.element.body.iter(qn("w:p"))):
        if not _numero_vacio(paragraph):
            continue
        parent = paragraph.getparent()
        if not _oculto(paragraph) or (parent.tag == qn("w:tc") and len(parent.findall(qn("w:p"))) == 1):
            properties = paragraph.find(qn("w:pPr"))
            properties.remove(properties.find(qn("w:numPr")))
        else:
            parent.remove(paragraph)
        changed = True
    return changed


def corregir_copia(raw: bytes) -> bytes:
    """Devuelve la misma copia si ya es compatible, sin tocar el archivo conservado."""
    document = Document(BytesIO(raw))
    if not normalizar_disposicion(document):
        return raw
    buffer = BytesIO()
    guardar_documento(document, buffer)
    return buffer.getvalue()
