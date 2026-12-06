import unittest
from decimal import Decimal

from app.services.importes_formato_requerimiento import calcular_importes_formato


class ImportesFormatoRequerimientoTests(unittest.TestCase):
    def test_agrega_igv_registrado_en_spring_sin_forzar_suma_de_redondeos(self):
        detalles = [
            {"PrecioxCantidad": Decimal("4421.9200"), "IGVExoneradoFlag": "N"},
            {"PrecioxCantidad": Decimal("4421.9200"), "IGVExoneradoFlag": "N"},
            {"PrecioxCantidad": Decimal("13265.7600"), "IGVExoneradoFlag": "N"},
        ]
        lineas, total = calcular_importes_formato(detalles, Decimal("22109.6000"), Decimal("3979.7280"))
        self.assertEqual(lineas, [Decimal("5217.87"), Decimal("5217.87"), Decimal("15653.60")])
        self.assertEqual(total, Decimal("26089.33"))

    def test_no_duplica_igv_si_el_total_ya_lo_incluye(self):
        detalles = [{"PrecioxCantidad": Decimal("100.00"), "IGVExoneradoFlag": "N"}]
        lineas, total = calcular_importes_formato(detalles, Decimal("118.00"), Decimal("18.00"))
        self.assertEqual(lineas, [Decimal("118.00")])
        self.assertEqual(total, Decimal("118.00"))

    def test_no_agrega_igv_a_linea_exonerada(self):
        detalles = [
            {"PrecioxCantidad": Decimal("100"), "IGVExoneradoFlag": "N"},
            {"PrecioxCantidad": Decimal("50"), "IGVExoneradoFlag": "S"},
        ]
        lineas, total = calcular_importes_formato(detalles, Decimal("150"), Decimal("18"))
        self.assertEqual(lineas, [Decimal("118.00"), Decimal("50.00")])
        self.assertEqual(total, Decimal("168.00"))


if __name__ == "__main__":
    unittest.main()
