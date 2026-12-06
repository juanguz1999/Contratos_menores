import unittest
from unittest.mock import patch

from types import SimpleNamespace

from app.services.ficha_presupuestal import ficha_desde_spring, motivo_ficha_no_respaldada


class FichaSpringAprobacionTests(unittest.TestCase):
    def test_cronograma_con_igv_no_oculta_cotizacion_aprobada(self):
        cotizacion = {
            "cotizacion_numero": "0000010967",
            "monto": 25686.90,
            "monto_sin_igv": 21768.55,
        }
        calendario = {"2026": [0.0] * 11 + [25686.90]}
        with patch("app.integrations.erp.get_cotizacion_asignada", return_value=cotizacion), patch(
            "app.integrations.erp.get_cronograma_requisicion", return_value={"calendario": calendario}
        ):
            ficha = ficha_desde_spring("2026000602", "00000000")
        self.assertEqual(ficha["calendario"], calendario)
        self.assertEqual(ficha["cotizacion_numero"], "0000010967")

    def test_sin_cotizacion_aprobada_no_hay_ficha(self):
        with patch("app.integrations.erp.get_cotizacion_asignada", return_value=None):
            self.assertIsNone(ficha_desde_spring("2026000602", "00000000"))

    def test_ficha_aprobada_no_se_bloquea_por_seleccion_local_distinta(self):
        calendario = {"2026": [0.0] * 11 + [25686.90]}
        spring = {"monto": 25686.90, "fecha": None, "plazo_dias": None, "calendario": calendario}
        ficha = SimpleNamespace(monto=25686.90, fecha=None, plazo_dias=None, calendario_json='{"2026": [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 25686.9]}')
        seleccion = SimpleNamespace(monto_seleccionado=12000)
        self.assertIsNone(motivo_ficha_no_respaldada(ficha, seleccion, spring))


if __name__ == "__main__":
    unittest.main()
