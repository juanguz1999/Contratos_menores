"""
Integración de solo lectura con ERP Spring - SQL Server.

Consulta requisiciones aprobadas, identifica el área y la persona que elaboró
el requerimiento, obtiene el detalle de los ítems y valida la conexión.

Este módulo no ejecuta INSERT, UPDATE ni DELETE en BD_SPRING.
"""

import logging
import threading
import time
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Iterable, Optional, Sequence

import pymssql

from app.config import cfg
from app.domain.importes_requerimiento import total_requerimiento
from app.services.importes_formato_requerimiento import calcular_importes_formato


settings = cfg()
logger = logging.getLogger(__name__)


class ERPConnectionError(RuntimeError):
    """Error controlado al establecer conexión con el ERP."""


class ERPQueryError(RuntimeError):
    """Error controlado al consultar información del ERP."""


# =========================================================
# CACHÉ DE CABECERAS Y CORTE DE CIRCUITO
#
# Los listados (panel, expedientes, aprobaciones) muestran objeto, área y
# monto de cada requisición, que viven en Spring. Sin caché, cada carga de
# página abría una conexión por fila. La cabecera de una requisición
# aprobada casi no cambia, así que se conserva en memoria unos minutos.
#
# Si el ERP no responde, cada intento de conexión espera hasta
# `erp_connection_timeout` segundos: con 25 filas la página tardaría
# minutos. Tras una falla de conexión, durante `_VENTANA_FALLA_ERP`
# segundos no se reintenta y se responde de inmediato con un error
# controlado (las pantallas lo muestran como "ERP no disponible").
# =========================================================

_CACHE_CABECERA_TTL = 600  # segundos (10 minutos)
_VENTANA_FALLA_ERP = 60  # segundos sin reintentar tras una falla de conexión

_cache_cabeceras: dict[tuple[str, str], tuple[float, dict[str, Any]]] = {}
_cache_lock = threading.Lock()
_ultima_falla_erp: float = 0.0


def _clave_cabecera(company: Optional[str], number: Any) -> tuple[str, str]:
    return (str(company or "").strip(), str(number or "").strip())


def _cabecera_en_cache(clave: tuple[str, str]) -> Optional[dict[str, Any]]:
    with _cache_lock:
        entrada = _cache_cabeceras.get(clave)
        if entrada is None:
            return None
        guardado, datos = entrada
        if time.monotonic() - guardado > _CACHE_CABECERA_TTL:
            _cache_cabeceras.pop(clave, None)
            return None
        # Copia: quien la recibe puede agregarle claves sin tocar la caché.
        return dict(datos)


def _guardar_cabecera(datos: dict[str, Any]) -> None:
    cabecera = {k: v for k, v in datos.items() if k != "detalles"}
    clave = _clave_cabecera(cabecera.get("compania"), cabecera.get("numero"))
    with _cache_lock:
        _cache_cabeceras[clave] = (time.monotonic(), cabecera)
        # Una búsqueda sin compañía también debe encontrarla.
        _cache_cabeceras[("", clave[1])] = (time.monotonic(), cabecera)


def erp_en_falla_reciente() -> bool:
    """True si el ERP falló hace menos de `_VENTANA_FALLA_ERP` segundos."""
    return (
        _ultima_falla_erp > 0
        and time.monotonic() - _ultima_falla_erp < _VENTANA_FALLA_ERP
    )


def _registrar_falla_erp() -> None:
    global _ultima_falla_erp
    _ultima_falla_erp = time.monotonic()


def _limpiar_falla_erp() -> None:
    global _ultima_falla_erp
    _ultima_falla_erp = 0.0


