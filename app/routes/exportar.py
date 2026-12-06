"""Exportación a Excel de los listados (Expedientes, Requerimientos ERP y
Auditoría).

Cada exportación descarga lo mismo que se ve en pantalla con los filtros
actuales, pero con TODAS las páginas, y con los mismos permisos y la misma
visibilidad que la pantalla (un analista que solo ve lo suyo solo exporta
lo suyo). Los filtros se calculan con los mismos helpers que usan las
rutas de app/routes/web/, para no duplicar la lógica.

Cada descarga queda en Auditoría (evento EXPORTACION_EXCEL).
"""

from __future__ import annotations

from datetime import date, datetime
from io import BytesIO
from typing import Any, Iterable, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import permissions
from app.db import get_db
from app.models import Auditoria, Expediente, Usuario
from app.routes import web
from app.template_filters import _a_fecha, estado_label, simbolo_moneda, sin_rutas

router = APIRouter(prefix="/exportar")

# Tope de filas de auditoría por archivo (el registro puede ser muy grande).
MAX_FILAS_AUDITORIA = 50000

_TIPO_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_FILA_ENCABEZADO = 5

_COLOR_TITULO = "0C2340"
_FILL_ENCABEZADO = PatternFill("solid", fgColor="E8EEF5")
_BORDE_ENCABEZADO = Border(bottom=Side(style="thin", color="8593A7"))
_FORMATO = {
    "monto": "#,##0.00",
    "fecha": "dd/mm/yyyy",
    "fecha_hora": "dd/mm/yyyy hh:mm",
    "entero": "0",
}


# ------------------------------------------------------------------
# Construcción del libro
# ------------------------------------------------------------------

def _valor(valor: Any, tipo: str) -> Any:
    """Convierte el valor a lo que Excel debe guardar: número, fecha o texto."""
    if valor is None or valor == "":
        return None
    if tipo == "monto":
        try:
            return float(valor)
        except (TypeError, ValueError):
            return None
    if tipo == "entero":
        try:
            return int(valor)
        except (TypeError, ValueError):
            return None
    if tipo in {"fecha", "fecha_hora"}:
        f = _a_fecha(valor)
        if f is None:
            return str(valor)
        if tipo == "fecha" and isinstance(f, datetime):
            return f.date()
        return f
    # Los textos del ERP pueden traer caracteres de control que Excel no
    # admite (p. ej. saltos de línea antiguos): se reemplazan por un espacio.
    return ILLEGAL_CHARACTERS_RE.sub(" ", str(valor))


def construir_libro(
    titulo: str,
    columnas: list[tuple[str, int, str]],
    filas: Iterable[list[Any]],
    usuario: Usuario,
    filtros_texto: str,
    nota: Optional[str] = None,
) -> tuple[bytes, int]:
    """Libro de una hoja: título, fecha de generación y filtros arriba;
    encabezado congelado con autofiltro; números y fechas con formato.
    `columnas` = [(encabezado, ancho, tipo)], tipo: texto | monto | fecha |
    fecha_hora | entero. Devuelve (contenido, cantidad de filas)."""
    libro = Workbook()
    hoja = libro.active
    hoja.title = titulo[:31]

    hoja["A1"] = titulo
    hoja["A1"].font = Font(size=14, bold=True, color=_COLOR_TITULO)
    hoja["A2"] = (
        f"Generado el {datetime.now():%d/%m/%Y %H:%M} por "
        f"{usuario.nombre_completo or usuario.correo} · Contratos Menores AMSAC"
    )
    hoja["A2"].font = Font(size=10, color="475569")
    hoja["A3"] = f"Filtros: {filtros_texto}" if filtros_texto else "Filtros: ninguno (todos los registros)"
    hoja["A3"].font = Font(size=10, color="475569")
    if nota:
        hoja["A4"] = nota
        hoja["A4"].font = Font(size=10, bold=True, color="8A5A00")

    for indice, (encabezado, ancho, _tipo) in enumerate(columnas, 1):
        celda = hoja.cell(row=_FILA_ENCABEZADO, column=indice, value=encabezado)
        celda.font = Font(bold=True, color="0F172A")
        celda.fill = _FILL_ENCABEZADO
        celda.border = _BORDE_ENCABEZADO
        celda.alignment = Alignment(vertical="center", wrap_text=True)
        hoja.column_dimensions[get_column_letter(indice)].width = ancho

    cantidad = 0
    for fila in filas:
        cantidad += 1
        numero_fila = _FILA_ENCABEZADO + cantidad
        for indice, ((_enc, _ancho, tipo), valor) in enumerate(zip(columnas, fila), 1):
            celda = hoja.cell(row=numero_fila, column=indice, value=_valor(valor, tipo))
            if tipo in _FORMATO:
                celda.number_format = _FORMATO[tipo]
            elif tipo == "texto_largo":
                celda.alignment = Alignment(wrap_text=True, vertical="top")

    ultima_columna = get_column_letter(len(columnas))
    hoja.freeze_panes = hoja.cell(row=_FILA_ENCABEZADO + 1, column=1)
    hoja.auto_filter.ref = f"A{_FILA_ENCABEZADO}:{ultima_columna}{_FILA_ENCABEZADO + max(cantidad, 1)}"
    hoja.row_dimensions[_FILA_ENCABEZADO].height = 30
    hoja.sheet_view.zoomScale = 100

    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue(), cantidad


