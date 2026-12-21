"""Jerarquía del autor, numeración coherente y vista Vue sin perder contenido."""
from collections import Counter
from io import BytesIO
import re
from zipfile import ZipFile

from docx import Document
from docx.oxml.ns import qn
from docxtpl import DocxTemplate
from lxml import etree
import pytest

from app.services import plantillas_tecnicas as pt
from app.services.tdr.template_headings import nivel_encabezado, niveles_estilo
from scripts.normalizar_niveles_plantillas import LIST_NAME, normalizar_copia


def _niveles(raw):
    doc = Document(BytesIO(raw))
    styles = niveles_estilo(doc.styles.element)
    return Counter(level for p in doc.element.body.iter(qn('w:p'))
                   if (level := nivel_encabezado(p, styles)) is not None)


@pytest.mark.parametrize('tipo', ['TDR', 'EETT'])
def test_normalizacion_conserva_texto_niveles_y_partes_institucionales(tipo):
    original = pt.ruta_plantilla(tipo).read_bytes()
    corrected = normalizar_copia(original, tipo)
    assert _niveles(original) == _niveles(corrected)
    with ZipFile(BytesIO(original)) as source, ZipFile(BytesIO(corrected)) as target:
        assert source.namelist() == target.namelist()
        for name in source.namelist():
            if name not in {'word/document.xml', 'word/numbering.xml'}:
                assert source.read(name) == target.read(name), name
        before = etree.fromstring(source.read('word/document.xml'))
        after = etree.fromstring(target.read('word/document.xml'))
        texts = lambda root: ''.join(n.text or '' for n in root.iter(qn('w:t')))
        assert texts(before).replace('grado academico_personalc', 'grado_academico_personalc') == texts(after)
        before_body = [p.find('w:pPr/w:numPr', p.nsmap) for p in before.iter(qn('w:p'))
                       if nivel_encabezado(p, {}) is None]
        after_body = [p.find('w:pPr/w:numPr', p.nsmap) for p in after.iter(qn('w:p'))
                      if nivel_encabezado(p, {}) is None]
        serialize = lambda values: [etree.tostring(n) if n is not None else None for n in values]
        assert serialize(before_body) == serialize(after_body)
    assert normalizar_copia(corrected, tipo) == corrected
    assert pt.ruta_plantilla(tipo).read_bytes() == original


@pytest.mark.parametrize('tipo', ['TDR', 'EETT'])
def test_titulos_numerados_siguen_el_esquema_en_una_lista_independiente(tipo):
    doc = Document(pt.ruta_plantilla(tipo))
    styles = niveles_estilo(doc.styles.element)
    identifiers = set()
    for p in doc.element.body.iter(qn('w:p')):
        level = nivel_encabezado(p, styles)
        num = p.find('w:pPr/w:numPr', p.nsmap)
        if level is not None and num is not None and num.find(qn('w:numId')).get(qn('w:val')) != '0':
            assert int(num.find(qn('w:ilvl')).get(qn('w:val'))) == level - 1
            identifiers.add(num.find(qn('w:numId')).get(qn('w:val')))
    assert len(identifiers) == 1
    root = doc.part.numbering_part.element
    number = root.find(f"w:num[@w:numId='{next(iter(identifiers))}']", root.nsmap)
    abstract_id = number.find(qn('w:abstractNumId')).get(qn('w:val'))
    abstract = root.find(f"w:abstractNum[@w:abstractNumId='{abstract_id}']", root.nsmap)
    assert abstract.find(qn('w:name')).get(qn('w:val')) == LIST_NAME
    assert len(abstract.findall(qn('w:lvl'))) == 3
    levels = abstract.findall(qn('w:lvl'))
    assert levels[0].find(qn('w:numFmt')).get(qn('w:val')) == 'upperRoman'
    for level in levels[1:]:
        assert level.find(qn('w:numFmt')).get(qn('w:val')) == 'decimal'
        assert level.find(qn('w:isLgl')) is not None


@pytest.mark.parametrize('tipo', ['TDR', 'EETT'])
def test_render_y_vista_preservan_los_tres_niveles(tipo):
    source = pt.ruta_plantilla(tipo).read_bytes()
    raw = pt.generar_docx({'tipo': tipo, 'grado_academico_personalc': 'Grado QA conservado'}, borrador=True)
    assert _niveles(source) == _niveles(raw)
    lines = [line for group in pt.vista_editor_por_seccion(tipo).values() for line in group]
    levels = {len(match[1]) for line in lines if (match := re.match(r'^(#{1,3}) ', line))}
    assert levels == {1, 2, 3}
    if tipo == 'TDR':
        doc = Document(BytesIO(raw))
        assert 'Grado QA conservado' in ''.join(n.text or '' for n in doc.element.body.iter(qn('w:t')))
        variables = DocxTemplate(str(pt.ruta_plantilla(tipo))).get_undeclared_template_variables()
        assert 'grado_academico_personalc' in variables


def test_estilos_heredados_y_nivel_directo_tienen_prioridad_sobre_listas():
    ns = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    root = etree.fromstring(f'''<w:styles xmlns:w="{ns}">
      <w:style w:styleId="Base"><w:pPr><w:outlineLvl w:val="1"/></w:pPr></w:style>
      <w:style w:styleId="Child"><w:basedOn w:val="Base"/></w:style></w:styles>''')
    styles = niveles_estilo(root)
    p = etree.fromstring(f'''<w:p xmlns:w="{ns}"><w:pPr><w:pStyle w:val="Child"/>
      <w:numPr><w:ilvl w:val="0"/></w:numPr></w:pPr></w:p>''')
    assert nivel_encabezado(p, styles) == 2
    outline = etree.SubElement(p.find(qn('w:pPr')), qn('w:outlineLvl'), {qn('w:val'): '2'})
    assert nivel_encabezado(p, styles) == 3
    outline.set(qn('w:val'), '9')
    assert nivel_encabezado(p, styles) is None


@pytest.mark.parametrize('level', [1, 2, 3])
def test_extractor_distingue_cada_nivel_de_una_lista(level):
    ns = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    p = etree.fromstring(f'''<w:p xmlns:w="{ns}"><w:pPr><w:outlineLvl w:val="{level - 1}"/>
      <w:numPr><w:ilvl w:val="0"/></w:numPr></w:pPr></w:p>''')
    assert pt._linea_vista_editor(p, 'Titulo de prueba', 'consideraciones') == '#' * level + ' Titulo de prueba'
