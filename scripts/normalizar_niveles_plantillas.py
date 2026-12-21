"""Alinea listas de títulos a los tres niveles definidos por el autor del Word."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import argparse
import sys
from zipfile import ZipFile

from lxml import etree
from lxml.etree import _Element
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.services.tdr.template_headings import nivel_encabezado, niveles_estilo
from scripts.normalizar_plantillas_nuevas import normalize_paragraph

LIST_NAME = 'CMTemplateHierarchy3'


def _value(parent: _Element, tag: str, value: str | int) -> _Element:
    node = parent.find(qn('w:' + tag))
    if node is None:
        node = etree.SubElement(parent, qn('w:' + tag))
    node.set(qn('w:val'), str(value))
    return node


def _configurar_niveles(abstract: _Element) -> None:
    for level, node in enumerate(abstract.findall(qn('w:lvl'))):
        for child in list(node):
            if child.tag in {qn('w:pStyle'), qn('w:lvlRestart'), qn('w:isLgl')}:
                node.remove(child)
        _value(node, 'start', 1)
        _value(node, 'numFmt', 'upperRoman' if level == 0 else 'decimal')
        _value(node, 'lvlText', '.'.join('%' + str(i + 1) for i in range(level + 1)) + ('.' if level == 0 else ''))
        if level:
            restart = etree.Element(qn('w:lvlRestart'), {qn('w:val'): str(level)})
            node.insert(2, restart)
            node.insert(3, etree.Element(qn('w:isLgl')))


def _lista_titulos(numbering: _Element, original_id: str) -> str:
    for abstract in numbering.findall(qn('w:abstractNum')):
        name = abstract.find(qn('w:name'))
        if name is not None and name.get(qn('w:val')) == LIST_NAME:
            for number in numbering.findall(qn('w:num')):
                if number.find(qn('w:abstractNumId')).get(qn('w:val')) == abstract.get(qn('w:abstractNumId')):
                    _configurar_niveles(abstract)
                    return number.get(qn('w:numId'))
    original = numbering.find(f"w:num[@w:numId='{original_id}']", numbering.nsmap)
    reference = original.find(qn('w:abstractNumId')).get(qn('w:val'))
    source = numbering.find(f"w:abstractNum[@w:abstractNumId='{reference}']", numbering.nsmap)
    abstract_id = max(int(x.get(qn('w:abstractNumId'))) for x in numbering.findall(qn('w:abstractNum'))) + 1
    abstract = etree.Element(qn('w:abstractNum'), {qn('w:abstractNumId'): str(abstract_id)})
    _value(abstract, 'multiLevelType', 'multilevel')
    _value(abstract, 'name', LIST_NAME)
    for level in range(3):
        old_level = source.find(f"w:lvl[@w:ilvl='{level}']", source.nsmap)
        node = deepcopy(old_level) if old_level is not None else etree.Element(qn('w:lvl'))
        node.set(qn('w:ilvl'), str(level))
        abstract.append(node)
    _configurar_niveles(abstract)
    numbering.find(qn('w:num')).addprevious(abstract)
    number_id = max(int(x.get(qn('w:numId'))) for x in numbering.findall(qn('w:num'))) + 1
    number = etree.SubElement(numbering, qn('w:num'), {qn('w:numId'): str(number_id)})
    _value(number, 'abstractNumId', abstract_id)
    return str(number_id)


def normalizar_copia(raw: bytes, tipo: str) -> bytes:
    with ZipFile(BytesIO(raw)) as source:
        document = etree.fromstring(source.read('word/document.xml'))
        numbering = etree.fromstring(source.read('word/numbering.xml'))
        styles = niveles_estilo(etree.fromstring(source.read('word/styles.xml')))
        headings = [(p, nivel_encabezado(p, styles)) for p in document.iter(qn('w:p'))]
        numbered = [(p, level) for p, level in headings if level is not None
                    and (number := p.find('w:pPr/w:numPr/w:numId', p.nsmap)) is not None
                    and number.get(qn('w:val')) != '0']
        if not numbered:
            raise ValueError('La plantilla no contiene títulos numerados para alinear.')
        first = numbered[0][0].find('w:pPr/w:numPr/w:numId', document.nsmap)
        number_id = _lista_titulos(numbering, first.get(qn('w:val')))
        for paragraph, level in numbered:
            props = paragraph.find('w:pPr/w:numPr', paragraph.nsmap)
            ilvl = props.find(qn('w:ilvl'))
            if ilvl is None:
                ilvl = etree.Element(qn('w:ilvl'))
                props.insert(0, ilvl)
            ilvl.set(qn('w:val'), str(level - 1))
            props.find(qn('w:numId')).set(qn('w:val'), number_id)
        for paragraph, _ in headings:
            text = ''.join(n.text or '' for n in paragraph.iter(qn('w:t')))
            if tipo == 'TDR' and 'grado academico_personalc' in text:
                normalize_paragraph(paragraph, tipo)
                for node in paragraph.iter(qn('w:t')):
                    if node.text == '':
                        node.text = None
        replacements = {'word/document.xml': document, 'word/numbering.xml': numbering}
        output = BytesIO()
        with ZipFile(output, 'w') as target:
            target.comment = source.comment
            for item in source.infolist():
                data = source.read(item.filename)
                if item.filename in replacements:
                    data = etree.tostring(replacements[item.filename], encoding='UTF-8', xml_declaration=True, standalone=True)
                target.writestr(item, data)
        return output.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='Guardar las correcciones comprobadas.')
    args = parser.parse_args()
    for tipo, name in (('TDR', 'plantilla_servicios.docx'), ('EETT', 'plantilla_bienes.docx')):
        path = ROOT / 'app/assets/tdr_templates' / name
        original = path.read_bytes()
        corrected = normalizar_copia(original, tipo)
        if args.apply and corrected != original:
            if path.read_bytes() != original:
                raise RuntimeError('La plantilla cambió durante la corrección; no se sobrescribe.')
            temporary = path.with_suffix('.niveles.tmp')
            temporary.write_bytes(corrected)
            temporary.replace(path)
        print(tipo, 'actualizada' if args.apply else 'simulación', 'cambios=' + str(corrected != original))


if __name__ == '__main__':
    main()
