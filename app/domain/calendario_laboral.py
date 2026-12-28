"""Calendario peruano de plazos internos; independiente de red y persistencia.

Referencia: https://www.gob.pe/feriados (DL 713 y modificatorias).
Los días no laborables compensables se incorporan como excepciones de AMSAC.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

FUENTE = "https://www.gob.pe/feriados"
REGLAS = "PE-2026-12-v1"
LIMA = ZoneInfo("America/Lima")


@dataclass(frozen=True)
class DiaNoLaborable:
    fecha: date
    nombre: str
    fuente: str = FUENTE


def _pascua(anio: int) -> date:
    """Computus gregoriano de Meeus/Jones/Butcher."""
    a = anio % 19
    b, c = divmod(anio, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes, dia = divmod(h + l - 7 * m + 114, 31)
    return date(anio, mes, dia + 1)


@lru_cache(maxsize=64)
def feriados_nacionales(anio: int) -> tuple[DiaNoLaborable, ...]:
    if not 2024 <= anio <= 2100:
        raise ValueError("El calendario laboral admite años entre 2024 y 2100.")
    fijos = ((1, 1, "Año Nuevo"), (5, 1, "Día del Trabajo"),
             (6, 7, "Batalla de Arica y Día de la Bandera"), (6, 29, "San Pedro y San Pablo"),
             (7, 23, "Día de la Fuerza Aérea del Perú"), (7, 28, "Fiestas Patrias"),
             (7, 29, "Fiestas Patrias"), (8, 6, "Batalla de Junín"),
             (8, 30, "Santa Rosa de Lima"), (10, 8, "Combate de Angamos"),
             (11, 1, "Todos los Santos"), (12, 8, "Inmaculada Concepción"),
             (12, 9, "Batalla de Ayacucho"), (12, 25, "Navidad"))
    pascua = _pascua(anio)
    dias = [DiaNoLaborable(date(anio, mes, dia), nombre) for mes, dia, nombre in fijos]
    dias.extend((DiaNoLaborable(pascua - timedelta(days=3), "Jueves Santo"),
                 DiaNoLaborable(pascua - timedelta(days=2), "Viernes Santo")))
    return tuple(sorted(dias, key=lambda dia: dia.fecha))


@dataclass(frozen=True)
class CalendarioLaboral:
    adicionales: frozenset[date] = frozenset()

    def es_habil(self, dia: date) -> bool:
        return (dia.weekday() < 5 and dia not in self.adicionales
                and dia not in {f.fecha for f in feriados_nacionales(dia.year)})

    def transcurridos(self, inicio: date, fin: date) -> int:
        """Días hábiles del intervalo (inicio, fin], sin contar el día inicial."""
        total = 0
        while inicio < fin:
            inicio += timedelta(days=1)
            total += int(self.es_habil(inicio))
        return total

    def sumar(self, inicio: datetime, dias: int) -> datetime:
        """Excluye el día inicial; conserva hora local de Lima y forma temporal.

        Los datetime sin zona de la BD ya representan hora de Lima.
        No se inventa una hora de corte institucional.
        """
        if isinstance(dias, bool) or not isinstance(dias, int) or not 1 <= dias <= 365:
            raise ValueError("Indique entre 1 y 365 días hábiles.")
        local = inicio.astimezone(LIMA) if inicio.tzinfo else inicio
        fecha = local.date()
        restantes = dias
        while restantes:
            fecha += timedelta(days=1)
            if self.es_habil(fecha):
                restantes -= 1
        resultado = local.replace(year=fecha.year, month=fecha.month, day=fecha.day)
        return resultado.astimezone(inicio.tzinfo) if inicio.tzinfo else resultado
