"""Distribución institucional de requerimientos de compras con aprobación registrada."""
from contextlib import closing
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal

from pymssql import DatabaseError

from app.domain.filtro_compras import FiltroCompras
from app.integrations import erp


@dataclass(frozen=True)
class AreaRequerimientos:
    nombre: str
    aprobados: int
    completados: int

    @property
    def total(self) -> int:
        return self.aprobados + self.completados


def por_area() -> tuple[AreaRequerimientos, ...]:
    consulta = """
        WITH compras AS (
            SELECT COALESCE(NULLIF(LTRIM(RTRIM(r.Departamento)), ''),
                            NULLIF(LTRIM(RTRIM(hr.CENTROCOSTO)), ''),
                            NULLIF(LTRIM(RTRIM(hr.DEPTOORGANIZACION)), ''),
                            'Sin área registrada') AS area, r.Estado
            FROM dbo.WH_Requisiciones AS r
            OUTER APPLY (
                SELECT TOP 1 v.CENTROCOSTO, v.DEPTOORGANIZACION
                FROM dbo.VW_HR_PERSONAEMPLEADO AS v
                WHERE v.EMPLEADO = r.PreparadaPor AND NULLIF(LTRIM(RTRIM(r.Departamento)), '') IS NULL
                ORDER BY v.CENTROCOSTO, v.DEPTOORGANIZACION
            ) AS hr
            WHERE r.Clasificacion IN ('SER','BIE','ACT','SUM')
              AND r.ComprasAlmacenFlag = 'C' AND r.FechaAprobacion IS NOT NULL
              AND r.Estado IN ('AP','CO')
        )
        SELECT area, SUM(CASE WHEN Estado='AP' THEN 1 ELSE 0 END) AS aprobados,
               SUM(CASE WHEN Estado='CO' THEN 1 ELSE 0 END) AS completados
        FROM compras GROUP BY area ORDER BY COUNT(*) DESC, area
    """
    try:
        with closing(erp.get_erp_connection()) as conexion, closing(conexion.cursor(as_dict=True)) as cursor:
            cursor.execute(consulta)
            return tuple(AreaRequerimientos(fila["area"], fila["aprobados"], fila["completados"]) for fila in cursor.fetchall())
    except erp.ERPConnectionError:
        raise
    except Exception as error:
        raise erp.ERPQueryError("No se pudo consultar la distribución por área.") from error


@dataclass(frozen=True)
class ComprasMes:
    mes: int
    anio: int
    moneda: str
    clase: str
    cantidad: int
    importe: Decimal | None


def compras_periodo(desde: date, hasta: date) -> tuple[ComprasMes, ...]:
    consulta = """
        SELECT MONTH(FechaAprobacion) AS mes, YEAR(FechaAprobacion) AS anio,
               RTRIM(MonedaCodigo) AS moneda, RTRIM(Clasificacion) AS clase,
               COUNT(*) AS cantidad, SUM(CAST(PrecioTotal AS decimal(22,2))) AS importe
        FROM dbo.WH_Requisiciones
        WHERE Clasificacion IN ('SER','BIE','ACT','SUM') AND ComprasAlmacenFlag = 'C'
          AND Estado IN ('AP','CO') AND FechaAprobacion >= %s AND FechaAprobacion < %s
        GROUP BY YEAR(FechaAprobacion), MONTH(FechaAprobacion), MonedaCodigo, Clasificacion
    """
    try:
        with closing(erp.get_erp_connection()) as conexion, closing(conexion.cursor(as_dict=True)) as cursor:
            cursor.execute(consulta, (desde, hasta))
            return tuple(ComprasMes(r["mes"], r["anio"], erp.map_currency(r["moneda"])["code"]
                                    if r["moneda"] else "Sin moneda", r["clase"],
                                    r["cantidad"], r["importe"]) for r in cursor.fetchall())
    except erp.ERPConnectionError:
        raise
    except Exception as error:
        raise erp.ERPQueryError("No se pudo consultar la actividad del periodo.") from error