def serialize_value(value: Any) -> Any:
    """Convierte valores de SQL Server a tipos compatibles con JSON."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def clean_text(value: Any) -> Optional[str]:
    """Elimina espacios y convierte cadenas vacías en None."""
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned or None


def get_erp_connection(respetar_corte: bool = True):
    """Crea una conexión con BD_SPRING usando la configuración del .env.

    Con `respetar_corte`, si el ERP falló hace menos de un minuto no se
    reintenta: se lanza ERPConnectionError de inmediato (ver arriba). La
    prueba de conexión de Configuración lo desactiva para forzar el intento.
    """
    if respetar_corte and erp_en_falla_reciente():
        raise ERPConnectionError(
            "El ERP Spring no respondió hace unos instantes; se reintentará en "
            "menos de un minuto."
        )
    if not settings.erp_enabled:
        raise ERPConnectionError(
            "La integración ERP no está habilitada. Configure ERP_ENABLED=true."
        )

    required = {
        "ERP_SERVER": settings.erp_server,
        "ERP_DATABASE": settings.erp_database,
        "ERP_USERNAME": settings.erp_username,
        "ERP_PASSWORD": settings.erp_password,
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        raise ERPConnectionError(
            "Faltan variables de configuración del ERP: " + ", ".join(missing)
        )

    try:
        return pymssql.connect(
            server=settings.erp_server,
            port=str(settings.erp_port),
            user=settings.erp_username,
            password=settings.erp_password,
            database=settings.erp_database,
            login_timeout=settings.erp_connection_timeout,
            timeout=30,
            tds_version="7.4",
            charset="UTF-8",
            as_dict=True,
        )
    except Exception as error:
        _registrar_falla_erp()
        raise ERPConnectionError(
            "No fue posible conectar con el ERP Spring. "
            f"Tipo de error: {type(error).__name__}."
        ) from error


def get_safnet_connection():
    """Conexión de solo lectura con BD_SAFNET en SRVBDCENTER (el SAFNET en
    uso). Devuelve None si no está configurada o no responde: quien la usa
    recurre entonces a la copia de BD_SAFNET del servidor del ERP."""
    if not (settings.safnet_enabled and settings.safnet_server and settings.safnet_username):
        return None
    try:
        return pymssql.connect(
            server=settings.safnet_server,
            port=str(settings.safnet_port),
            user=settings.safnet_username,
            password=settings.safnet_password,
            database=settings.safnet_database,
            login_timeout=settings.erp_connection_timeout,
            timeout=30,
            tds_version="7.4",
            charset="UTF-8",
            as_dict=True,
        )
    except Exception as error:
        print(f"[SAFNET] Sin conexión ({type(error).__name__}); se usa la copia del servidor del ERP.")
        return None


def map_currency(currency_code: Optional[str]) -> dict[str, str]:
    """Normaliza los códigos de moneda utilizados por el ERP."""
    code = clean_text(currency_code) or ""
    currencies = {
        "LO": {"code": "PEN", "symbol": "S/"},
        "SO": {"code": "PEN", "symbol": "S/"},
        "MN": {"code": "PEN", "symbol": "S/"},
        "PEN": {"code": "PEN", "symbol": "S/"},
        "EX": {"code": "USD", "symbol": "US$"},
        "DO": {"code": "USD", "symbol": "US$"},
        "ME": {"code": "USD", "symbol": "US$"},
        "USD": {"code": "USD", "symbol": "US$"},
    }
    return currencies.get(
        code,
        {"code": code or "SIN_MONEDA", "symbol": code or ""},
    )


def get_technical_document_type(
    classification: Optional[str],
    purchases_warehouse_flag: Optional[str] = None,
) -> str:
    """Determina si corresponde TDR, EETT o un documento técnico genérico."""
    classification_code = str(classification or "").strip().upper()
    flag_code = str(purchases_warehouse_flag or "").strip().upper()

    if classification_code == "SER":
        return "TDR"

    if classification_code in {
        "BIE", "BIEN", "BIENES", "ACT", "SUM",
        "SUMINISTRO", "SUMINISTROS",
    }:
        return "EETT"

    if flag_code == "A":
        return "EETT"

    return "DOCUMENTO_TECNICO"


def get_technical_document_name(document_type: str) -> str:
    """Devuelve el nombre legible del documento técnico."""
    names = {
        "TDR": "Términos de Referencia",
        "EETT": "Especificaciones Técnicas",
        "DOCUMENTO_TECNICO": "Documento técnico",
    }
    return names.get(document_type, "Documento técnico")


def _area_data(row: dict[str, Any]) -> dict[str, Optional[str]]:
    """Obtiene el área usando fuentes priorizadas y conserva trazabilidad."""
    requirement_department = clean_text(row.get("DepartamentoRequisicion"))
    employee_cost_center = clean_text(row.get("CentroCostoEmpleado"))
    employee_department = clean_text(row.get("DepartamentoOrganizacion"))
    area = requirement_department or employee_cost_center or employee_department

    return {
        "departamento_requisicion": requirement_department,
        "centro_costo_empleado": employee_cost_center,
        "departamento_organizacion": employee_department,
        "departamento": area,
        "area": area,
        "area_usuaria": area,
    }


def _requester_data(row: dict[str, Any]) -> dict[str, Any]:
    """Normaliza la información de quien elaboró la requisición."""
    return {
        "preparada_por": serialize_value(row.get("PreparadaPor")),
        "preparada_por_nombre": clean_text(row.get("NombrePreparadaPor")),
        "preparada_por_usuario": clean_text(row.get("UsuarioPreparadaPor")),
        "preparada_por_email": clean_text(row.get("CorreoPreparadaPor")),
    }


def _approver_data(row: dict[str, Any]) -> dict[str, Any]:
    """Normaliza la información de quien aprobó la requisición."""
    return {
        "aprobada_por_id": serialize_value(row.get("AprobadaPor")),
        "aprobada_por_nombre": clean_text(row.get("NombreAprobadaPor")),
        "aprobada_por_usuario": clean_text(row.get("UsuarioAprobadaPor")),
        "aprobada_por_email": clean_text(row.get("CorreoAprobadaPor")),
    }


# Códigos de Estado de dbo.WH_Requisiciones, tal como los traduce el propio
# ERP en su procedimiento WHP_REQUERIMIENTOREPORTAR (CASE Estado WHEN ...).
ESTADO_LABELS = {
    "PR": "En preparación",
    "AP": "Aprobado",
    "RV": "Revisado",
    "AN": "Anulado",
    "RE": "Rechazado",
    "CO": "Completado",
}


def _format_header(row: dict[str, Any]) -> dict[str, Any]:
    """Normaliza la cabecera de una requisición."""
    company = clean_text(row.get("CompaniaSocio"))
    number = clean_text(row.get("RequisicionNumero"))
    currency = map_currency(row.get("MonedaCodigo"))
    amount = serialize_value(row.get("PrecioTotal")) or 0.0
    tax_amount = serialize_value(row.get("MontoImpuestoVentas")) or 0.0
    description = clean_text(row.get("Comentarios")) or "Requerimiento sin descripción"
    status = clean_text(row.get("Estado"))
    technical_document_type = get_technical_document_type(
        row.get("Clasificacion"),
        row.get("ComprasAlmacenFlag"),
    )

    item: dict[str, Any] = {
        "id": f"{company}-{number}",
        "erp_id": f"{company}-{number}",
        "numero": number,
        "number": number,
        "compania": company,
        "clasificacion": clean_text(row.get("Clasificacion")),
        "tipo": clean_text(row.get("ComprasAlmacenFlag")),
        "tipo_documento_tecnico": technical_document_type,
        "nombre_documento_tecnico": get_technical_document_name(
            technical_document_type
        ),
        "fecha_preparacion": serialize_value(row.get("FechaPreparacion")),
        "fecha_requerida": serialize_value(row.get("FechaRequerida")),
        "fecha_revision": serialize_value(row.get("FechaRevision")),
        "fecha_aprobacion": serialize_value(row.get("FechaAprobacion")),
        "fecha": serialize_value(row.get("FechaAprobacion")),
        "ultima_fecha_modificacion": serialize_value(row.get("UltimaFechaModif")),
        "revisada_por": serialize_value(row.get("RevisadaPor")),
        "observacion": description,
        "objeto": description,
        "justificacion": clean_text(row.get("Justificacion")),
        "notas": clean_text(row.get("Notas")),
        "monto": float(total_requerimiento(row.get("PrecioTotal"), row.get("MontoImpuestoVentas"))),
        "subtotal": amount,
        "precio_total": amount,
        "monto_impuesto": tax_amount,
        "moneda": currency["code"],
        "moneda_codigo": clean_text(row.get("MonedaCodigo")),
        "moneda_simbolo": currency["symbol"],
        "estado": status,
        "estado_erp": status,
        "estado_descripcion": ESTADO_LABELS.get(status, status or "Sin especificar"),
        "prioridad": serialize_value(row.get("PrioridadCodigo")),
        "almacen": clean_text(row.get("AlmacenCodigo")),
        "unidad_negocio": clean_text(row.get("UnidadNegocio")),
        "unidad_replicacion": clean_text(row.get("UnidadReplicacion")),
        "sucursal": clean_text(row.get("Sucursal")),
        "numero_orden": clean_text(row.get("NumeroOrden")),
        "proveedor_codigo": serialize_value(row.get("Proveedor")),
        "certificacion_numero": clean_text(row.get("CertificacionNumero")),
        "certificacion_estado": clean_text(row.get("CertificacionEstado")),
        "modalidad": clean_text(row.get("Modalidad")),
        "sistema_contratacion": clean_text(row.get("SistemaContratacion")),
        "plan_operativo": clean_text(row.get("PlanOperativo")),
        "expediente_id": None,
    }
    item.update(_area_data(row))
    item.update(_requester_data(row))
    item.update(_approver_data(row))
    return item


def get_approved_requirements(
    limit: Optional[int] = None,
    year: Optional[int] = None,
    sort: str = "fecha",
    estados: Optional[Sequence[str]] = None,
) -> list[dict[str, Any]]:
    """Obtiene requisiciones de servicios con fecha de aprobación.

    `estados` filtra por `r.Estado` (p. ej. ['AP'] o ['AP', 'CO']) dentro
    de la propia consulta SQL. Es importante hacerlo aquí y no después en
    Python: `limit` recorta a los N registros más recientes de CUALQUIER
    estado, así que si el filtro por estado se aplicara recién sobre esos
    N ya recortados, una requisición aprobada y nunca completada, pero
    antigua, podría quedar fuera del recorte antes de llegar a
    filtrarse — desaparecería de la bandeja sin ningún aviso.
    """
    try:
        safe_limit = None
        if limit is not None:
            safe_limit = max(1, min(int(limit), 10000))
    except (TypeError, ValueError):
        safe_limit = None

    connection = None
    cursor = None

    try:
        connection = get_erp_connection()
        cursor = connection.cursor(as_dict=True)

        year_condition = ""
        parameters: list[Any] = []
        if year is not None:
            selected_year = int(year)
            year_condition = """
                AND r.FechaAprobacion >= %s
                AND r.FechaAprobacion < %s
            """
            parameters.extend([
                f"{selected_year}-01-01",
                f"{selected_year + 1}-01-01",
            ])

        estado_condition = ""
        if estados:
            placeholders = ", ".join(["%s"] * len(estados))
            estado_condition = f"AND r.Estado IN ({placeholders})"
            parameters.extend(estados)

        # Determinar ordenamiento
        order_clause = "ORDER BY r.FechaAprobacion DESC, r.RequisicionNumero DESC"
        if sort == "numero":
            order_clause = "ORDER BY r.RequisicionNumero DESC, r.FechaAprobacion DESC"
        elif sort == "numero_asc":
            order_clause = "ORDER BY r.RequisicionNumero ASC, r.FechaAprobacion DESC"

        limit_clause = ""
        if safe_limit:
            limit_clause = f"TOP {safe_limit}"

        query = f"""
            SELECT {limit_clause}
                RTRIM(r.CompaniaSocio) AS CompaniaSocio,
                RTRIM(r.RequisicionNumero) AS RequisicionNumero,
                RTRIM(r.Clasificacion) AS Clasificacion,
                RTRIM(r.ComprasAlmacenFlag) AS ComprasAlmacenFlag,
                RTRIM(r.AlmacenCodigo) AS AlmacenCodigo,
                RTRIM(r.MonedaCodigo) AS MonedaCodigo,
                r.FechaRequerida,
                r.FechaPreparacion,
                r.FechaRevision,
                r.FechaAprobacion,
                r.PreparadaPor,
                r.RevisadaPor,
                r.AprobadaPor,
                RTRIM(r.Departamento) AS DepartamentoRequisicion,
                RTRIM(pm.Busqueda) AS NombrePreparadaPor,
                RTRIM(pm.CodigoUsuario) AS UsuarioPreparadaPor,
                RTRIM(pm.CorreoElectronico) AS CorreoPreparadaPor,
                RTRIM(pma.Busqueda) AS NombreAprobadaPor,
                RTRIM(pma.CodigoUsuario) AS UsuarioAprobadaPor,
                RTRIM(pma.CorreoElectronico) AS CorreoAprobadaPor,
                RTRIM(hr.CENTROCOSTO) AS CentroCostoEmpleado,
                RTRIM(hr.DEPTOORGANIZACION) AS DepartamentoOrganizacion,
                r.PrecioTotal,
                r.MontoImpuestoVentas,
                r.PrioridadCodigo,
                RTRIM(r.UnidadNegocio) AS UnidadNegocio,
                RTRIM(r.UnidadReplicacion) AS UnidadReplicacion,
                RTRIM(r.Sucursal) AS Sucursal,
                CONVERT(VARCHAR(MAX), r.Comentarios) AS Comentarios,
                CONVERT(VARCHAR(MAX), r.Justificacion) AS Justificacion,
                CONVERT(VARCHAR(MAX), r.Notas) AS Notas,
                RTRIM(r.Estado) AS Estado,
                r.UltimaFechaModif,
                RTRIM(r.NumeroOrden) AS NumeroOrden,
                r.Proveedor,
                RTRIM(r.CertificacionNumero) AS CertificacionNumero,
                RTRIM(r.CertificacionEstado) AS CertificacionEstado,
                RTRIM(r.Modalidad) AS Modalidad,
                RTRIM(r.SistemaContratacion) AS SistemaContratacion,
                RTRIM(r.PlanOperativo) AS PlanOperativo
            FROM dbo.WH_Requisiciones AS r
            LEFT JOIN dbo.PersonaMast AS pm
                ON r.PreparadaPor = pm.Persona
            LEFT JOIN dbo.PersonaMast AS pma
                ON r.AprobadaPor = pma.Persona
            OUTER APPLY (
                SELECT TOP 1
                    v.CENTROCOSTO,
                    v.DEPTOORGANIZACION
                FROM dbo.VW_HR_PERSONAEMPLEADO AS v
                WHERE v.EMPLEADO = r.PreparadaPor
            ) AS hr
            WHERE r.Clasificacion IN ('SER', 'BIE', 'ACT', 'SUM')
              AND r.ComprasAlmacenFlag = 'C'
              AND r.FechaAprobacion IS NOT NULL
              {year_condition}
              {estado_condition}
            {order_clause}
        """

        if parameters:
            cursor.execute(query, tuple(parameters))
        else:
            cursor.execute(query)

        return [_format_header(row) for row in cursor.fetchall()]

    except ERPConnectionError:
        raise
    except Exception as error:
        raise ERPQueryError(
            "No fue posible obtener los requerimientos del ERP. "
            f"Tipo de error: {type(error).__name__}."
        ) from error
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def get_requirement_header(
    requisition_number: str,
    company: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    """Obtiene solo la cabecera de una requisición, sin consultar sus líneas.

    Usa la caché en memoria de 10 minutos (ver `_CACHE_CABECERA_TTL`).
    """
    if not requisition_number:
        raise ValueError("Debe indicar el número de requisición.")

    en_cache = _cabecera_en_cache(_clave_cabecera(company, requisition_number))
    if en_cache is not None:
        return en_cache

    connection = None
    cursor = None

    try:
        connection = get_erp_connection()
        cursor = connection.cursor(as_dict=True)

        company_condition = ""
        parameters: list[Any] = [requisition_number]
        if company:
            company_condition = "AND r.CompaniaSocio = %s"
            parameters.append(company)

        query = f"""
            SELECT TOP 1
            {_COLUMNAS_CABECERA}
            WHERE r.RequisicionNumero = %s
              {company_condition}
        """

        cursor.execute(query, tuple(parameters))
        row = cursor.fetchone()
        if not row:
            return None
        cabecera = _format_header(row)
        _guardar_cabecera(cabecera)
        return dict(cabecera)

    except ERPConnectionError:
        raise
    except Exception as error:
        raise ERPQueryError(
            f"No fue posible obtener la cabecera de la requisición {requisition_number}. "
            f"Tipo de error: {type(error).__name__}."
        ) from error
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def get_ordenes_de_requisicion(
    requisition_number: str,
    company: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Órdenes emitidas en Spring para una requisición (las anuladas no).

    - Orden de servicio: `Compromiso` (TipoCompromiso 'SO'), enlazada por
      `AP_OrdenServicioRequisicion`.
    - Orden de compra: `WH_OrdenCompra`, enlazada por
      `WH_OrdenCompraRequisicion`.
    El proveedor se identifica por su RUC (`PersonaMast.Documento`). La más
    reciente va primero. El PDF de la orden no está en el ERP (Spring lo
    genera al vuelo), así que no se devuelve.
    """
    if not requisition_number:
        return []
    connection = None
    cursor = None
    try:
        connection = get_erp_connection()
        cursor = connection.cursor(as_dict=True)
        filtro_os = "AND r.CompaniaSocio = %s" if company else ""
        filtro_oc = "AND r.RequisicionCompaniaSocio = %s" if company else ""
        parametros: list[Any] = [requisition_number] + ([company] if company else [])
        cursor.execute(
            f"""
            SELECT DISTINCT
                'ORDEN_DE_SERVICIO' AS Tipo,
                RTRIM(c.NumeroCompromiso) AS Numero,
                c.FechaDocumento AS Fecha,
                c.MontoCompromiso AS Monto,
                RTRIM(c.MonedaDocumento) AS Moneda,
                c.PlazoEntrega AS PlazoDias,
                CAST(NULL AS CHAR(1)) AS DiasFlag,
                RTRIM(c.EstadoCompromiso) AS Estado,
                RTRIM(p.Documento) AS ProveedorRuc,
                RTRIM(p.Busqueda) AS ProveedorNombre
            FROM dbo.AP_OrdenServicioRequisicion AS r
            JOIN dbo.Compromiso AS c
              ON c.TipoCompromiso = r.TipoCompromiso
             AND c.NumeroCompromiso = r.NumeroCompromiso
            LEFT JOIN dbo.PersonaMast AS p ON p.Persona = c.Proveedor
            WHERE r.RequisicionNumero = %s {filtro_os}
              AND ISNULL(c.EstadoCompromiso, '') <> 'AN'
            """,
            tuple(parametros),
        )
        filas = list(cursor.fetchall())
        cursor.execute(
            f"""
            SELECT DISTINCT
                'ORDEN_DE_COMPRA' AS Tipo,
                RTRIM(o.NumeroOrden) AS Numero,
                COALESCE(o.FechaAprobacion, o.FechaPreparacion) AS Fecha,
                o.MontoTotal AS Monto,
                RTRIM(o.MonedaCodigo) AS Moneda,
                o.PlazoEntrega AS PlazoDias,
                RTRIM(o.DiasCalendarioFlag) AS DiasFlag,
                RTRIM(o.Estado) AS Estado,
                RTRIM(p.Documento) AS ProveedorRuc,
                RTRIM(p.Busqueda) AS ProveedorNombre
            FROM dbo.WH_OrdenCompraRequisicion AS r
            JOIN dbo.WH_OrdenCompra AS o
              ON o.CompaniaSocio = r.CompaniaSocio
             AND o.NumeroOrden = r.NumeroOrden
            LEFT JOIN dbo.PersonaMast AS p ON p.Persona = o.Proveedor
            WHERE r.RequisicionNumero = %s {filtro_oc}
              AND ISNULL(o.Estado, '') <> 'AN'
            """,
            tuple(parametros),
        )
        filas += list(cursor.fetchall())
    except ERPConnectionError:
        raise
    except Exception as error:
        raise ERPQueryError(
            f"No fue posible consultar las órdenes de la requisición {requisition_number}. "
            f"Tipo de error: {type(error).__name__}."
        ) from error
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()

    ordenes: list[dict[str, Any]] = []
    for fila in filas:
        dias = fila.get("PlazoDias")
        try:
            dias = int(dias) if dias is not None else None
        except (TypeError, ValueError):
            dias = None
        # En las OC, DiasCalendarioFlag 'H' = días hábiles; si no, calendario.
        tipo_dias = "hábiles" if clean_text(fila.get("DiasFlag")) == "H" else "calendario"
        fecha = fila.get("Fecha")
        ordenes.append({
            "tipo": fila.get("Tipo"),
            "numero": clean_text(fila.get("Numero")),
            "fecha": fecha.date() if hasattr(fecha, "date") else fecha,
            "monto": serialize_value(fila.get("Monto")),
            "moneda": map_currency(fila.get("Moneda"))["code"],
            "plazo": f"{dias} días {tipo_dias}" if dias else None,
            "estado": clean_text(fila.get("Estado")),
            "proveedor_ruc": clean_text(fila.get("ProveedorRuc")),
            "proveedor_nombre": clean_text(fila.get("ProveedorNombre")),
        })
    ordenes.sort(key=lambda o: (o["fecha"] is not None, o["fecha"] or ""), reverse=True)
    return ordenes


