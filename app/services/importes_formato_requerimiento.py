"""Importes del formato de requerimiento tal como los presenta SPRING."""

from decimal import Decimal, ROUND_HALF_UP
from typing import Any


CENTIMO = Decimal("0.01")


def _numero(valor: Any) -> Decimal:
    return Decimal(str(valor or 0))


def calcular_importes_formato(
    detalles: list[dict[str, Any]], precio_total: Any, impuesto: Any
) -> tuple[list[Decimal], Decimal]:
    """Agrega el impuesto de cabecera solo cuando PrecioTotal representa la base.

    SPRING guarda PrecioxCantidad sin IGV y MontoImpuestoVentas por separado.
    Si PrecioTotal ya incluye el impuesto, se respetan los importes originales.
    """
    bases = [_numero(d.get("PrecioxCantidad")) for d in detalles]
    suma_bases = sum(bases, Decimal(0))
    precio = _numero(precio_total) if precio_total is not None else suma_bases
    igv = _numero(impuesto)
    gravado = sum(
        (base for base, detalle in zip(bases, detalles)
         if str(detalle.get("IGVExoneradoFlag") or "").strip().upper() != "S"),
        Decimal(0),
    )
    precio_es_base = abs(precio - suma_bases) <= CENTIMO
    precio_incluye_igv = abs(precio - suma_bases - igv) <= CENTIMO
    if igv > 0 and gravado > 0 and (precio_es_base or precio_incluye_igv):
        tasa = igv / gravado
        lineas = [
            (base * (Decimal(1) + tasa) if str(detalle.get("IGVExoneradoFlag") or "").strip().upper() != "S" else base).quantize(CENTIMO, rounding=ROUND_HALF_UP)
            for base, detalle in zip(bases, detalles)
        ]
        total = (precio + igv if precio_es_base else precio).quantize(CENTIMO, rounding=ROUND_HALF_UP)
        return lineas, total
    return [base.quantize(CENTIMO, rounding=ROUND_HALF_UP) for base in bases], precio.quantize(CENTIMO, rounding=ROUND_HALF_UP)
