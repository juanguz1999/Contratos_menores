from base64 import b64decode
from unittest.mock import patch
import re

from app.integrations import logo_correo
from app.services import configuracion_correos as general, tipos_correo


def test_previsualizacion_incorpora_logo_local_sin_url_vacia_o_remota():
    html = general.previsualizar(general.PREDETERMINADA)
    logo = re.search(r'<img[^>]+src="([^"]+)"', html).group(1)
    assert logo.startswith('data:image/png;base64,')
    assert b64decode(logo.split(',', 1)[1]) == logo_correo.adjunto()['contenido']
    assert 'src=""' not in html
    assert '__LOGO_URL__' not in html
    assert '__LOGO_URL__' in general.PREDETERMINADA


def test_tipo_de_correo_tambien_incorpora_logo_y_conserva_asunto():
    subject, html = tipos_correo.previsualizar('tdr_nueva_version', general.PREDETERMINADA, '__ASUNTO__')
    assert 'Nueva versión de TDR/EETT' in subject
    assert 'data:image/png;base64,' in html
    assert 'Aviso al recibir una versión corregida.' in html


def test_logo_ausente_tiene_imagen_de_respaldo_valida():
    with patch.object(logo_correo, 'adjunto', return_value=None):
        html = general.previsualizar(general.PREDETERMINADA)
    assert 'data:image/svg+xml;base64,' in html
    assert 'src=""' not in html


def test_estados_tienen_colores_distintos_y_marcadores_resueltos():
    from app.domain.presentacion_correo import colores
    for tipo in ('info', 'success', 'warning', 'danger'):
        html = general.previsualizar(general.PREDETERMINADA, tipo,
            titulo='TDR-2026-000001: Documento de ejemplo')
        assert colores(tipo).accent in html
        assert colores(tipo).suave in html
        assert '__ICONO__' not in html and '__TITULO_CORTO__' not in html
        assert 'prefers-color-scheme:dark' in html


def test_logo_blanco_real_se_incrusta_y_es_distinto_del_verde():
    claro = logo_correo.adjunto()
    oscuro = logo_correo.adjunto('blanco')
    assert oscuro and oscuro['content_id'] == 'logo-amsac-blanco'
    assert oscuro['contenido'] != claro['contenido']
    html = general.previsualizar(general.PREDETERMINADA)
    logos = re.findall(r'<img[^>]+src="([^"]+)"', html)
    assert len(logos) == 2
    assert b64decode(logos[1].split(',', 1)[1]) == oscuro['contenido']
    assert '__LOGO_OSCURO_URL__' not in html
    assert {a['content_id'] for a in logo_correo.adjuntos_para_html(
        'cid:logo-amsac cid:logo-amsac-blanco')} == {'logo-amsac', 'logo-amsac-blanco'}
