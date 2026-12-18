"""Bandejas: mis expedientes, aprobaciones, auditoría y configuración."""

from datetime import datetime, timedelta
from typing import Any, Optional
from urllib.parse import urlencode

from fastapi import Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app import proceso
from app.db import get_db
from app.integrations.erp import test_erp_connection
from app.models import Auditoria, Documento, Expediente, ParticipanteExpediente, Usuario
from app.services import alertas as alertas_service
from app.services import flujos
from app.services import completado_ia_config
from app.template_filters import estado_label, fecha_hora, moneda
from app.routes.web.comun import (
    ctx,
    _enrich_expedientes,
    _estados_aprobacion,
    _le_toca_aprobar,
    logger,
    _pasos_aprobacion,
    _requisitos_envio_aprobacion,
    router,
    settings,
    templates,
    _tipos_aprobacion_por_expediente,
)
from app.routes.web.requerimientos import (
    _normalize_search_text,
)
from app.routes.web.expediente import (
    _mensaje_nivel_sin_aprobadores,
)
from app.routes.web.postulantes import (
    _ESTADOS_CERRADOS,
)
from app.routes.web.evaluacion import (
    _fechas_envio_aprobacion,
    _llegada_nivel,
)


# Estados en los que el siguiente paso depende del analista.
_ESTADOS_ME_TOCA = {
    "PENDIENTE_ENVIO_APROBACION", "PENDIENTE_REGISTRO_PROVEEDORES",
    "PENDIENTE_EVALUACION", "EN_EVALUACION", "PENDIENTE_CUADRO_COMPARATIVO",
    "PENDIENTE_FICHA_PRESUPUESTAL", "PENDIENTE_ORDEN", "ORDEN_EMITIDA",
}

# Estado -> (siguiente paso en pocas palabras, sección del detalle).
_SIGUIENTE_PASO = {
    "PENDIENTE_ENVIO_APROBACION": ("Enviar a aprobación", "seccion-aprobacion"),
    "PENDIENTE_APROBACION": ("Esperar la decisión de los aprobadores", "seccion-aprobacion"),
    "PENDIENTE_REGISTRO_PROVEEDORES": ("Registrar proveedores y cotizaciones", "seccion-proveedores"),
    "PENDIENTE_EVALUACION": ("Evaluar a los proveedores", "seccion-proveedores"),
    "EN_EVALUACION": ("Completar la evaluación", "seccion-proveedores"),
    "PENDIENTE_CUADRO_COMPARATIVO": ("Seleccionar al proveedor", "seccion-seleccion"),
    "PENDIENTE_FICHA_PRESUPUESTAL": ("Enviar la ficha presupuestal", "seccion-ficha"),
    "PENDIENTE_ORDEN": ("Registrar la orden", "seccion-orden"),
    "ORDEN_EMITIDA": ("Enviar la orden al proveedor", "seccion-cierre"),
    "ORDEN_NOTIFICADA": ("Esperar devolución y confirmar culminación", "seccion-cierre"),
    "CULMINADO": ("Ninguno: expediente culminado", ""),
    "CANCELADO": ("Ninguno: expediente cancelado", ""),
}


def _siguiente_paso_expediente(
    estado: str,
    *,
    devuelto: bool = False,
    tipos_cargados: Optional[set[str]] = None,
    proveedores: Optional[int] = None,
    aprobacion: Optional[dict[str, Any]] = None,
) -> tuple[str, str]:
    """(siguiente paso, ancla del detalle) para los listados, con la misma
    prioridad que el recuadro "Próximo paso" del detalle: antes de enviar a
    aprobación, primero lo que falta (`_requisitos_envio_aprobacion`); luego
    las observaciones de una devolución; luego el envío."""
    texto, ancla = _SIGUIENTE_PASO.get(estado, ("Revisar el expediente", ""))
    if estado == "PENDIENTE_ENVIO_APROBACION" and tipos_cargados is not None:
        tecnico = _requisitos_envio_aprobacion(tipos_cargados)[0]
        if not tecnico["cumple"]:
            return "Cargar el documento técnico", "seccion-documentos"
    if devuelto:
        return "Corregir las observaciones y reenviar a aprobación", "seccion-aprobacion"
    if (
        estado in {"PENDIENTE_EVALUACION", "EN_EVALUACION", "PENDIENTE_CUADRO_COMPARATIVO"}
        and proveedores == 0
    ):
        return _SIGUIENTE_PASO["PENDIENTE_REGISTRO_PROVEEDORES"]
    if aprobacion and aprobacion.get("nivel_actual"):
        texto = (
            f"Esperar la decisión del nivel {aprobacion['nivel_actual']} "
            f"de {aprobacion['total_niveles']}"
        )
    return texto, ancla


