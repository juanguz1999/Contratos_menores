from app.services.conversaciones_aprobacion import conversaciones_aprobacion
from app.services.documentos_tecnicos import cargar as cargar_datos_tecnicos
"""Listado y detalle de expedientes, visor de documentos, RUC y sugerencias del SEACE."""

import asyncio
import html
import json
import re
import time
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable, Optional
from urllib.parse import quote, urlencode

from fastapi import Depends, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from sqlalchemy import func, select
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app import proceso
from app.template_filters import fecha_hora, moneda
from app.db import get_db
from app.integrations.erp import (
    ERPConnectionError,
    ERPQueryError,
    get_formato_requerimiento,
    get_ordenes_de_requisicion,
    get_requirement_detail,
)
from app.integrations.json_pe import get_ruc_data
from app.tipo_proveedor import tipo_persona
from app.integrations.oece import get_rnp_data
from app.models import (
    Auditoria,
    CriterioEvaluacion,
    Documento,
    FichaPresupuestal,
    FirmaOrden,
    Expediente,
    HistorialEstado,
    OrdenExpediente,
    ParticipanteExpediente,
    Proveedor,
    RevisionAprobador,
    SeleccionProveedor,
    Subsanacion,
    TdrFirmado,
    TdrFirmadoRevision,
    Usuario,
)
from app.services import firma_orden as firma_orden_service
from app.services import flujos
from app.services import sugerencias_seace
from app.services import expedientes_area
from app.services import organizacion_creadores
from app.services.archivos import EXTENSIONES_POSTOR, tipo_mime
from app.services.formato_requerimiento import (
    construir_pdf as construir_pdf_formato_requerimiento,
)
from app.services.orden_pdf import TITULOS as TITULOS_ORDEN_PDF
from app.services.ficha_presupuestal import (
    calendario_desde_json,
    calendario_sugerido,
    ficha_desde_spring,
    motivo_ficha_no_respaldada,
    importe_calendario,
)
from app.template_filters import estado_label
from app.routes.web.comun import (
    _cabeceras_erp,
    ctx,
    _documentos_aprobacion_cargados,
    _enrich_expediente,
    _enrich_expedientes,
    _estados_aprobacion,
    _le_toca_aprobar,
    logger,
    _mensaje_error_tecnico,
    _requisitos_envio_aprobacion_db,
    _reservar_correlativo,
    router,
    settings,
    templates,
    _TIPOS_DOC_APROBACION,
    _TIPOS_DOC_PRINCIPAL,
)
from app.routes.web.requerimientos import (
    _search_matcher,
)


def _consulta_expedientes(
    db: Session,
    current_user: Usuario,
    anio: Optional[str],
    q: Optional[str],
    estado: Optional[str],
    etapa: Optional[str] = None,
) -> dict[str, Any]:
    """Filtros del listado de expedientes (visibilidad, año, estado, etapa
    del proceso y texto), normalizados como los muestra la pantalla. Los
    comparten /expedientes y su exportación a Excel, para que exporten
    exactamente lo mismo.

    `condiciones_conteo` (visibilidad y año, sin estado ni etapa) es la base
    de los conteos de la barra de etapas."""
    alcance = expedientes_area.alcance_lectura(current_user)
    if not alcance.permitido:
        raise HTTPException(403, "No se pudo verificar un área o una asignación que permita consultar expedientes.")
    condiciones = []
    visibilidad = expedientes_area.filtro_area(current_user, alcance)
    if visibilidad is not None:
        condiciones.append(visibilidad)
    condiciones_conteo = list(condiciones)

    # El año del expediente es el de creación, no el año que aparece en el
    # número de requerimiento del ERP.
    resumen = db.execute(
        select(Expediente.fecha_creacion, Expediente.estado).where(*condiciones)
    ).all()

    estados_disponibles = sorted({estado_fila for _, estado_fila in resumen if estado_fila})
    # Se acepta cualquier estado del proceso, exista o no hoy entre los
    # expedientes: un enlace a "?estado=PENDIENTE_APROBACION" debe filtrar
    # de verdad (y mostrar "No hay expedientes en aprobación"), no caer en
    # "Todos los estados" y listar lo que no se pidió.
    estado = (estado or "").strip().upper()
    estado_sel = estado if estado in estados_disponibles or estado in proceso.ESTADOS_EXPEDIENTE else ""
    if estado_sel and estado_sel not in estados_disponibles:
        estados_disponibles = sorted(estados_disponibles + [estado_sel])
    if estado_sel:
        condiciones.append(Expediente.estado == estado_sel)

    # Si se busca un texto sin elegir año (p. ej. desde el buscador global),
    # se busca en todos los años para no ocultar el expediente buscado.
    texto = (q or "").strip()
    if texto and not anio:
        anio = "todos"

    # Filtro por año de creación. Por defecto, el año en
    # curso; "todos" muestra todos los años.
    anio_actual = str(datetime.now().year)
    anio_sel = anio if anio == "todos" or (re.fullmatch(r"[0-9]{4}", anio or "") and 1 <= int(anio) < 9999) else anio_actual
    anios = sorted(
        {str(fecha.year) for fecha, _ in resumen if fecha} | {anio_actual},
        reverse=True,
    )
    if anio_sel != "todos":
        inicio_anio = datetime(int(anio_sel), 1, 1)
        fin_anio = datetime(int(anio_sel) + 1, 1, 1)
        condiciones.extend((Expediente.fecha_creacion >= inicio_anio, Expediente.fecha_creacion < fin_anio))
        condiciones_conteo.extend((Expediente.fecha_creacion >= inicio_anio, Expediente.fecha_creacion < fin_anio))

    # Etapa del proceso (barra de 7 pasos): misma definición que el detalle.
    etapa_def = proceso.etapa_por_clave(etapa)
    etapa_sel = etapa_def["clave"] if etapa_def else ""
    if etapa_def:
        condiciones.append(Expediente.estado.in_(etapa_def["estados"]))

    query = _query_expedientes(condiciones)
    return {
        "condiciones": condiciones,
        "condiciones_conteo": condiciones_conteo,
        "etapa_sel": etapa_sel,
        "etapa_nombre": etapa_def["nombre"] if etapa_def else "",
        "query": query,
        "texto": texto,
        "anio_sel": anio_sel,
        "anio_actual": anio_actual,
        "anios": anios,
        "estado_sel": estado_sel,
        "estados_disponibles": estados_disponibles,
        "estado_nombre": etiqueta_filtro_estado(estado_sel) if estado_sel else "",
        "estado_frase": _frase_estado_vacio(estado_sel) if estado_sel else "",
    }


# Texto del filtro "Estado" de /expedientes (y de su exportación) cuando el
# código no basta: un pendiente de envío puede estar en preparación, listo
# o devuelto, y un cancelado puede ser un rechazo del aprobador.
_ETIQUETAS_FILTRO_ESTADO = {
    "PENDIENTE_ENVIO_APROBACION": "En preparación o listo para enviar (incluye devueltos)",
    "PENDIENTE_APROBACION": "En aprobación",
    "CANCELADO": "Cancelado o rechazado",
}


def etiqueta_filtro_estado(estado: str) -> str:
    """Nombre del estado en el desplegable de /expedientes."""
    return _ETIQUETAS_FILTRO_ESTADO.get(estado, estado_label(estado))


def _frase_estado_vacio(estado: str) -> str:
    """Completa "No hay expedientes …" cuando el filtro por estado no
    encuentra nada: "en aprobación", "en preparación", "cancelados o
    rechazados" o, en general, "con el estado «…»"."""
    frases = {
        "PENDIENTE_APROBACION": "en aprobación",
        "PENDIENTE_ENVIO_APROBACION": "en preparación",
        "CANCELADO": "cancelados o rechazados",
        "CULMINADO": "culminados",
    }
    return frases.get(estado) or f"con el estado «{estado_label(estado)}»"


def _query_expedientes(condiciones: list[Any]):
    """Expedientes que cumplen las condiciones, el más reciente primero."""
    return (
        select(Expediente)
        .options(
            selectinload(Expediente.analista_responsable).selectinload(Usuario.roles)
        )
        .where(*condiciones)
        .order_by(Expediente.id.desc())
    )


def _conteo_por_estado(db: Session, condiciones: list[Any]) -> dict[str, int]:
    """{estado: cantidad} de los expedientes que cumplen las condiciones
    (base de la barra de etapas; ver app/proceso.py)."""
    return {
        estado or "": cantidad
        for estado, cantidad in db.execute(
            select(Expediente.estado, func.count())
            .where(*condiciones)
            .group_by(Expediente.estado)
        ).all()
    }


def _buscar_expedientes_texto(db: Session, query, texto: str) -> tuple[list[Expediente], bool]:
    """Búsqueda por código, N.° de requerimiento, objeto o área (sin
    distinguir mayúsculas ni tildes). El objeto y el área vienen del ERP: se
    consultan por lotes (y quedan en caché) solo para los expedientes del
    año/estado filtrado. Devuelve (coincidencias, erp_disponible)."""
    rows = db.scalars(query).all()
    cabeceras = _cabeceras_erp(rows)
    # Misma búsqueda que en Requerimientos: todas las palabras, en
    # cualquier orden, al inicio de alguna palabra (números en cualquier
    # parte).
    coincide = _search_matcher(texto, ("codigo", "numero", "objeto", "area"))
    coincidencias = []
    for row in rows:
        erp_data = (cabeceras or {}).get(
            (
                str(row.compania_socio or "").strip(),
                str(row.requisicion_numero or "").strip(),
            ),
            {},
        )
        if coincide({
            "codigo": row.codigo,
            "numero": row.requisicion_numero,
            "objeto": erp_data.get("objeto"),
            "area": erp_data.get("area"),
        }):
            coincidencias.append(row)
    return coincidencias, cabeceras is not None


def _agregar_ultima_actualizacion(db: Session, items: list[dict[str, Any]]) -> None:
    """Última actualización de cada expediente: el cambio más reciente entre
    su fecha de modificación y su historial de estados (una consulta por
    lote de 1000)."""
    ids = [item["id"] for item in items]
    ultimos_cambios: dict[int, datetime] = {}
    for inicio in range(0, len(ids), 1000):
        ultimos_cambios.update(dict(db.execute(
            select(HistorialEstado.expediente_id, func.max(HistorialEstado.fecha_cambio))
            .where(HistorialEstado.expediente_id.in_(ids[inicio:inicio + 1000]))
            .group_by(HistorialEstado.expediente_id)
        ).all()))
    for item in items:
        fechas = [
            f for f in (item["fecha_modificacion"], ultimos_cambios.get(item["id"]))
            if f is not None
        ]
        item["fecha_ultima_actualizacion"] = max(fechas) if fechas else item["fecha_creacion"]


