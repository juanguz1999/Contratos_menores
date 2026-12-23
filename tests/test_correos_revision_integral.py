"""Casos heredados que podían restaurar el diseño anterior."""
from html.parser import HTMLParser
import re

import pytest

from app.domain.plantilla_correo import ConfiguracionCorreo, aplicar
from app.domain.tipos_correo import ConfiguracionTipoCorreo, TIPOS
from app.services.configuracion_correos import PREDETERMINADA, actualizar_diseno_institucional
from app.services.contenido_correo import preparar
from app.services.correo_cola import recuperar
from app.services.notificaciones import CorreoAviso

ANTIGUA = ('<html><body><table class="email-container"><tr><td>Activos Mineros S.A.C.'
    '<img src="__LOGO_URL__"><div style="height: 3px"></div>'
    '<h1 class="email-heading">__TITULO__</h1>'
    '<div class="email-copy">__PARRAFOS__</div>'
    '<a href="__BOTON_URL__">Ver documento</a>'
    '<div class="email-footer">__PIE__</div></td></tr></table></body></html>')


def comprobar(html):
    assert 'class="email-brand-group"' in html
    assert len(re.findall(r"<html\b", html, re.I)) == 1
    assert not re.search(r"__[A-Z_]+__", html)
    assert 'cid:logo-amsac-blanco' in html
    assert 'href="https://example.invalid/documento"' in html
    assert 'Detalle que se conserva' in html


@pytest.mark.parametrize("tipo", TIPOS, ids=lambda tipo: tipo.codigo)
def test_cola_antigua_sin_marcadores_nuevos(tipo):
    valores = (("__TITULO__", "TDR-2026-000001: Aviso"),
        ("__PARRAFOS__", "<p>Detalle que se conserva</p>"),
        ("__PREHEADER__", "Aviso"), ("__LOGO_URL__", "cid:logo-amsac"),
        ("__BOTON_TEXTO__", "Abrir"), ("__BOTON_URL__", "https://example.invalid/documento"),
        ("__FIRMA__", ""), ("__PIE__", ""), ("__ACCENT__", "#1764a0"),
        ("__SUAVE__", "#eaf4ff"), ("__TEXTO_SUAVE__", "#164b7d"), ("__ETIQUETA__", "Aviso"))
    aviso = recuperar(aplicar(ANTIGUA, valores), {
        "valores_plantilla": [list(p) for p in valores], "responder_a": ["contacto@example.invalid"]})
    salida = preparar("TDR-2026-000001: Aviso", aviso, ConfiguracionCorreo(html=ANTIGUA),
                      ConfiguracionTipoCorreo(tipo.codigo))
    comprobar(salida.html)
    assert aviso.responder_a == ["contacto@example.invalid"]
    assert aviso.valores_plantilla == valores


@pytest.mark.parametrize("espaciado", ["height:3px", "height: 3px", "HEIGHT : 3px", "height:\n 3px"])
def test_copia_antigua_con_distinto_formato(espaciado):
    assert actualizar_diseno_institucional(ANTIGUA.replace("height: 3px", espaciado)) == PREDETERMINADA


def test_html_renderizado_en_cola_no_anida_plantillas_ni_repite_asunto():
    cuerpo = aplicar(ANTIGUA, (("__TITULO__", "TDR-2026-000001: Aviso"),
        ("__LOGO_URL__", "cid:logo-amsac"), ("__PIE__", ""),
        ("__BOTON_URL__", "https://example.invalid/documento"),
        ("__PARRAFOS__", "<p>Aviso</p><p>Detalle que se conserva</p><p>Código: <b>123456</b></p>")))
    salida = preparar("TDR-2026-000001: Aviso", cuerpo, ConfiguracionCorreo(),
                      ConfiguracionTipoCorreo("tdr_anexos_confirmados"))
    comprobar(salida.html)
    assert "123456" in salida.html
    assert "<p>Aviso</p>" not in salida.html
    assert salida.html.count('class="email-container"') == 1


def test_vista_previa_del_marco_antiguo_muestra_diseno_efectivo():
    from app.services.configuracion_correos import previsualizar
    antigua = ANTIGUA.replace("__PARRAFOS__", "__PARRAFOS__ __FIRMA__").replace(
        ">Ver documento</a>", ">__BOTON_TEXTO__</a>")
    salida = previsualizar(antigua)
    assert 'data-email-design="amsac-ejecutivo-2026-12-v2"' in salida
    assert 'class="email-brand-group"' in salida
    assert "height: 3px" not in salida