def get_detalle_orden_servicio(numero: str, company: Optional[str] = None) -> dict[str, Any]:
    """Datos de la orden aprobada en Compromiso y sus líneas reales de Spring."""
    connection = None
    cursor = None
    try:
        connection = get_erp_connection()
        cursor = connection.cursor(as_dict=True)
        filtro = "AND c.CompaniaCodigo = %s" if company else ""
        params = (numero, company) if company else (numero,)
        cursor.execute(
            f"""
            SELECT RTRIM(c.NumeroCompromiso) AS Numero, c.FechaDocumento AS Fecha,
                   c.MontoCompromiso AS Monto, RTRIM(c.MonedaDocumento) AS Moneda,
                   c.PlazoEntrega AS Plazo, RTRIM(c.EstadoCompromiso) AS Estado,
                   c.Descripcion AS Descripcion, c.Comentarios AS Comentarios,
                   c.FormadePago AS FormaPago, c.Notas AS Notas,
                   c.Justificacion AS Justificacion,
                   c.LicitacionNumeroProceso AS NumeroProceso,
                   c.MontoAfecto AS MontoAfecto, c.MontoImpuesto AS MontoImpuesto,
                   preparado.Busqueda AS PreparadaPorNombre,
                   RTRIM(p.Documento) AS ProveedorRuc, RTRIM(p.Busqueda) AS ProveedorNombre,
                   p.Direccion AS ProveedorDireccion,
                   zona.DescripcionCorta AS ProveedorDistrito,
                   provincia.DescripcionCorta AS ProveedorProvincia,
                   departamento.DescripcionCorta AS ProveedorDepartamento,
                   p.Telefono AS ProveedorTelefono,
                   p.CorreoElectronico AS ProveedorCorreo
            FROM dbo.Compromiso AS c
            LEFT JOIN dbo.PersonaMast AS p ON p.Persona = c.Proveedor
            LEFT JOIN dbo.ZonaPostal AS zona
              ON zona.Departamento = p.Departamento AND zona.Provincia = p.Provincia
             AND zona.CodigoPostal = p.CodigoPostal
            LEFT JOIN dbo.Provincia AS provincia
              ON provincia.Departamento = p.Departamento AND provincia.Provincia = p.Provincia
            LEFT JOIN dbo.Departamento AS departamento ON departamento.Departamento = p.Departamento
            LEFT JOIN dbo.PersonaMast AS preparado ON preparado.Persona = c.PreparadaPor
            WHERE c.TipoCompromiso = 'SO' AND c.NumeroCompromiso = %s {filtro}
            """, params,
        )
        cabecera = cursor.fetchone()
        if not cabecera:
            return {}
        cursor.execute(
            """
            SELECT d.LineaDetalle AS Linea, d.Cantidad AS Cantidad,
                   d.Commodity AS Commodity, d.Descripcion AS Descripcion,
                   d.PrecioUnitario AS PrecioUnitario, d.MontoTotal AS MontoTotal,
                   d.CuentaContable AS CuentaContable,
                   d.CentroCosto AS CentroCosto,
                   d.Proyecto AS Proyecto,
                   d.ReferenciaFiscal02 AS ReferenciaFiscal02,
                   d.ReferenciaFiscal03 AS ReferenciaFiscal03
            FROM dbo.CompromisoDetalle AS d
            WHERE d.TipoCompromiso = 'SO' AND d.NumeroCompromiso = %s
            ORDER BY d.LineaDetalle
            """, (numero,),
        )
        return {"cabecera": cabecera, "lineas": list(cursor.fetchall())}
    except ERPConnectionError:
        raise
    except Exception as error:
        raise ERPQueryError(f"No fue posible consultar el detalle de la orden {numero}.") from error
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def get_numero_proceso(
    requisition_number: str, company: Optional[str] = None
) -> Optional[str]:
    """N° de proceso logístico de la requisición (WH_RequisicionDetalle.
    LicitacionNumeroProceso, p. ej. '0000009059'), el mismo que llevan la
    ficha presupuestal y la orden. None si aún no tiene."""
    if not requisition_number:
        return None
    connection = None
    cursor = None
    try:
        connection = get_erp_connection()
        cursor = connection.cursor(as_dict=True)
        filtro = "AND CompaniaSocio = %s" if company else ""
        cursor.execute(
            f"""
            SELECT TOP 1 RTRIM(LicitacionNumeroProceso) AS Proceso
            FROM dbo.WH_RequisicionDetalle
            WHERE RequisicionNumero = %s {filtro}
              AND NULLIF(RTRIM(LicitacionNumeroProceso), '') IS NOT NULL
            ORDER BY Secuencia
            """,
            tuple([requisition_number] + ([company] if company else [])),
        )
        fila = cursor.fetchone()
        return clean_text(fila.get("Proceso")) if fila else None
    except ERPConnectionError:
        raise
    except Exception as error:
        raise ERPQueryError(
            f"No fue posible consultar el proceso de la requisición {requisition_number}. "
            f"Tipo de error: {type(error).__name__}."
        ) from error
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def get_cronograma_requisicion(
    requisition_number: str, company: Optional[str] = None
) -> dict[str, Any]:
    """Cronograma de compromisos que Logística cargó en Spring para la
    requisición (WH_RequisicionCronograma), el mismo que imprime la ficha
    presupuestal del ERP: {"calendario": {"2026": [ene..dic], ...},
    "igv_exonerado": bool}. Los montos van sin IGV, como en Spring.
    Calendario vacío si aún no tiene cronograma."""
    resultado: dict[str, Any] = {"calendario": {}, "igv_exonerado": False}
    if not requisition_number:
        return resultado
    connection = None
    cursor = None
    try:
        connection = get_erp_connection()
        cursor = connection.cursor(as_dict=True)
        filtro = "AND CompaniaSocio = %s" if company else ""
        parametros = tuple([requisition_number] + ([company] if company else []))
        cursor.execute(
            f"""
            SELECT RTRIM(Periodo) AS Periodo, SUM(Monto) AS Monto
            FROM dbo.WH_RequisicionCronograma
            WHERE RequisicionNumero = %s {filtro}
            GROUP BY RTRIM(Periodo)
            """,
            parametros,
        )
        calendario: dict[str, list[float]] = {}
        for fila in cursor.fetchall():
            periodo = clean_text(fila.get("Periodo")) or ""
            if len(periodo) != 6 or not periodo.isdigit() or not 1 <= int(periodo[4:]) <= 12:
                continue
            fila_anio = calendario.setdefault(periodo[:4], [0.0] * 12)
            fila_anio[int(periodo[4:]) - 1] += round(float(fila.get("Monto") or 0), 2)
        resultado["calendario"] = dict(sorted(calendario.items()))
        cursor.execute(
            f"""
            SELECT COUNT(*) AS Lineas,
                   SUM(CASE WHEN RTRIM(IGVExoneradoFlag) = 'S' THEN 1 ELSE 0 END) AS Exoneradas
            FROM dbo.WH_RequisicionDetalle
            WHERE RequisicionNumero = %s {filtro}
            """,
            parametros,
        )
        fila = cursor.fetchone() or {}
        lineas = int(fila.get("Lineas") or 0)
        resultado["igv_exonerado"] = lineas > 0 and int(fila.get("Exoneradas") or 0) == lineas
        return resultado
    except ERPConnectionError:
        raise
    except Exception as error:
        raise ERPQueryError(
            f"No fue posible consultar el cronograma de la requisición {requisition_number}. "
            f"Tipo de error: {type(error).__name__}."
        ) from error
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def get_cotizacion_asignada(
    requisition_number: str, company: Optional[str] = None
) -> Optional[dict[str, Any]]:
    """Cotización que Logística asignó en Spring a la requisición (la que
    imprime la ficha presupuestal del ERP): WH_Cotizacion enlazada por
    WH_RequisicionDetalle.CotizacionSecuencia. Devuelve proveedor (nombre y
    RUC), montos con y sin IGV, moneda, plazo, observación, N° de proceso,
    quién la registró (PersonaMast.Busqueda, cortado a 30 caracteres como en
    la ficha del ERP) y la fecha de aprobación de la requisición. None si aún
    no tiene cotización asignada."""
    if not requisition_number:
        return None
    connection = None
    cursor = None
    try:
        connection = get_erp_connection()
        cursor = connection.cursor(as_dict=True)
        filtro = "AND d.CompaniaSocio = %s" if company else ""
        cursor.execute(
            f"""
            SELECT TOP 1
                c.CompaniaSocio,
                c.CotizacionSecuencia,
                RTRIM(c.CotizacionNumero) AS CotizacionNumero,
                RTRIM(c.NumeroOrden) AS NumeroProceso,
                RTRIM(c.ProveedorNombre) AS ProveedorNombre,
                RTRIM(pv.Busqueda) AS ProveedorBusqueda,
                RTRIM(COALESCE(NULLIF(pv.DocumentoFiscal, ''), pv.Documento)) AS ProveedorRuc,
                c.MontoTotal,
                c.MontoTotalconIGV,
                RTRIM(c.IGVExoneradoFlag) AS IGVExoneradoFlag,
                RTRIM(c.MonedaCodigo) AS MonedaCodigo,
                c.PlazoEntrega,
                CONVERT(VARCHAR(MAX), c.ObservacionAdicional2) AS Observacion,
                RTRIM(c.UltimoUsuario) AS Usuario,
                RTRIM(us.Busqueda) AS UsuarioNombre,
                r.FechaAprobacion
            FROM dbo.WH_RequisicionDetalle AS d
            JOIN dbo.WH_Requisiciones AS r
              ON r.CompaniaSocio = d.CompaniaSocio AND r.RequisicionNumero = d.RequisicionNumero
            JOIN dbo.WH_Cotizacion AS c
              ON c.CompaniaSocio = d.CompaniaSocio AND c.CotizacionSecuencia = d.CotizacionSecuencia
            LEFT JOIN dbo.PersonaMast AS pv ON pv.Persona = c.Proveedor
            OUTER APPLY (
                SELECT TOP 1 p.Busqueda FROM dbo.PersonaMast AS p
                WHERE RTRIM(p.CodigoUsuario) = RTRIM(c.UltimoUsuario)
            ) AS us
            WHERE d.RequisicionNumero = %s {filtro}
              AND c.AsignadoFlag = 'S'
              AND r.Estado IN ('AP', 'CO')
            ORDER BY CASE WHEN c.AsignadoFlag = 'S' THEN 0 ELSE 1 END, d.Secuencia
            """,
            tuple([requisition_number] + ([company] if company else [])),
        )
        fila = cursor.fetchone()
        if fila:
            # Una cotización puede abarcar varias secuencias del requerimiento.
            # Se suman las líneas de WH_Cotizacion una sola vez, incluso si
            # WH_RequisicionDetalle repite la secuencia para otro ejercicio.
            cursor.execute(
                """
                SELECT SUM(c.MontoTotalconIGV) AS MontoTotalconIGV,
                       SUM(c.MontoTotal) AS MontoTotal
                FROM dbo.WH_Cotizacion AS c
                WHERE c.CompaniaSocio = %s AND c.CotizacionNumero = %s
                  AND EXISTS (
                    SELECT 1 FROM dbo.WH_RequisicionDetalle AS d
                    WHERE d.CompaniaSocio = c.CompaniaSocio
                      AND d.RequisicionNumero = %s
                      AND d.CotizacionSecuencia = c.CotizacionSecuencia
                  )
                """,
                (company or fila.get("CompaniaSocio") or "00000000",
                 fila.get("CotizacionNumero"), requisition_number),
            )
            totales = cursor.fetchone() or {}
            fila["MontoTotalconIGV"] = totales.get("MontoTotalconIGV")
            fila["MontoTotal"] = totales.get("MontoTotal")
            cursor.execute(
                """
                SELECT DISTINCT d.Secuencia, c.CotizacionSecuencia,
                       c.MontoTotalconIGV
                FROM dbo.WH_RequisicionDetalle AS d
                JOIN dbo.WH_Cotizacion AS c
                  ON c.CompaniaSocio = d.CompaniaSocio
                 AND c.CotizacionSecuencia = d.CotizacionSecuencia
                WHERE d.CompaniaSocio = %s AND d.RequisicionNumero = %s
                  AND c.CotizacionNumero = %s AND c.AsignadoFlag = 'S'
                ORDER BY d.Secuencia, c.CotizacionSecuencia
                """,
                (company or fila.get("CompaniaSocio") or "00000000",
                 requisition_number, fila.get("CotizacionNumero")),
            )
            fila["LineasCotizacion"] = cursor.fetchall()
    except ERPConnectionError:
        raise
    except Exception as error:
        raise ERPQueryError(
            f"No fue posible consultar la cotización de la requisición {requisition_number}. "
            f"Tipo de error: {type(error).__name__}."
        ) from error
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()
    if not fila:
        return None
    fecha = fila.get("FechaAprobacion")
    plazo = fila.get("PlazoEntrega")
    return {
        "cotizacion": serialize_value(fila.get("CotizacionSecuencia")),
        "cotizacion_numero": clean_text(fila.get("CotizacionNumero")),
        "numero_proceso": clean_text(fila.get("NumeroProceso")),
        "proveedor_nombre": clean_text(fila.get("ProveedorNombre")) or clean_text(fila.get("ProveedorBusqueda")),
        "proveedor_ruc": clean_text(fila.get("ProveedorRuc")),
        "monto": float(fila.get("MontoTotalconIGV") or 0),
        "monto_sin_igv": float(fila.get("MontoTotal") or 0),
        "lineas": [
            {"secuencia": int(linea["Secuencia"]), "monto": float(linea["MontoTotalconIGV"] or 0)}
            for linea in fila.get("LineasCotizacion") or []
        ],
        "igv_exonerado": clean_text(fila.get("IGVExoneradoFlag")) == "S",
        "moneda": map_currency(fila.get("MonedaCodigo"))["code"],
        "plazo_dias": int(plazo) if plazo not in (None, "") else None,
        "observaciones": clean_text(fila.get("Observacion")),
        "elaborado_por": (clean_text(fila.get("UsuarioNombre")) or clean_text(fila.get("Usuario")) or "")[:30] or None,
        "fecha": fecha.date() if hasattr(fecha, "date") else fecha,
    }