@router.get("/expedientes", response_class=HTMLResponse)
def expedientes(
    request: Request,
    anio: Optional[str] = None,
    q: Optional[str] = None,
    estado: Optional[str] = None,
    etapa: Optional[str] = None,
    page: int = 1,
    db: Session = Depends(get_db),
):
    if not isinstance(request.session.get("user"), dict):
        return RedirectResponse(url="/login", status_code=303)
    current_user = permissions.require_roles(
        request, db,
        *permissions.EXPEDIENTE_VIEW_ROLES,
    )

    por_pagina = 25
    page = max(1, page)

    filtro = _consulta_expedientes(db, current_user, anio, q, estado, etapa)
    condiciones = filtro["condiciones"]
    query = filtro["query"]
    texto = filtro["texto"]
    anio_sel = filtro["anio_sel"]
    anio_actual = filtro["anio_actual"]
    anios = filtro["anios"]
    estado_sel = filtro["estado_sel"]
    estados_disponibles = filtro["estados_disponibles"]
    etapa_sel = filtro["etapa_sel"]

    erp_disponible = True
    if texto:
        # La búsqueda se hace sobre la base (visibilidad y año) para contar
        # por etapa lo que coincide; luego se aplican estado y etapa.
        base_rows, erp_disponible = _buscar_expedientes_texto(
            db, _query_expedientes(filtro["condiciones_conteo"]), texto
        )
        conteo_estados = proceso.contar_estados(row.estado for row in base_rows)
        estados_etapa = (proceso.etapa_por_clave(etapa_sel) or {}).get("estados")
        coincidencias = [
            row for row in base_rows
            if (not estado_sel or row.estado == estado_sel)
            and (not estados_etapa or row.estado in estados_etapa)
        ]
        total_items = len(coincidencias)
        total_pages = (total_items + por_pagina - 1) // por_pagina
        if total_pages and page > total_pages:
            page = total_pages
        pagina_rows = coincidencias[(page - 1) * por_pagina:page * por_pagina]
    else:
        total_items = db.scalar(
            select(func.count()).select_from(Expediente).where(*condiciones)
        ) or 0
        total_pages = (total_items + por_pagina - 1) // por_pagina
        if total_pages and page > total_pages:
            page = total_pages
        pagina_rows = db.scalars(
            query.offset((page - 1) * por_pagina).limit(por_pagina)
        ).all()
        conteo_estados = _conteo_por_estado(db, filtro["condiciones_conteo"])

    items, erp_pagina = _enrich_expedientes(pagina_rows)
    erp_disponible = erp_disponible and erp_pagina
    _agregar_ultima_actualizacion(db, items)
    # La devolución sigue vigente hasta el reenvío, pero el listado debe
    # distinguir los casos cuya nueva versión documental ya se incorporó.
    devueltos_ids = [item["id"] for item in items if item["devuelto"]]
    if devueltos_ids:
        ultimas_devoluciones = {}
        for rev in db.scalars(
            select(RevisionAprobador)
            .where(
                RevisionAprobador.expediente_id.in_(devueltos_ids),
                RevisionAprobador.etapa == "EXPEDIENTE",
                RevisionAprobador.decision == "DEVUELTO_CON_OBSERVACIONES",
            )
            .order_by(RevisionAprobador.id.desc())
        ):
            ultimas_devoluciones.setdefault(rev.expediente_id, rev.fecha_revision)
        tdrs = db.scalars(
            select(TdrFirmado).where(
                TdrFirmado.expediente_id.in_(devueltos_ids),
                TdrFirmado.correccion_de_id.is_not(None),
            )
        ).all()
        usos = {}
        if tdrs:
            for uso in db.scalars(
                select(TdrFirmadoRevision).where(
                    TdrFirmadoRevision.tdr_id.in_([tdr.id for tdr in tdrs]),
                    TdrFirmadoRevision.accion == "USADO_EN_EXPEDIENTE",
                )
            ):
                usos[uso.tdr_id] = max(usos.get(uso.tdr_id, uso.fecha), uso.fecha)
        correcciones_listas = {
            tdr.expediente_id for tdr in tdrs
            if tdr.expediente_id in ultimas_devoluciones
            and usos.get(tdr.id, datetime.min) >= ultimas_devoluciones[tdr.expediente_id]
        }
        for item in items:
            item["correccion_lista"] = item["id"] in correcciones_listas

    # Enlaces de paginación conservando los filtros.
    filtros_url = {"anio": anio_sel}
    if texto:
        filtros_url["q"] = texto
    if estado_sel:
        filtros_url["estado"] = estado_sel
    if etapa_sel:
        filtros_url["etapa"] = etapa_sel

    # Barra de etapas: cada bloque filtra por su etapa conservando año,
    # búsqueda y estado (y vuelve a la página 1).
    filtros_barra = {k: v for k, v in filtros_url.items() if k != "etapa"}
    barra = proceso.barra(conteo_estados, etapa_sel)
    for bloque in (*barra["etapas"], barra["cancelados"]):
        bloque["url"] = "/expedientes?" + urlencode({**filtros_barra, "etapa": bloque["clave"]})
    barra["url_todas"] = "/expedientes?" + urlencode(filtros_barra)
    barra["ambito"] = (
        f"que coinciden con «{texto}»" if texto
        else ("de todos los años" if anio_sel == "todos" else f"de {anio_sel}")
    )
    filtros_estado = {"anio": anio_sel}
    if texto:
        filtros_estado["q"] = texto
    grupos_estado = [
        {
            "value": codigo,
            "label": estado_label(codigo),
            "count": cantidad,
            "active": codigo == estado_sel,
            "url": "/expedientes?" + urlencode({**filtros_estado, "estado": codigo}),
        }
        for codigo, cantidad in sorted(
            conteo_estados.items(), key=lambda par: (proceso.etapa_de_estado(par[0]) or {}).get("n") or 99
        ) if cantidad > 0
    ]

    def _url_pagina(numero: int) -> str:
        return "/expedientes?" + urlencode({**filtros_url, "page": numero})

    pagination = {
        "page": page,
        "per_page": por_pagina,
        "total_items": total_items,
        "total_pages": total_pages,
        "has_prev": page > 1,
        "has_next": page < total_pages,
        "prev_url": _url_pagina(page - 1) if page > 1 else None,
        "next_url": _url_pagina(page + 1) if page < total_pages else None,
        "desde": (page - 1) * por_pagina + 1 if total_items else 0,
        "hasta": (page - 1) * por_pagina + len(items),
    }

    vue_items = []
    for item in items:
        req = item.get("requirement") or {}
        actualizado = item.get("fecha_ultima_actualizacion") or item.get("fecha_creacion")
        analista = item.get("analista_responsable")
        vue_items.append({
            "id": item["id"], "codigo": item["codigo"],
            "requisicion": req.get("number") or "", "objeto": req.get("objeto") or "",
            "area": req.get("area") or "", "erp_disponible": bool(item.get("erp_disponible")),
            "estado_color": item.get("estado_color") or "", "estado_texto": item.get("estado_texto") or "",
            "monto": moneda(req.get("monto"), req.get("moneda"), req.get("moneda_simbolo")),
            "analista": ((analista.get("nombre") or analista.get("correo")) if isinstance(analista, dict) else (getattr(analista, "nombre", None) or getattr(analista, "correo", None))) or "Sin asignar",
            "actualizado": fecha_hora(actualizado),
            "correccion_lista": bool(item.get("correccion_lista")),
        })
    vue_state = {
        "items": vue_items, "years": anios, "year": anio_sel, "currentYear": anio_actual,
        "query": texto or "", "status": estado_sel or "", "stage": etapa_sel or "",
        "stageName": filtro["etapa_nombre"] or "", "statusPhrase": filtro["estado_frase"] or "",
        "statuses": [{"value": value, "label": etiqueta_filtro_estado(value)} for value in estados_disponibles],
        "process": barra, "statusGroups": grupos_estado,
        "allStatusesUrl": "/expedientes?" + urlencode(filtros_estado),
        "pagination": pagination, "erpAvailable": erp_disponible,
        "exportUrl": "/exportar/expedientes.xlsx?" + urlencode(filtros_url),
    }

    return templates.TemplateResponse(
        "expedientes.html",
        ctx(
            request, "expedientes",
            items=items, anios=anios, anio_sel=anio_sel,
            # Para saber si el año elegido es un filtro ("Limpiar filtros").
            anio_actual=anio_actual,
            q=texto, estado_sel=estado_sel,
            estados_disponibles=estados_disponibles,
            # Nombres del filtro de estado (una sola redacción con el chip).
            etiquetas_estado={e: etiqueta_filtro_estado(e) for e in estados_disponibles},
            estado_frase=filtro["estado_frase"],
            etapa_sel=etapa_sel, etapa_nombre=filtro["etapa_nombre"], barra=barra,
            pagination=pagination,
            erp_disponible=erp_disponible,
            # Exportar a Excel con los mismos filtros (todas las páginas).
            url_exportar="/exportar/expedientes.xlsx?" + urlencode(filtros_url),
            vue_state=vue_state,
        ),
    )


# ------------------------------------------------------------------
# Tiempos del proceso (pestaña Historial del detalle)
# ------------------------------------------------------------------
# Etapa en curso según el estado del expediente (None = proceso terminado).
_TP_ETAPA_POR_ESTADO = {
    "PENDIENTE_REGISTRO_PROVEEDORES": "Proveedores y evaluación",
    "PENDIENTE_EVALUACION": "Proveedores y evaluación",
    "EN_EVALUACION": "Proveedores y evaluación",
    "PENDIENTE_CUADRO_COMPARATIVO": "Proveedores y evaluación",
    "PENDIENTE_VALIDACION_TECNICA": "Proveedores y evaluación",
    "PENDIENTE_DEBIDA_DILIGENCIA": "Proveedores y evaluación",
    "DEBIDA_DILIGENCIA_OBSERVADA": "Proveedores y evaluación",
    "PENDIENTE_FICHA_PRESUPUESTAL": "Ficha presupuestal",
    "FICHA_PRESUPUESTAL_APROBADA": "Ficha presupuestal",
    "DOCUMENTOS_INCOMPLETOS": "Proveedores y evaluación",
    "PROVEEDOR_SELECCIONADO": "Orden de compra o servicio",
    "PENDIENTE_ORDEN": "Orden de compra o servicio",
    "ORDEN_EMITIDA": "Notificación y cierre",
    "ORDEN_NOTIFICADA": "Devolución y confirmación de la orden",
}


def _tp_nombre(usuario: Any) -> Optional[str]:
    if usuario is None:
        return None
    return getattr(usuario, "nombre_completo", None) or getattr(usuario, "correo", None)


def _tp_segundos_habiles(inicio: datetime, fin: datetime) -> float:
    """Segundos del intervalo que caen de lunes a viernes (sin feriados)."""
    from datetime import timedelta

    total = 0.0
    dia = datetime.combine(inicio.date(), datetime.min.time())
    while dia < fin:
        siguiente = dia + timedelta(days=1)
        if dia.weekday() < 5:
            desde, hasta = max(inicio, dia), min(fin, siguiente)
            if hasta > desde:
                total += (hasta - desde).total_seconds()
        dia = siguiente
    return total


