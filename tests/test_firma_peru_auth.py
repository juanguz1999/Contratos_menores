from __future__ import annotations

import json
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import Mock, patch

from app.services import firma_orden


def rutas_publicadas(app):
    """Incluye los routers anidados de FastAPI 0.167, aunque no tengan path propio."""
    pendientes, rutas = list(app.routes), set()
    while pendientes:
        ruta = pendientes.pop()
        if hasattr(ruta, "path"):
            rutas.add(ruta.path)
        if hasattr(ruta, "original_router"):
            pendientes.extend(ruta.original_router.routes)
        elif hasattr(ruta, "routes"):
            pendientes.extend(ruta.routes)
    return rutas


class CredencialesFirmaPeru(unittest.TestCase):
    def setUp(self) -> None:
        self.settings_anteriores = {
            nombre: getattr(firma_orden.settings, nombre)
            for nombre in (
                "firmaperu_firma_client_id",
                "firmaperu_firma_client_secret",
                "firmaperu_firma_token_url",
                "firmaperu_firma_credencial",
            )
        }
        self.token_anterior = dict(firma_orden._TOKEN_FP)
        firma_orden.settings.firmaperu_firma_client_id = "test-client"
        firma_orden.settings.firmaperu_firma_client_secret = "test-secret"
        firma_orden.settings.firmaperu_firma_token_url = "https://firmaperu.test/token"
        firma_orden.settings.firmaperu_firma_credencial = ""
        firma_orden._TOKEN_FP.update(valor=None, expira=0.0)

    def tearDown(self) -> None:
        for nombre, valor in self.settings_anteriores.items():
            setattr(firma_orden.settings, nombre, valor)
        firma_orden._TOKEN_FP.update(self.token_anterior)

    def test_usa_credenciales_directas_y_solicita_token(self):
        cred = firma_orden.credencial()
        self.assertEqual(
            cred,
            {
                "client_id": "test-client",
                "client_secret": "test-secret",
                "token_url": "https://firmaperu.test/token",
            },
        )

        respuesta = Mock(text="mock-access-token")
        respuesta.raise_for_status.return_value = None
        with patch.object(firma_orden.httpx, "post", return_value=respuesta) as post:
            self.assertEqual(firma_orden.token_firmaperu(), "mock-access-token")

        post.assert_called_once_with(
            "https://firmaperu.test/token",
            data={"client_id": "test-client", "client_secret": "test-secret"},
            timeout=30,
        )

    def test_conserva_compatibilidad_con_fw_authorization_json(self):
        firma_orden.settings.firmaperu_firma_client_id = ""
        firma_orden.settings.firmaperu_firma_client_secret = ""
        firma_orden.settings.firmaperu_firma_token_url = ""
        datos = {
            "client_id": "legacy-client",
            "client_secret": "legacy-secret",
            "token_url": "https://firmaperu.test/legacy-token",
        }
        with tempfile.TemporaryDirectory() as directorio:
            archivo = Path(directorio) / "fwAuthorization.json"
            archivo.write_text(json.dumps(datos), encoding="utf-8")
            firma_orden.settings.firmaperu_firma_credencial = str(archivo)
            self.assertEqual(firma_orden.credencial(), datos)

    def test_envia_motivo_del_paso_al_cliente_integrado(self):
        paso = SimpleNamespace(paso=3, es_tdr=False, es_ficha=True, ficha_id=123,
                               rol=firma_orden.permissions.JEFE_LOGISTICA)
        with patch.object(firma_orden, "token_firmaperu", return_value="mock-token"):
            parametros = firma_orden.parametros_firma(paso, "one-use-token", 1, "Cargo real de Entra")
        datos = json.loads(__import__("base64").b64decode(parametros))
        self.assertEqual(datos["signatureReason"], firma_orden.motivo(paso))
        self.assertEqual(datos["role"], "Cargo real de Entra")
        self.assertEqual(datos["stampTextSize"], 14)
        self.assertEqual(datos["stampWordWrap"], 37)
        self.assertEqual(datos["signatureStyle"], 1)
        self.assertIn("/firmaperu/orden/sello/one-use-token.png", datos["imageToStamp"])

    def test_motivo_elegido_viaja_en_el_token_hasta_los_parametros(self):
        paso = SimpleNamespace(paso=1, es_tdr=True, es_ficha=False, tdr_id=241,
                               rol=firma_orden.FIRMA_JEFE_AREA)
        usuario = SimpleNamespace(id=17, nombre_completo="Juan Guzmán")
        for razon in firma_orden.RAZONES_FIRMA.values():
            token = firma_orden.emitir_token(paso, usuario, razon)
            self.assertNotIn(".", token)
            self.assertEqual(paso.token_hash, firma_orden._hash(token))
            with patch.object(firma_orden, "token_firmaperu", return_value="mock-token"):
                parametros = firma_orden.parametros_firma(paso, token, 3)
            datos = json.loads(__import__("base64").b64decode(parametros))
            self.assertEqual(datos["signatureReason"], razon)

    def test_firmaperu_es_el_unico_metodo_real_aunque_existan_credenciales_refirma(self):
        with (
            patch.object(firma_orden.settings, "firmaperu_firma_client_id", "client"),
            patch.object(firma_orden.settings, "firmaperu_firma_client_secret", "secret"),
            patch.object(firma_orden.settings, "firmaperu_firma_token_url", "https://example.test/token"),
            patch.object(firma_orden.settings, "refirma_client_id", "legacy-client"),
            patch.object(firma_orden.settings, "refirma_client_secret", "legacy-secret"),
        ):
            self.assertEqual(firma_orden.metodos_disponibles(), ["firmaperu"])

    def test_no_hay_rutas_ni_metodo_de_firma_de_prueba(self):
        from app.main import app

        self.assertNotIn("prueba", firma_orden.metodos_disponibles())
        rutas = rutas_publicadas(app)
        self.assertIn("/auth/login", rutas)
        self.assertNotIn("/firmas/certificado-prueba.pfx", rutas)
        self.assertNotIn("/firmas/certificado/{token}", rutas)

    def test_inicio_entrega_url_para_confirmar_la_firma(self):
        from app.routes import firma_orden as rutas

        paso = SimpleNamespace(id=42, paso=1)
        usuario = SimpleNamespace(id=7, nombre_completo="Juan Guzmán")
        db = Mock()
        with patch.object(rutas.fo, "puede_firmar", return_value=True), patch.object(
            rutas.fo, "emitir_token", return_value="token-unico"
        ), patch.object(rutas.fo, "param_inicio", return_value="param"):
            respuesta = rutas._iniciar(db, usuario, paso, None, "firmaperu")
        self.assertEqual(respuesta["estado_url"], "/firmas/estado/42")
        self.assertEqual(respuesta["metodo"], "firmaperu")
        db.commit.assert_called_once()


if __name__ == "__main__":
    unittest.main()