def get_requirement_headers(
    claves: Iterable[tuple[Optional[str], str]],
) -> dict[tuple[str, str], dict[str, Any]]:
    """Cabeceras de varias requisiciones en UNA sola conexión.

    `claves` son pares (compañía, número). Devuelve un diccionario
    {(compañía, número): cabecera} solo con las encontradas; las que ya
    estaban en caché no se vuelven a consultar. Si el ERP no responde lanza
    ERPConnectionError / ERPQueryError (quien llama decide cómo avisarlo).
    """
    resultado: dict[tuple[str, str], dict[str, Any]] = {}
    faltantes: list[tuple[str, str]] = []
    for company, number in claves:
        clave = _clave_cabecera(company, number)
        if not clave[1] or clave in resultado or clave in faltantes:
            continue
        en_cache = _cabecera_en_cache(clave)
        if en_cache is not None:
            resultado[clave] = en_cache
        else:
            faltantes.append(clave)

    if not faltantes:
        return resultado

    connection = None
    cursor = None
    try:
        connection = get_erp_connection()
        cursor = connection.cursor(as_dict=True)

        # Lotes de 200 pares (400 parámetros): bien por debajo del límite de
        # 2100 parámetros por consulta de SQL Server.
        for inicio in range(0, len(faltantes), 200):
            lote = faltantes[inicio:inicio + 200]
            condiciones = []
            parameters: list[Any] = []
            for company, number in lote:
                if company:
                    condiciones.append("(r.RequisicionNumero = %s AND r.CompaniaSocio = %s)")
                    parameters.extend([number, company])
                else:
                    condiciones.append("(r.RequisicionNumero = %s)")
                    parameters.append(number)

            cursor.execute(
                f"""
                SELECT
                {_COLUMNAS_CABECERA}
                WHERE {" OR ".join(condiciones)}
                """,
                tuple(parameters),
            )
            for row in cursor.fetchall():
                cabecera = _format_header(row)
                _guardar_cabecera(cabecera)
                clave = _clave_cabecera(cabecera.get("compania"), cabecera.get("numero"))
                resultado.setdefault(clave, dict(cabecera))
                # Si se pidió sin compañía, también se responde por esa clave.
                if ("", clave[1]) in lote:
                    resultado.setdefault(("", clave[1]), dict(cabecera))

        return resultado

    except ERPConnectionError:
        raise
    except Exception as error:
        raise ERPQueryError(
            "No fue posible obtener las cabeceras de las requisiciones. "
            f"Tipo de error: {type(error).__name__}."
        ) from error
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


