"""Inspección y renderizado aislado del DOCX candidato, sin tocar la vigente."""
from collections.abc import Callable
from dataclasses import dataclass
from io import BytesIO
import re
from zipfile import BadZipFile, ZipFile
from urllib.parse import urlsplit

from docxtpl import DocxTemplate
from jinja2 import StrictUndefined, TemplateError
from jinja2.sandbox import SandboxedEnvironment
from lxml import etree
from lxml.etree import _Element


@dataclass(frozen=True)
class PlantillaInspeccionada:
    marcadores: tuple[str, ...]
    niveles: tuple[int, int, int]
    ejemplo: bytes


def _paquete(raw: bytes) -> ZipFile:
    if not raw or len(raw) > 25 * 1024 * 1024:
        raise ValueError('Adjunte un DOCX de hasta 25 MB.')
    try:
        package = ZipFile(BytesIO(raw))
        entries = package.infolist()
        if len(entries) > 2500 or sum(e.file_size for e in entries) > 100 * 1024 * 1024:
            raise ValueError('El archivo expandido supera los límites permitidos.')
        if len({e.filename for e in entries}) != len(entries):
            raise ValueError('El DOCX contiene entradas duplicadas.')
        if not {'word/document.xml', 'word/styles.xml', '[Content_Types].xml'} <= set(package.namelist()):
            raise ValueError('No es una plantilla DOCX completa.')
        for name in package.namelist():
            if 'vbaproject' in name.lower() or name.lower().startswith(('word/embeddings/', 'word/activex/')):
                raise ValueError('La plantilla contiene macros u objetos incrustados no admitidos.')
        return package
    except BadZipFile:
        raise ValueError('El archivo no es un DOCX válido.') from None


def inspeccionar(raw: bytes, permitidos: set[str],
                 contar_niveles: Callable[[_Element, _Element], tuple[int, int, int]]) -> PlantillaInspeccionada:
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    try:
        with _paquete(raw) as package:
            for name in package.namelist():
                if not (name.endswith('.xml') or name.endswith('.rels')):
                    continue
                node = etree.fromstring(package.read(name), parser)
                if node.getroottree().docinfo.doctype or any(isinstance(n, etree._Entity) for n in node.iter()):
                    raise ValueError('La plantilla contiene declaraciones XML no admitidas.')
                if name.endswith('.rels'):
                    for relation in node:
                        if relation.get('TargetMode') != 'External':
                            continue
                        uri = urlsplit(relation.get('Target', ''))
                        if not relation.get('Type', '').endswith('/hyperlink') or uri.scheme not in {'https', 'http', 'mailto'}:
                            raise ValueError('La plantilla contiene recursos externos; incorpore imágenes y objetos dentro del DOCX.')
                if name.startswith('word/'):
                    for element in node.iter():
                        if any(any(token in value for token in ('{{', '{%', '{#')) for value in element.attrib.values()):
                            raise ValueError('Los marcadores deben estar en el texto, no en propiedades XML.')
                    instructions = ' '.join(node.xpath('//w:instrText/text()', namespaces=ns))
                    if re.search(r'\b(?:DDEAUTO|DDE|INCLUDETEXT|INCLUDEPICTURE|DATABASE|LINK)\b', instructions, re.I):
                        raise ValueError('La plantilla contiene campos que cargan datos o ejecutan acciones externas.')
                    if node.xpath('//w:altChunk|//w:object', namespaces=ns):
                        raise ValueError('La plantilla contiene objetos activos no admitidos.')
                    text = ''.join(node.itertext())
                    if '{%' in text or '{#' in text:
                        raise ValueError('No se admiten instrucciones de programación en la plantilla.')
                    for marker in re.findall(r'{{(.*?)}}', text, flags=re.S):
                        marker = re.sub(r'^r\s+', '', marker.strip())
                        if not marker.isidentifier() or marker not in permitidos:
                            raise ValueError('La plantilla contiene un marcador no reconocido. Use los nombres del catálogo disponible.')
            document = etree.fromstring(package.read('word/document.xml'), parser)
            levels = contar_niveles(document, etree.fromstring(package.read('word/styles.xml'), parser))
        doc = DocxTemplate(BytesIO(raw))
        markers = tuple(sorted(doc.get_undeclared_template_variables()))
        if set(markers) - permitidos:
            raise ValueError('La plantilla contiene marcadores no admitidos.')
        if not markers:
            raise ValueError('La plantilla debe conservar sus marcadores de campos.')
        doc.render({key: '' for key in markers}, jinja_env=SandboxedEnvironment(undefined=StrictUndefined), autoescape=True)
        output = BytesIO()
        doc.save(output)
        return PlantillaInspeccionada(markers, levels, output.getvalue())
    except (etree.XMLSyntaxError, KeyError, RuntimeError, TemplateError, BadZipFile) as error:
        raise ValueError('No se pudo interpretar la estructura del DOCX.') from error
