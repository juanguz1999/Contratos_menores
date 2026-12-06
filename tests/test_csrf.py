"""
Protección CSRF (app/middleware_csrf.py): las acciones solo se aceptan si el
navegador las envió desde la propia aplicación.
"""

from __future__ import annotations

import unittest

from _base import PruebaIntegracion

# Una acción inocua con sesión: descarta el Excel del CMN en curso y redirige.
ACCION = "/cmn/cancelar"


class Csrf(PruebaIntegracion):
    def setUp(self) -> None:
        super().setUp()
        self.correo = self.correo_con_rol("ADMINISTRADOR")
        if not self.correo:
            self.skipTest("No hay un administrador activo.")

    def post(self, cabeceras: dict, correo: str | None = "usar") -> int:
        cl = self.cliente(self.correo if correo == "usar" else correo)
        for nombre in ("origin", "referer"):
            cl.headers.pop(nombre, None)
        return cl.post(ACCION, headers=cabeceras).status_code

    def test_mismo_origen_se_acepta(self):
        self.assertEqual(self.post({"Origin": "https://testserver"}), 303)
        self.assertEqual(self.post({"Referer": "https://testserver/cmn"}), 303)

    def test_otro_sitio_se_rechaza(self):
        for cabeceras in (
            {"Origin": "https://malicioso.example"},
            {"Origin": "https://testserver.malicioso.example"},
            {"Origin": "null"},
            {"Referer": "https://malicioso.example/pagina"},
        ):
            with self.subTest(cabeceras=cabeceras):
                self.assertEqual(self.post(cabeceras), 403)

    def test_sin_origen_con_sesion_se_rechaza(self):
        self.assertEqual(self.post({}), 403)

    def test_sin_sesion_no_se_bloquea(self):
        # Sin cookie de sesión no hay a quién suplantar: decide la ruta (login).
        self.assertNotEqual(self.post({}, correo=None), 403)

    def test_firmador_exento(self):
        # El firmador de Firma Perú llama desde la PC, sin sesión ni Origin de la app.
        cl = self.cliente(None)
        r = cl.post("/firmaperu/orden/param", headers={"Origin": "https://otro.example"},
                    data={"param_token": "no-existe"})
        self.assertNotEqual(r.status_code, 403)

    def test_get_no_se_verifica(self):
        cl = self.cliente(self.correo)
        r = cl.get("/", headers={"Origin": "https://malicioso.example"})
        self.assertEqual(r.status_code, 200)


if __name__ == "__main__":
    unittest.main()