# Columnas y JOIN de la cabecera de una requisición (compartido por la
# consulta individual y la consulta por lotes).
_COLUMNAS_CABECERA = """
                RTRIM(r.CompaniaSocio) AS CompaniaSocio,
                RTRIM(r.RequisicionNumero) AS RequisicionNumero,
                RTRIM(r.Clasificacion) AS Clasificacion,
                RTRIM(r.ComprasAlmacenFlag) AS ComprasAlmacenFlag,
                RTRIM(r.AlmacenCodigo) AS AlmacenCodigo,
                RTRIM(r.MonedaCodigo) AS MonedaCodigo,
                r.FechaRequerida,
                r.FechaPreparacion,
                r.FechaRevision,
                r.FechaAprobacion,
                r.PreparadaPor,
                r.RevisadaPor,
                r.AprobadaPor,
                RTRIM(r.Departamento) AS DepartamentoRequisicion,
                RTRIM(pm.Busqueda) AS NombrePreparadaPor,
                RTRIM(pm.CodigoUsuario) AS UsuarioPreparadaPor,
                RTRIM(pm.CorreoElectronico) AS CorreoPreparadaPor,
                RTRIM(pma.Busqueda) AS NombreAprobadaPor,
                RTRIM(pma.CodigoUsuario) AS UsuarioAprobadaPor,
                RTRIM(pma.CorreoElectronico) AS CorreoAprobadaPor,
                RTRIM(hr.CENTROCOSTO) AS CentroCostoEmpleado,
                RTRIM(hr.DEPTOORGANIZACION) AS DepartamentoOrganizacion,
                r.PrecioTotal,
                r.MontoImpuestoVentas,
                r.PrioridadCodigo,
                RTRIM(r.UnidadNegocio) AS UnidadNegocio,
                RTRIM(r.UnidadReplicacion) AS UnidadReplicacion,
                RTRIM(r.Sucursal) AS Sucursal,
                CONVERT(VARCHAR(MAX), r.Comentarios) AS Comentarios,
                CONVERT(VARCHAR(MAX), r.Justificacion) AS Justificacion,
                CONVERT(VARCHAR(MAX), r.Notas) AS Notas,
                RTRIM(r.Estado) AS Estado,
                r.UltimaFechaModif,
                RTRIM(r.NumeroOrden) AS NumeroOrden,
                r.Proveedor,
                RTRIM(r.CertificacionNumero) AS CertificacionNumero,
                RTRIM(r.CertificacionEstado) AS CertificacionEstado,
                RTRIM(r.Modalidad) AS Modalidad,
                RTRIM(r.SistemaContratacion) AS SistemaContratacion,
                RTRIM(r.PlanOperativo) AS PlanOperativo
            FROM dbo.WH_Requisiciones AS r
            LEFT JOIN dbo.PersonaMast AS pm
                ON r.PreparadaPor = pm.Persona
            LEFT JOIN dbo.PersonaMast AS pma
                ON r.AprobadaPor = pma.Persona
            OUTER APPLY (
                SELECT TOP 1
                    v.CENTROCOSTO,
                    v.DEPTOORGANIZACION
                FROM dbo.VW_HR_PERSONAEMPLEADO AS v
                WHERE v.EMPLEADO = r.PreparadaPor
            ) AS hr
"""


