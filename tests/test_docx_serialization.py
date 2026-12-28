from io import BytesIO
from zipfile import ZipFile
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
import time

from docx import Document
import pytest

from app.integrations.docx_serialization import guardar_documento, clonar_plantilla_publica
from app.services import plantillas_tecnicas as pt
from app.services.tdr import docx_builder, word_layout_checks


@pytest.mark.parametrize('tipo', ['TDR', 'EETT'])
def test_serializacion_conserva_todos_los_miembros_y_contenido(tipo):
    doc = Document(pt.ruta_plantilla(tipo))
    doc.add_paragraph('Texto sintético con negrita').runs[0].bold = True
    standard, optimized = BytesIO(), BytesIO()
    doc.save(standard)
    guardar_documento(doc, optimized)
    with ZipFile(standard) as before, ZipFile(optimized) as after:
        assert set(before.namelist()) == set(after.namelist())
        for name in before.namelist():
            assert before.read(name) == after.read(name), name
    assert Document(optimized).paragraphs[-1].text == 'Texto sintético con negrita'


def test_comprobacion_layout_no_cachea_bytes(monkeypatch):
    calls = []
    monkeypatch.setattr(word_layout_checks, '_checked', OrderedDict())
    monkeypatch.setattr(word_layout_checks, 'corregir_copia', lambda raw: calls.append(1) or raw)
    assert word_layout_checks.compatible(b'contenido sintetico', 'hash-sintetico')
    assert word_layout_checks.compatible(b'contenido sintetico', 'hash-sintetico')
    assert len(calls) == 1
    assert list(word_layout_checks._checked.values()) == [None]


def test_plantilla_preparada_devuelve_buffers_independientes():
    first = pt._plantilla_para_render('TDR')
    expected = first.getvalue()
    first.write(b'cambio local sintetico')
    assert pt._plantilla_para_render('TDR').getvalue() == expected


def test_textos_dinamicos_de_plantilla_se_generan_en_negro():
    contexto = docx_builder._preparar_contexto({
        'denominacion': 'Texto sintético',
        'objetivo': 'Objetivo sintético',
    })
    assert contexto['denominacion'] == 'Texto sintético'
    assert 'w:color w:val="000000"' in contexto['objetivo'].xml
    doc = Document()
    run = doc.add_paragraph(contexto['denominacion']).runs[0]
    from docx.shared import RGBColor
    run.font.color.rgb = RGBColor(0, 0, 255)
    docx_builder._aplicar_formatos_parrafo(doc)
    assert str(run.font.color.rgb) == '000000'


def test_clones_no_comparten_documento_ni_relaciones():
    raw = pt._plantilla_para_render('TDR').getvalue()
    first, second = clonar_plantilla_publica(raw), clonar_plantilla_publica(raw)
    first.add_paragraph('Texto exclusivo del primer usuario sintético')
    assert 'Texto exclusivo' not in '\n'.join(p.text for p in second.paragraphs)
    assert first.part.package is not second.part.package
    assert first.part.rels is not second.part.rels


def test_25_generaciones_esperan_y_no_superan_dos_plazas():
    from app.services.tdr.render_capacity import limitar_generacion
    lock = Lock()
    active, peak = 0, 0

    @limitar_generacion
    def work(index):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        try:
            time.sleep(.01)
            return index
        finally:
            with lock:
                active -= 1

    with ThreadPoolExecutor(max_workers=25) as pool:
        assert list(pool.map(work, range(25))) == list(range(25))
    assert peak == 2


def test_plantilla_preparada_se_invalida_al_reemplazar_archivo(tmp_path, monkeypatch):
    path = tmp_path / 'plantilla.docx'
    original = pt.ruta_plantilla('TDR')
    doc = Document(original)
    doc.save(path)
    monkeypatch.setattr(pt, 'ruta_plantilla', lambda tipo: path)
    first = pt._plantilla_para_render('TDR').getvalue()
    doc.add_paragraph('Párrafo sintético de plantilla nueva')
    doc.save(path)
    second = pt._plantilla_para_render('TDR').getvalue()
    assert first != second
    assert Document(BytesIO(second)).paragraphs[-1].text == 'Párrafo sintético de plantilla nueva'
