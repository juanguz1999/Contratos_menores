import pytest

from pruebas_carga.seguridad import validar_destino


@pytest.mark.parametrize("url,bd", [("https://cm.example.invalid", "Contratos_Test"),
                                   ("http://localhost:8000", "Negocio"),
                                   ("https://usuario:clave@localhost", "Contratos_Test")])
def test_carga_rechaza_produccion_y_credenciales_en_url(url, bd):
    with pytest.raises(ValueError):
        validar_destino(url, bd)


def test_carga_admite_entorno_exclusivo():
    validar_destino("http://localhost:8000", "Contratos_Test")