def get_requirement_detail(
    requisition_number: str,
    company: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    """Obtiene la cabecera, responsable, área y líneas de una requisición."""
    if not requisition_number:
        raise ValueError("Debe indicar el número de requisición.")

    connection = None
    cursor = None

    try:
        connection = get_erp_connection()
        cursor = connection.cursor(as_dict=True)

        company_condition = ""
        parameters: list[Any] = [requisition_number]
        if company:
            company_condition = "AND r.CompaniaSocio = %s"
            parameters.append(company)

        query = f"""
            SELECT
                RTRIM(r.CompaniaSocio) AS CompaniaSocio,
                RTRIM(r.RequisicionNumero) AS RequisicionNumero,
                RTRIM(r.Clasificacion) AS Clasificacion,
                RTRIM(r.ComprasAlmacenFlag) AS ComprasAlmacenFlag,
                r.FechaPreparacion,
                r.FechaRequerida,
                r.FechaRevision,
                r.FechaAprobacion,
                RTRIM(r.MonedaCodigo) AS MonedaCodigo,
                RTRIM(r.AlmacenCodigo) AS AlmacenCodigo,
                RTRIM(r.Departamento) AS DepartamentoRequisicion,
                r.PreparadaPor,
                r.RevisadaPor,
                r.AprobadaPor,
                RTRIM(pm.Busqueda) AS NombrePreparadaPor,
                RTRIM(pm.CodigoUsuario) AS UsuarioPreparadaPor,
                RTRIM(pm.CorreoElectronico) AS CorreoPreparadaPor,
                RTRIM(pma.Busqueda) AS NombreAprobadaPor,
                RTRIM(pma.CodigoUsuario) AS UsuarioAprobadaPor,
                RTRIM(pma.CorreoElectronico) AS CorreoAprobadaPor,
                RTRIM(hr.CENTROCOSTO) AS CentroCostoEmpleado,
                RTRIM(hr.DEPTOORGANIZACION) AS DepartamentoOrganizacion,
                CONVERT(VARCHAR(MAX), r.Comentarios) AS Comentarios,
                CONVERT(VARCHAR(MAX), r.Justificacion) AS Justificacion,
                CONVERT(VARCHAR(MAX), r.Notas) AS Notas,
                RTRIM(r.Estado) AS Estado,
                r.PrioridadCodigo,
                r.PrecioTotal,
                r.MontoImpuestoVentas,
                RTRIM(r.NumeroOrden) AS NumeroOrden,
                r.Proveedor,
                d.Secuencia,
                RTRIM(d.Item) AS Item,
                RTRIM(d.Condicion) AS Condicion,
                RTRIM(d.Commodity) AS Commodity,
                RTRIM(d.UnidadCodigo) AS UnidadCodigo,
                CONVERT(VARCHAR(MAX), d.Descripcion) AS Descripcion,
                d.CantidadPedida AS Cantidad,
                d.PrecioUnitario,
                d.PrecioxCantidad AS DetallePrecioTotal,
                RTRIM(d.CentroCosto) AS CentroCostoDetalle,
                RTRIM(d.Estado) AS EstadoDetalle
            FROM dbo.WH_Requisiciones AS r
            LEFT JOIN dbo.PersonaMast AS pm
                ON r.PreparadaPor = pm.Persona
            LEFT JOIN dbo.PersonaMast AS pma
                ON r.AprobadaPor = pma.Persona
            OUTER APPLY (
                SELECT TOP 1
                    v.CENTROCOSTO,
                    v.DEPTOORGANIZACION
                FROM dbo.VW_HR_PERSONAEMPLEADO AS v
                WHERE v.EMPLEADO = r.PreparadaPor
            ) AS hr
            LEFT JOIN dbo.WH_RequisicionDetalle AS d
                ON r.CompaniaSocio = d.CompaniaSocio
                AND r.RequisicionNumero = d.RequisicionNumero
            WHERE r.RequisicionNumero = %s
              {company_condition}
            ORDER BY d.Secuencia
        """

        cursor.execute(query, tuple(parameters))
        rows = cursor.fetchall()
        if not rows:
            return None

        result = _format_header(rows[0])
        details: list[dict[str, Any]] = []

        for row in rows:
            if row.get("Secuencia") is None:
                continue
            details.append(
                {
                    "secuencia": serialize_value(row.get("Secuencia")),
                    "item": clean_text(row.get("Item")),
                    "condicion": clean_text(row.get("Condicion")),
                    "commodity": clean_text(row.get("Commodity")),
                    "descripcion": clean_text(row.get("Descripcion")),
                    "cantidad": serialize_value(row.get("Cantidad")),
                    "unidad": clean_text(row.get("UnidadCodigo")),
                    "precio_unitario": serialize_value(row.get("PrecioUnitario")),
                    "precio_total": serialize_value(row.get("DetallePrecioTotal")),
                    "centro_costo": clean_text(row.get("CentroCostoDetalle")),
                    "estado": clean_text(row.get("EstadoDetalle")),
                }
            )

        # La cabecera ya viene en esta misma consulta: se guarda en caché para
        # que los listados no vuelvan a pedirla.
        _guardar_cabecera(result)
        result["detalles"] = details
        return result

    except ERPConnectionError:
        raise
    except Exception as error:
        raise ERPQueryError(
            f"No fue posible obtener el detalle de la requisición {requisition_number}. "
            f"Tipo de error: {type(error).__name__}."
        ) from error
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def _safnet_query(cursor, sql: str, params: tuple) -> list[dict[str, Any]]:
    """Consulta de apoyo a los catálogos de BD_SAFNET (mismo servidor que
    BD_SPRING). Si BD_SAFNET no está disponible, devuelve [] y el formato
    se arma solo con datos de Spring."""
    try:
        cursor.execute(sql, params)
        return cursor.fetchall()
    except Exception as error:
        logger.warning("BD_SAFNET no respondió (%s); el formato se arma solo con Spring.", error)
        return []


def _linea_formulacion(documento_referencia: Optional[str]) -> Optional[str]:
    """Línea de formulación de SAFNET a partir de la referencia que Spring
    guarda en el detalle: '202601100219' (año + centro de costo + línea)
    → '20260219' (año + línea)."""
    ref = clean_text(documento_referencia) or ""
    if len(ref) == 12 and ref.isdigit():
        return ref[:4] + ref[-4:]
    return ref or None


def get_requerimiento_firmas(
    requisition_number: str,
    company: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Devuelve el estado de los pasos de firma que imprime el formato.

    SAFNET registra las firmas en pasos M/A y el estado 2 indica que el paso
    fue cerrado. Si no hay pasos SAFNET, se revisan las tres fechas y personas
    de Spring, como en la alternativa del formato.
    """
    if not requisition_number:
        raise ValueError("Debe indicar el número de requisición.")

    connection = None
    cursor = None
    safnet = None
    try:
        connection = get_erp_connection()
        cursor = connection.cursor(as_dict=True)
        safnet = get_safnet_connection()
        sc = safnet.cursor(as_dict=True) if safnet else cursor
        pasos = _safnet_query(
            sc,
            """
            SELECT RTRIM(p.cPaso) AS Paso, RTRIM(p.cCodEmpleado) AS Empleado,
                   p.dFecPaso AS Fecha, RTRIM(p.cEstadoPaso) AS Estado
            FROM BD_SAFNET.Gestion.tbl_mvto_Paso_Requerimiento AS p
            WHERE RTRIM(p.CnumRequerimiento) = %s
              AND RTRIM(p.cTipoPaso) IN ('M', 'A')
            ORDER BY p.cPaso, p.dFecPaso
            """,
            (requisition_number,),
        )
        ultimo_por_paso: dict[str, dict[str, Any]] = {}
        for paso in pasos:
            ultimo_por_paso[paso["Paso"]] = paso
        if ultimo_por_paso:
            return [
                {
                    "persona": paso.get("Empleado"),
                    "fecha": paso.get("Fecha"),
                    "cerrado": clean_text(paso.get("Estado")) == "2",
                }
                for _, paso in sorted(ultimo_por_paso.items())
            ]

        company_condition = ""
        parameters: list[Any] = [requisition_number]
        if company:
            company_condition = "AND CompaniaSocio = %s"
            parameters.append(company)
        cursor.execute(
            f"""
            SELECT PreparadaPor, FechaPreparacion, RevisadaPor, FechaRevision,
                   AprobadaPor, FechaAprobacion
            FROM dbo.WH_Requisiciones
            WHERE RequisicionNumero = %s {company_condition}
            """,
            tuple(parameters),
        )
        header = cursor.fetchone() or {}
        return [
            {"persona": header.get(persona), "fecha": header.get(fecha),
             "cerrado": bool(header.get(persona) and header.get(fecha))}
            for persona, fecha in (
                ("PreparadaPor", "FechaPreparacion"),
                ("RevisadaPor", "FechaRevision"),
                ("AprobadaPor", "FechaAprobacion"),
            )
        ]
    except ERPConnectionError:
        raise
    except Exception as error:
        raise ERPQueryError(
            f"No fue posible verificar las firmas de la requisición {requisition_number}. "
            f"Tipo de error: {type(error).__name__}."
        ) from error
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()
        if safnet is not None:
            safnet.close()


def get_formato_requerimiento(
    requisition_number: str,
    company: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    """Datos del formato de requerimiento tal como lo imprime SAFNET GESTION
    ("Requerimiento N° AAAA-NNNNNN").

    Los montos, fechas y firmantes salen de Spring (BD_SPRING, al día). Los
    códigos y nombres propios de SAFNET (centro gestor, centro de costo,
    componente, cargo de cada firmante) salen de los catálogos de BD_SAFNET
    de este mismo servidor, enlazados por la línea de formulación.
    Firmantes: elaborado (PreparadaPor), jefe (responsable superior del
    centro de costo, SY_DocumentoResponsable 'RQ') y gerente (AprobadaPor).
    Solo lectura.
    """
    if not requisition_number:
        raise ValueError("Debe indicar el número de requisición.")

    connection = None
    cursor = None
    safnet = None
    try:
        connection = get_erp_connection()
        cursor = connection.cursor(as_dict=True)
        # SAFNET en uso (SRVBDCENTER); si no hay conexión, la copia de
        # BD_SAFNET del servidor del ERP (mismos nombres de tabla).
        safnet = get_safnet_connection()
        sc = safnet.cursor(as_dict=True) if safnet else cursor

        company_condition = ""
        parameters: list[Any] = [requisition_number]
        if company:
            company_condition = "AND r.CompaniaSocio = %s"
            parameters.append(company)

        cursor.execute(
            f"""
            SELECT TOP 1
                RTRIM(r.CompaniaSocio) AS CompaniaSocio,
                RTRIM(r.RequisicionNumero) AS RequisicionNumero,
                RTRIM(r.Clasificacion) AS Clasificacion,
                RTRIM(r.MonedaCodigo) AS MonedaCodigo,
                RTRIM(r.PAAC) AS PAAC,
                RTRIM(r.Ano) AS Ano,
                r.FechaPreparacion,
                r.FechaRevision,
                r.FechaAprobacion,
                r.PreparadaPor,
                r.RevisadaPor,
                r.AprobadaPor,
                r.PrecioTotal,
                r.MontoImpuestoVentas,
                resp.CCSupResponsable AS Jefe,
                CONVERT(VARCHAR(MAX), r.Comentarios) AS Comentarios,
                CONVERT(VARCHAR(MAX), r.Justificacion) AS Justificacion,
                RTRIM(cc.LocalName) AS CentroCostoNombre
            FROM dbo.WH_Requisiciones AS r
            LEFT JOIN dbo.AC_CostCenterMst AS cc ON cc.CostCenter = r.DefaultPrime
            OUTER APPLY (
                SELECT TOP 1 ISNULL(d.CCSupResponsable, d.CCResponsable) AS CCSupResponsable
                FROM dbo.SY_DocumentoResponsable AS d
                WHERE d.CompaniaSocio = r.CompaniaSocio
                  AND d.TipoDocumento = 'RQ'
                  AND d.NumeroDocumento = r.RequisicionNumero
            ) AS resp
            WHERE r.RequisicionNumero = %s
              {company_condition}
            """,
            tuple(parameters),
        )
        header = cursor.fetchone()
        if not header:
            return None
        compania = header["CompaniaSocio"]
        anio = header.get("Ano") or ""

        cursor.execute(
            """
            SELECT
                d.Secuencia,
                d.SecuenciaRef,
                d.CantidadPedida,
                d.PrecioxCantidad,
                RTRIM(d.IGVExoneradoFlag) AS IGVExoneradoFlag,
                RTRIM(d.DocumentoReferencia) AS DocumentoReferencia,
                RTRIM(ISNULL(dist.CentroCosto, d.CentroCosto)) AS CentroCosto,
                RTRIM(ccd.LocalName) AS CentroCostoNombre,
                RTRIM(dist.ReferenciaFiscal01) AS Componente,
                RTRIM(dist.ReferenciaFiscal02) AS Clasificador,
                RTRIM(dist.ReferenciaFiscal03) AS Fuente,
                RTRIM(dist.Afe) AS Proyecto,
                RTRIM(af.englishname) AS ProyectoNombre,
                RTRIM(af.AfeGroup) AS MacroProyecto,
                RTRIM(ag.LocalName) AS MacroProyectoNombre,
                RTRIM(dist.Account) AS Cuenta,
                RTRIM(ac.LocalName) AS CuentaNombre,
                (SELECT TOP 1 RTRIM(rf.DescripcionLocal) FROM dbo.AC_ReferenciaFiscal AS rf
                  WHERE LEFT(rf.CompaniaSocio, 6) = LEFT(d.CompaniaSocio, 6)
                    AND rf.TipoReferenciaFiscal = '02'
                    AND RTRIM(rf.ReferenciaFiscal) = RTRIM(dist.ReferenciaFiscal02)
                  ORDER BY CASE WHEN rf.Ano = %s THEN 0 ELSE 1 END, rf.Ano DESC, rf.Version DESC
                ) AS ClasificadorNombre,
                (SELECT TOP 1 RTRIM(rf.DescripcionLocal) FROM dbo.AC_ReferenciaFiscal AS rf
                  WHERE LEFT(rf.CompaniaSocio, 6) = LEFT(d.CompaniaSocio, 6)
                    AND rf.TipoReferenciaFiscal = '03' AND rf.Nivel = '02'
                    AND RTRIM(rf.ReferenciaFiscal) = RTRIM(dist.ReferenciaFiscal03)
                  ORDER BY CASE WHEN rf.Ano = %s THEN 0 ELSE 1 END, rf.Ano DESC, rf.Version DESC
                ) AS FuenteNombre
            FROM dbo.WH_RequisicionDetalle AS d
            OUTER APPLY (
                SELECT TOP 1 x.ReferenciaFiscal01, x.ReferenciaFiscal02,
                       x.ReferenciaFiscal03, x.CentroCosto, x.Afe, x.Account
                FROM dbo.WH_RequisitionDistribucion AS x
                WHERE x.CompaniaSocio = d.CompaniaSocio
                  AND x.RequisicionNumero = d.RequisicionNumero
                  AND x.Secuencia = d.Secuencia
                ORDER BY x.Linea
            ) AS dist
            LEFT JOIN dbo.AC_CostCenterMst AS ccd ON ccd.CostCenter = ISNULL(dist.CentroCosto, d.CentroCosto)
            LEFT JOIN dbo.afemst AS af ON af.afe = dist.Afe
            LEFT JOIN dbo.AC_AfeGroups AS ag ON RTRIM(ag.AfeGroup) = RTRIM(af.AfeGroup)
            LEFT JOIN dbo.accountmst AS ac ON ac.Account = dist.Account
            WHERE d.CompaniaSocio = %s
              AND d.RequisicionNumero = %s
            ORDER BY d.Secuencia
            """,
            (anio, anio, compania, header["RequisicionNumero"]),
        )
        detail_rows = cursor.fetchall()

        importes_items, importe_total = calcular_importes_formato(
            detail_rows, header.get("PrecioTotal"), header.get("MontoImpuestoVentas")
        )
        items: list[dict[str, Any]] = []
        area_codigo = area_nombre = None
        for row, importe_item in zip(detail_rows, importes_items):
            linea = _linea_formulacion(row.get("DocumentoReferencia"))
            # Datos SAFNET de la línea de formulación (centro gestor/costo).
            form = _safnet_query(
                sc,
                """
                SELECT TOP 1 RTRIM(f.cCodCeGe) AS CeGe, RTRIM(g.vNomCeGe) AS CeGeNombre,
                       RTRIM(f.cCodCeCo) AS CeCo, RTRIM(c.vNomCeCo) AS CeCoNombre
                FROM BD_SAFNET.Formulacion.tbl_mvto_Formulacion AS f
                LEFT JOIN BD_SAFNET.Formulacion.tbl_msto_CentroGestor AS g ON g.cCodCeGe = f.cCodCeGe
                LEFT JOIN BD_SAFNET.Formulacion.tbl_msto_CentroCosto AS c ON c.cCodCeCo = f.cCodCeCo
                WHERE RTRIM(f.cCodFormulacion) = %s
                """,
                (linea or "",),
            )
            form = form[0] if form else {}
            componente = clean_text(row.get("Componente"))
            comp = _safnet_query(
                sc,
                """
                SELECT TOP 1 RTRIM(vNomComponente) AS Nombre
                FROM BD_SAFNET.Proyecto.tbl_msto_Proyecto_Componente
                WHERE RTRIM(cCodComponente) = %s AND RTRIM(cCodProyecto) = %s
                """,
                (componente or "", clean_text(row.get("Proyecto")) or ""),
            )
            componente_nombre = (
                clean_text(comp[0].get("Nombre")) if comp
                else ("General" if componente == "9999" else None)
            )

            total = float(importe_item)

            if area_codigo is None and form.get("CeGe"):
                area_codigo = clean_text(form.get("CeGe"))
                area_nombre = clean_text(form.get("CeGeNombre"))

            items.append({
                "item": serialize_value(row.get("Secuencia")),
                "linea_formulacion": linea,
                "fuente": clean_text(row.get("Fuente")),
                "fuente_nombre": clean_text(row.get("FuenteNombre")),
                "anio": anio,
                "total": round(total, 2),
                "centro_costo": clean_text(form.get("CeCo")) or clean_text(row.get("CentroCosto")),
                "centro_costo_nombre": clean_text(form.get("CeCoNombre")) or clean_text(row.get("CentroCostoNombre")),
                # Spring: centro de costo, macro proyecto y la línea de la que
                # es continuación (1001 = parte del año siguiente de la 1), como
                # los imprime la ficha presupuestal del ERP.
                "secuencia_ref": serialize_value(row.get("SecuenciaRef")),
                "centro_costo_erp": clean_text(row.get("CentroCosto")),
                "centro_costo_erp_nombre": clean_text(row.get("CentroCostoNombre")),
                "macro_proyecto": clean_text(row.get("MacroProyecto")),
                "macro_proyecto_nombre": clean_text(row.get("MacroProyectoNombre")),
                "proyecto": clean_text(row.get("Proyecto")),
                "proyecto_nombre": clean_text(row.get("ProyectoNombre")),
                "componente": componente,
                "componente_nombre": componente_nombre,
                "clasificador": clean_text(row.get("Clasificador")),
                "clasificador_nombre": clean_text(row.get("ClasificadorNombre")),
                "cuenta": clean_text(row.get("Cuenta")),
                "cuenta_nombre": clean_text(row.get("CuentaNombre")),
            })

        def _firmante(persona: Any, fecha: Any, cargo_paso: Optional[str] = None) -> Optional[dict[str, Any]]:
            if persona in (None, "", 0):
                return None
            codigo = str(persona).strip()
            # Nombre como lo imprime SAFNET (apellidos + primer nombre) y
            # "cargo" = centro gestor con el que firma sus pasos.
            datos = _safnet_query(
                sc,
                """
                SELECT TOP 1
                    RTRIM(RTRIM(e.vPriApellido) + ' ' + RTRIM(ISNULL(e.vSegApellido, '')) + ' ' + RTRIM(e.vPriNombre)) AS Nombre,
                    (SELECT TOP 1 RTRIM(g.vNomCeGe)
                       FROM BD_SAFNET.Gestion.tbl_mvto_Paso_Requerimiento AS p
                       JOIN BD_SAFNET.Formulacion.tbl_msto_CentroGestor AS g ON g.cCodCeGe = p.CcodCeGe
                      WHERE RTRIM(p.cCodEmpleado) = RTRIM(e.cCodEmpleado)
                      ORDER BY p.dFecPaso DESC) AS Cargo
                FROM BD_SAFNET.RRHH.tbl_msto_empleado AS e
                WHERE RTRIM(e.cCodEmpleado) = %s
                """,
                (codigo,),
            )
            datos = datos[0] if datos else {}
            nombre = clean_text(datos.get("Nombre"))
            cargo = cargo_paso or clean_text(datos.get("Cargo"))
            if not nombre or not cargo:
                cursor.execute(
                    """
                    SELECT TOP 1 RTRIM(p.NombreCompleto) AS Nombre, RTRIM(h.Descripcion) AS Cargo
                    FROM dbo.PersonaMast AS p
                    LEFT JOIN dbo.EmpleadoMast AS e ON e.Empleado = p.Persona
                    LEFT JOIN dbo.HR_PuestoEmpresa AS h ON h.CodigoPuesto = e.CodigoCargo
                    WHERE p.Persona = %s
                    """,
                    (persona,),
                )
                spring = cursor.fetchone() or {}
                nombre = nombre or clean_text(spring.get("Nombre"))
                cargo = cargo or clean_text(spring.get("Cargo"))
            return {"nombre": nombre, "cargo": cargo, "fecha": fecha}

        clasificacion = (clean_text(header.get("Clasificacion")) or "").upper()
        moneda_codigo = clean_text(header.get("MonedaCodigo")) or ""
        numero = clean_text(header.get("RequisicionNumero")) or ""

        # Firmas: pasos M y A que aparecen en el reporte SAFNET (elaborado,
        # jefe y gerente), con su fecha, hora y centro gestor. Si un paso se
        # repitió (devuelto y reenviado), vale el último.
        pasos = _safnet_query(
            sc,
            """
            SELECT RTRIM(p.cPaso) AS Paso, RTRIM(p.cCodEmpleado) AS Empleado,
                   p.dFecPaso AS Fecha, RTRIM(g.vNomCeGe) AS CeGeNombre
            FROM BD_SAFNET.Gestion.tbl_mvto_Paso_Requerimiento AS p
            LEFT JOIN BD_SAFNET.Formulacion.tbl_msto_CentroGestor AS g ON g.cCodCeGe = p.CcodCeGe
            WHERE p.CnumRequerimiento = %s
              AND RTRIM(p.cTipoPaso) IN ('M', 'A')
                            AND RTRIM(p.cEstadoPaso) = '2'
            ORDER BY p.cPaso, p.dFecPaso
            """,
            (numero,),
        )
        ultimo_por_paso: dict[str, dict[str, Any]] = {}
        for paso in pasos:
            ultimo_por_paso[paso["Paso"]] = paso
        if ultimo_por_paso:
            firmantes = [
                _firmante(p["Empleado"], p["Fecha"], clean_text(p.get("CeGeNombre")))
                for _, p in sorted(ultimo_por_paso.items())
            ]
        else:  # Requerimiento sin pasos en SAFNET: datos de Spring.
            firmantes = [
                _firmante(header.get("PreparadaPor"), header.get("FechaPreparacion")),
                _firmante(header.get("RevisadaPor"), header.get("FechaRevision")),
                _firmante(header.get("AprobadaPor"), header.get("FechaAprobacion")),
            ]

        return {
            "numero": numero,
            "numero_formato": f"{numero[:4]}-{numero[4:]}" if len(numero) == 10 else numero,
            "tipo": "Servicio" if clasificacion == "SER" else "Bien",
            "area_codigo": area_codigo,
            "area_nombre": area_nombre or clean_text(header.get("CentroCostoNombre")),
            "detalle_contratacion": (clean_text(header.get("Comentarios")) or "").strip() or None,
            "finalidad_publica": (clean_text(header.get("Justificacion")) or "").strip() or None,
            "moneda": {"LO": "Nuevos Soles", "EX": "Dólares Americanos"}.get(moneda_codigo, moneda_codigo),
            "tipo_cambio": 0.0,
            "paac": clean_text(header.get("PAAC")),
            "items": items,
            "total": float(importe_total),
            "firmantes": firmantes,
        }

    except ERPConnectionError:
        raise
    except Exception as error:
        raise ERPQueryError(
            f"No fue posible obtener el formato de la requisición {requisition_number}. "
            f"Tipo de error: {type(error).__name__}."
        ) from error
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()
        if safnet is not None:
            safnet.close()


def get_requirement_status_summary() -> list[dict[str, Any]]:
    """Agrupa requisiciones por estado, clasificación y tipo."""
    connection = None
    cursor = None
    try:
        connection = get_erp_connection()
        cursor = connection.cursor(as_dict=True)
        cursor.execute(
            """
            SELECT
                RTRIM(Estado) AS Estado,
                RTRIM(Clasificacion) AS Clasificacion,
                RTRIM(ComprasAlmacenFlag) AS ComprasAlmacenFlag,
                COUNT(*) AS Cantidad,
                SUM(CASE WHEN FechaAprobacion IS NOT NULL THEN 1 ELSE 0 END)
                    AS ConFechaAprobacion,
                MIN(FechaAprobacion) AS PrimeraAprobacion,
                MAX(FechaAprobacion) AS UltimaAprobacion
            FROM dbo.WH_Requisiciones
            GROUP BY RTRIM(Estado), RTRIM(Clasificacion), RTRIM(ComprasAlmacenFlag)
            ORDER BY Cantidad DESC
            """
        )
        return [
            {key: serialize_value(value) for key, value in row.items()}
            for row in cursor.fetchall()
        ]
    except ERPConnectionError:
        raise
    except Exception as error:
        raise ERPQueryError(
            "No fue posible obtener el resumen de estados. "
            f"Tipo de error: {type(error).__name__}."
        ) from error
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def test_erp_connection() -> dict[str, Any]:
    """Prueba la conexión sin modificar información del ERP."""
    connection = None
    cursor = None
    try:
        # La prueba manual siempre intenta conectar, aunque haya una falla
        # reciente registrada.
        connection = get_erp_connection(respetar_corte=False)
        cursor = connection.cursor(as_dict=True)
        cursor.execute(
            """
            SELECT
                @@SERVERNAME AS Servidor,
                DB_NAME() AS BaseDatos,
                SYSTEM_USER AS UsuarioConectado,
                GETDATE() AS FechaServidor
            """
        )
        server_info = cursor.fetchone()
        if not server_info:
            raise ERPQueryError("SQL Server no devolvió información técnica.")
        _limpiar_falla_erp()

        cursor.execute(
            """
            SELECT COUNT(*) AS Cantidad
            FROM dbo.WH_Requisiciones
            WHERE Clasificacion = 'SER'
              AND ComprasAlmacenFlag = 'C'
              AND FechaAprobacion IS NOT NULL
            """
        )
        count_info = cursor.fetchone() or {}
        count = int(count_info.get("Cantidad") or 0)
        return {
            "status": "success",
            "server": clean_text(server_info.get("Servidor")),
            "database": clean_text(server_info.get("BaseDatos")),
            "connected_user": clean_text(server_info.get("UsuarioConectado")),
            "server_date": serialize_value(server_info.get("FechaServidor")),
            "requirements_count": count,
            "message": (
                f"Conexión exitosa. {count} requisiciones cumplen el filtro preliminar."
            ),
        }
    except Exception as error:
        return {
            "status": "error",
            "error": type(error).__name__,
            "message": f"No fue posible probar la conexión con el ERP: {error}",
        }
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()