# Filtros de "Mis expedientes" (indicadores clicables) y su orden de urgencia.
_VISTAS_MIS_EXPEDIENTES = {"devueltos", "me_toca", "en_aprobacion", "completados", "cancelados"}
_PRIORIDAD_MIS_EXPEDIENTES = {
    "devueltos": 0, "me_toca": 1, "en_aprobacion": 2, "": 3,
    "completados": 4, "cancelados": 5,
}


@router.get("/mis-expedientes", response_class=HTMLResponse)
def my_expedientes(
    request: Request,
    db: Session = Depends(get_db),
    cerrados: bool = False,
    vista: Optional[str] = None,
    etapa: Optional[str] = None,
):
    if not isinstance(request.session.get("user"), dict):
        return RedirectResponse(url="/login", status_code=303)
    current_user = permissions.require_login(request, db)
    if vista not in _VISTAS_MIS_EXPEDIENTES:
        vista = None
    etapa_def = proceso.etapa_por_clave(etapa)
    if etapa_def:
        # La etapa elegida en la barra reemplaza a la vista.
        vista = None

    rows = db.scalars(
        select(Expediente)
        .options(
            selectinload(Expediente.analista_responsable).selectinload(Usuario.roles)
        )
        .where(Expediente.analista_responsable_id == current_user.id)
        .order_by(Expediente.id.desc())
    ).all()
    ids = [row.id for row in rows]

    # Conteos de todos los expedientes en una consulta cada uno (GROUP BY),
    # no dos consultas por expediente.
    docs_por_expediente: dict[int, int] = {}
    proveedores_por_expediente: dict[int, int] = {}
    for inicio in range(0, len(ids), 1000):
        lote = ids[inicio:inicio + 1000]
        docs_por_expediente.update(dict(db.execute(
            select(Documento.expediente_id, func.count())
            .where(Documento.expediente_id.in_(lote))
            .group_by(Documento.expediente_id)
        ).all()))
        proveedores_por_expediente.update(dict(db.execute(
            select(ParticipanteExpediente.expediente_id, func.count())
            .where(ParticipanteExpediente.expediente_id.in_(lote))
            .group_by(ParticipanteExpediente.expediente_id)
        ).all()))

    # Documentos para enviar a aprobación, en bloque, solo de los que están
    # por enviar (el siguiente paso depende de lo que falta).
    tipos_aprobacion = _tipos_aprobacion_por_expediente(
        db, [row.id for row in rows if row.estado == "PENDIENTE_ENVIO_APROBACION"]
    )

    # El devuelto con observaciones y "En preparación / Listo para enviar"
    # los calcula `_enrich_expedientes` (mismo criterio en todos los
    # listados); los documentos ya leídos se reutilizan.
    items, erp_disponible = _enrich_expedientes(rows, tipos_cargados=tipos_aprobacion)
    # Nivel en el que está cada expediente en aprobación.
    aprobaciones = _estados_aprobacion(
        db, [row.id for row in rows if row.estado == "PENDIENTE_APROBACION"]
    )
    summary = {"me_toca": 0, "en_aprobacion": 0, "completados": 0, "cancelados": 0, "devueltos": 0}
    # Alertas de plazos (detenido, subsanación por vencer): marca la fila.
    alertas_fila = alertas_service.por_expediente(
        alertas_service.alertas_seguras(db, current_user)
    )

    for item in items:
        estado = item["estado"] or ""
        item["alerta"] = alertas_fila.get(item["id"])
        item["docs_count"] = docs_por_expediente.get(item["id"], 0)
        item["providers_count"] = proveedores_por_expediente.get(item["id"], 0)
        aprobacion = aprobaciones.get(item["id"])
        item["nivel_actual"] = aprobacion["nivel_actual"] if aprobacion else None
        item["total_niveles"] = aprobacion["total_niveles"] if aprobacion else None
        # Mismo próximo paso que el detalle (documentos que faltan primero).
        texto, ancla = _siguiente_paso_expediente(
            estado,
            devuelto=bool(item["devuelto"]),
            tipos_cargados=tipos_aprobacion.get(item["id"], set()),
            proveedores=item["providers_count"],
            aprobacion=aprobacion,
        )
        item["siguiente_paso"] = texto
        item["siguiente_paso_url"] = f"/expedientes/{item['id']}" + (f"#{ancla}" if ancla else "")

        if item["devuelto"]:
            item["vista"] = "devueltos"
        elif estado in _ESTADOS_ME_TOCA:
            item["vista"] = "me_toca"
        elif estado == "PENDIENTE_APROBACION":
            item["vista"] = "en_aprobacion"
        elif estado == "CULMINADO":
            item["vista"] = "completados"
        elif estado == "CANCELADO":
            item["vista"] = "cancelados"
        else:
            item["vista"] = ""

        if estado in _ESTADOS_ME_TOCA:
            summary["me_toca"] += 1
        elif estado == "PENDIENTE_APROBACION":
            summary["en_aprobacion"] += 1
        elif estado == "CULMINADO":
            summary["completados"] += 1
        elif estado == "CANCELADO":
            summary["cancelados"] += 1
        if item["devuelto"]:
            summary["devueltos"] += 1

    # Por urgencia: primero los devueltos (hay que corregirlos), luego los
    # que le tocan, luego los que esperan a otros; dentro de cada grupo,
    # el más reciente primero (orden de la consulta, estable).
    items.sort(key=lambda item: _PRIORIDAD_MIS_EXPEDIENTES.get(item["vista"], 9))

    # Los culminados y cancelados se ocultan por defecto (la lista solo
    # crecía con expedientes ya cerrados); el resumen sí los cuenta todos.
    total_cerrados = sum(1 for item in items if (item["estado"] or "") in {"CULMINADO", "CANCELADO"})

    # Barra de las 7 etapas con los conteos de sus expedientes (todos,
    # también los cerrados).
    barra = proceso.barra(proceso.contar_estados(item["estado"] for item in items), etapa)
    for bloque in (*barra["etapas"], barra["cancelados"]):
        bloque["url"] = "/mis-expedientes?" + urlencode({"etapa": bloque["clave"]})
    barra["url_todas"] = "/mis-expedientes"
    barra["ambito"] = "a su cargo"

    if etapa_def:
        items = [item for item in items if (item["estado"] or "") in etapa_def["estados"]]
    elif vista:
        # Indicador elegido como filtro. "Me toca" incluye los devueltos.
        items = [
            item for item in items
            if item["vista"] == vista
            or (vista == "me_toca" and item["vista"] == "devueltos")
        ]
    elif not cerrados:
        items = [item for item in items if (item["estado"] or "") not in {"CULMINADO", "CANCELADO"}]

    vue_state = {
        "items": [{
            "id": item["id"], "codigo": item["codigo"],
            "requisicion": item.get("requisicion_numero") or "",
            "objeto": (item.get("requirement") or {}).get("objeto") or "Objeto no disponible",
            "area": (item.get("requirement") or {}).get("area") or "",
            "erpDisponible": bool(item.get("erp_disponible")),
            "estado": item.get("estado") or "", "estadoColor": item.get("estado_color") or "",
            "estadoTexto": item.get("estado_texto") or "", "devuelto": bool(item.get("devuelto")),
            "nivelActual": item.get("nivel_actual"), "totalNiveles": item.get("total_niveles"),
            "alerta": ({key: item["alerta"].get(key) for key in ("gravedad", "url", "detalle", "marca")}
                       if item.get("alerta") else None), "siguientePaso": item.get("siguiente_paso") or "",
            "siguientePasoUrl": item.get("siguiente_paso_url") or f"/expedientes/{item['id']}",
        } for item in items],
        "summary": summary, "erpDisponible": erp_disponible,
        "verCerrados": cerrados, "totalCerrados": total_cerrados,
        "vista": vista or "", "barra": barra,
        "etapa": barra["etapa_sel"] or "", "etapaNombre": barra["etapa_sel_nombre"] or "",
    }

    return templates.TemplateResponse(
        "mis_expedientes.html",
        ctx(
            request, "mis_expedientes",
            items=items, summary=summary, erp_disponible=erp_disponible,
            ver_cerrados=cerrados, total_cerrados=total_cerrados,
            vista=vista or "",
            barra=barra, etapa_sel=barra["etapa_sel"], etapa_nombre=barra["etapa_sel_nombre"],
            vue_state=vue_state,
        ),
    )


