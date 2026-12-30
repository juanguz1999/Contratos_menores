"""Copias configurables de la orden enviada al proveedor."""

import pytest

from app.services.copias_orden import preparar


def test_analista_por_defecto_y_correos_adicionales_sin_duplicados():
    assert preparar('proveedor@example.test', 'Analista@example.test', 'si',
                   'otra@example.test; proveedor@example.test, otra@example.test') == [
        'analista@example.test', 'otra@example.test',
    ]


def test_analista_se_puede_excluir():
    assert preparar('proveedor@example.test', 'analista@example.test', 'no', '') == []


def test_rechaza_direccion_de_copia_invalida():
    with pytest.raises(ValueError, match='direcciones en copia'):
        preparar('proveedor@example.test', 'analista@example.test', 'si', 'correo-invalido')
