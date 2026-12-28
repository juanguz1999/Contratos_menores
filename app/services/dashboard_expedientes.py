from collections import Counter
from decimal import Decimal
from datetime import date, datetime
from zoneinfo import ZoneInfo
from app.integrations import erp, requerimientos_dashboard
from app.repositories import dashboard_ejecutivo as ejecutivo
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app import permissions, proceso
from app.domain.filtro_compras import FiltroCompras
from app.domain.acceso_expedientes import AlcanceLectura
from app.models import Usuario
from app.repositories.expedientes_visibles import conteos_por_estado


@dataclass(frozen=True)
class PeriodoSpring:
    actividad: tuple[tuple[str, int], ...]
    montos: tuple[tuple[str, Decimal], ...]
    clases: tuple[tuple[str, int], ...]


@dataclass(frozen=True)
class Indicador:
    nombre: str
    cantidad: int
    clave: str


@dataclass(frozen=True)
class Dashboard:
    global_: bool
    total: int
    etapas: tuple[Indicador, ...]
    en_tramite: int
    culminados: int
    cancelados: int
    actividad: tuple[tuple[str, int, int], ...] = ()
    escala: int = 1
    montos: tuple[ejecutivo.MontoSeleccion, ...] = ()
    areas: tuple[tuple[str, int], ...] = ()
    requerimientos: int = 0
    serie_requerimientos: tuple[tuple[str, int], ...] = ()


    resumen_spring: tuple[tuple[str, int], ...] | None = None

    areas_spring: tuple[requerimientos_dashboard.AreaRequerimientos, ...] | None = None

    periodo_spring: PeriodoSpring | None = None

    @property
    def meses_con_movimiento(self) -> int:
        return sum(bool(altas or cierres) for _, altas, cierres in self.actividad)

    @property
    def etapas_abiertas(self) -> tuple[Indicador, ...]:
        return tuple(e for e in self.etapas if e.clave and e.clave not in {"culminado", "cancelados"})

    @property
    def concentracion(self) -> str:
        if not self.en_tramite:
            return "Sin expedientes en trámite."
        mayor = max(e.cantidad for e in self.etapas_abiertas)
        nombres = [e.nombre for e in self.etapas_abiertas if e.cantidad == mayor]
        if len(nombres) > 1:
            return f"{len(nombres)} etapas comparten la mayor carga, con {mayor} cada una."
        return f"{nombres[0]} concentra {mayor} de {self.en_tramite} en trámite."


def construir(db: Session, usuario: Usuario) -> Dashboard:
    roles = permissions.get_role_codes(usuario)
    global_ = permissions.puede_ver_dashboard(usuario)
    propio = usuario.activo and permissions.ANALISTA in roles
    alcance = AlcanceLectura(todos=global_, analista_id=usuario.id if propio else None)
    conteos = conteos_por_estado(db, alcance)
    barra = proceso.barra(conteos)
    etapas = tuple(Indicador(e["nombre"], e["cantidad"], e["clave"])
                   for e in (*barra["etapas"], barra["cancelados"]))
    otros = sum(conteos.values()) - barra["total"]
    if otros:
        etapas += (Indicador("Sin etapa clasificada", otros, ""),)
    culminados = next(e.cantidad for e in etapas if e.clave == "culminado")
    cancelados = barra["cancelados"]["cantidad"]
    hoy = datetime.now(ZoneInfo("America/Lima")).date()
    serie = actividad_reciente(db, alcance, hoy)
    escala = max(1, *(max(altas, cierres) for _, altas, cierres in serie))
    registrados = ejecutivo.altas_requerimientos(db, alcance)
    serie_req = tuple((etiqueta, registrados.get((mes.year, mes.month), 0))
                      for (etiqueta, _, _), mes in zip(serie, meses_recientes(hoy)))
    areas = None
    if global_:
        try:
            areas = requerimientos_dashboard.por_area()
        except (erp.ERPConnectionError, erp.ERPQueryError):
            pass
    resumen = None if areas is None else (
        ("Aprobados", sum(a.aprobados for a in areas)),
        ("Completados", sum(a.completados for a in areas)),
    )
    return Dashboard(global_, sum(conteos.values()), etapas,
                     barra["total"] - culminados - cancelados, culminados, cancelados,
                     serie, escala, ejecutivo.montos(db, alcance), ejecutivo.principales_areas(db, alcance),
                     sum(registrados.values()), serie_req, resumen, areas,
                     periodo_spring(hoy, serie) if global_ and areas is not None else None)


def actividad_reciente(db: Session, alcance: AlcanceLectura, hoy: date) -> tuple[tuple[str, int, int], ...]:
    meses = meses_recientes(hoy)
    altas = ejecutivo.actividad(db, alcance, meses[0], meses[-1], cierres=False)
    cierres = ejecutivo.actividad(db, alcance, meses[0], meses[-1], cierres=True)
    nombres = "Ene Feb Mar Abr May Jun Jul Ago Sep Oct Nov Dic".split()
    return tuple((f"{nombres[m.month - 1]} {m.year}", altas.get((m.year, m.month), 0),
                  cierres.get((m.year, m.month), 0)) for m in meses[:-1])


def meses_recientes(hoy: date) -> list[date]:
    indice = hoy.year * 12 + hoy.month - 1
    return [date(i // 12, i % 12 + 1, 1) for i in range(indice - 5, indice + 2)]



def resumen_spring() -> tuple[tuple[str, int], ...] | None:
    try:
        filas = erp.get_requirement_status_summary()
    except (erp.ERPConnectionError, erp.ERPQueryError):
        return None
    cantidades = {"AP": 0, "CO": 0}
    for fila in filas:
        estado = fila["Estado"]
        if (estado in cantidades and fila["ComprasAlmacenFlag"] == "C"
                and fila["Clasificacion"] in {"SER", "BIE", "ACT", "SUM"}):
            cantidades[estado] += int(fila["ConFechaAprobacion"] or 0)
    return (("Aprobados", cantidades["AP"]), ("Completados", cantidades["CO"]))


def periodo_spring(hoy: date, serie: tuple[tuple[str, int, int], ...]) -> PeriodoSpring | None:
    meses = meses_recientes(hoy)
    try:
        filas = requerimientos_dashboard.compras_periodo(meses[0], meses[-1])
    except (erp.ERPConnectionError, erp.ERPQueryError):
        return None
    conteos = Counter()
    clases = Counter()
    montos: dict[str, Decimal] = {}
    nombres = {"SER": "Servicios", "BIE": "Bienes", "ACT": "Activos", "SUM": "Suministros"}
    for fila in filas:
        conteos[fila.anio, fila.mes] += fila.cantidad
        clases[nombres.get(fila.clase, fila.clase)] += fila.cantidad
        if fila.importe is not None:
            montos[fila.moneda] = montos.get(fila.moneda, Decimal(0)) + fila.importe
    actividad = tuple((etiqueta, conteos[m.year, m.month])
                      for (etiqueta, _, _), m in zip(serie, meses))
    return PeriodoSpring(actividad, tuple(sorted(montos.items())), tuple(clases.most_common()))


def consultar_compras(filtro: FiltroCompras):
    try:
        return requerimientos_dashboard.detalle(filtro)
    except (erp.ERPConnectionError, erp.ERPQueryError):
        return None
