"""El servidor documental no permite URLs arbitrarias ni paquetes Word activos."""
from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile

from docx import Document
import httpx
import pytest

from app.domain.word_editable import ErrorWord
from app.integrations.onlyoffice import Onlyoffice
from app.services import word_archivos

ENGINE = Onlyoffice("https://word.example.invalid", "http://localhost:8082", "synthetic-signing-test-key-1234567890")


@pytest.mark.parametrize("url", ["http://other.example.invalid/a.docx", "file:///a.docx", "https://word.example.invalid.evil.invalid/a",
                                "http://user@localhost:8082/a", "http://localhost:8083/a", "https://word.example.invalid/a#fragment"])
def test_callback_no_puede_descargar_de_otro_origen(url):
    with patch("app.integrations.onlyoffice.httpx.Client") as network:
        with pytest.raises(ErrorWord):
            ENGINE.descargar(url)
        network.assert_not_called()


def test_firma_vincula_el_cuerpo_completo_del_guardado():
    body = {"key": "documento-sintetico", "status": 6, "url": "http://localhost:8082/cache/result.docx"}
    token = ENGINE.firmar(body)
    ENGINE.verificar_callback(token, body)
    for change in ({"key": "otro"}, {"status": 2}, {"url": "http://localhost:8082/otro"}):
        with pytest.raises(ErrorWord):
            ENGINE.verificar_callback(token, {**body, **change})


def test_descarga_no_sigue_redirecciones():
    calls = []
    def handle(request):
        calls.append(str(request.url))
        return httpx.Response(302, headers={"location": "http://other.example.invalid/private"})
    client = httpx.Client(transport=httpx.MockTransport(handle), follow_redirects=False)
    with patch("app.integrations.onlyoffice.httpx.Client", return_value=client):
        with pytest.raises(ErrorWord):
            ENGINE.descargar("http://localhost:8082/cache/result.docx")
    assert len(calls) == 1


def test_descarga_acotada_rechaza_archivos_excesivos():
    engine = Onlyoffice(ENGINE.public_url, ENGINE.internal_url, ENGINE.secret, max_bytes=32)
    client = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, content=b"x" * 33)))
    with patch("app.integrations.onlyoffice.httpx.Client", return_value=client):
        with pytest.raises(ErrorWord):
            engine.descargar("http://localhost:8082/cache/result.docx")


@pytest.mark.parametrize("entry", ["word/vbaProject.bin", "word/embeddings/object.bin"])
def test_word_con_macros_u_objetos_incrustados_es_rechazado(entry):
    original = BytesIO(); Document().save(original)
    with ZipFile(original, "a") as package:
        package.writestr(entry, b"contenido no admitido")
    with pytest.raises(ErrorWord):
        word_archivos.validar_docx(original.getvalue())


@pytest.mark.parametrize("raw", [b"", b"PK-no-es-word", b"<html>error</html>"])
def test_respuesta_danada_no_reemplaza_un_word(raw):
    with pytest.raises(ErrorWord):
        word_archivos.validar_docx(raw)


def test_lectura_no_admite_salir_de_uploads_ni_cambiar_el_contenido(tmp_path, monkeypatch):
    from app.config import cfg
    import hashlib
    root = tmp_path / "uploads"; root.mkdir()
    monkeypatch.setattr(cfg(), "upload_dir", root)
    outside = tmp_path / "fuera.docx"; outside.write_bytes(b"original")
    digest = hashlib.sha256(b"original").hexdigest()
    with pytest.raises(ErrorWord):
        word_archivos.leer_seguro(str(outside), digest)
    inside = root / "dentro.docx"; inside.write_bytes(b"cambiado")
    with pytest.raises(ErrorWord):
        word_archivos.leer_seguro(str(inside), digest)


def test_cambiar_la_plantilla_no_invalida_el_word_ya_conservado(tmp_path, monkeypatch):
    from datetime import datetime
    from types import SimpleNamespace
    from app.config import cfg
    from app.services import plantillas_tecnicas as pt
    monkeypatch.setattr(cfg(), "upload_dir", tmp_path)
    raw = BytesIO(); Document().save(raw)
    datos = {"tipo": "TDR", "objetivo": "Texto original"}
    stored = word_archivos.conservar(raw.getvalue(), SimpleNamespace(codigo="QA-WORD", fecha_creacion=datetime(2026, 12, 11)), datos)
    word_archivos.aplicar_referencia(datos, stored)
    monkeypatch.setitem(pt.CLAVES_POR_TIPO, "TDR", list(pt.CLAVES_POR_TIPO["TDR"]) + ["campo_nuevo_de_plantilla"])
    assert word_archivos.manual(datos) == raw.getvalue()
    current = {**datos, "campo_nuevo_de_plantilla": ""}
    word_archivos.preservar(datos, current)
    assert word_archivos.manual(current) == raw.getvalue()


@pytest.mark.parametrize("info,expected", [({"error": 1}, True), ({"error": 0, "users": ["qa"]}, False),
                                        ({"error": 0, "users": []}, True)])
def test_renovar_requiere_sesion_ausente_o_sin_editores_ni_cambios(info, expected):
    client = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=info)))
    with patch("app.integrations.onlyoffice.httpx.Client", return_value=client), patch.object(Onlyoffice, "guardar", return_value=False):
        assert ENGINE.puede_renovar("documento-qa") is expected


def test_no_renueva_mientras_se_conserva_un_cambio_pendiente():
    client = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"error": 0, "users": []})))
    with patch("app.integrations.onlyoffice.httpx.Client", return_value=client), patch.object(Onlyoffice, "guardar", return_value=True):
        assert not ENGINE.puede_renovar("documento-qa")


def test_renovar_falla_si_el_motor_no_confirma_los_editores():
    client = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"error": 0})))
    with patch("app.integrations.onlyoffice.httpx.Client", return_value=client):
        with pytest.raises(ErrorWord):
            ENGINE.puede_renovar("documento-qa")
