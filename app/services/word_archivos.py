"""Integridad y almacenamiento de Word editado sin regenerar su contenido."""
from dataclasses import asdict, dataclass
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from zipfile import BadZipFile, ZipFile
import hashlib

from lxml import etree

from app.config import cfg
from app.domain.word_editable import ErrorWord, comprobar_campos, huella_campos
from app.services import plantillas_tecnicas as pt
from app.services.storage_paths import carpeta_tdr


@dataclass(frozen=True)
class WordGuardado:
    archivo: str
    sha256: str
    campos: str
    claves: tuple[str, ...] = ()


def campos_documento(tipo: str) -> set[str]:
    return set(pt.CLAVES_POR_TIPO[tipo]) | {"tipo"}


def huella(datos: dict) -> str:
    return huella_campos(datos, campos_documento(datos["tipo"]))


def validar_docx(raw: bytes) -> None:
    if not raw or len(raw) > 25 * 1024 * 1024:
        raise ErrorWord("El Word está vacío o supera los 25 MB.", 422)
    try:
        with ZipFile(BytesIO(raw)) as package:
            entries = package.infolist()
            if len(entries) > 2500 or sum(entry.file_size for entry in entries) > 100 * 1024 * 1024:
                raise ValueError("Paquete excesivo")
            names = set(package.namelist())
            if any("vbaproject" in name.lower() or name.lower().startswith("word/embeddings/") for name in names):
                raise ValueError("Contenido activo no permitido")
            if not {"[Content_Types].xml", "word/document.xml"} <= names:
                raise ValueError("No es un DOCX")
            parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
            root = etree.fromstring(package.read("word/document.xml"), parser)
            if root.tag != "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}document":
                raise ValueError("Documento no válido")
            if root.getroottree().docinfo.doctype:
                raise ValueError("DTD no permitida")
    except (BadZipFile, etree.XMLSyntaxError, ValueError, RuntimeError, KeyError):
        raise ErrorWord("El archivo guardado no es un Word válido o contiene elementos no admitidos.", 422) from None


def leer_seguro(archivo: str, sha256: str) -> bytes:
    root = cfg().upload_dir.resolve()
    path = Path(archivo).resolve()
    if not path.is_relative_to(root) or path.suffix.lower() != ".docx" or not path.is_file():
        raise ErrorWord("No se encontró la copia Word conservada. No se regeneró para evitar perder cambios.")
    if path.stat().st_size > 25 * 1024 * 1024:
        raise ErrorWord("El Word conservado supera el tamaño permitido.")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha256:
        raise ErrorWord("La copia Word conservada no supera la comprobación de integridad.")
    return raw


def conservar(raw: bytes, tdr, datos: dict) -> WordGuardado:
    validar_docx(raw)
    folder = carpeta_tdr(tdr.codigo, tdr.fecha_creacion)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"word_editado_{uuid4().hex}.docx"
    path.write_bytes(raw)
    return WordGuardado(str(path), hashlib.sha256(raw).hexdigest(), huella(datos), tuple(sorted(campos_documento(datos["tipo"]))))


def borrar_no_confirmado(word: WordGuardado) -> None:
    path = Path(word.archivo).resolve()
    if path.is_relative_to(cfg().upload_dir.resolve()) and path.name.startswith("word_editado_"):
        path.unlink(missing_ok=True)


def manual(datos: dict) -> bytes | None:
    reference = datos.get("_word_manual")
    if reference is None:
        return None
    try:
        word = WordGuardado(**reference)
        return leer_seguro(word.archivo, word.sha256)
    except (TypeError, KeyError):
        raise ErrorWord("La referencia al Word editado no es válida.") from None


def preservar(antes: dict, datos: dict, *, descartar: bool = False) -> None:
    if not antes.get("_word_manual"):
        return
    if descartar:
        datos.pop("_word_manual", None)
        datos.pop("_docx_url", None)
        datos.pop("_docx_sha256", None)
        return
    reference = antes["_word_manual"]
    comprobar_campos(reference["campos"], datos, set(reference.get("claves") or campos_documento(datos["tipo"])))
    datos["_word_manual"] = antes["_word_manual"]


def aplicar_referencia(datos: dict, word: WordGuardado) -> None:
    datos["_word_manual"] = asdict(word)
    datos["_docx_url"] = word.archivo
    datos["_docx_sha256"] = word.sha256
