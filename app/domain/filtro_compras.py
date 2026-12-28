from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class FiltroCompras:
    desde: date
    hasta: date
    estado: str = ""
    clase: str = ""
    moneda: str = ""
    minimo: Decimal | None = None
    maximo: Decimal | None = None
    pagina: int = 1

    def __post_init__(self):
        if self.desde > self.hasta or self.hasta >= date.max:
            raise ValueError("Revise las fechas del periodo.")
        if self.estado not in ("", "AP", "CO") or self.clase not in ("", "SER", "BIE", "ACT", "SUM"):
            raise ValueError("Seleccione un estado y un tipo válidos.")
        if self.moneda not in ("", "PEN", "USD") or self.pagina < 1 or self.pagina > 1000000:
            raise ValueError("Moneda o página inválida.")
        valores = [v for v in (self.minimo, self.maximo) if v is not None]
        if valores and not self.moneda:
            raise ValueError("Seleccione la moneda del rango de importes.")
        if any(not v.is_finite() or v < 0 or v > Decimal("9999999999999999.99") for v in valores):
            raise ValueError("Revise los importes.")
        if len(valores) == 2 and self.minimo > self.maximo:
            raise ValueError("El importe mínimo supera al máximo.")
