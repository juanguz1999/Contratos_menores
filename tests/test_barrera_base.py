from unittest.mock import MagicMock, patch

import pytest

from database_support import _marcar_base, nombre_pruebas, preparar


def test_base_de_negocio_es_rechazada_antes_de_conectar(monkeypatch):
    from pathlib import Path
    import tempfile
    from app.config import cfg
    assert cfg().upload_dir.is_relative_to(Path(tempfile.gettempdir()))
    monkeypatch.setenv("CM_TEST_DATABASE_NAME", "BaseDeNegocio")
    with pytest.raises(RuntimeError, match="_Test"):
        nombre_pruebas()
    # También falla cerrado si un plugin importó cfg antes del conftest.
    from sqlalchemy import URL
    monkeypatch.setenv("CM_TEST_DATABASE_NAME", "Exclusiva_Test")
    monkeypatch.setenv("APP_DATABASE_NAME", "Exclusiva_Test")
    with patch("app.db.build_database_url", return_value=URL.create("mssql", database="BaseDeNegocio")), \
         patch("database_support._crear_base") as crear:
        with pytest.raises(RuntimeError, match="antes de conectar"):
            preparar()
        crear.assert_not_called()


def test_base_existente_sin_marca_no_recibe_ddl():
    engine = MagicMock()
    con = engine.begin.return_value.__enter__.return_value
    con.execute.return_value.scalar.return_value = None
    with pytest.raises(RuntimeError, match="no se toca"):
        _marcar_base(engine, False)
    con.execute.assert_called_once()
    assert str(con.execute.call_args.args[0]).startswith("SELECT")
