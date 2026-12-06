import unittest

from app.services.ficha_presupuestal import cadena_desde_cotizacion


class CadenaFichaSpringTests(unittest.TestCase):
    def test_agrupa_importes_reales_de_cotizacion_por_fuente(self):
        items = [
            {"item": 1, "fuente": "020", "centro_costo_erp": "5015", "cuenta": "04380460", "macro_proyecto": "30", "proyecto": "CAUDALOSA", "clasificador": "33"},
            {"item": 2, "fuente": "020", "centro_costo_erp": "5015", "cuenta": "04380460", "macro_proyecto": "30", "proyecto": "CAUDALOSA", "clasificador": "33"},
            {"item": 3, "fuente": "002", "centro_costo_erp": "0901", "cuenta": "04380460", "macro_proyecto": "06", "proyecto": "DELTA", "clasificador": "33"},
        ]
        lineas = [
            {"secuencia": 1, "monto": 5217.87},
            {"secuencia": 2, "monto": 5217.87},
            {"secuencia": 3, "monto": 15251.16},
        ]
        cadena = cadena_desde_cotizacion(items, lineas)
        self.assertEqual([(fila["fuente"], fila["importe"]) for fila in cadena], [
            ("002", 15251.16), ("020", 10435.74),
        ])


if __name__ == "__main__":
    unittest.main()
