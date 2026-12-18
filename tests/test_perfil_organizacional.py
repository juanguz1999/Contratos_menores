from unittest.mock import Mock, patch

from app.integrations import graph_directory


def test_office_es_gerencia_y_department_es_area():
    respuesta = Mock(status_code=200)
    respuesta.json.return_value = {
        "id": "qa", "department": " Departamento QA ",
        "officeLocation": " Gerencia QA ", "jobTitle": "Analista",
    }
    with patch.dict(graph_directory._PERFILES, clear=True), \
         patch.object(graph_directory, "_acquire_app_token_sync", return_value="solo-prueba"), \
         patch("httpx.get", return_value=respuesta) as consulta:
        perfil = graph_directory.perfil_de("qa@example.invalid")
    assert perfil["gerencia"] == "Gerencia QA"
    assert perfil["departamento"] == "Departamento QA"
    assert perfil["ubicacion_oficina"] == perfil["gerencia"]
    assert "department" in consulta.call_args.kwargs["params"]["$select"]
    assert "officeLocation" in consulta.call_args.kwargs["params"]["$select"]


def test_fallo_graph_no_publica_correos_ni_respuesta(caplog):
    respuesta = Mock(status_code=403, text="contenido privado de directorio")
    with patch.dict(graph_directory._PERFILES, clear=True), \
         patch.object(graph_directory, "_acquire_app_token_sync", return_value="solo-prueba"), \
         patch("httpx.get", return_value=respuesta):
        assert graph_directory.perfil_de("qa@example.invalid") is None
    assert "403" in caplog.text
    assert "qa@example.invalid" not in caplog.text
    assert "privado" not in caplog.text


def test_departamento_para_lectura_no_se_conserva_una_hora_en_cache():
    reloj = [0]
    primera = Mock(status_code=200)
    primera.json.return_value = {"department": "DTIC", "officeLocation": "GAF"}
    segunda = Mock(status_code=200)
    segunda.json.return_value = {"department": "LEGAL", "officeLocation": "GAF"}
    with patch.dict(graph_directory._PERFILES, clear=True), \
         patch("time.monotonic", side_effect=lambda: reloj[0]), \
         patch.object(graph_directory, "_acquire_app_token_sync", return_value="solo-prueba"), \
         patch("httpx.get", side_effect=[primera, segunda]) as consulta:
        assert graph_directory.perfil_de("qa@example.invalid")["departamento"] == "DTIC"
        reloj[0] = 59
        assert graph_directory.perfil_de("qa@example.invalid")["departamento"] == "DTIC"
        reloj[0] = 61
        assert graph_directory.perfil_de("qa@example.invalid")["departamento"] == "LEGAL"
        assert consulta.call_count == 2
