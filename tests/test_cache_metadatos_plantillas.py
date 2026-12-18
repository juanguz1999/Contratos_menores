from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from app.services.tdr.template_metadata_cache import metadatos_plantilla


def test_reutiliza_metadatos_y_aisla_mutaciones(tmp_path):
    from app.services import plantillas_tecnicas as pt
    path = tmp_path / 'plantilla.docx'
    path.write_bytes(b'plantilla sintetica')
    calls = []

    @metadatos_plantilla
    def metadata(tipo):
        calls.append(tipo)
        return {'columnas': ['QA']}

    with patch.object(pt, 'ruta_plantilla', return_value=path):
        first = metadata('TDR')
        first['columnas'].append('cambio local')
        assert metadata('TDR') == {'columnas': ['QA']}
        assert len(calls) == 1
        path.write_bytes(b'plantilla sintetica reemplazada')
        metadata('TDR')
        assert len(calls) == 2


def test_25_consultas_no_reconstruyen_25_veces(tmp_path):
    from app.services import plantillas_tecnicas as pt
    path = tmp_path / 'plantilla.docx'
    path.write_bytes(b'QA')
    calls = []

    @metadatos_plantilla
    def metadata(tipo):
        calls.append(tipo)
        return ['QA']

    with patch.object(pt, 'ruta_plantilla', return_value=path), ThreadPoolExecutor(max_workers=25) as executor:
        assert list(executor.map(metadata, ['TDR'] * 25)) == [['QA']] * 25
    assert len(calls) == 1


def test_invalida_si_cambia_esquema(tmp_path, monkeypatch):
    from app.services import plantillas_tecnicas as pt
    path = tmp_path / 'plantilla.docx'
    path.write_bytes(b'QA')
    calls = []

    @metadatos_plantilla
    def metadata(tipo):
        calls.append(tipo)
        return []

    with patch.object(pt, 'ruta_plantilla', return_value=path):
        metadata('TDR')
        monkeypatch.setattr(pt, 'SECCIONES', {'TDR': ()})
        metadata('TDR')
    assert len(calls) == 2
