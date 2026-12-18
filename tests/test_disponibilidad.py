from unittest.mock import Mock, patch

import pytest

from app.services import disponibilidad


def test_fallo_migracion_impide_arrancar():
    with pytest.raises(RuntimeError, match="arranque cancelado"):
        disponibilidad.preparar_esquema(Mock(), lambda _: {"fallidas": ["pendiente.sql"]})


@pytest.mark.parametrize("codigo", [-1, -2, -3, -999, None])
def test_migracion_no_continua_sin_candado_exclusivo(codigo):
    from app.migraciones import _adquirir_candado
    con = Mock()
    con.execute.return_value.scalar.return_value = codigo
    with pytest.raises(RuntimeError, match="candado"):
        _adquirir_candado(con)


def test_error_bd_impide_arrancar_sin_publicar_detalle():
    def fallo(_):
        raise ValueError("detalle privado de conexión")
    with pytest.raises(RuntimeError, match="arranque cancelado") as error:
        disponibilidad.preparar_esquema(Mock(), fallo)
    assert "privado" not in str(error.value)


def test_sonda_detecta_migracion_pendiente_y_almacenamiento_inaccesible(tmp_path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "requerida.sql").write_text("SELECT 1")
    with patch.object(disponibilidad, "migraciones_aplicadas", return_value=set()):
        resultado = disponibilidad.comprobar(tmp_path / "no-existe", scripts)
    assert resultado.database
    assert not resultado.migrations
    assert not resultado.storage
    assert not resultado.ready


def test_sonda_completa_y_no_deja_archivos(tmp_path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    with patch.object(disponibilidad, "migraciones_aplicadas", return_value=set()):
        assert disponibilidad.comprobar(tmp_path, scripts).ready
    assert list(tmp_path.iterdir()) == [scripts]