@router.get("/aprobaciones", response_class=HTMLResponse)
def pending_approvals(request: Request, db: Session = Depends(get_db)):
    """Bandeja del aprobador: expedientes cuyo nivel en curso es el suyo y
    que todavía no aprobó. Los que están en otro nivel (anterior o
    posterior) no aparecen: no le corresponde decidir todavía."""
    if not isinstance(request.session.get("user"), dict):
        return RedirectResponse(url="/login", status_code=303)
    current_user = permissions.require_login(request, db)

    rows = db.scalars(
        select(Expediente)
        .options(
            selectinload(Expediente.analista_responsable).selectinload(Usuario.roles),
            selectinload(Expediente.tdr_firmado),
        )
        .where(Expediente.estado == "PENDIENTE_APROBACION")
        .order_by(Expediente.fecha_modificacion.desc())
    ).all()
    estados = _estados_aprobacion(db, [row.id for row in rows])

    por_decidir: list[tuple[Expediente, dict[str, Any]]] = []
    # Expedientes que estarían en su nivel pero de los que es el analista
    # responsable: no puede decidirlos, solo se le informan.
    propios: list[dict[str, Any]] = []
    for row in rows:
        aprobacion = estados[row.id]
        if _le_toca_aprobar(aprobacion, current_user.id):
            por_decidir.append((row, aprobacion))
        elif row.analista_responsable_id == current_user.id and any(
            fila["aprobador"].id == current_user.id
            for nivel in aprobacion["niveles"]
            if nivel["nivel"] == aprobacion["nivel_actual"]
            for fila in nivel["detalle"]
        ):
            propios.append({
                "id": row.id,
                "codigo": row.codigo,
                "nivel_actual": aprobacion["nivel_actual"],
                "aviso_bloqueo": _mensaje_nivel_sin_aprobadores(aprobacion),
            })

    # Fecha del último envío a aprobación (cambio de estado en el historial),
    # en una sola consulta para toda la bandeja.
    envios = _fechas_envio_aprobacion(db, [row.id for row, _ in por_decidir])

    items, erp_disponible = _enrich_expedientes([row for row, _ in por_decidir])
    ahora = datetime.now()
    # Alertas de plazos del usuario: marca la fila de los que esperan de más.
    alertas_fila = alertas_service.por_expediente(
        alertas_service.alertas_seguras(db, current_user)
    )
    for item, (row, aprobacion) in zip(items, por_decidir):
        item["nivel_actual"] = aprobacion["nivel_actual"]
        item["total_niveles"] = aprobacion["total_niveles"]
        item["tdr_firmado"] = row.tdr_firmado.codigo if row.tdr_firmado else None
        # Sin registro de envío en el historial se muestra la última
        # actualización, rotulada como tal (no es la fecha de envío).
        item["fecha_envio"] = envios.get(row.id)
        item["fecha_actualizacion"] = row.fecha_modificacion or row.fecha_inicio
        llegada = _llegada_nivel(aprobacion)
        item["llegada_nivel"] = llegada or item["fecha_envio"]
        item["llegada_es_envio"] = llegada is None and item["fecha_envio"] is not None
        referencia = item["llegada_nivel"] or item["fecha_actualizacion"]
        item["dias_esperando"] = (
            max(0, (ahora.date() - referencia.date()).days)
            if isinstance(referencia, datetime) else None
        )
        item["alerta"] = alertas_fila.get(row.id)

    # Por urgencia: el que más tiempo lleva esperando en su nivel, primero.
    items.sort(key=lambda item: (
        item["dias_esperando"] is None, -(item["dias_esperando"] or 0),
        item["llegada_nivel"] or item["fecha_actualizacion"] or ahora,
    ))

    umbral = settings.alerta_dias_aprobacion
    vue_state = {
        "items": [{
            "id": item["id"], "codigo": item["codigo"],
            "objeto": (item.get("requirement") or {}).get("objeto") or "Sin descripción",
            "area": (item.get("requirement") or {}).get("area") or "",
            "erpDisponible": bool(item.get("erp_disponible")),
            "requisicion": item.get("requisicion_numero") or "",
            "analista": ((item["analista_responsable"].get("nombre") or item["analista_responsable"].get("correo"))
                         if isinstance(item.get("analista_responsable"), dict)
                         else (getattr(item.get("analista_responsable"), "nombre", None)
                               or getattr(item.get("analista_responsable"), "correo", None))) or "Sin asignar",
            "monto": moneda((item.get("requirement") or {}).get("monto"),
                            (item.get("requirement") or {}).get("moneda"),
                            (item.get("requirement") or {}).get("moneda_simbolo")),
            "nivel": item.get("nivel_actual"), "niveles": item.get("total_niveles"),
            "desde": fecha_hora(item.get("llegada_nivel") or item.get("fecha_actualizacion")),
            "desdeEnvio": bool(item.get("llegada_nivel")),
            "dias": item.get("dias_esperando"),
            "gravedad": (item.get("alerta") or {}).get("gravedad") or
                        ("danger" if item.get("dias_esperando") is not None and item["dias_esperando"] >= 2 * umbral else
                         "warning" if item.get("dias_esperando") is not None and item["dias_esperando"] >= umbral else ""),
        } for item in items],
        "propios": propios, "erpDisponible": erp_disponible, "umbral": umbral,
        "modo": _modo_aprobacion(db),
    }

    return templates.TemplateResponse(
        "aprobaciones.html",
        ctx(
            request, "aprobaciones",
            items=items, propios=propios, erp_disponible=erp_disponible,
            dias_alerta_aprobacion=settings.alerta_dias_aprobacion,
            # Cómo se decide hoy quién aprueba (flujo configurado, niveles
            # de Usuarios y roles o todos los aprobadores en un paso).
            modo_aprobacion=vue_state["modo"], vue_state=vue_state,
        ),
    )