def _descarga(contenido: bytes, prefijo: str) -> Response:
    nombre = f"{prefijo}_{date.today():%Y-%m-%d}.xlsx"
    return Response(
        content=contenido,
        media_type=_TIPO_XLSX,
        headers={
            "Content-Disposition": f"attachment; filename=\"{nombre}\"; filename*=UTF-8''{quote(nombre)}",
            "Cache-Control": "no-store",
        },
    )


def _registrar_exportacion(
    db: Session, request: Request, usuario: Usuario, reporte: str, filas: int, filtros_texto: str
) -> None:
    """Deja constancia en Auditoría. Un fallo aquí no impide la descarga."""
    try:
        db.add(Auditoria(
            usuario_id=usuario.id,
            usuario_correo=usuario.correo,
            evento="EXPORTACION_EXCEL",
            entidad="REPORTE",
            entidad_id=reporte,
            detalle=(
                f"Exportó a Excel {reporte} ({filas} fila{'' if filas == 1 else 's'}). "
                f"Filtros: {filtros_texto or 'ninguno'}."
            ),
            direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            resultado="EXITOSO",
        ))
        db.commit()
    except Exception:
        db.rollback()
        web.logger.exception("No se pudo registrar en Auditoría la exportación de %s.", reporte)


def _sin_sesion(request: Request) -> bool:
    return not isinstance(request.session.get("user"), dict)


# ------------------------------------------------------------------
# Expedientes
# ------------------------------------------------------------------

_ETIQUETA_ESTADO_FILTRO = {
    "CANCELADO": "Cancelado o rechazado",
    "PENDIENTE_ENVIO_APROBACION": "Pendiente de envío o devuelto con observaciones",
}


@router.get("/expedientes.xlsx")
def exportar_expedientes(
    request: Request,
    anio: Optional[str] = None,
    q: Optional[str] = None,
    estado: Optional[str] = None,
    etapa: Optional[str] = None,
    db: Session = Depends(get_db),
):
    if _sin_sesion(request):
        return RedirectResponse(url="/login", status_code=303)
    usuario = permissions.require_roles(
        request, db,
        *permissions.EXPEDIENTE_VIEW_ROLES,
    )
    filtro = web._consulta_expedientes(db, usuario, anio, q, estado, etapa)
    if filtro["texto"]:
        rows, erp_ok = web._buscar_expedientes_texto(db, filtro["query"], filtro["texto"])
    else:
        rows, erp_ok = db.scalars(filtro["query"]).all(), True
    items, erp_items = web._enrich_expedientes(rows)
    web._agregar_ultima_actualizacion(db, items)
    erp_ok = erp_ok and erp_items

    partes = ["todos los años" if filtro["anio_sel"] == "todos" else f"año {filtro['anio_sel']}"]
    if filtro["estado_sel"]:
        partes.append("estado: " + (
            _ETIQUETA_ESTADO_FILTRO.get(filtro["estado_sel"]) or estado_label(filtro["estado_sel"])
        ))
    if filtro["etapa_sel"]:
        partes.append("etapa: " + filtro["etapa_nombre"])
    if filtro["texto"]:
        partes.append(f"búsqueda «{filtro['texto']}»")
    if permissions.restricted_to_own_expedientes(usuario):
        partes.append("solo sus expedientes")
    filtros_texto = "; ".join(partes)

    columnas = [
        ("Código", 18, "texto"),
        ("N.° de requerimiento", 16, "texto"),
        ("Objeto de contratación", 60, "texto_largo"),
        ("Área usuaria", 34, "texto"),
        ("Moneda", 9, "texto"),
        ("Monto", 15, "monto"),
        ("Analista responsable", 30, "texto"),
        ("Estado", 30, "texto"),
        ("Fecha de creación", 13, "fecha"),
        ("Última actualización", 17, "fecha_hora"),
    ]

    def filas():
        for e in items:
            req = e["requirement"]
            analista = e["analista_responsable"]
            yield [
                e["codigo"],
                e["requisicion_numero"],
                req["objeto"] if e["erp_disponible"] else "No disponible (ERP sin respuesta)",
                req["area"] if e["erp_disponible"] else None,
                simbolo_moneda(req["moneda"], req["moneda_simbolo"]) if req["monto"] is not None else None,
                req["monto"],
                (analista["nombre"] or analista["correo"]) if analista else "Sin asignar",
                e["estado_texto"],
                e["fecha_creacion"],
                e["fecha_ultima_actualizacion"],
            ]

    nota = None if erp_ok else web._AVISO_ERP_NO_DISPONIBLE
    contenido, cantidad = construir_libro(
        "Expedientes electrónicos", columnas, filas(), usuario, filtros_texto, nota
    )
    _registrar_exportacion(db, request, usuario, "Expedientes", cantidad, filtros_texto)
    return _descarga(contenido, "expedientes")


