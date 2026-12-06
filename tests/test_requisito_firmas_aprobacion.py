import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import patch

from app.integrations.erp import ERPConnectionError
from app.routes.web.comun import _requisito_formato_requerimiento


class RequisitoFirmasAprobacion(unittest.TestCase):
    def setUp(self):
        self.expediente = SimpleNamespace(
            requisicion_numero="2026000532",
            compania_socio="00000000",
        )
        self.firmas = [
            {"persona": "11270", "fecha": datetime(2026, 9, 9, 15, 19), "cerrado": True},
            {"persona": "6732", "fecha": datetime(2026, 9, 10, 12, 44), "cerrado": True},
            {"persona": "6732", "fecha": datetime(2026, 9, 10, 12, 44), "cerrado": True},
        ]

    @patch("app.routes.web.comun.get_requerimiento_firmas")
    def test_tres_firmas_cerradas_habilitan_envio(self, get_firmas):
        get_firmas.return_value = self.firmas

        requisito = _requisito_formato_requerimiento(self.expediente)

        self.assertTrue(requisito["cumple"])

    @patch("app.routes.web.comun.get_requerimiento_firmas")
    def test_dos_firmas_bloquean_envio(self, get_firmas):
        get_firmas.return_value = self.firmas[:2]

        requisito = _requisito_formato_requerimiento(self.expediente)

        self.assertFalse(requisito["cumple"])
        self.assertIn("2 de 3", requisito["aviso"])
        self.assertIn("ERP Spring o SAFNET", requisito["aviso"])

    @patch("app.routes.web.comun.get_requerimiento_firmas")
    def test_paso_abierto_bloquea_envio(self, get_firmas):
        get_firmas.return_value = [*self.firmas[:2], {**self.firmas[2], "cerrado": False}]

        requisito = _requisito_formato_requerimiento(self.expediente)

        self.assertFalse(requisito["cumple"])
        self.assertIn("2 de 3", requisito["aviso"])

    @patch("app.routes.web.comun.get_requerimiento_firmas", side_effect=ERPConnectionError("offline"))
    def test_falla_erp_bloquea_envio_con_aviso_de_verificacion(self, get_firmas):
        requisito = _requisito_formato_requerimiento(self.expediente)

        self.assertFalse(requisito["cumple"])
        self.assertIn("No se pudo verificar", requisito["aviso"])


if __name__ == "__main__":
    unittest.main()