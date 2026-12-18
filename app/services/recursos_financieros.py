"""Catálogo de presupuesto aprobado y validación de combinaciones."""
from datetime import datetime
from threading import Lock
from time import monotonic
from zoneinfo import ZoneInfo

from app.domain.recursos_financieros import CatalogoFinanciero
from app.integrations.recursos_financieros_spring import consultar

_lock = Lock()
_cache: CatalogoFinanciero | None = None
_vence = 0.0
CAMPOS = ('centro_costo', 'clasificador', 'fuente_financiamiento', 'cuenta_contable', 'cod_proyecto', 'componente')


class CatalogoNoDisponible(ValueError):
    pass


def catalogo() -> CatalogoFinanciero:
    global _cache, _vence
    anio = datetime.now(ZoneInfo('America/Lima')).year
    with _lock:
        if _cache and _cache.anio == anio and monotonic() < _vence:
            return _cache
        try:
            recursos = consultar(anio)
        except Exception:
            raise CatalogoNoDisponible('No se pudo consultar el presupuesto de SPRING. Vuelva a intentar.') from None
        if not recursos:
            raise CatalogoNoDisponible('SPRING no tiene combinaciones de presupuesto aprobado disponibles para este año.')
        _cache = CatalogoFinanciero(anio, recursos)
        _vence = monotonic() + 300
        return _cache


def validar(nuevos: tuple[str, ...], anteriores: tuple[str, ...] = ('',) * 6, *, completo: bool = False) -> None:
    if nuevos == anteriores or not any(nuevos):
        return
    if len(nuevos) != 6 or (completo and not all(nuevos[:4])):
        raise ValueError('Seleccione los recursos financieros del presupuesto aprobado.')
    if any(value and not all(nuevos[:min(index, 4)]) for index, value in enumerate(nuevos)):
        raise ValueError('Seleccione los recursos financieros en orden desde el centro de costo.')
    compatibles = [row for row in catalogo().recursos
                   if all(not value or getattr(row, campo) == value for campo, value in zip(CAMPOS, nuevos))]
    if not compatibles:
        raise ValueError('La combinación financiera no pertenece al presupuesto aprobado. Selecciónela de nuevo.')
    if completo and not any(all(getattr(row, campo) == value for campo, value in zip(CAMPOS, nuevos)) for row in compatibles):
        raise ValueError('Complete el proyecto y componente relacionados con los recursos financieros seleccionados.')