# ------------------------------------------------------------------
# Requerimientos del ERP
# ------------------------------------------------------------------

_CLASIFICACIONES = {"SER": "Servicios", "BIE": "Bienes", "ACT": "Activos", "SUM": "Suministros"}
_ORDEN = {
    "numero": "N.° (mayor primero)",
    "numero_asc": "N.° (menor primero)",
    "fecha": "aprobación más reciente",
    "monto": "monto",
}


@router.get("/requerimientos.xlsx")
def exportar_requerimientos(
    request: Request,
    year: Optional[str] = None,
    sort: str = "numero",
    q: Optional[str] = None,
    clasificacion: Optional[str] = None,
    incluir_completados: bool = False,
    db: Session = Depends(get_db),
):
    if _sin_sesion(request):
        return RedirectResponse(url="/login", status_code=303)
    usuario = permissions.require_roles(
        request, db,
        permissions.ADMIN, permissions.ANALISTA,
        permissions.GERENTE_GENERAL,
    )
    if not web.settings.erp_enabled:
        raise HTTPException(status_code=503, detail="La consulta al ERP Spring está deshabilitada; no hay requerimientos que exportar.")

    filters = web._filtros_requerimientos(year, sort, q, clasificacion, incluir_completados)
    try:
        requerimientos, limite_alcanzado = web._requerimientos_filtrados(filters)
    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=web._mensaje_error_tecnico(
                "No se pudieron exportar los requerimientos del ERP Spring.", error
            ),
        ) from error
    web._marcar_expedientes_de_requerimientos(db, usuario, requerimientos)

    tipo_cambio = filters["tipo_cambio"]
    partes = [f"año {filters['year']}" if filters["year"] else "todos los años"]
    partes.append("aprobados y completados" if filters["incluir_completados"] else "solo aprobados")
    if filters["clasificacion"]:
        partes.append(f"clasificación: {_CLASIFICACIONES.get(filters['clasificacion'], filters['clasificacion'])}")
    if filters["q"]:
        partes.append(f"búsqueda «{filters['q']}»")
    orden = _ORDEN.get(filters["sort"], filters["sort"])
    if filters["sort"] == "monto":
        orden = "monto en soles (mayor primero)" if tipo_cambio else "monto (soles primero, mayor a menor)"
    partes.append(f"orden: {orden}")
    filtros_texto = "; ".join(partes)

    columnas = [
        ("N.° de requerimiento", 16, "texto"),
        ("Clasificación", 13, "texto"),
        ("Documento técnico", 12, "texto"),
        ("Objeto de contratación", 60, "texto_largo"),
        ("Área usuaria", 34, "texto"),
        ("Elaborado por", 28, "texto"),
        ("Aprobado por", 28, "texto"),
        ("Fecha de aprobación", 13, "fecha"),
        ("Moneda", 9, "texto"),
        ("Monto", 15, "monto"),
    ]
    if tipo_cambio:
        columnas.append(("Equivalente en S/ (referencial)", 18, "monto"))
    columnas += [
        ("Estado en el ERP", 13, "texto"),
        ("Expediente", 18, "texto"),
    ]

    def filas():
        for r in requerimientos:
            if r.get("expediente_id"):
                expediente = r.get("expediente_codigo") if r.get("expediente_accesible") else "A cargo de otro analista"
            else:
                expediente = None
            fila = [
                r.get("numero"),
                _CLASIFICACIONES.get((r.get("clasificacion") or "").upper(), r.get("clasificacion")),
                r.get("tipo_documento_tecnico") if r.get("tipo_documento_tecnico") != "DOCUMENTO_TECNICO" else "Doc. técnico",
                r.get("objeto"),
                r.get("area"),
                r.get("preparada_por_nombre"),
                r.get("aprobada_por_nombre"),
                r.get("fecha_aprobacion"),
                simbolo_moneda(r.get("moneda"), r.get("moneda_simbolo")),
                r.get("monto"),
            ]
            if tipo_cambio:
                fila.append(r.get("monto_soles") if web._es_dolares(r) else r.get("monto"))
            fila += [r.get("estado_descripcion"), expediente]
            yield fila

    notas = []
    if tipo_cambio:
        fecha_tc = f" del {tipo_cambio['fecha']:%d/%m/%Y}" if isinstance(tipo_cambio.get("fecha"), datetime) else ""
        notas.append(
            f"Equivalente en soles con el tipo de cambio venta {tipo_cambio['valor']:.3f}{fecha_tc} ({tipo_cambio['fuente']})."
        )
    if limite_alcanzado:
        notas.append("Se exportan los 1000 requerimientos más recientes; acote por año o búsqueda para ver otros.")
    contenido, cantidad = construir_libro(
        "Requerimientos del ERP", columnas, filas(), usuario, filtros_texto, " ".join(notas) or None
    )
    _registrar_exportacion(db, request, usuario, "Requerimientos ERP", cantidad, filtros_texto)
    return _descarga(contenido, "requerimientos_erp")


