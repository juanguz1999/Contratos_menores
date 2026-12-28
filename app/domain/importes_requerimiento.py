"""Importe de cabecera de requisiciones SPRING."""
from decimal import Decimal, ROUND_HALF_UP


def total_requerimiento(subtotal: Decimal | str | float | None,
                        impuesto: Decimal | str | float | None) -> Decimal:
    """PrecioTotal es la base; MontoImpuestoVentas se registra por separado."""
    return (Decimal(str(subtotal or 0)) + Decimal(str(impuesto or 0))).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP,
    )
