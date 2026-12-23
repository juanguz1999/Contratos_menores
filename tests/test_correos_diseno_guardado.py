"""Regresión: un diseño institucional guardado no restaura el marco antiguo."""
from unittest.mock import patch

import pytest

from app.domain.plantilla_correo import ConfiguracionCorreo
from app.domain.tipos_correo import ConfiguracionTipoCorreo, TIPOS
from app.services.configuracion_correos import PREDETERMINADA, plantilla_vigente
from app.services.contenido_correo import preparar

ANTERIOR = ('<html><body><table class="email-container"><tr><td>Activos Mineros S.A.C.'
    '<img src="__LOGO_URL__"><div style="height:3px"></div>'
    '<h1 class="email-heading">__TITULO__</h1>__PARRAFOS__'
    '<footer class="email-footer"></footer></td></tr></table></body></html>')


@pytest.mark.parametrize("tipo", TIPOS, ids=lambda tipo: tipo.codigo)
@pytest.mark.parametrize("individual", [False, True])
def test_diseno_guardado_antiguo_usa_presentacion_actual(tipo, individual):
    general = ConfiguracionCorreo(html="" if individual else ANTERIOR)
    evento = ConfiguracionTipoCorreo(tipo.codigo, html=ANTERIOR if individual else "",
                                    asunto="Aviso: __ASUNTO__")
    resultado = preparar("TDR-2026-000001: Confirme documentos opcionales",
        '<p>Contenido que debe conservarse</p><a href="https://example.invalid/tdr">Abrir</a>', general, evento)
    assert 'class="email-brand-group"' in resultado.html
    assert 'class="email-status-icon"' in resultado.html
    assert "height:3px" not in resultado.html
    assert "Contenido que debe conservarse" in resultado.html
    assert 'href="https://example.invalid/tdr"' in resultado.html
    assert "cid:logo-amsac-blanco" in resultado.html
    assert resultado.asunto.startswith("Aviso: TDR-2026-000001")
    assert general.html == ("" if individual else ANTERIOR)
    assert evento.html == (ANTERIOR if individual else "")


def test_generacion_inicial_tampoco_usa_cache_del_diseno_anterior():
    with patch("app.repositories.correos_config.instantanea", return_value=ConfiguracionCorreo(html=ANTERIOR)):
        assert plantilla_vigente() == PREDETERMINADA


def test_plantilla_personalizada_ajena_al_marco_anterior_se_conserva():
    personalizada = "<h1>Diseño propio</h1>__PARRAFOS__"
    resultado = preparar("Aviso", "<p>Detalle</p>", ConfiguracionCorreo(),
                         ConfiguracionTipoCorreo("otros", html=personalizada))
    assert resultado.html == "<h1>Diseño propio</h1><p>Detalle</p>"
