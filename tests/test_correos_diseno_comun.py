"""Todos los eventos heredan el dise?o com?n sin env?os reales."""
import re

import pytest

from app.domain.plantilla_correo import ConfiguracionCorreo
from app.domain.tipos_correo import TIPOS, ConfiguracionTipoCorreo
from app.services.contenido_correo import preparar


@pytest.mark.parametrize("tipo", TIPOS, ids=lambda tipo: tipo.codigo)
def test_todos_los_eventos_aplican_diseno_a_html_heredado(tipo):
    cuerpo = ('<!doctype html><html><body><p>Detalle importante 123456</p>'
              '<a href="https://example.invalid/documento">Consultar</a></body></html>')
    resultado = preparar("Aviso de ejemplo", cuerpo, ConfiguracionCorreo(),
                         ConfiguracionTipoCorreo(tipo.codigo))
    assert 'class="email-brand-group"' in resultado.html
    assert 'class="email-status-icon"' in resultado.html
    assert 'class="email-content email-content-padding email-copy"' in resultado.html
    assert "Detalle importante 123456" in resultado.html
    assert 'href="https://example.invalid/documento"' in resultado.html
    assert "cid:logo-amsac-blanco" in resultado.html
    assert "background-color:transparent!important" in resultado.html
    assert len(re.findall(r"<html\b", resultado.html, re.I)) == 1
    assert not re.search(r"__[A-Z_]+__", resultado.html)
    assert resultado.asunto == "Aviso de ejemplo"
