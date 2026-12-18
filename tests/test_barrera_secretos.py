import pytest

from scripts.verificar_secretos_versionados import prohibido


@pytest.mark.parametrize("nombre", [".env", ".env.local", "certs_respaldo_pc/servidor.key",
                                 "certificado.PFX", "respaldos/copia.zip"])
def test_bloquea_nombres_privados_sin_leer_contenido(nombre):
    assert prohibido(nombre)


@pytest.mark.parametrize("nombre", [".env.example", "requirements.txt", "app/config.py"])
def test_permite_codigo_y_ejemplo_sin_secretos(nombre):
    assert not prohibido(nombre)
