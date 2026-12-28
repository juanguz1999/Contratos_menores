from decimal import Decimal

import pytest

from app.integrations.erp import _format_header


@pytest.mark.parametrize("subtotal,impuesto,total", [
    ("15943.69", "2869.86", "18813.55"),
    ("16949.15", "3050.85", "20000.00"),
    ("18000.00", "0", "18000.00"),
    ("100.00", None, "100.00"),
    (None, None, "0.00"),
])
def test_cabecera_muestra_total_incluido_impuesto(subtotal, impuesto, total):
    fila = {"PrecioTotal": Decimal(subtotal) if subtotal else None,
            "MontoImpuestoVentas": Decimal(impuesto) if impuesto else None}
    cabecera = _format_header(fila)
    assert cabecera["monto"] == float(total)
    assert cabecera["subtotal"] == float(subtotal or 0)
    assert cabecera["precio_total"] == float(subtotal or 0)
    assert cabecera["monto_impuesto"] == float(impuesto or 0)
