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
