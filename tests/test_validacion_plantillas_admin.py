"""La prevalidación inspecciona paquetes y campos, sin ejecutar código ni publicar."""
from io import BytesIO
from zipfile import ZipFile

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
import fitz
import pytest

from app.integrations.validar_plantilla_docx import inspeccionar
from app.services.plantillas_admin import _contar
from app.services import plantillas_tecnicas as pt
from app.services.docx_pdf import convertir_docx_a_pdf


def documento(extra=''):
    doc = Document()
    for level in (1, 2, 3):
        doc.add_heading(f'Encabezado {level}', level=level)
    doc.add_paragraph('{{denominacion}} {{area_usuaria}} ' + extra)
    output = BytesIO()
    doc.save(output)
    return output.getvalue()


@pytest.mark.parametrize('content', ['{{desconocido}}', '{{denominacion.__class__}}', '{% for x in datos %}', '{{denominacion', '{{\ncycler.__init__\n}}'])
def test_rechaza_marcadores_desconocidos_codigo_y_sintaxis_incompleta(content):
    with pytest.raises(ValueError):
        inspeccionar(documento(content), {'denominacion', 'area_usuaria'}, _contar)


def test_rechaza_macro_sin_publicar_paquete():
    raw = documento()
    output = BytesIO()
    with ZipFile(BytesIO(raw)) as source, ZipFile(output, 'w') as target:
        for item in source.infolist():
            target.writestr(item, source.read(item.filename))
        target.writestr('word/vbaProject.bin', b'fake-test-macro')
    with pytest.raises(ValueError, match='macros'):
        inspeccionar(output.getvalue(), {'denominacion', 'area_usuaria'}, _contar)


def test_rechaza_marcador_oculto_en_propiedades_xml():
    doc = Document(BytesIO(documento()))
    doc.paragraphs[-1]._p.set('data-qa', '{{unknown}}')
    output = BytesIO()
    doc.save(output)
    with pytest.raises(ValueError, match='propiedades XML'):
        inspeccionar(output.getvalue(), {'denominacion', 'area_usuaria'}, _contar)


def test_detecta_niveles_y_no_acepta_salto_de_uno_a_tres():
    valid = inspeccionar(documento(), {'denominacion', 'area_usuaria'}, _contar)
    assert valid.niveles == (1, 1, 1)
    doc = Document(BytesIO(documento()))
    p = doc.paragraphs[1]._p
    p.getparent().remove(p)
    output = BytesIO()
    doc.save(output)
    with pytest.raises(ValueError, match='saltan'):
        inspeccionar(output.getvalue(), {'denominacion', 'area_usuaria'}, _contar)


@pytest.mark.parametrize('tipo', ['TDR', 'EETT'])
def test_pdf_real_de_prevalidacion_conserva_documento_institucional(tipo):
    raw = pt.ruta_plantilla(tipo).read_bytes()
    inspected = inspeccionar(raw, pt.variables_plantilla(tipo), _contar)
    pdf = convertir_docx_a_pdf(inspected.ejemplo)
    with fitz.open(stream=pdf, filetype='pdf') as doc:
        assert doc.page_count >= 1
        text = ' '.join(page.get_text() for page in doc)
    assert 'FINALIDAD' in text.upper()
    assert '{{' not in text