def _modo_aprobacion(db: Session) -> dict[str, Any]:
    """Resumen de la ruta explícita configurada por Administración."""
    return {"modo": "flujo", "total": len(_pasos_aprobacion(db))}


def _filtros_auditoria(
    usuario: str,
    expediente_id: str,
    evento: str,
    resultado: str,
    desde: str,
    hasta: str,
) -> tuple[list[Any], dict[str, str], Optional[str]]:
    """Condiciones del registro de auditoría a partir de los filtros (las
    comparten la pantalla y su exportación a Excel). Devuelve
    (condiciones, filtros normalizados, aviso sobre el rango de fechas)."""
    usuario = (usuario or "").strip()
    evento = (evento or "").strip()
    resultado = (resultado or "").strip()
    expediente_id = (expediente_id or "").strip()
    desde = (desde or "").strip()
    hasta = (hasta or "").strip()

    conditions = []
    if usuario:
        conditions.append(Auditoria.usuario_correo.ilike(f"%{usuario}%"))
    if expediente_id:
        # Solo número = ID interno o número de requerimiento del código EXP-.
        if expediente_id.isdigit():
            coincide_codigo = select(Expediente.id).where(
                Expediente.requisicion_numero.like(f"%{expediente_id}%")
            )
            conditions.append(
                (Auditoria.expediente_id == int(expediente_id))
                | Auditoria.expediente_id.in_(coincide_codigo)
            )
        else:
            coincide_codigo = select(Expediente.id).where(
                Expediente.codigo.ilike(f"%{expediente_id}%")
            )
            conditions.append(Auditoria.expediente_id.in_(coincide_codigo))
    if evento:
        conditions.append(Auditoria.evento == evento)
    if resultado:
        conditions.append(Auditoria.resultado == resultado)
    desde_dt = hasta_dt = None
    if desde:
        try:
            desde_dt = datetime.strptime(desde, "%Y-%m-%d")
            conditions.append(Auditoria.fecha_evento >= desde_dt)
        except ValueError:
            desde = ""
    if hasta:
        try:
            hasta_dt = datetime.strptime(hasta, "%Y-%m-%d")
            # Hasta el final de ese día: antes del inicio del día siguiente
            # (con "< 23:59:59" se perdían los eventos del último segundo).
            conditions.append(Auditoria.fecha_evento < hasta_dt + timedelta(days=1))
        except ValueError:
            hasta = ""

    aviso_fechas = None
    if desde_dt and hasta_dt and desde_dt > hasta_dt:
        aviso_fechas = (
            f"La fecha «Desde» ({desde_dt:%d/%m/%Y}) es posterior a «Hasta» "
            f"({hasta_dt:%d/%m/%Y}), por eso no hay eventos. Corrija el rango de fechas."
        )

    filtros = {
        "usuario": usuario,
        "expediente_id": expediente_id,
        "evento": evento,
        "resultado": resultado,
        "desde": desde,
        "hasta": hasta,
    }
    return conditions, filtros, aviso_fechas