@dataclass(frozen=True)
class CompraDetalle:
    numero: str
    objeto: str
    fecha: date
    clase: str
    estado: str
    moneda: str
    monto: Decimal | None
    coincidencias: int
    importe_filtrado: Decimal | None
    pasos_cerrados: int | None = None


def detalle(filtro: FiltroCompras) -> tuple[CompraDetalle, ...]:
    condiciones = ["FechaAprobacion >= %s", "FechaAprobacion < %s", "ComprasAlmacenFlag='C'",
                   "Estado IN ('AP','CO')", "Clasificacion IN ('SER','BIE','ACT','SUM')"]
    parametros = [filtro.desde, filtro.hasta + timedelta(days=1)]
    for expresion, valor in (("Estado=%s", filtro.estado), ("Clasificacion=%s", filtro.clase),
                              ("PrecioTotal >= %s", filtro.minimo), ("PrecioTotal <= %s", filtro.maximo)):
        if valor is not None and valor != "":
            condiciones.append(expresion)
            parametros.append(valor)
    if filtro.moneda:
        codigos = ("LO", "SO", "MN", "PEN") if filtro.moneda == "PEN" else ("EX", "DO", "ME", "USD")
        condiciones.append("MonedaCodigo IN (%s,%s,%s,%s)")
        parametros.extend(codigos)
    sql = """
        SELECT RequisicionNumero AS numero, Comentarios AS objeto, FechaAprobacion AS fecha,
               Clasificacion AS clase, Estado AS estado, MonedaCodigo AS moneda, PrecioTotal AS monto,
               COUNT(*) OVER () AS coincidencias,
               CASE WHEN %s = 1 THEN SUM(CAST(PrecioTotal AS decimal(22,2))) OVER () END AS importe_filtrado
        FROM dbo.WH_Requisiciones WHERE """ + " AND ".join(condiciones) + """
        ORDER BY FechaAprobacion DESC, RequisicionNumero DESC, CompaniaSocio
        OFFSET %s ROWS FETCH NEXT 26 ROWS ONLY
    """
    parametros.insert(0, int(bool(filtro.moneda)))
    parametros.append((filtro.pagina - 1) * 25)
    try:
        with closing(erp.get_erp_connection()) as conexion, closing(conexion.cursor(as_dict=True)) as cursor:
            cursor.execute(sql, tuple(parametros))
            filas = tuple(CompraDetalle(r["numero"].strip(), (r["objeto"] or "").strip(),
                                       r["fecha"], r["clase"].strip(), r["estado"].strip(),
                                       erp.map_currency(r["moneda"])["code"] if r["moneda"] else "—",
                                       r["monto"], r["coincidencias"], r["importe_filtrado"]) for r in cursor.fetchall())
    except erp.ERPConnectionError:
        raise
    except Exception as error:
        raise erp.ERPQueryError("No se pudo consultar el detalle de compras.") from error
    return con_pasos_safnet(filas)


def con_pasos_safnet(filas: tuple[CompraDetalle, ...]) -> tuple[CompraDetalle, ...]:
    if not filas:
        return filas
    numeros = tuple({fila.numero for fila in filas})
    parametros = ", ".join("%s" for _ in numeros)
    sql = f"""
        SELECT RTRIM(CnumRequerimiento) AS numero, COUNT(DISTINCT cPaso) AS cerrados
        FROM BD_SAFNET.Gestion.tbl_mvto_Paso_Requerimiento
        WHERE CnumRequerimiento IN ({parametros})
          AND RTRIM(cTipoPaso) IN ('M','A') AND RTRIM(cEstadoPaso) = '2'
        GROUP BY CnumRequerimiento
    """
    try:
        with closing(erp.get_safnet_connection() or erp.get_erp_connection()) as conexion:
            with closing(conexion.cursor(as_dict=True)) as cursor:
                cursor.execute(sql, numeros)
                pasos = {r["numero"].strip(): r["cerrados"] for r in cursor.fetchall()}
    except (erp.ERPConnectionError, DatabaseError):
        return filas
    return tuple(replace(fila, pasos_cerrados=pasos.get(fila.numero, 0)) for fila in filas)
