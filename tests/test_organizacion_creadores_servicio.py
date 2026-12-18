from unittest.mock import patch

import httpx
import pytest
import requests

from app.models import Expediente, TdrFirmado, Usuario
from app.services import organizacion_creadores as servicio


@pytest.mark.parametrize("error", [httpx.ConnectError, requests.ConnectionError, ValueError])
def test_directorio_no_disponible_no_interrumpe_creacion_ni_expone_datos(error, caplog):
    creador = Usuario(id=1, correo="qa@example.invalid")
    documento = Expediente(creado_por_id=1)
    with patch.object(servicio.graph_directory, "perfil_de", side_effect=error("detalle privado")):
        servicio.registrar(documento, creador)
    assert documento.creador_gerencia is None
    assert documento.creador_area is None
    assert "privado" not in caplog.text
    assert creador.correo not in caplog.text


@pytest.mark.parametrize("documento", [Expediente(id=1, creado_por_id=1), TdrFirmado(cargado_por_id=2)])
def test_no_reescribe_historia_ni_atribuye_a_otro_usuario(documento):
    with patch.object(servicio.graph_directory, "perfil_de") as consulta:
        with pytest.raises(ValueError):
            servicio.registrar(documento, Usuario(id=1, correo="qa@example.invalid"))
        consulta.assert_not_called()


def test_perfil_parcial_no_usa_office_como_departamento():
    perfil = {"gerencia": " Gerencia QA ", "departamento": "  "}
    with patch.object(servicio.graph_directory, "perfil_de", return_value=perfil):
        origen = servicio.consultar(Usuario(correo="qa@example.invalid"))
    assert origen.gerencia == "Gerencia QA"
    assert origen.area is None