@router.get("/auditoria", response_class=HTMLResponse)
def audit(
    request: Request,
    db: Session = Depends(get_db),
    usuario: str = "",
    # Texto y no int: el filtro vacío (?expediente_id=) no debe dar error, y
    # admite el código del expediente (EXP-…) además del ID interno.
    expediente_id: str = "",
    evento: str = "",
    resultado: str = "",
    desde: str = "",
    hasta: str = "",
    page: str = "1",
    per_page: str = "50",
):
    if not isinstance(request.session.get("user"), dict):
        return RedirectResponse(url="/login", status_code=303)
    permissions.require_roles(request, db, permissions.ADMIN)

    page = max(1, int(page)) if page.strip().isdigit() else 1
    per_page = max(10, min(int(per_page), 200)) if per_page.strip().isdigit() else 50

    conditions, filtros_auditoria, aviso_fechas = _filtros_auditoria(
        usuario, expediente_id, evento, resultado, desde, hasta
    )

    count_query = select(func.count()).select_from(Auditoria)
    query = select(Auditoria)
    for condition in conditions:
        count_query = count_query.where(condition)
        query = query.where(condition)

    total_items = db.scalar(count_query) or 0
    total_pages = (total_items + per_page - 1) // per_page
    if total_pages and page > total_pages:
        page = total_pages

    items = db.scalars(
        query.order_by(Auditoria.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    ).all()

    # Código visible (EXP-…) de los expedientes de la página, en vez del ID interno.
    ids_expediente = {x.expediente_id for x in items if x.expediente_id}
    codigos_expediente = dict(
        db.execute(
            select(Expediente.id, Expediente.codigo).where(Expediente.id.in_(ids_expediente))
        ).all()
    ) if ids_expediente else {}

    # Ordenados por la etiqueta que ve el usuario (no por el código interno).
    eventos_disponibles = sorted(
        (row for row in db.scalars(select(Auditoria.evento).distinct()).all() if row),
        key=lambda codigo: _normalize_search_text(estado_label(codigo)),
    )
    resultados_disponibles = sorted(
        (row for row in db.scalars(select(Auditoria.resultado).distinct()).all() if row),
        key=lambda codigo: _normalize_search_text(estado_label(codigo)),
    )

    pagination = {
        "page": page,
        "per_page": per_page,
        "total_items": total_items,
        "total_pages": total_pages,
        "has_prev": page > 1,
        "has_next": page < total_pages,
        "prev_page": page - 1 if page > 1 else None,
        "next_page": page + 1 if page < total_pages else None,
    }

    filtros_activos = {k: v for k, v in filtros_auditoria.items() if v}
    # Filas de la pantalla: los eventos idénticos y consecutivos (p. ej. una
    # corrección masiva de estado) se muestran en una sola fila con la
    # lista de expedientes, y el texto interno queda como "Detalle técnico".
    from app.services import auditoria_vista

    from app.template_filters import fecha_hora, sin_rutas
    grupos = auditoria_vista.agrupar_consecutivos(items, codigos_expediente)
    vista_vue = {
        "filters": filtros_auditoria, "dateWarning": aviso_fechas,
        "groupedOnPage": len(grupos) < len(items),
        "pagination": pagination,
        "events": [{"value": value, "label": estado_label(value)} for value in eventos_disponibles],
        "results": [{"value": value, "label": estado_label(value)} for value in resultados_disponibles],
        "exportUrl": "/exportar/auditoria.xlsx" + ("?" + urlencode(filtros_activos) if filtros_activos else ""),
        "groups": [{"date": fecha_hora(g["fecha_evento"]), "until": fecha_hora(g["fecha_hasta"]),
                    "event": estado_label(g["evento"]) if g["evento"] else "Sin evento",
                    "count": g["n"], "user": g["usuario_correo"] or "Usuario no identificado",
                    "entity": estado_label(g["entidad"]) if g["entidad"] else "—",
                    "entityId": g["primero"].entidad_id if g["n"] == 1 else None,
                    "result": estado_label(g["resultado"] or "SIN_RESULTADO"),
                    "resultClass": {"exitoso": "ok", "error": "danger", "denegado": "warning"}.get((g["resultado"] or "").lower(), "neutral"),
                    "detail": g["detalle"] or "", "technicalDetail": sin_rutas(g["detalle_tecnico"]) if g["detalle_tecnico"] else "",
                    "cases": [{"id": eid, "code": codigos_expediente.get(eid) or f"#{eid}"} for eid in g["expediente_ids"]]}
                   for g in grupos],
    }

    return templates.TemplateResponse(
        "auditoria.html",
        ctx(
            request,
            "auditoria",
            vue_state=vista_vue,
        ),
    )


@router.get("/configuracion", response_class=HTMLResponse)
def config(request: Request, db: Session = Depends(get_db)):
    if not isinstance(request.session.get("user"), dict):
        return RedirectResponse(url="/login", status_code=303)
    permissions.require_roles(request, db, permissions.ADMIN)

    erp_status: Optional[dict[str, Any]] = None

    if settings.erp_enabled:
        try:
            erp_status = test_erp_connection()
        except Exception as error:
            erp_status = {
                "status": "error",
                "message": f"{type(error).__name__}: {error}",
            }
        if erp_status.get("status") == "error":
            # Mensaje llano para la vista; el texto del driver va aparte,
            # en un bloque plegado de "Detalle técnico".
            logger.warning("Prueba de conexión al ERP fallida: %s", erp_status.get("message"))
            erp_status = {
                "status": "error",
                "message": "No se pudo conectar con el ERP Spring. Verifique que el "
                "servidor esté disponible y que la configuración de conexión sea correcta.",
                "detalle_tecnico": erp_status.get("message") or erp_status.get("error"),
            }

    return templates.TemplateResponse(
        "configuracion.html",
        ctx(
            request,
            "configuracion",
            config=settings,
            erp_status=erp_status,
            completado_ia=completado_ia_config.estado(db),
        ),
    )


class CambioCompletadoIA(BaseModel):
    model_config = ConfigDict(extra="forbid")
    habilitado: StrictBool
    version: int = Field(ge=0, strict=True)


@router.post("/configuracion/completado-ia")
def configurar_completado_ia(
    cambio: CambioCompletadoIA, request: Request, db: Session = Depends(get_db),
):
    usuario = permissions.require_roles(request, db, permissions.ADMIN)
    try:
        estado = completado_ia_config.cambiar(db, cambio.habilitado, cambio.version, usuario.id)
    except completado_ia_config.ConfiguracionDesactualizada:
        return JSONResponse({"detail": "Otro administrador cambió esta configuración. Recargue la página antes de continuar."},
                            status_code=409, headers={"Cache-Control": "no-store"})
    return JSONResponse({"habilitado": estado.habilitado, "version": estado.version},
                        headers={"Cache-Control": "no-store"})
