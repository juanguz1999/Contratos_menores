import unittest
import re

from fastapi.testclient import TestClient

from app.main import app


class RecursosPwa(unittest.TestCase):
    def setUp(self):
        self.cliente = TestClient(app)

    def tearDown(self):
        self.cliente.close()

    def test_manifiesto_y_iconos(self):
        respuesta = self.cliente.get("/static/manifest.webmanifest")
        self.assertEqual(respuesta.status_code, 200)
        manifiesto = respuesta.json()
        self.assertEqual(manifiesto["display"], "standalone")
        self.assertEqual(manifiesto["start_url"], "/")
        self.assertEqual(manifiesto["theme_color"], "#067a6b")

        for icono in manifiesto["icons"]:
            with self.subTest(icono=icono["src"]):
                imagen = self.cliente.get(icono["src"])
                self.assertEqual(imagen.status_code, 200)
                self.assertEqual(imagen.headers.get("content-type"), "image/png")

    def test_service_worker_puede_controlar_la_aplicacion(self):
        respuesta = self.cliente.get("/service-worker.js")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.headers.get("service-worker-allowed"), "/")
        self.assertIn("addEventListener", respuesta.text)

    def test_ingreso_muestra_opcion_de_instalacion_iphone(self):
        respuesta = self.cliente.get("/login")
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('rel="manifest"', respuesta.text)
        self.assertIn('name="apple-mobile-web-app-capable" content="yes"', respuesta.text)
        self.assertIn('name="apple-mobile-web-app-status-bar-style" content="default"', respuesta.text)
        self.assertIn('name="theme-color" content="#067a6b"', respuesta.text)
        self.assertIn("-mobile-brand-5", respuesta.text)
        script = re.search(r'<script type="module" src="([^"]*vue/login\.js[^"]*)"', respuesta.text)
        self.assertIsNotNone(script)
        componente = self.cliente.get(script.group(1))
        self.assertEqual(componente.status_code, 200)
        self.assertIn("data-pwa-install", componente.text)


if __name__ == "__main__":
    unittest.main()