# ------------------------------------------------------------------
# Auditoría
# ------------------------------------------------------------------

@router.get("/auditoria.xlsx")
def exportar_auditoria(
    request: Request,
    usuario: str = "",
    expediente_id: str = "",
    evento: str = "",
    resultado: str = "",
    desde: str = "",
    hasta: str = "",
    db: Session = Depends(get_db),
):
    if _sin_sesion(request):
        return RedirectResponse(url="/login", status_code=303)
    actual = permissions.require_roles(request, db, permissions.ADMIN)

    condiciones, filtros, _aviso = web._filtros_auditoria(
        usuario, expediente_id, evento, resultado, desde, hasta
    )
    total = db.scalar(select(func.count()).select_from(Auditoria).where(*condiciones)) or 0
    eventos = db.scalars(
        select(Auditoria).where(*condiciones).order_by(Auditoria.id.desc()).limit(MAX_FILAS_AUDITORIA)
    ).all()
    ids_expediente = {x.expediente_id for x in eventos if x.expediente_id}
    codigos: dict[int, str] = {}
    lista_ids = list(ids_expediente)
    for inicio in range(0, len(lista_ids), 1000):
        codigos.update(dict(db.execute(
            select(Expediente.id, Expediente.codigo).where(Expediente.id.in_(lista_ids[inicio:inicio + 1000]))
        ).all()))

    nombres = {
        "usuario": "usuario", "expediente_id": "expediente", "evento": "evento",
        "resultado": "resultado", "desde": "desde", "hasta": "hasta",
    }
    partes = []
    for clave, valor in filtros.items():
        if not valor:
            continue
        if clave in {"evento", "resultado"}:
            valor = estado_label(valor)
        elif clave in {"desde", "hasta"}:
            f = _a_fecha(valor)
            valor = f.strftime("%d/%m/%Y") if f else valor
        partes.append(f"{nombres[clave]}: {valor}")
    filtros_texto = "; ".join(partes)

    columnas = [
        ("Fecha y hora", 17, "fecha_hora"),
        ("Evento", 34, "texto"),
        ("Expediente", 18, "texto"),
        ("Usuario", 32, "texto"),
        ("Entidad", 26, "texto"),
        ("ID de entidad", 12, "texto"),
        ("Resultado", 12, "texto"),
        ("Detalle", 80, "texto_largo"),
        ("Dirección IP", 15, "texto"),
    ]

    def filas():
        for x in eventos:
            yield [
                x.fecha_evento,
                estado_label(x.evento) if x.evento else "Sin evento",
                codigos.get(x.expediente_id) or (f"#{x.expediente_id}" if x.expediente_id else None),
                x.usuario_correo or "Usuario no identificado",
                estado_label(x.entidad) if x.entidad else None,
                x.entidad_id,
                estado_label(x.resultado or "SIN_RESULTADO"),
                # Excel admite hasta 32 767 caracteres por celda.
                sin_rutas(x.detalle)[:32000] if x.detalle else None,
                x.direccion_ip,
            ]

    nota = None
    if total > MAX_FILAS_AUDITORIA:
        nota = (
            f"Se exportan los {MAX_FILAS_AUDITORIA:,} eventos más recientes de {total:,}. "
            "Acote por fechas para exportar el resto."
        ).replace(",", " ")
    contenido, cantidad = construir_libro(
        "Registro de auditoría", columnas, filas(), actual, filtros_texto, nota
    )
    _registrar_exportacion(db, request, actual, "Auditoría", cantidad, filtros_texto)
    return _descarga(contenido, "auditoria")