def _tp_texto(segundos: float, habil: bool = False) -> str:
    sufijo = " hábil" if habil else ""
    if segundos < 86400:
        if habil:
            return "menos de 1 día hábil"
        return "menos de 1 h" if segundos < 3600 else f"{int(segundos // 3600)} h"
    dias = int(segundos // 86400)
    if dias == 1:
        return "1 día" + sufijo
    return f"{dias} días" + (" hábiles" if habil else "")


def _tiempos_proceso(
    expediente: Any,
    historial: Iterable[Any],
    revisiones: Iterable[Any],
    seleccion: Any = None,
    orden: Any = None,
    ahora: Optional[datetime] = None,
    nivel_actual: Optional[int] = None,
) -> Optional[dict[str, Any]]:
    """Etapas recorridas por el expediente con su duración, para la pestaña
    Historial. Se arma con lo que ya existe: historial de estados (envío a
    aprobación, cierre, cancelación), decisiones de los aprobadores (por
    nivel), selección del proveedor y orden registrada. Si falta un dato, la
    etapa se omite. Devuelve None si no hay nada que mostrar.

    Cada etapa va del hito anterior (o de la generación del expediente) a su
    propio hito. La duración se da en días naturales y en días hábiles
    (lunes a viernes, sin feriados)."""
    ahora = ahora or datetime.now()
    inicio = getattr(expediente, "fecha_inicio", None) or getattr(expediente, "fecha_creacion", None)
    if not isinstance(inicio, datetime):
        return None

    # (fecha, prioridad, etapa que termina, hito, quién actuó, terminal)
    eventos: list[tuple[datetime, int, str, str, Optional[str], bool]] = []
    filas = sorted(
        (h for h in historial if isinstance(getattr(h, "fecha_cambio", None), datetime)),
        key=lambda h: (h.fecha_cambio, getattr(h, "id", 0) or 0),
    )
    revs = sorted(
        (
            r for r in revisiones
            if isinstance(getattr(r, "fecha_revision", None), datetime)
            and (getattr(r, "etapa", "EXPEDIENTE") or "EXPEDIENTE") == "EXPEDIENTE"
        ),
        key=lambda r: (r.fecha_revision, getattr(r, "id", 0) or 0),
    )

    envios = [
        h for h in filas
        if h.estado_nuevo == "PENDIENTE_APROBACION" and h.estado_anterior != "PENDIENTE_APROBACION"
    ]
    for n, h in enumerate(envios):
        eventos.append((
            h.fecha_cambio, 1,
            "Preparación del expediente" if n == 0 else "Corrección y reenvío",
            "Enviado a aprobación" if n == 0 else "Reenviado a aprobación",
            _tp_nombre(getattr(h, "usuario", None)), False,
        ))

    if revs:
        for r in revs:
            nivel = f"nivel {r.nivel}" if getattr(r, "nivel", None) else ""
            etapa = "Aprobación" + (f" · {nivel}" if nivel else "")
            if r.decision == "APROBADO":
                eventos.append((r.fecha_revision, 2, etapa, f"Aprobado{(' (' + nivel + ')') if nivel else ''}",
                                _tp_nombre(getattr(r, "aprobador", None)), False))
            elif r.decision == "DEVUELTO_CON_OBSERVACIONES":
                eventos.append((r.fecha_revision, 2, etapa, "Devuelto con observaciones",
                                _tp_nombre(getattr(r, "aprobador", None)), False))
            elif r.decision == "RECHAZADO":
                eventos.append((r.fecha_revision, 2, etapa, "Rechazado",
                                _tp_nombre(getattr(r, "aprobador", None)), True))
    else:
        # Expedientes sin decisiones registradas por nivel: la salida del
        # estado "pendiente de aprobación" marca el fin de la aprobación.
        for h in filas:
            if h.estado_anterior == "PENDIENTE_APROBACION" and h.estado_nuevo not in {
                "PENDIENTE_APROBACION", "CANCELADO"
            }:
                devuelto = h.estado_nuevo == "PENDIENTE_ENVIO_APROBACION"
                eventos.append((h.fecha_cambio, 2, "Aprobación",
                                "Devuelto con observaciones" if devuelto else "Aprobado",
                                _tp_nombre(getattr(h, "usuario", None)), False))

    fecha_sel = getattr(seleccion, "fecha_seleccion", None) if seleccion is not None else None
    if isinstance(fecha_sel, datetime):
        eventos.append((fecha_sel, 3, "Proveedores y evaluación", "Proveedor seleccionado",
                        _tp_nombre(getattr(seleccion, "analista_responsable", None)), False))

    fecha_orden = getattr(orden, "fecha_registro", None) if orden is not None else None
    if isinstance(fecha_orden, datetime):
        eventos.append((fecha_orden, 4, "Orden de compra o servicio", "Orden registrada",
                        _tp_nombre(getattr(orden, "registrado_por", None)), False))

    notificacion = next((h for h in filas if h.estado_nuevo == "ORDEN_NOTIFICADA"), None)
    if notificacion is not None:
        eventos.append((notificacion.fecha_cambio, 5, "Notificación y cierre", "Orden enviada al proveedor",
                        _tp_nombre(getattr(notificacion, "usuario", None)), False))
    cierre = next((h for h in filas if h.estado_nuevo == "CULMINADO"), None)
    if cierre is not None:
        eventos.append((cierre.fecha_cambio, 6, "Devolución y confirmación de la orden", "Culminación confirmada",
                        _tp_nombre(getattr(cierre, "usuario", None)), True))
    elif getattr(expediente, "estado", None) == "CULMINADO" and isinstance(
        getattr(expediente, "fecha_cierre", None), datetime
    ):
        eventos.append((expediente.fecha_cierre, 6, "Devolución y confirmación de la orden", "Culminación confirmada", None, True))

    if not any(e[5] for e in eventos):
        cancelado = next((h for h in filas if h.estado_nuevo == "CANCELADO"), None)
        if cancelado is not None:
            eventos.append((cancelado.fecha_cambio, 6, "Hasta la cancelación", "Cancelado",
                            _tp_nombre(getattr(cancelado, "usuario", None)), True))

    eventos.sort(key=lambda e: (e[0], e[1]))
    # Lo registrado después de un hito final (p. ej. una corrección de
    # estado) no abre etapas nuevas.
    fin_idx = next((i for i, e in enumerate(eventos) if e[5]), None)
    if fin_idx is not None:
        eventos = eventos[: fin_idx + 1]

    etapas: list[dict[str, Any]] = []
    desde, hito_desde = inicio, "Expediente generado"
    for fecha, _, nombre, hito, actor, _terminal in eventos:
        if fecha < desde:
            fecha = desde
        etapas.append({
            "nombre": nombre, "inicio": desde, "fin": fecha, "desde": hito_desde, "hito": hito,
            "actor": actor, "en_curso": False,
        })
        desde, hito_desde = fecha, hito

    estado = getattr(expediente, "estado", None) or ""
    en_curso = None
    if fin_idx is None and estado != "CANCELADO":
        if estado == "PENDIENTE_ENVIO_APROBACION":
            en_curso = "Corrección y reenvío" if envios else "Preparación del expediente"
        elif estado == "PENDIENTE_APROBACION":
            ultimo_envio = envios[-1].fecha_cambio if envios else inicio
            niveles = [
                r.nivel for r in revs
                if r.decision == "APROBADO" and r.fecha_revision >= ultimo_envio and getattr(r, "nivel", None)
            ]
            nivel = nivel_actual or (max(niveles) + 1 if niveles else None)
            en_curso = f"Aprobación · nivel {nivel}" if nivel else "Aprobación"
        else:
            en_curso = _TP_ETAPA_POR_ESTADO.get(estado)
    if en_curso:
        etapas.append({
            "nombre": en_curso, "inicio": desde, "fin": None, "desde": hito_desde, "hito": None,
            "actor": None, "en_curso": True,
        })
    if not etapas:
        return None

    for etapa in etapas:
        fin = etapa["fin"] or max(ahora, etapa["inicio"])
        segundos = max((fin - etapa["inicio"]).total_seconds(), 0.0)
        habiles = _tp_segundos_habiles(etapa["inicio"], fin)
        etapa["segundos"] = segundos
        etapa["duracion"] = _tp_texto(segundos)
        etapa["habiles"] = _tp_texto(habiles, habil=True)
        etapa["mas_lenta"] = False

    total = sum(e["segundos"] for e in etapas)
    for etapa in etapas:
        etapa["peso"] = round(etapa["segundos"] / total * 100, 2) if total else round(100 / len(etapas), 2)
    if len(etapas) >= 2 and total > 0:
        max(etapas, key=lambda e: e["segundos"])["mas_lenta"] = True

    fin_total = etapas[-1]["fin"] or max(ahora, inicio)
    return {
        "etapas": etapas,
        "en_curso": bool(en_curso),
        "inicio": inicio,
        "fin": None if en_curso else fin_total,
        "total": _tp_texto(max((fin_total - inicio).total_seconds(), 0.0)),
        "total_habiles": _tp_texto(_tp_segundos_habiles(inicio, fin_total), habil=True),
    }


@router.get("/expedientes/{eid}", response_class=HTMLResponse)
def detail(eid: int, request: Request, db: Session = Depends(get_db)):
    if not isinstance(request.session.get("user"), dict):
        return RedirectResponse(url="/login", status_code=303)
    current_user = permissions.require_roles(
        request, db,
        *permissions.EXPEDIENTE_VIEW_ROLES,
    )

    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_ver(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")

    docs = db.scalars(
        select(Documento)
        .where(Documento.expediente_id == eid, Documento.estado_documento == "VIGENTE")
        .order_by(Documento.id.desc())
    ).all()
    # Un CV ya vinculado a un proveedor se muestra en su tarjeta, no aquí.
    # Un CV histórico sin proveedor (cargado antes de este cambio) sigue
    # apareciendo aquí para no perderlo de vista.
    # Los anexos para la aprobación se muestran en su propio bloque.
    # La cotización de un proveedor, igual que su CV, va en su tarjeta.
    docs_tecnicos = [
        d for d in docs
        if (d.tipo_documento not in _TIPOS_DOC_POR_PROVEEDOR or d.proveedor_id is None)
        and d.tipo_documento not in _TIPOS_DOC_APROBACION
        and d.tipo_documento != "FORMATO_REQUERIMIENTO"
    ]
    doc_formato = next(
        (d for d in docs if d.tipo_documento == "FORMATO_REQUERIMIENTO"), None
    )
    doc_proveedores = next((d for d in docs if d.tipo_documento == "PROVEEDORES_PROPUESTOS"), None)
    doc_informe = next((d for d in docs if d.tipo_documento == "INFORME_TECNICO_PREVIO"), None)
    tdr_cargado = any(d.tipo_documento == "TDR" for d in docs)
    # El documento técnico principal (TDR, EETT o documento técnico general)
    # es único por expediente: si ya existe, no se ofrece volver a subirlo.
    doc_principal = next(
        (d for d in docs if d.tipo_documento in _TIPOS_DOC_PRINCIPAL), None
    )
    # Si vino del módulo de TDR firmados (verificado CONFORME), no se puede
    # eliminar ni reemplazar: anularía esa verificación.
    tdr_firmado = expediente.tdr_firmado
    # Los anexos se completan después de aprobar el TDR/EETT. En expedientes
    # ya creados, la copia de datos técnicos puede ser anterior a esa etapa.
    datos_expediente = cargar_datos_tecnicos(expediente.datos_tecnicos_json)
    datos_tecnicos_vigentes = (
        cargar_datos_tecnicos(tdr_firmado.datos_json)
        if tdr_firmado and tdr_firmado.datos_json else datos_expediente
    )
    if tdr_firmado and doc_proveedores and not datos_tecnicos_vigentes.get("referidos"):
        # La propuesta generada puede quedar en la copia del expediente o en
        # la última versión de datos, aunque el JSON vigente no la incluya.
        # No se recuperan listas antiguas si el usuario pasó a adjuntar PDF.
        ultima_version = next(
            (v for v in reversed(tdr_firmado.datos_versiones)
             if v.version == tdr_firmado.version), None
        )
        datos_version = cargar_datos_tecnicos(ultima_version.datos_json) if ultima_version else {}
        if datos_tecnicos_vigentes.get("proveedores_modo") != "adjuntar":
            for fuente in (datos_version, datos_expediente):
                if fuente.get("referidos") and fuente.get("proveedores_modo", "generar") == "generar":
                    datos_tecnicos_vigentes["referidos"] = fuente["referidos"]
                    datos_tecnicos_vigentes["proveedores_modo"] = "generar"
                    break
    from app.services import correccion_tdr_expediente as correccion_tdr
    correccion_tdr_pendiente = correccion_tdr.pendiente(db, tdr_firmado)
    referidos_sin_cambio = False
    if tdr_firmado and tdr_firmado.correccion_de_id:
        tdr_anterior = db.get(TdrFirmado, tdr_firmado.correccion_de_id)
        if tdr_anterior:
            actuales = datos_tecnicos_vigentes.get("referidos") or []
            anteriores = cargar_datos_tecnicos(tdr_anterior.datos_json).get("referidos") or []
            referidos_sin_cambio = bool(actuales) and actuales == anteriores
    doc_protegido_id = (
        doc_principal.id
        if doc_principal and tdr_firmado and doc_principal.hash_sha256 == tdr_firmado.hash_sha256
        else None
    )
    cv_por_proveedor: dict[int, Documento] = {}
    # Documentos del postor (varios por proveedor), del más antiguo al más nuevo.
    docs_postor_por_proveedor: dict[int, list[Documento]] = {}
    for documento in docs:
        if documento.tipo_documento == "CV" and documento.proveedor_id is not None:
            cv_por_proveedor.setdefault(documento.proveedor_id, documento)
        elif documento.tipo_documento == "DOC_POSTOR" and documento.proveedor_id is not None:
            docs_postor_por_proveedor.setdefault(documento.proveedor_id, []).insert(0, documento)
    # Documentos observados o subsanados en una subsanación: no se ofrecen
    # para eliminar (la ruta tampoco lo permite).
    docs_en_subsanacion: set[int] = set()
    ids_docs = [d.id for d in docs]
    if ids_docs:
        for observado, subsanado in db.execute(
            select(Subsanacion.documento_observado_id, Subsanacion.documento_subsanado_id)
            .join(CriterioEvaluacion, CriterioEvaluacion.id == Subsanacion.criterio_evaluacion_id)
            .where(CriterioEvaluacion.expediente_id == eid)
        ).all():
            docs_en_subsanacion.update(i for i in (observado, subsanado) if i)

    candidates, provider_module_pending = _cargar_candidatos(
        db, eid, cv_por_proveedor, docs_postor_por_proveedor
    )
    documentos_proveedores_registrados = {
        "".join(ch for ch in str(c.get("documento") or "") if ch.isdigit())
        for c in candidates
    }
    for referido in datos_tecnicos_vigentes.get("referidos") or []:
        documento = "".join(ch for ch in str(referido.get("documento") or "") if ch.isdigit())
        referido["registrado_en_expediente"] = bool(documento and documento in documentos_proveedores_registrados)

    # El detalle del ERP ya trae la cabecera completa: se usa para enriquecer
    # el expediente sin volver a consultar Spring. Solo si el detalle falla
    # se intenta la cabecera sola (que puede estar en caché).
    try:
        detailed_erp = get_requirement_detail(
            expediente.requisicion_numero,
            expediente.compania_socio,
        )
    except Exception as error:
        logger.warning(
            "No se pudo obtener el detalle ERP de %s: %s", expediente.codigo, error
        )
        detailed_erp = None
    if detailed_erp:
        item = _enrich_expediente(expediente, detailed_erp)
    else:
        item = _enrich_expediente(expediente)

    ultima_evaluacion, criterios_generales = _cargar_evaluacion_general(db, eid)

    role_codes = permissions.get_role_codes(current_user)
    can_manage = (
        permissions.ANALISTA in role_codes
        and expediente.analista_responsable_id == current_user.id
    )

    revisiones_aprobador, seleccion, aprobacion_module_pending = (
        _cargar_revision_y_seleccion(db, eid)
    )
    otros_proveedores_resultado = []
    if seleccion and seleccion.resultado_otros_participantes:
        for linea in seleccion.resultado_otros_participantes.split("; "):
            nombre, separador, detalle = linea.rpartition(": ")
            if not separador:
                continue
            resultado, separador_monto, monto = detalle.partition(", cotizó ")
            otros_proveedores_resultado.append({
                "nombre": nombre,
                "resultado": resultado.replace("_", " ").strip().capitalize(),
                "monto": monto.strip() if separador_monto else None,
            })

    aprobacion = _estado_aprobacion_expediente(db, eid)
    bloqueo_config_aprobacion = (
        "No hay aprobadores configurados. Un administrador debe agregar al menos uno en Flujos de aprobación."
        if not aprobacion["total_niveles"] else _mensaje_nivel_sin_aprobadores(aprobacion)
    )
    # Revisiones de la etapa actual (aprobación del expediente); las de la
    # etapa RECOMENDACION son del flujo anterior y se muestran aparte.
    revisiones_expediente = [r for r in revisiones_aprobador if r.etapa == "EXPEDIENTE"]
    revisiones_recomendacion = [r for r in revisiones_aprobador if r.etapa != "EXPEDIENTE"]
    ultima_revision = max(revisiones_expediente, key=lambda r: r.id, default=None)
    ultima_devolucion = (
        ultima_revision
        if expediente.estado == "PENDIENTE_ENVIO_APROBACION"
        and ultima_revision
        and ultima_revision.decision == "DEVUELTO_CON_OBSERVACIONES"
        else None
    )
    # Mostrar la sustitución solo si corresponde a la devolución que sigue
    # pendiente. Una corrección antigua no debe aparentar atender otra nueva.
    correccion_tdr_aplicada = None
    if ultima_devolucion and tdr_firmado and tdr_firmado.correccion_de_id:
        uso_correccion = db.scalar(
            select(TdrFirmadoRevision)
            .where(
                TdrFirmadoRevision.tdr_id == tdr_firmado.id,
                TdrFirmadoRevision.accion == "USADO_EN_EXPEDIENTE",
                TdrFirmadoRevision.fecha >= ultima_devolucion.fecha_revision,
            )
            .order_by(TdrFirmadoRevision.id.desc())
            .limit(1)
        )
        if uso_correccion:
            correccion_tdr_aplicada = {
                "version": correccion_tdr.version_visible(db, tdr_firmado),
                "fecha": uso_correccion.fecha,
                "sin_firma": tdr_firmado.firma_estado == "SIN_FIRMA",
            }

    puede_enviar_aprobacion = (
        expedientes_area.puede_enviar_aprobacion(current_user, expediente)
        and expediente.estado == "PENDIENTE_ENVIO_APROBACION"
    )
    # Lista de verificación para enviar a aprobación: la misma regla con la
    # que el POST de envío rechaza (el botón se deshabilita mientras falte algo).
    requisitos_envio = _requisitos_envio_aprobacion_db(
        db, eid, expediente, verificar_formato=puede_enviar_aprobacion
    )
    envio_listo = all(item["cumple"] for item in requisitos_envio)

    # Lo escrito en un formulario que el servidor rechazó: se precarga una
    # sola vez (se saca de la sesión al leerlo).
    form_previo = request.session.pop("form_previo", None)
    if not isinstance(form_previo, dict) or form_previo.get("eid") != eid:
        form_previo = None
    puede_revisar_aprobador = (
        expediente.estado == "PENDIENTE_APROBACION"
        and _le_toca_aprobar(aprobacion, current_user.id)
    )
    autoaprobacion_bloqueada, motivo_bloqueo = _bloqueo_autoaprobacion(
        expediente, aprobacion, current_user.id
    )
    cotizacion_habilitada = expediente.estado not in _ESTADOS_SIN_COTIZACION
    puede_seleccionar_proveedor = (
        can_manage
        and not aprobacion_module_pending
        and expediente.estado in _ESTADOS_SELECCIONABLES
        and bool(candidates)
    )

    orden, orden_module_pending = _cargar_orden(db, eid)
    puede_generar_orden = (
        can_manage
        and not orden_module_pending
        and expediente.estado == "PENDIENTE_ORDEN"
    )
    # Firma digital de la orden de servicio (analista -> Jefe -> Gerente).
    firma_pasos: list[FirmaOrden] = []
    firma_actual: Optional[FirmaOrden] = None
    if orden is not None and firma_orden_service.requiere_firma(orden):
        try:
            firma_pasos = firma_orden_service.pasos(db, orden.id)
        except ProgrammingError:  # tabla aún sin migrar
            db.rollback()
        firma_actual = firma_orden_service.paso_actual(firma_pasos)
    firmas_completas = not firma_pasos or firma_actual is None
    puede_firmar_orden = (
        expediente.estado == "ORDEN_EMITIDA"
        and firma_orden_service.puede_firmar(current_user, expediente, firma_actual)
    )
    puede_cerrar_expediente = (
        can_manage
        and not orden_module_pending
        and expediente.estado == "ORDEN_EMITIDA"
        and firmas_completas
    )
    # Datos para precargar el registro de la orden: la orden ya emitida en
    # Spring para esta requisición (la del proveedor seleccionado, si hay
    # varias) y, si aún no existe, el plazo que pide el TDR.
    # Ficha presupuestal (entre la selección y la orden).
    ficha: Optional[FichaPresupuestal] = None
    try:
        ficha = db.scalar(
            select(FichaPresupuestal)
            .options(selectinload(FichaPresupuestal.revisada_por), selectinload(FichaPresupuestal.enviada_por),
                     selectinload(FichaPresupuestal.documento))
            .where(FichaPresupuestal.expediente_id == eid)
        )
        # Una ficha retirada al retroceder de etapa conserva su PDF y firma
        # como antecedentes, pero no es la ficha activa de la nueva selección.
        if ficha is not None and ficha.documento is not None and ficha.documento.estado_documento != "VIGENTE":
            ficha = None
    except ProgrammingError:  # tabla aún sin migrar
        db.rollback()
    # Firma digital de la ficha (analista -> Jefe de Logística -> Presupuesto).
    ficha_pasos: list[FirmaOrden] = []
    if ficha is not None:
        try:
            ficha_pasos = firma_orden_service.pasos_ficha(db, ficha.id)
        except ProgrammingError:  # columna aún sin migrar
            db.rollback()
    ficha_firma_actual = firma_orden_service.paso_actual(ficha_pasos)
    ficha_etiquetas_flujo = {
        paso.paso: firma_orden_service.etiqueta(paso)
        for paso in ficha_pasos
    }
    puede_firmar_ficha = firma_orden_service.puede_firmar(current_user, expediente, ficha_firma_actual)
    # Ficha y TDR/EETT para los visores de las pestañas Ficha y Orden (misma
    # regla que la bandeja «Por firmar» y que la ruta que entrega los PDF).
    orden_documentos = (firma_orden_service.documentos_relacionados(db, eid)
                        if orden is not None or ficha is not None else {})
    orden_devuelta = db.scalar(select(Documento).where(
        Documento.expediente_id == eid,
        Documento.proveedor_id == orden.proveedor_id,
        Documento.tipo_documento == "ORDEN_FIRMADA_PROVEEDOR",
        Documento.estado_documento == "VIGENTE",
    ).order_by(Documento.id.desc())) if orden is not None else None
    puede_enviar_ficha = (
        can_manage
        and expediente.estado == "PENDIENTE_FICHA_PRESUPUESTAL"
        and seleccion is not None
        and (ficha is None or ficha.estado == "OBSERVADA")
    )
    ficha_plazo_dias: Optional[int] = None
    ficha_calendario: dict[str, list[float]] = {}
    ficha_importe_calendario: Optional[float] = None
    ficha_calendario_erp = False
    ficha_spring: Optional[dict[str, Any]] = None
    ficha_spring_error = False
    if ficha is not None:
        ficha_calendario = calendario_desde_json(ficha.calendario_json)
        ficha_plazo_dias = ficha.plazo_dias
    if expediente.estado == "PENDIENTE_FICHA_PRESUPUESTAL" or (ficha is not None and ficha.estado in ("REVISION", "PENDIENTE")):
        # Con cotización asignada en Spring, la ficha sale tal cual de Spring.
        try:
            ficha_spring = ficha_desde_spring(expediente.requisicion_numero, expediente.compania_socio)
        except Exception:
            logger.warning("Ficha: sin datos de Spring para %s", expediente.requisicion_numero, exc_info=True)
            ficha_spring_error = True
    ficha_bloqueo_spring = None
    if ficha is not None and ficha.estado == "PENDIENTE":
        ficha_bloqueo_spring = (
            "No se pudo verificar la ficha en SPRING. Intente más tarde."
            if ficha_spring_error else motivo_ficha_no_respaldada(ficha, seleccion, ficha_spring)
        )
        if ficha_bloqueo_spring:
            puede_firmar_ficha = False
            if (can_manage and expediente.estado == "PENDIENTE_FICHA_PRESUPUESTAL"
                    and ficha_pasos and all(paso.estado == "PENDIENTE" for paso in ficha_pasos)):
                puede_enviar_ficha = True

    orden_erp: Optional[dict[str, Any]] = None
    plazo_sugerido: Optional[str] = None
    numeros_sugeridos: dict[str, str] = {}
    if expediente.estado == "PENDIENTE_ORDEN" and seleccion is not None:
        orden_erp = _orden_erp_de_expediente(expediente, seleccion)
        plazo_sugerido = _plazo_de_requisitos(db, eid)
        # Correlativo que tomaría cada tipo si no se indica otro número.
        numeros_sugeridos = {
            tipo: _siguiente_numero_orden(db, tipo, date.today().year)
            for tipo in TITULOS_ORDEN_PDF
        }

    # Pestaña "Historial": cambios de estado y comentarios, más reciente primero.
    historial = db.scalars(
        select(HistorialEstado)
        .options(selectinload(HistorialEstado.usuario))
        .where(HistorialEstado.expediente_id == eid)
        .order_by(HistorialEstado.id.desc())
    ).all()
    # "Tiempos del proceso" (arriba del historial): si algo falla, la
    # pestaña sigue mostrando el historial.
    try:
        tiempos = _tiempos_proceso(
            expediente, historial, revisiones_aprobador, seleccion, orden,
            nivel_actual=(aprobacion or {}).get("nivel_actual") if isinstance(aprobacion, dict) else None,
        )
    except Exception:
        logger.exception("No se pudieron calcular los tiempos del expediente %s", expediente.codigo)
        tiempos = None

    # Avance de la cabecera: las mismas 7 etapas que la barra de los
    # listados (app/proceso.py). Un cancelado se detiene en la etapa del
    # estado que tenía al cancelarse.
    avance = proceso.avance(
        expediente.estado,
        next(
            (h.estado_anterior for h in historial
             if h.estado_nuevo == "CANCELADO" and h.estado_anterior != "CANCELADO"),
            None,
        ),
    )

    invitaciones_registradas = db.scalars(
        select(Auditoria)
        .where(
            Auditoria.expediente_id == eid,
            Auditoria.evento == "PROVEEDOR_INVITADO",
        )
        .order_by(Auditoria.fecha_evento, Auditoria.id)
    ).all()
    envios_por_participante: dict[str, int] = {}
    historial_invitaciones = []
    for registro in invitaciones_registradas:
        clave = registro.entidad_id or ""
        envios_por_participante[clave] = envios_por_participante.get(clave, 0) + 1
        historial_invitaciones.append({
            "fecha": registro.fecha_evento,
            "detalle": registro.detalle,
            "tipo": "Reenvío" if envios_por_participante[clave] > 1 else "Invitación",
            "usuario": registro.usuario_correo,
        })
    historial_invitaciones.reverse()

    return templates.TemplateResponse(
        "detalle.html",
        ctx(
            request,
            "expedientes",
            e=item,
            creador_vista=asdict(organizacion_creadores.para_vista(expediente)),
            docs=docs,
            docs_tecnicos=docs_tecnicos,
            doc_formato=doc_formato,
            tdr_cargado=tdr_cargado,
            doc_principal=doc_principal,
            doc_protegido_id=doc_protegido_id,
            docs_en_subsanacion=docs_en_subsanacion,
            tdr_firmado=tdr_firmado,
            correccion_tdr_pendiente=correccion_tdr_pendiente,
            correccion_tdr_aplicada=correccion_tdr_aplicada,
            referidos_sin_cambio=referidos_sin_cambio,
            datos_tecnicos=datos_tecnicos_vigentes,
            candidates=candidates,
            documentos_proveedores_registrados=documentos_proveedores_registrados,
            evaluation=ultima_evaluacion,
            criterios_generales=criterios_generales,
            document_module_enabled=True,
            extensiones_postor=EXTENSIONES_POSTOR,
            recepcion=_estado_recepcion(db, expediente),
            historial_invitaciones=historial_invitaciones,
            provider_module_pending=provider_module_pending,
            evaluation_module_pending=not settings.groq_enabled,
            can_manage=can_manage,
            aprobacion_module_pending=aprobacion_module_pending,
            revisiones_aprobador=revisiones_aprobador,
            revisiones_expediente=revisiones_expediente,
            revisiones_recomendacion=revisiones_recomendacion,
            ultima_devolucion=ultima_devolucion,
            conversaciones=conversaciones_aprobacion(revisiones_expediente, historial),
            aprobacion=aprobacion,
            bloqueo_config_aprobacion=bloqueo_config_aprobacion,
            seleccion=seleccion,
            otros_proveedores_resultado=otros_proveedores_resultado,
            historial=historial,
            tiempos=tiempos,
            avance=avance,
            doc_proveedores=doc_proveedores,
            doc_informe=doc_informe,
            puede_enviar_aprobacion=puede_enviar_aprobacion,
            puede_revisar_aprobador=puede_revisar_aprobador,
            cotizacion_habilitada=cotizacion_habilitada,
            puede_seleccionar_proveedor=puede_seleccionar_proveedor,
            orden=orden,
            orden_module_pending=orden_module_pending,
            puede_generar_orden=puede_generar_orden,
            orden_erp=orden_erp,
            plazo_sugerido=plazo_sugerido,
            numeros_sugeridos=numeros_sugeridos,
            ficha=ficha,
            puede_enviar_ficha=puede_enviar_ficha,
            ficha_plazo_dias=ficha_plazo_dias,
            ficha_calendario=ficha_calendario,
            ficha_importe_calendario=ficha_importe_calendario,
            ficha_calendario_erp=ficha_calendario_erp,
            ficha_spring=ficha_spring,
            ficha_spring_error=ficha_spring_error,
            ficha_bloqueo_spring=ficha_bloqueo_spring,
            hoy=date.today(),
            puede_cerrar_expediente=puede_cerrar_expediente,
            firma_pasos=firma_pasos,
            orden_documentos=orden_documentos,
            orden_devuelta=orden_devuelta,
            firma_actual=firma_actual,
            firmas_completas=firmas_completas,
            puede_firmar_orden=puede_firmar_orden,
            firma_etiquetas=firma_orden_service.ETIQUETA_PASO,
            firma_metodos=(firma_orden_service.metodos_disponibles()
                           if puede_firmar_orden or puede_firmar_ficha else []),
            ficha_pasos=ficha_pasos,
            ficha_firma_actual=ficha_firma_actual,
            revisor_ficha_nombre=permissions.role_label(flujos.rol_revision_ficha(db)),
            puede_firmar_ficha=puede_firmar_ficha,
            firma_etiquetas_ficha=ficha_etiquetas_flujo,
            refirma_script=settings.refirma_script_url,
            current_user_id=current_user.id,
            analista_nombre=(
                (expediente.analista_responsable.nombre_completo
                 or expediente.analista_responsable.correo)
                if expediente.analista_responsable else None
            ),
            erp_disponible=item["erp_disponible"],
            autoaprobacion_bloqueada=autoaprobacion_bloqueada,
            motivo_bloqueo=motivo_bloqueo,
            requisitos_envio=requisitos_envio,
            envio_listo=envio_listo,
            form_previo=form_previo,
        ),
    )


def _aviso_visor(mensaje: str, url_reintento: str, status_code: int = 502) -> HTMLResponse:
    """HTML mínimo para mostrar dentro de un iframe cuando el documento no se
    pudo generar: mensaje y botón «Reintentar» (sin menú ni cabecera)."""
    cuerpo = (
        "<!doctype html><html lang=\"es\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>No se pudo generar el documento</title>"
        "<style>body{margin:0;min-height:100vh;display:grid;place-items:center;"
        "background:#f1f5f9;font-family:Inter,'Segoe UI',Arial,sans-serif;color:#334155}"
        ".caja{max-width:420px;margin:16px;padding:24px;text-align:center;background:white;"
        "border:1px solid #e2e8f0;border-radius:14px}"
        "p{margin:0 0 16px;line-height:1.5;font-size:14px}"
        "a{display:inline-block;padding:10px 16px;border-radius:10px;background:#078776;"
        "color:white;font-weight:700;text-decoration:none}</style></head><body>"
        f"<div class=\"caja\" role=\"alert\"><p>{html.escape(mensaje)}</p>"
        f"<a href=\"{html.escape(url_reintento)}\" target=\"_self\">Reintentar</a></div>"
        "</body></html>"
    )
    return HTMLResponse(cuerpo, status_code=status_code, headers={"Cache-Control": "no-store"})


@router.get("/expedientes/{eid}/formato-requerimiento")
def formato_requerimiento_pdf(
    eid: int,
    request: Request,
    descargar: bool = False,
    embed: bool = False,
    db: Session = Depends(get_db),
):
    """Muestra el formato actual antes del envío y la copia archivada después."""
    if not isinstance(request.session.get("user"), dict):
        return RedirectResponse(url="/login", status_code=303)
    current_user = permissions.require_roles(
        request, db,
        *permissions.EXPEDIENTE_VIEW_ROLES,
    )

    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_ver(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")

    if expediente.estado != "PENDIENTE_ENVIO_APROBACION":
        documento = db.scalars(
            select(Documento)
            .where(
                Documento.expediente_id == eid,
                Documento.tipo_documento == "FORMATO_REQUERIMIENTO",
                Documento.estado_documento == "VIGENTE",
            )
            .order_by(Documento.id.desc())
        ).first()
        if documento and documento.url_archivo:
            ruta = Path(documento.url_archivo)
            if ruta.is_file():
                nombre_seguro = Path(documento.nombre_archivo).name.replace('"', "")
                disposicion = "attachment" if descargar else "inline"
                return FileResponse(
                    ruta,
                    media_type="application/pdf",
                    headers={
                        "Content-Disposition": f'{disposicion}; filename="{nombre_seguro}"',
                        "Cache-Control": "private, no-store",
                    },
                )
        raise HTTPException(
            status_code=409,
            detail=(
                "Este expediente no tiene una copia archivada del formato al "
                "momento del envío; no se mostrará el formato vivo de Spring."
            ),
        )

    # Dentro de un visor (iframe del aprobador o vista previa del detalle) un
    # error no debe pintar la página completa con menú: basta un aviso corto
    # con la opción de reintentar.
    en_visor = embed or request.headers.get("sec-fetch-dest", "").lower() in {
        "iframe", "embed", "object", "frame",
    }
    try:
        formato = get_formato_requerimiento(
            expediente.requisicion_numero,
            expediente.compania_socio,
        )
    except (ERPConnectionError, ERPQueryError) as error:
        if en_visor:
            logger.warning(
                "No se pudo generar el formato de requerimiento de %s: %s",
                expediente.codigo, error,
            )
            return _aviso_visor(
                "No se pudo generar el formato de requerimiento porque el ERP "
                "Spring no respondió. Reintente en unos momentos.",
                str(request.url),
                status_code=502,
            )
        raise HTTPException(
            status_code=502,
            detail=_mensaje_error_tecnico(
                "No se pudo generar el formato de requerimiento porque el ERP "
                "Spring no respondió.",
                error,
            ),
        ) from error
    if formato is None:
        if en_visor:
            return _aviso_visor(
                "No se encontró el requerimiento en el ERP; no se pudo generar el formato.",
                str(request.url),
                status_code=404,
            )
        raise HTTPException(status_code=404, detail="Requerimiento no encontrado en el ERP.")

    contenido = construir_pdf_formato_requerimiento(formato)
    nombre = f"Requerimiento_{expediente.requisicion_numero}.pdf"
    disposicion = "attachment" if descargar else "inline"
    return Response(
        content=contenido,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disposicion}; filename="{nombre}"',
            # Se genera al momento con datos vivos: que el navegador no
            # muestre una versión guardada.
            "Cache-Control": "no-store",
        },
    )


@router.get("/expedientes/{eid}/revision", response_class=HTMLResponse)
def vista_decision_aprobacion(eid: int, request: Request, db: Session = Depends(get_db)):
    """Vista enfocada para el aprobador: lo esencial del expediente (objeto,
    monto, documento técnico firmado) y el avance por niveles, para decidir
    (aprobar, devolver o rechazar) sin la carga operativa del expediente."""
    if not isinstance(request.session.get("user"), dict):
        return RedirectResponse(url="/login", status_code=303)
    current_user = permissions.require_login(request, db)

    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_ver(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")

    item = _enrich_expediente(expediente)
    try:
        detalle_requerimiento = get_requirement_detail(
            expediente.requisicion_numero, expediente.compania_socio
        ) or {}
        items_requerimiento = detalle_requerimiento.get("detalles") or []
    except (ERPConnectionError, ERPQueryError) as error:
        logger.warning(
            "ERP: no se obtuvieron los ítems del requerimiento %s (%s).",
            expediente.requisicion_numero, error,
        )
        items_requerimiento = []
    revisiones_aprobador, seleccion, aprobacion_module_pending = (
        _cargar_revision_y_seleccion(db, eid)
    )
    revisiones_expediente = [r for r in revisiones_aprobador if r.etapa == "EXPEDIENTE"]
    aprobacion = _estado_aprobacion_expediente(db, eid)

    documentos_revision = _documentos_revision(db, expediente)
    documento_tecnico = _documentos_aprobacion_cargados(db, eid)[0]
    # Obligatorios sin archivo: el aprobador no puede aprobar (solo devolver
    # o rechazar) hasta que el analista los adjunte.
    faltan_obligatorios = [
        d["titulo"] for d in documentos_revision if d["obligatorio"] and not d["url"]
    ]
    # Decisión y observación que el servidor rechazó (p. ej. observación en
    # blanco): se restauran para no obligar a escribirlas otra vez.
    borrador = request.session.pop(f"revision_borrador_{eid}", None) or {}

    en_aprobacion = expediente.estado == "PENDIENTE_APROBACION"
    ultimo_envio = db.scalar(
        select(HistorialEstado)
        .where(
            HistorialEstado.expediente_id == eid,
            HistorialEstado.estado_nuevo == "PENDIENTE_APROBACION",
        )
        .order_by(HistorialEstado.id.desc())
        .limit(1)
    )
    respuesta_subsanacion = (
        ultimo_envio.comentario.split("Respuesta del analista: ", 1)[1]
        if ultimo_envio and ultimo_envio.comentario
        and "Respuesta del analista: " in ultimo_envio.comentario
        else ""
    )
    puede_decidir = en_aprobacion and _le_toca_aprobar(aprobacion, current_user.id)
    # Quien es el analista responsable no puede aprobar su propio expediente.
    autoaprobacion_bloqueada, motivo_bloqueo = _bloqueo_autoaprobacion(
        expediente, aprobacion, current_user.id
    )
    filas_propias = [
        fila
        for nivel in aprobacion["niveles"]
        for fila in nivel["detalle"]
        if fila["aprobador"].id == current_user.id
    ]
    es_aprobador = bool(filas_propias)
    if not es_aprobador and not (
        permissions.get_role_codes(current_user)
        & {permissions.ADMIN, permissions.ANALISTA}
    ):
        raise HTTPException(status_code=403, detail="No participa en la aprobación de este expediente.")
    ya_aprobo = en_aprobacion and any(fila["aprobado"] for fila in filas_propias)

    return templates.TemplateResponse(
        "revision_aprobador.html",
        ctx(
            request,
            "aprobaciones",
            e=item,
            items_requerimiento=items_requerimiento,
            tdr_firmado=expediente.tdr_firmado,
            datos_tecnicos=cargar_datos_tecnicos(expediente.datos_tecnicos_json),
            documento_tecnico=documento_tecnico,
            documentos_revision=documentos_revision,
            revisiones_expediente=revisiones_expediente,
            respuesta_subsanacion=respuesta_subsanacion,
            aprobacion=aprobacion,
            en_aprobacion=en_aprobacion,
            puede_decidir=puede_decidir,
            ya_aprobo=ya_aprobo,
            es_aprobador=es_aprobador,
            autoaprobacion_bloqueada=autoaprobacion_bloqueada,
            motivo_bloqueo=motivo_bloqueo,
            faltan_obligatorios=faltan_obligatorios,
            borrador=borrador,
            erp_disponible=item["erp_disponible"],
        ),
    )


# Nombre legible del documento técnico principal según su tipo.
_NOMBRE_DOC_PRINCIPAL = {
    "TDR": "TDR",
    "EETT": "EETT",
    "DOCUMENTO_TECNICO": "Documento técnico",
}


def _documentos_revision(db: Session, expediente: Expediente) -> list[dict[str, Any]]:
    """Lo que revisa el aprobador para aprobar, en el orden en que lo lee:
    formato de requerimiento, documento técnico, proveedores propuestos e
    documento adicional (este último opcional). `url` es None si falta."""
    eid = expediente.id
    documento_tecnico, anexos = _documentos_aprobacion_cargados(db, eid)

    def _doc(clave, titulo, documento, obligatorio, ayuda):
        disponible = bool(
            documento and documento.url_archivo and Path(documento.url_archivo).is_file()
        )
        return {
            "clave": clave,
            "titulo": titulo,
            "url": f"/expedientes/{eid}/documentos/{documento.id}/archivo" if disponible else None,
            "nombre": documento.nombre_archivo if disponible else None,
            "obligatorio": obligatorio,
            "ayuda": ayuda,
        }

    titulo_tecnico = (
        _NOMBRE_DOC_PRINCIPAL.get(documento_tecnico.tipo_documento, "Documento técnico")
        if documento_tecnico else "TDR/EETT"
    )
    formato_archivado = db.scalars(
        select(Documento)
        .where(
            Documento.expediente_id == eid,
            Documento.tipo_documento == "FORMATO_REQUERIMIENTO",
            Documento.estado_documento == "VIGENTE",
        )
        .order_by(Documento.id.desc())
    ).first()
    return [
        _doc(
            "formato", "Formato de requerimiento", formato_archivado, True,
            "Copia archivada al enviar el expediente a aprobación.",
        ),
        _doc("tecnico", titulo_tecnico,
             documento_tecnico, True, "Documento técnico firmado por el área usuaria."),
        _doc("proveedores", "Proveedores propuestos",
             anexos.get("PROVEEDORES_PROPUESTOS"), False, "Opcional: propuestos por el área usuaria."),
        _doc("informe", "Documento adicional",
             anexos.get("INFORME_TECNICO_PREVIO"), False, "Solo si el requerimiento lo requiere."),
    ]


@router.get("/expedientes/{eid}/documentos/{doc_id}/archivo")
def ver_documento(
    eid: int,
    doc_id: int,
    request: Request,
    descargar: bool = False,
    db: Session = Depends(get_db),
):
    """Muestra el PDF de un documento del expediente (p. ej. al aprobador,
    para revisar el TDR/EETT antes de decidir), o lo descarga con
    `?descargar=1`."""
    current_user = permissions.require_roles(
        request, db,
        *permissions.EXPEDIENTE_VIEW_ROLES,
    )
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_ver(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")

    documento = db.get(Documento, doc_id)
    if documento is None or documento.expediente_id != eid or not documento.url_archivo:
        raise HTTPException(status_code=404, detail="Documento no encontrado.")
    ruta = Path(documento.url_archivo)
    if not ruta.exists():
        raise HTTPException(status_code=404, detail="Archivo no encontrado.")
    # Los documentos del postor pueden ser Word, Excel, imágenes o ZIP: el
    # tipo real se deduce del nombre; solo PDF e imágenes se muestran en
    # línea, el resto siempre se descarga.
    media_type = tipo_mime(documento.nombre_archivo) if ruta.suffix.lower() != ".pdf" else "application/pdf"
    en_linea = media_type == "application/pdf" or media_type.startswith("image/")
    disposicion = "attachment" if (descargar or not en_linea) else "inline"
    nombre_seguro = Path(documento.nombre_archivo).name.replace('"', "")
    return FileResponse(
        ruta,
        media_type=media_type,
        headers={
            "Content-Disposition": f"{disposicion}; filename=\"{nombre_seguro}\"; filename*=UTF-8''{quote(nombre_seguro)}",
        },
    )


# Consultas de RUC recientes (json.pe + OECE). El analista consulta el RUC al
# escribirlo y, segundos después, al guardar se vuelve a validar: la caché
# evita repetir las dos llamadas externas.
_RUC_CACHE_TTL = 600  # segundos
_ruc_cache: dict[str, tuple[float, Optional[dict[str, Any]], Optional[dict[str, Any]]]] = {}


async def _consultar_ruc(ruc: str) -> tuple[Optional[dict[str, Any]], Optional[dict[str, Any]]]:
    """(datos json.pe, datos RNP/OECE) de un RUC, consultando ambos servicios
    en paralelo. Devuelve copias: quien llama puede modificarlas."""
    en_cache = _ruc_cache.get(ruc)
    if en_cache and time.monotonic() - en_cache[0] < _RUC_CACHE_TTL:
        _, data, rnp_data = en_cache
    else:
        data, rnp_data = await asyncio.gather(
            get_ruc_data(ruc), get_rnp_data(ruc), return_exceptions=True
        )
        if isinstance(data, BaseException):
            logger.warning("json.pe falló para el RUC %s: %s", ruc, data)
            data = None
        if isinstance(rnp_data, BaseException):
            logger.warning("OECE falló para el RUC %s: %s", ruc, rnp_data)
            rnp_data = None
        # Solo se guardan respuestas útiles: si ambos servicios fallaron, el
        # siguiente intento debe volver a consultarlos.
        if data is not None or rnp_data is not None:
            _ruc_cache[ruc] = (time.monotonic(), data, rnp_data)
            if len(_ruc_cache) > 500:
                _ruc_cache.pop(next(iter(_ruc_cache)), None)
    return (
        dict(data) if data is not None else None,
        dict(rnp_data) if rnp_data is not None else None,
    )


@router.get("/api/proveedores/ruc/{ruc}")
async def lookup_ruc(ruc: str, request: Request, db: Session = Depends(get_db)):
    """Consulta la razón social de un RUC en json.pe y su perfil en el RNP (OECE)."""
    # También se usa al registrar empresas en el directorio. Son datos de
    # registros públicos; guardar o editar conserva sus propios permisos.
    permissions.require_login(request, db)

    ruc = ruc.strip()
    if not ruc.isdigit() or len(ruc) != 11:
        raise HTTPException(
            status_code=400,
            detail="El RUC debe tener 11 dígitos.",
        )

    data, rnp_data = await _consultar_ruc(ruc)

    # Si json.pe no responde (servicio caído, plan vencido, etc.), se usan
    # los datos de SUNAT que ya trae la ficha del OECE.
    if data is None and rnp_data is not None and rnp_data.get("razon_social"):
        data = {
            "ruc": rnp_data["ruc"],
            "razon_social": rnp_data["razon_social"],
            "estado": rnp_data.get("estado_sunat"),
            "condicion": rnp_data.get("condicion_sunat"),
            "direccion": None,
        }

    if data is None:
        raise HTTPException(
            status_code=404,
            detail="No se encontró información para el RUC ingresado.",
        )

    data["rnp"] = rnp_data
    data["tipo_persona"] = tipo_persona(ruc)
    data["representante_principal"] = (rnp_data or {}).get("representante_principal")
    return data


def _expediente_para_sugerencias(eid: int, request: Request, db: Session) -> tuple[Expediente, bool]:
    """Expediente visible para el usuario y si puede lanzar la búsqueda
    (solo su analista responsable)."""
    current_user = permissions.require_roles(
        request, db,
        *permissions.EXPEDIENTE_VIEW_ROLES,
    )
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_ver(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    puede_buscar = (
        permissions.ANALISTA in permissions.get_role_codes(current_user)
        and expediente.analista_responsable_id == current_user.id
    )
    return expediente, puede_buscar


@router.get("/api/expedientes/{eid}/sugerencias-seace")
def sugerencias_seace_estado(
    eid: int, request: Request, iniciar: bool = False, db: Session = Depends(get_db)
):
    """Estado y resultado de la búsqueda de proveedores similares en el SEACE.

    Con `iniciar=1` (al abrir el registro de proveedores) la lanza si aún no
    existe o si quedó a medias por un reinicio del servidor."""
    from app.models import SugerenciaSeace

    expediente, puede_buscar = _expediente_para_sugerencias(eid, request, db)
    try:
        fila = db.scalar(select(SugerenciaSeace).where(SugerenciaSeace.expediente_id == eid))
    except ProgrammingError:  # tabla aún sin migrar
        db.rollback()
        return {"estado": "NO_DISPONIBLE", "mensaje": "La función aún no está habilitada."}

    en_curso = sugerencias_seace.en_curso(eid)
    interrumpida = fila is not None and fila.estado == "PROCESANDO" and not en_curso
    resultado_guardado = json.loads(fila.resultado_json) if fila and fila.resultado_json else {}
    busqueda_anterior = fila is not None and fila.estado == "LISTO" and resultado_guardado.get("version_busqueda") != 4
    if iniciar and puede_buscar and (fila is None or interrumpida or busqueda_anterior):
        en_curso = sugerencias_seace.lanzar(eid)

    rucs_registrados = set(db.scalars(
        select(Proveedor.numero_documento)
        .join(ParticipanteExpediente, ParticipanteExpediente.proveedor_id == Proveedor.id)
        .where(ParticipanteExpediente.expediente_id == eid)
    ).all())

    if en_curso or (fila is not None and fila.estado == "PROCESANDO"):
        return {
            "estado": "PROCESANDO" if en_curso else "INTERRUMPIDA",
            "avance": sugerencias_seace.avance(eid),
            "terminos": fila.terminos if fila else None,
            "puede_buscar": puede_buscar,
        }
    if fila is None:
        return {"estado": "SIN_BUSQUEDA", "puede_buscar": puede_buscar}
    if busqueda_anterior:
        return {
            "estado": "SIN_BUSQUEDA",
            "mensaje": "Actualizando las sugerencias para mostrar los proveedores con contratos más recientes.",
            "puede_buscar": puede_buscar,
        }

    resultado = resultado_guardado
    for proveedor in resultado.get("proveedores") or []:
        proveedor["registrado"] = bool(proveedor.get("ruc")) and proveedor["ruc"] in rucs_registrados
    return {
        "estado": fila.estado,
        "mensaje": fila.mensaje,
        "terminos": fila.terminos,
        "fecha_fin": fila.fecha_fin.strftime("%d/%m/%Y %H:%M") if fila.fecha_fin else None,
        "resultado": resultado,
        "puede_buscar": puede_buscar,
    }


@router.post("/api/expedientes/{eid}/sugerencias-seace/buscar")
def sugerencias_seace_buscar(eid: int, request: Request, meses: int = 6,
                            db: Session = Depends(get_db)):
    """Vuelve a buscar proveedores similares en el SEACE (analista responsable)."""
    _, puede_buscar = _expediente_para_sugerencias(eid, request, db)
    if not puede_buscar:
        raise HTTPException(status_code=403, detail="Solo el analista responsable puede buscar.")
    if meses not in (3, 6, 12):
        raise HTTPException(status_code=422, detail="Elija un rango de 3, 6 o 12 meses.")
    sugerencias_seace.lanzar(eid, meses)
    return {"estado": "PROCESANDO"}


# Documentos que se guardan ligados a un proveedor del expediente (se
# muestran en su tarjeta, no en la lista general).
_TIPOS_DOC_POR_PROVEEDOR = {"CV", "COTIZACION", "DOC_POSTOR"}

# Documentos del postor cuyo texto puede leer la evaluación con IA.
_EXTENSIONES_LEGIBLES_IA = {".pdf", ".docx"}


def _documento_postor_legible(documento: Documento) -> bool:
    return Path(documento.nombre_archivo or "").suffix.lower() in _EXTENSIONES_LEGIBLES_IA


_EVALUACION_RE = re.compile(r"^(?P<etiqueta>.+?) \(modelo (?P<modelo>.+?)\): (?P<json>\{.*\})$", re.DOTALL)


def _parse_evaluacion(auditoria: Optional[Auditoria]) -> Optional[dict[str, Any]]:
    """Reconstruye la última evaluación de IA guardada en Auditoria.detalle."""
    if auditoria is None or not auditoria.detalle:
        return None
    coincidencia = _EVALUACION_RE.match(auditoria.detalle)
    if not coincidencia:
        return None
    try:
        datos = json.loads(coincidencia.group("json"))
    except json.JSONDecodeError:
        return None
    return {
        "etiqueta": coincidencia.group("etiqueta"),
        "modelo": coincidencia.group("modelo"),
        "datos": datos,
        "fecha": auditoria.fecha_evento,
    }


def _cargar_candidatos(
    db: Session,
    eid: int,
    cv_por_proveedor: Optional[dict[int, Documento]] = None,
    docs_postor_por_proveedor: Optional[dict[int, list[Documento]]] = None,
) -> tuple[list[dict[str, Any]], bool]:
    """Arma la lista de proveedores participantes de un expediente, con su
    evaluación de IA y criterios ya persistidos.

    Se usa tanto en el detalle operativo del analista (que ya tiene a mano
    `cv_por_proveedor` a partir de sus documentos) como en la vista de
    revisión del aprobador (que no necesita esa información y la calcula
    aquí mismo).
    """
    candidates: list[dict[str, Any]] = []
    provider_module_pending = False
    try:
        if cv_por_proveedor is None:
            cv_por_proveedor = {}
            for documento in db.scalars(
                select(Documento).where(
                    Documento.expediente_id == eid,
                    Documento.tipo_documento == "CV",
                    Documento.proveedor_id.isnot(None),
                )
            ).all():
                cv_por_proveedor.setdefault(documento.proveedor_id, documento)
        if docs_postor_por_proveedor is None:
            docs_postor_por_proveedor = {}
            for documento in db.scalars(
                select(Documento)
                .where(
                    Documento.expediente_id == eid,
                    Documento.tipo_documento == "DOC_POSTOR",
                    Documento.proveedor_id.isnot(None),
                )
                .order_by(Documento.id.asc())
            ).all():
                docs_postor_por_proveedor.setdefault(documento.proveedor_id, []).append(documento)

        # PDF de la cotización de cada proveedor (el más reciente).
        cotizacion_por_proveedor: dict[int, Documento] = {}
        for documento in db.scalars(
            select(Documento)
            .where(
                Documento.expediente_id == eid,
                Documento.tipo_documento == "COTIZACION",
                Documento.proveedor_id.isnot(None),
            )
            .order_by(Documento.id.desc())
        ).all():
            cotizacion_por_proveedor.setdefault(documento.proveedor_id, documento)

        participations = db.scalars(
            select(ParticipanteExpediente)
            .options(selectinload(ParticipanteExpediente.proveedor))
            .where(ParticipanteExpediente.expediente_id == eid)
            .order_by(ParticipanteExpediente.id.desc())
        ).all()

        evaluaciones_por_participante: dict[str, Auditoria] = {}
        if participations:
            filas_evaluacion = db.scalars(
                select(Auditoria)
                .where(
                    Auditoria.expediente_id == eid,
                    Auditoria.evento == "EVALUACION_IA_EJECUTADA",
                    Auditoria.entidad == "PARTICIPANTE_EXPEDIENTE",
                    Auditoria.entidad_id.in_(
                        [str(p.id) for p in participations]
                    ),
                )
                .order_by(Auditoria.id.desc())
            ).all()
            for fila in filas_evaluacion:
                evaluaciones_por_participante.setdefault(fila.entidad_id, fila)

        criterios_por_participante: dict[int, list[CriterioEvaluacion]] = {}
        auditoria_ids = [fila.id for fila in evaluaciones_por_participante.values()]
        if auditoria_ids:
            filas_criterios = db.scalars(
                select(CriterioEvaluacion)
                .options(selectinload(CriterioEvaluacion.subsanacion))
                .where(CriterioEvaluacion.auditoria_origen_id.in_(auditoria_ids))
                .order_by(CriterioEvaluacion.id.asc())
            ).all()
            for criterio in filas_criterios:
                criterios_por_participante.setdefault(
                    criterio.participante_expediente_id, []
                ).append(criterio)

        candidates = [
            {
                "id": participation.id,
                "codigo": participation.proveedor.numero_documento,
                "nombre": participation.proveedor.razon_social,
                "documento": participation.proveedor.numero_documento,
                "tipo_persona": tipo_persona(participation.proveedor.numero_documento),
                "email": participation.proveedor.correo,
                "telefono": participation.proveedor.telefono,
                "estado": participation.estado,
                "fecha_registro": participation.fecha_registro,
                "proveedor_id": participation.proveedor_id,
                "cv_documento": cv_por_proveedor.get(participation.proveedor_id),
                "documentos_postor": docs_postor_por_proveedor.get(participation.proveedor_id, []),
                "documentos_postor_evaluables": [
                    d for d in docs_postor_por_proveedor.get(participation.proveedor_id, [])
                    if _documento_postor_legible(d)
                ],
                "cotizacion_documento": cotizacion_por_proveedor.get(participation.proveedor_id),
                "token_portal": participation.token_portal,
                "enlace_portal": _enlace_portal(participation.token_portal),
                "fecha_invitacion": participation.fecha_invitacion,
                "fecha_cotizacion_enviada": participation.fecha_cotizacion_enviada,
                "monto_cotizado": participation.monto_cotizado,
                "moneda_cotizacion": participation.moneda_cotizacion,
                "evaluacion": _parse_evaluacion(
                    evaluaciones_por_participante.get(str(participation.id))
                ),
                "criterios": criterios_por_participante.get(participation.id, []),
            }
            for participation in participations
        ]
        # El resultado general que se muestra sale de los requisitos guardados
        # (con las correcciones del analista), no del que eligió la IA.
        for candidato in candidates:
            evaluacion = candidato["evaluacion"]
            if evaluacion and candidato["criterios"] and isinstance(evaluacion.get("datos"), dict):
                general = _resultado_general_desde(
                    [c.resultado for c in candidato["criterios"]]
                )
                if general:
                    evaluacion["datos"] = {**evaluacion["datos"], "resultado_general": general}
    except ProgrammingError:
        db.rollback()
        provider_module_pending = True

    return candidates, provider_module_pending


def _cargar_evaluacion_general(
    db: Session, eid: int
) -> tuple[Optional[dict[str, Any]], list[CriterioEvaluacion]]:
    """Última evaluación/recomendación de IA a nivel de expediente (no por
    proveedor puntual), con los criterios persistidos ligados a ella."""
    ultima_evaluacion_row = db.scalars(
        select(Auditoria)
        .where(
            Auditoria.expediente_id == eid,
            Auditoria.evento == "EVALUACION_IA_EJECUTADA",
            Auditoria.entidad == "EXPEDIENTE",
        )
        .order_by(Auditoria.id.desc())
    ).first()
    ultima_evaluacion = _parse_evaluacion(ultima_evaluacion_row)

    criterios_generales: list[CriterioEvaluacion] = []
    if ultima_evaluacion_row is not None:
        criterios_generales = db.scalars(
            select(CriterioEvaluacion)
            .options(selectinload(CriterioEvaluacion.subsanacion))
            .where(CriterioEvaluacion.auditoria_origen_id == ultima_evaluacion_row.id)
            .order_by(CriterioEvaluacion.id.asc())
        ).all()

    return ultima_evaluacion, criterios_generales


def _cargar_revision_y_seleccion(
    db: Session, eid: int
) -> tuple[list[RevisionAprobador], Optional[SeleccionProveedor], bool]:
    """Historial de revisiones del aprobador y la selección de proveedor
    registrada (si la hay), tolerando que las tablas aún no existan en un
    entorno donde no se haya aplicado la migración correspondiente."""
    revisiones_aprobador: list[RevisionAprobador] = []
    seleccion: Optional[SeleccionProveedor] = None
    aprobacion_module_pending = False
    try:
        revisiones_aprobador = db.scalars(
            select(RevisionAprobador)
            .options(selectinload(RevisionAprobador.aprobador))
            .where(RevisionAprobador.expediente_id == eid)
            .order_by(RevisionAprobador.id.desc())
        ).all()
        seleccion = db.scalar(
            select(SeleccionProveedor)
            .options(
                selectinload(SeleccionProveedor.participante).selectinload(
                    ParticipanteExpediente.proveedor
                ),
                selectinload(SeleccionProveedor.analista_responsable),
                selectinload(SeleccionProveedor.aprobador_expediente),
            )
            .where(SeleccionProveedor.expediente_id == eid)
        )
    except ProgrammingError:
        db.rollback()
        aprobacion_module_pending = True

    return revisiones_aprobador, seleccion, aprobacion_module_pending


def _cargar_orden(
    db: Session, eid: int
) -> tuple[Optional[OrdenExpediente], bool]:
    """Orden de Compra/Servicio/Contrato registrada para el expediente (si
    la hay), tolerando que la tabla aún no exista en un entorno donde no se
    haya aplicado la migración correspondiente."""
    orden: Optional[OrdenExpediente] = None
    orden_module_pending = False
    try:
        orden = db.scalar(
            select(OrdenExpediente)
            .options(
                selectinload(OrdenExpediente.proveedor),
                selectinload(OrdenExpediente.registrado_por),
            )
            .where(OrdenExpediente.expediente_id == eid)
        )
    except ProgrammingError:
        db.rollback()
        orden_module_pending = True

    return orden, orden_module_pending


def _estado_aprobacion_expediente(db: Session, eid: int) -> dict[str, Any]:
    """Progreso de la aprobación escalonada de la ronda vigente.

    Un nivel queda completo cuando aprobaron TODAS las personas de ese
    nivel que pueden decidir; recién entonces le toca al siguiente.
    `nivel_actual` es el primer nivel incompleto (None si ya aprobaron
    todos). El analista responsable del expediente, si además es
    aprobador, no puede aprobar su propio expediente: su fila queda
    marcada `excluido` y no se le espera (si era la única persona de su
    nivel, el nivel queda `sin_aprobadores` y un administrador debe
    reasignar el expediente o agregar aprobadores).
    """
    return _estados_aprobacion(db, [eid])[eid]


def _mensaje_nivel_sin_aprobadores(aprobacion: dict[str, Any]) -> Optional[str]:
    """Texto para avisar que un nivel quedó sin nadie que pueda aprobar."""
    nivel = aprobacion.get("nivel_sin_aprobadores")
    if nivel is None:
        return None
    return (
        f"El analista a cargo es el único aprobador del nivel {nivel} y no puede aprobar su propio expediente. "
        "Administración debe cambiar al analista o designar otro aprobador."
    )


def _bloqueo_autoaprobacion(
    expediente: Expediente, aprobacion: dict[str, Any], usuario_id: int
) -> tuple[bool, str]:
    """(bloqueado, motivo) cuando el usuario es aprobador del expediente y a
    la vez su analista responsable. Para la vista de revisión y el detalle."""
    if expediente.analista_responsable_id != usuario_id:
        return False, ""
    es_aprobador = any(
        fila["aprobador"].id == usuario_id
        for nivel in aprobacion["niveles"]
        for fila in nivel["detalle"]
    )
    if not es_aprobador:
        return False, ""
    motivo = (
        "Usted es el analista responsable de este expediente, por lo que no "
        "puede aprobarlo, devolverlo ni rechazarlo. Lo deciden los demás "
        "aprobadores de su nivel."
    )
    extra = _mensaje_nivel_sin_aprobadores(aprobacion)
    if extra:
        motivo = f"{motivo} {extra}"
    return True, motivo


def _resultado_general_desde(resultados: list[str]) -> Optional[str]:
    """Resultado general de un proveedor a partir de sus requisitos, con una
    regla fija (antes lo elegía la IA en cada llamada y dos proveedores con
    el mismo detalle podían salir uno «Requiere validación» y otro «No
    cumple»):
      - algún requisito NO_CUMPLE            -> NO_CUMPLE
      - todos CUMPLE                         -> CUMPLE
      - el resto (no acreditados o en
        subsanación, ninguno NO_CUMPLE)      -> REQUIERE_VALIDACION
    """
    valores = [str(r or "").strip().upper() for r in resultados]
    if not valores:
        return None
    if "NO_CUMPLE" in valores:
        return "NO_CUMPLE"
    if all(v == "CUMPLE" for v in valores):
        return "CUMPLE"
    return "REQUIERE_VALIDACION"


def _orden_erp_de_expediente(
    expediente: Expediente, seleccion: Optional[Any]
) -> Optional[dict[str, Any]]:
    """Orden ya emitida en Spring para la requisición del expediente: la del
    proveedor seleccionado (por RUC) o, si no coincide ninguna, la más
    reciente. None si aún no hay o el ERP no responde (el formulario se
    llena a mano)."""
    try:
        ordenes = get_ordenes_de_requisicion(
            expediente.requisicion_numero, expediente.compania_socio
        )
    except Exception:
        logger.warning(
            "No se pudieron consultar en Spring las órdenes de la requisición %s",
            expediente.requisicion_numero, exc_info=True,
        )
        return None
    if not ordenes:
        return None
    ruc = None
    if seleccion is not None and seleccion.participante and seleccion.participante.proveedor:
        ruc = (seleccion.participante.proveedor.numero_documento or "").strip()
    del_proveedor = next((o for o in ordenes if ruc and o.get("proveedor_ruc") == ruc), None)
    orden = dict(del_proveedor or ordenes[0])
    orden["coincide_proveedor"] = del_proveedor is not None
    return orden


# "Plazo de ejecución de 365 días calendario", "plazo de entrega: 30 días hábiles"...
_PLAZO_RE = re.compile(r"(\d{1,4})\s*d[ií]as?\s*(calendarios?|h[aá]biles)?", re.IGNORECASE)


def _plazo_de_requisitos(db: Session, eid: int) -> Optional[str]:
    """Plazo que pide el TDR, tomado de los requisitos evaluados que hablan
    de plazo (p. ej. «Plazo de ejecución de 365 días calendario»). Sirve
    para precargar la orden cuando todavía no está en Spring."""
    for requisito in db.scalars(
        select(CriterioEvaluacion.requisito)
        .where(
            CriterioEvaluacion.expediente_id == eid,
            CriterioEvaluacion.requisito.ilike("%plazo%"),
        )
        .order_by(CriterioEvaluacion.id.desc())
    ).all():
        coincidencia = _PLAZO_RE.search(requisito or "")
        if coincidencia:
            tipo = (coincidencia.group(2) or "calendario").lower()
            tipo = "hábiles" if tipo.startswith("h") else "calendario"
            return f"{int(coincidencia.group(1))} días {tipo}"
    return None

# Mientras el expediente no esté aprobado (o si fue rechazado) no se puede
# cotizar ni registrar proveedores.
_ESTADOS_SIN_COTIZACION = {"PENDIENTE_ENVIO_APROBACION", "PENDIENTE_APROBACION", "CANCELADO"}


def _recepcion_cerrada(expediente: Expediente, ahora: Optional[datetime] = None) -> bool:
    """True si ya no se reciben cotizaciones: cierre manual o plazo vencido."""
    ahora = ahora or datetime.now()
    if expediente.recepcion_cotizaciones_cerrada_en is not None:
        return True
    limite = expediente.fecha_limite_cotizacion
    return bool(limite and ahora > limite)


def _estado_recepcion(db: Session, expediente: Expediente) -> dict[str, Any]:
    """Resumen de la recepción de cotizaciones (vista y reglas)."""
    filas = db.execute(
        select(ParticipanteExpediente.id, ParticipanteExpediente.estado, Proveedor.razon_social)
        .join(Proveedor, Proveedor.id == ParticipanteExpediente.proveedor_id)
        .where(ParticipanteExpediente.expediente_id == expediente.id)
        .order_by(ParticipanteExpediente.id)
    ).all()
    ahora = datetime.now()
    pendientes = [f.razon_social for f in filas if f.estado == "INVITADO"]
    cotizaron = [f.razon_social for f in filas if f.estado == "COTIZO"]
    sin_invitar = [f.razon_social for f in filas if f.estado == "REGISTRADO"]
    cerrada = _recepcion_cerrada(expediente, ahora)
    limite = expediente.fecha_limite_cotizacion
    return {
        "total": len(filas),
        "invitados": len(pendientes) + len(cotizaron),
        "cotizaron": len(cotizaron),
        "pendientes": pendientes,
        "sin_invitar": sin_invitar,
        "fecha_limite": limite,
        "vencida": bool(limite and ahora > limite),
        "cerrada_en": expediente.recepcion_cotizaciones_cerrada_en,
        "cerrada": cerrada,
        # Bloquea evaluar y seleccionar: hay invitados sin cotizar y la
        # recepción sigue abierta.
        "bloquea": bool(pendientes) and not cerrada,
    }


def _enlace_portal(token: Optional[str]) -> Optional[str]:
    """URL pública del portal del postor (APP_BASE_URL del .env; al publicar
    la aplicación basta con cambiar esa variable)."""
    if not token:
        return None
    base = (settings.app_base_url or "").rstrip("/") or "http://localhost:8000"
    return f"{base}/postor/{token}"

# Estados desde los que el analista puede registrar al proveedor
# seleccionado: tras registrar y evaluar proveedores. PENDIENTE_CUADRO_
# COMPARATIVO queda por expedientes aprobados con el flujo anterior.
_ESTADOS_SELECCIONABLES = {"PENDIENTE_EVALUACION", "EN_EVALUACION", "PENDIENTE_CUADRO_COMPARATIVO"}


def _siguiente_numero_orden(db: Session, tipo_orden: str, anio: int) -> str:
    """Correlativo «AAAA-NNNN» por tipo de orden y año, como la orden
    impresa de Logística (p. ej. 2026-0005). Toma el mayor ya registrado con
    ese formato y suma uno."""
    _reservar_correlativo(db, f"orden.{tipo_orden}.{anio}")
    numeros = db.scalars(
        select(OrdenExpediente.numero_orden).where(
            OrdenExpediente.tipo_orden == tipo_orden,
            OrdenExpediente.numero_orden.like(f"{anio}-%"),
        )
    ).all()
    mayor = 0
    for numero in numeros:
        sufijo = (numero or "").split("-", 1)[-1]
        if sufijo.isdigit():
            mayor = max(mayor, int(sufijo))
    return f"{anio}-{mayor + 1:04d}"
