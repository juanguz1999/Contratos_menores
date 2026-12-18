"""Las listas editables usan numeración Word y las notas de elaboración no se publican."""
from io import BytesIO

import pytest
from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

from app.services import plantillas_tecnicas as pt


@pytest.mark.parametrize('tipo', ['TDR', 'EETT'])
def test_cada_vista_contiene_solo_los_encabezados_de_su_apartado(tipo):
    sections = pt.vista_editor_por_seccion(tipo)
    norms = ' '.join(sections['normas'])
    assert 'SEGUROS' not in norms
    assert 'ACONDICIONAMIENTO, MONTAJE O INSTALACIÓN' not in norms
    if tipo == 'TDR':
        assert 'PRESTACIONES ACCESORIAS' not in ' '.join(sections['seguros'])
        assert sections['accesorias'][0] == '## Prestaciones accesorias a la prestación principal'
    else:
        assert 'GARANTÍA COMERCIAL' not in ' '.join(sections['instalacion'])
        assert 'MUESTRAS' not in ' '.join(sections['garantia'])


def test_subtitulos_del_alcance_no_se_interpretan_como_vinetas():
    original = pt.ruta_plantilla('TDR').read_bytes()
    lines = pt.vista_editor_por_seccion('TDR')['alcance']
    for title in ['Actividades', 'Plan de trabajo', 'Información disponible']:
        assert f'## {title}' in lines
        assert not any(line.startswith(('* ', '- ')) and title in line for line in lines)
    assert pt.ruta_plantilla('TDR').read_bytes() == original


@pytest.mark.parametrize('tipo', ['TDR', 'EETT'])
def test_vista_previa_omite_notas_editoriales_y_conserva_listas_reales(tipo):
    sections = pt.vista_editor_por_seccion(tipo)
    assert 'eliminar este numeral' not in ' '.join(line for lines in sections.values() for line in lines)
    assert any(line.startswith('- ') for line in sections['pago'])


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_listas_son_nativas_y_reinician_sin_cambiar_clausulas(tipo):
    data = {"tipo": tipo, "objetivo": "[[p:a=left]]1. Primero **destacado**\n[[p:a=left]]2. Segundo\n[[p:a=left]]Separador\n[[p:a=left]]1. Reinicio\n[[p:a=left]]• Viñeta\n[[p:a=left]]- Guion"}
    doc = Document(BytesIO(pt.generar_docx(data, borrador=True)))
    paragraphs = [Paragraph(p, doc) for p in doc.element.body.iter(qn("w:p"))]
    listed = [p for p in paragraphs if p.text in ("Primero destacado", "Segundo", "Reinicio", "Viñeta", "Guion")]
    assert len(listed) == 5
    assert all(p._p.pPr.numPr is not None for p in listed)
    assert listed[0]._p.pPr.numPr.numId.val == listed[1]._p.pPr.numPr.numId.val
    assert listed[0]._p.pPr.numPr.numId.val != listed[2]._p.pPr.numPr.numId.val
    assert [r.text for r in listed[0].runs if r.bold] == ["destacado"]


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_notas_editoriales_no_salen_y_plantilla_no_se_modifica(tipo):
    path = pt.ruta_plantilla(tipo)
    original = path.read_bytes()
    doc = Document(BytesIO(pt.generar_docx({"tipo": tipo, "objetivo": "Texto del usuario"}, borrador=True)))
    text = " ".join(t.text or "" for t in doc.element.body.iter(qn("w:t")))
    assert "eliminar este numeral" not in text
    assert "Texto del usuario" in text
    assert "obligaciones de confidencialidad" in text
    assert path.read_bytes() == original


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_sublista_conserva_sangria_y_numeracion_del_nivel_superior(tipo):
    data = {"tipo": tipo, "objetivo": "[[p:a=left;l=n;d=0;n=1]]1. Principal\n[[p:a=left;l=b;d=1]]• Detalle\n[[p:a=left;l=n;d=0;n=2]]2. Continuación"}
    doc = Document(BytesIO(pt.generar_docx(data, borrador=True)))
    listed = {p.text: p for p in (Paragraph(node, doc) for node in doc.element.body.iter(qn("w:p")))
              if p.text in {"Principal", "Detalle", "Continuación"} and p._p.pPr is not None and p._p.pPr.numPr is not None}
    assert len(listed) == 3
    assert listed["Detalle"].paragraph_format.left_indent > listed["Principal"].paragraph_format.left_indent
    assert listed["Principal"]._p.pPr.numPr.numId.val == listed["Continuación"]._p.pPr.numPr.numId.val
