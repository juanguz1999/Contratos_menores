"""Requerimientos aprobados del ERP y creación de expedientes."""

import re
import time
import unicodedata
from datetime import datetime
from typing import Any, Iterable, Optional
from urllib.parse import quote, urlencode

from fastapi import Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import permissions
from app.db import get_db
from app.flash import flash
from app.integrations.erp import get_approved_requirements
from app.models import Auditoria, Expediente, HistorialEstado, TdrFirmado, Usuario
from app.services import emparejar_tdr
from app.services import expedientes_area
from app.services import organizacion_creadores
from app.services import sugerencias_seace
from app.template_filters import fecha as formato_fecha, moneda as formato_moneda
from app.routes.web.comun import (
    _agrupar_tdrs_por_area,
    ctx,
    _find_erp_requirement,
    _get_or_create_user,
    logger,
    _mensaje_error_tecnico,
    _codigo_expediente_requerimiento,
    router,
    settings,
    _tdr_conformes_disponibles,
    templates,
    _vincular_tdr_conforme,
)


def _normalize_search_text(value: Any) -> str:
    """Quita tildes y normaliza a minúsculas para comparar texto de búsqueda."""
    text = unicodedata.normalize("NFD", str(value or ""))
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return text.lower().strip()


_REQUIREMENT_SEARCH_FIELDS = (
    "numero", "objeto", "area", "preparada_por_nombre",
    "preparada_por_email", "preparada_por_usuario",
    "aprobada_por_nombre", "aprobada_por_email",
    "tipo_documento_tecnico", "nombre_documento_tecnico",
)


def _search_matcher(query: str, campos: Iterable[str] = _REQUIREMENT_SEARCH_FIELDS):
    """Construye el filtro de la búsqueda de requerimientos (y de
    expedientes, con otros `campos`: ambas bandejas buscan igual).

    Cada palabra escrita debe aparecer (todas, en cualquier orden) al
    INICIO de alguna palabra del requerimiento: así "gis" encuentra "GIS"
    pero no "Logística" ni "Registros", que con una búsqueda por
    subcadena llenaban la bandeja de falsos positivos. Las palabras
    numéricas sí se buscan en cualquier parte, para ubicar una requisición
    escribiendo solo el final de su número (p. ej. "437").
    """
    patrones = []
    for termino in _normalize_search_text(query).split():
        if termino.isdigit():
            patrones.append(re.compile(re.escape(termino)))
        else:
            patrones.append(re.compile(r"(?<![0-9a-z])" + re.escape(termino)))

    def coincide(item: dict[str, Any]) -> bool:
        texto = _normalize_search_text(
            " ".join(str(item.get(field) or "") for field in campos)
        )
        return all(patron.search(texto) for patron in patrones)

    return coincide


def _puede_ver_expediente(usuario: Usuario, analista_responsable_id: Optional[int],
                          area_expediente: Optional[str] = None) -> bool:
    """Misma regla de acceso que el detalle del expediente: el analista que
    solo ve lo suyo únicamente accede a los expedientes a su cargo."""
    if expedientes_area.es_usuario_area(usuario):
        return expedientes_area.pertenece_al_area(usuario, area_expediente)
    return (
        not permissions.restricted_to_own_expedientes(usuario)
        or analista_responsable_id == usuario.id
    )


def _volver_a_requerimientos(volver: Optional[str], numero: str) -> str:
    """Destino al que vuelve un error al generar el expediente: la misma
    página de la bandeja (filtros y página incluidos) y la tarjeta del
    requerimiento. Solo se acepta una ruta interna de /requerimientos o el
    detalle de un TDR/EETT (desde donde también se puede generar)."""
    from app.routes.auth import safe_next_path

    destino = safe_next_path(volver)
    ruta = (destino or "").split("?", 1)[0].split("#", 1)[0]
    if re.fullmatch(r"/tdr-eett/\d+", ruta):
        return f"{ruta}#requerimientos-candidatos"
    if not destino or ruta != "/requerimientos":
        destino = "/requerimientos"
    destino = destino.split("#", 1)[0]
    return f"{destino}#req-{quote(numero, safe='')}" if numero else destino


def _redirigir_expediente_existente(
    request: Request, usuario: Usuario, existente: Expediente, destino_sin_acceso: str
) -> RedirectResponse:
    """El requerimiento ya tiene expediente: se abre si el usuario puede
    verlo; si lo lleva otro analista, se le avisa en la bandeja (en vez de
    llevarlo a una página de acceso denegado)."""
    if expedientes_area.puede_ver(usuario, existente):
        flash(request, f"Este requerimiento ya tiene el expediente {existente.codigo}.", "info")
        return RedirectResponse(f"/expedientes/{existente.id}", status_code=303)
    flash(
        request,
        f"Este requerimiento ya tiene el expediente {existente.codigo}, "
        "a cargo de otro analista. No se generó uno nuevo.",
        "info",
    )
    return RedirectResponse(destino_sin_acceso, status_code=303)


def _filtros_requerimientos(
    year: Optional[str],
    sort: str,
    q: Optional[str],
    clasificacion: Optional[str],
    incluir_completados: bool,
    per_page: int = 50,
) -> dict[str, Any]:
    """Filtros de la bandeja de requerimientos normalizados (los comparten
    la pantalla y su exportación a Excel)."""
    per_page = max(10, min(per_page, 100))
    if sort not in {"numero", "numero_asc", "fecha", "monto"}:
        sort = "numero"

    # Año: por defecto el año en curso; "todos" quita el filtro.
    anio_actual = datetime.now().year
    if year == "todos":
        year_value: Optional[int] = None
    elif (year or "").isdigit():
        year_value = int(year)
    else:
        year_value = anio_actual

    clasificacion = (clasificacion or "").strip().upper()
    if clasificacion not in {"SER", "BIE", "ACT", "SUM"}:
        clasificacion = ""

    q = (q or "").strip()
    tipo_cambio = _tipo_cambio_usd() if settings.erp_enabled else None
    return {
        "year": year_value,
        "years": list(range(anio_actual, anio_actual - 6, -1)),
        "sort": sort,
        "per_page": per_page,
        "q": q,
        "clasificacion": clasificacion,
        "incluir_completados": incluir_completados,
        # Tipo de cambio para ordenar por monto (None si no hay ninguno).
        "tipo_cambio": tipo_cambio,
        # Algún filtro distinto del predeterminado: muestra "Limpiar filtros".
        "modificados": bool(
            q or clasificacion or incluir_completados
            or year_value != anio_actual or sort != "numero"
        ),
    }


def _params_requerimientos(filters: dict[str, Any]) -> dict[str, Any]:
    """Parámetros de URL equivalentes a los filtros (para exportar)."""
    params: dict[str, Any] = {"year": filters["year"] or "todos", "sort": filters["sort"]}
    if filters["clasificacion"]:
        params["clasificacion"] = filters["clasificacion"]
    if filters["q"]:
        params["q"] = filters["q"]
    if filters["incluir_completados"]:
        params["incluir_completados"] = "true"
    return params


# Tipo de cambio US$ -> S/ (venta) del ERP: (valor, fecha, consultado_en).
_TIPO_CAMBIO_CACHE: dict[str, Any] = {}
_TIPO_CAMBIO_TTL = 6 * 60 * 60


def _tipo_cambio_usd() -> Optional[dict[str, Any]]:
    """Tipo de cambio venta del dólar para ordenar y mostrar montos en
    dólares convertidos a soles. TIPO_CAMBIO_USD del .env tiene prioridad;
    si no, el último de dbo.TipoCambioMast del ERP Spring (EX -> LO), en
    caché 6 horas. None si no hay ninguno disponible."""
    if settings.tipo_cambio_usd and settings.tipo_cambio_usd > 0:
        return {"valor": float(settings.tipo_cambio_usd), "fecha": None, "fuente": "configuración"}
    ahora = time.time()
    if _TIPO_CAMBIO_CACHE and ahora - _TIPO_CAMBIO_CACHE["consultado"] < _TIPO_CAMBIO_TTL:
        return _TIPO_CAMBIO_CACHE["dato"]
    dato = None
    try:
        from app.integrations.erp import get_erp_connection

        conexion = get_erp_connection()
        try:
            cursor = conexion.cursor(as_dict=True)
            cursor.execute(
                """
                SELECT TOP 1 FactorVenta, FechaCambio
                FROM dbo.TipoCambioMast
                WHERE RTRIM(MonedaCodigo) = 'EX' AND RTRIM(MonedaCambioCodigo) = 'LO'
                  AND FactorVenta > 0
                ORDER BY FechaCambio DESC
                """
            )
            fila = cursor.fetchone()
        finally:
            conexion.close()
        if fila and fila.get("FactorVenta"):
            dato = {"valor": float(fila["FactorVenta"]), "fecha": fila.get("FechaCambio"), "fuente": "ERP Spring"}
    except Exception as error:
        logger.warning("No se pudo leer el tipo de cambio del ERP: %s", error)
        # Un fallo no se guarda 6 horas: se reintenta en 10 minutos.
        _TIPO_CAMBIO_CACHE.update({"dato": None, "consultado": ahora - _TIPO_CAMBIO_TTL + 600})
        return None
    _TIPO_CAMBIO_CACHE.update({"dato": dato, "consultado": ahora})
    return dato


def _es_dolares(item: dict[str, Any]) -> bool:
    return str(item.get("moneda") or "").upper() == "USD"


def _requerimientos_filtrados(filters: dict[str, Any]) -> tuple[list[dict[str, Any]], bool]:
    """Requerimientos del ERP filtrados y ordenados como en la bandeja.
    Devuelve (lista completa, se_alcanzo_el_limite). Puede lanzar el error
    del ERP: quien llama decide cómo mostrarlo."""
    # Del ERP solo interesan las requisiciones en 'AP' (Aprobado): son las
    # únicas pendientes de gestionar. 'CO' (Completado) ya tiene una
    # orden de servicio/compra generada en el propio ERP y se oculta por
    # defecto; el resto de estados (Anulado, Rechazado, Revisado, En
    # preparación) nunca son candidatos válidos para un expediente.
    #
    # Este filtro se manda al propio SQL (no se aplica después en
    # Python): `limit` recorta a las 1000 requisiciones más recientes
    # de CUALQUIER estado, así que si el filtro por estado se aplicara
    # recién sobre esas 1000 ya recortadas, una requisición aprobada
    # hace tiempo y nunca completada podría quedar fuera del recorte
    # antes de llegar a filtrarse, y desaparecer de la bandeja sin
    # ningún aviso.
    allowed_states = {"AP", "CO"} if filters["incluir_completados"] else {"AP"}
    limite = 1000
    erp_requirements = get_approved_requirements(
        limit=limite, year=filters["year"], estados=sorted(allowed_states)
    )
    # Si se llegó al tope, hay más requerimientos que los mostrados.
    limite_alcanzado = len(erp_requirements) >= limite

    clasificacion = filters["clasificacion"]
    if clasificacion:
        erp_requirements = [
            item for item in erp_requirements
            if (item.get("clasificacion") or "").upper() == clasificacion
        ]

    if filters["q"]:
        coincide = _search_matcher(filters["q"])
        erp_requirements = [item for item in erp_requirements if coincide(item)]

    # Montos en dólares convertidos a soles (referencial) si hay tipo de cambio.
    tipo_cambio = filters.get("tipo_cambio")
    for item in erp_requirements:
        if tipo_cambio and _es_dolares(item) and item.get("monto") is not None:
            item["monto_soles"] = round(float(item.get("monto") or 0) * tipo_cambio["valor"], 2)

    sort = filters["sort"]
    if sort == "fecha":
        erp_requirements.sort(
            key=lambda item: item.get("fecha_aprobacion") or "",
            reverse=True,
        )
    elif sort == "monto":
        if tipo_cambio:
            # Todo en soles: los dólares se convierten con el tipo de cambio.
            erp_requirements.sort(
                key=lambda item: float(item.get("monto_soles") or item.get("monto") or 0),
                reverse=True,
            )
        else:
            # Sin tipo de cambio no se mezclan monedas: primero soles y
            # luego dólares, cada grupo de mayor a menor.
            erp_requirements.sort(
                key=lambda item: (_es_dolares(item), -float(item.get("monto") or 0)),
            )
    else:
        erp_requirements.sort(
            key=lambda item: str(item.get("numero") or ""),
            reverse=(sort != "numero_asc"),
        )
    return erp_requirements, limite_alcanzado


def _marcar_expedientes_de_requerimientos(
    db: Session, current_user: Usuario, items: list[dict[str, Any]]
) -> None:
    """Agrega a cada requerimiento su expediente (si existe) y si el usuario
    puede abrirlo."""
    existing = expedientes_area.vinculos_requerimientos(db, current_user)
    for item in items:
        key = (
            str(item.get("compania") or "").strip(),
            str(item.get("numero") or "").strip(),
        )
        vinculo = existing.get(key)
        item["expediente_id"] = vinculo.id if vinculo else None
        item["expediente_codigo"] = vinculo.codigo if vinculo else None
        item["expediente_accesible"] = bool(vinculo and vinculo.accesible)


def _tdr_opcion(tdr: TdrFirmado, sugerido: int | None, otra_area: bool) -> dict[str, Any]:
    return {
        "id": tdr.id, "codigo": tdr.codigo, "tipo": tdr.tipo_documento,
        "area": tdr.area_usuaria or "Sin área", "nombre": tdr.denominacion,
        "fecha": formato_fecha(tdr.fecha_verificacion or tdr.fecha_carga, ""),
        "sugerido": tdr.id == sugerido, "otraArea": otra_area,
    }


def _item_vista_requerimiento(item: dict[str, Any], manual_allowed: bool = False) -> dict[str, Any]:
    monto = item.get("monto") if item.get("monto") is not None else item.get("precio_total")
    return {
        "numero": item.get("numero") or item.get("number") or "Sin número",
        "compania": item.get("compania") or "", "estado": item.get("estado") or item.get("estado_erp") or "",
        "tipo": item.get("tipo_documento_tecnico") or "DOCUMENTO_TECNICO",
        "objeto": item.get("observacion") or item.get("objeto") or "Requerimiento sin descripción",
        "area": item.get("area") or item.get("departamento") or item.get("area_usuaria") or "Área no identificada",
        "solicitante": item.get("preparada_por_nombre") or "Responsable no identificado",
        "fecha": formato_fecha(item.get("fecha_aprobacion") or item.get("fecha") or item.get("approved_at"), "Pendiente"),
        "monto": formato_moneda(monto, item.get("moneda_codigo") or item.get("moneda") or "LO"),
        "expedienteId": item.get("expediente_id"), "expedienteCodigo": item.get("expediente_codigo"),
        "expedienteAccesible": item.get("expediente_accesible", True),
        "tdrsArea": [_tdr_opcion(t, item.get("tdr_sugerido_id"), False) for t in item.get("tdrs_area", [])],
        "tdrsOtras": [_tdr_opcion(t, item.get("tdr_sugerido_id"), True) for t in item.get("tdrs_otras", [])],
        "manualAllowed": manual_allowed,
    }


@router.get("/requerimientos", response_class=HTMLResponse)
def requirements(
    request: Request,
    db: Session = Depends(get_db),
    page: int = 1,
    per_page: int = 20,
    year: Optional[str] = None,
    sort: str = "numero",
    q: Optional[str] = None,
    clasificacion: Optional[str] = None,
    incluir_completados: bool = False,
):
    """Muestra requerimientos del ERP con filtros y paginación."""
    user = request.session.get("user")
    if not isinstance(user, dict):
        return RedirectResponse(url="/login", status_code=303)
    current_user = permissions.require_roles(
        request, db,
        permissions.ADMIN, permissions.ANALISTA,
        permissions.GERENTE_GENERAL, permissions.USUARIO,
    )

    page = max(1, page)
    filters = _filtros_requerimientos(year, sort, q, clasificacion, incluir_completados, per_page)
    per_page = filters["per_page"]
    empty_pagination = {
        "page": page,
        "per_page": per_page,
        "total_items": 0,
        "total_pages": 0,
        "has_prev": False,
        "has_next": False,
        "prev_page": None,
        "next_page": None,
    }

    es_area = expedientes_area.es_usuario_area(current_user)
    area_usuario = expedientes_area.area_activa(current_user) if es_area else None
    if es_area and not area_usuario:
        raise HTTPException(403, "No se pudo verificar su área activa en Spring.")
    if not settings.erp_enabled:
        return templates.TemplateResponse(
            "requerimientos.html",
            ctx(
                request,
                "requerimientos",
                items=[],
                source="disabled",
                filters=filters,
                pagination=empty_pagination,
            ),
        )

    try:
        erp_requirements, limite_alcanzado = _requerimientos_filtrados(filters)
        if es_area:
            erp_requirements = [item for item in erp_requirements if expedientes_area.mismo_centro_spring(
                area_usuario, item.get("area") or item.get("departamento") or item.get("area_usuaria")
            )]

        total_items = len(erp_requirements)
        total_pages = (total_items + per_page - 1) // per_page
        if total_pages and page > total_pages:
            page = total_pages

        start_index = (page - 1) * per_page
        paginated_items = erp_requirements[start_index:start_index + per_page]
        _marcar_expedientes_de_requerimientos(db, current_user, paginated_items)

        # Sin un TDR/EETT CONFORME disponible no se puede generar ningún
        # expediente: la plantilla deshabilita el botón y orienta al usuario.
        tdrs_disponibles = _tdr_conformes_disponibles(db)
        if es_area:
            tdrs_disponibles = [tdr for tdr in tdrs_disponibles if expedientes_area.mismo_centro_spring(
                area_usuario, tdr.area_usuaria
            )]
        manual_allowed = permissions.ANALISTA in permissions.get_role_codes(current_user)
        for item in paginated_items:
            area_item = item.get("area") or item.get("departamento") or item.get("area_usuaria")
            item["tdrs_area"], item["tdrs_otras"] = _agrupar_tdrs_por_area(
                tdrs_disponibles, area_item
            )
            if es_area:
                item["tdrs_otras"] = []
            # Solo analistas pueden escoger manualmente. Los demás perfiles
            # reciben únicamente la coincidencia automática clara.
            if not item.get("expediente_id"):
                elegido = emparejar_tdr.sugerido(item, tdrs_disponibles)
                item["tdr_sugerido_id"] = elegido.id if elegido else None
            else:
                elegido = None
            if not manual_allowed:
                sugeridos = [tdr for tdr in item["tdrs_area"] + item["tdrs_otras"]
                             if elegido and tdr.id == elegido.id]
                item["tdrs_area"] = sugeridos
                item["tdrs_otras"] = []

        pagination = {
            "page": page,
            "per_page": per_page,
            "total_items": total_items,
            "total_pages": total_pages,
            "has_prev": page > 1,
            "has_next": page < total_pages,
            "prev_page": page - 1 if page > 1 else None,
            "next_page": page + 1 if page < total_pages else None,
            "desde": start_index + 1 if total_items else 0,
            "hasta": start_index + len(paginated_items),
            "limite_alcanzado": limite_alcanzado,
        }

        return templates.TemplateResponse(
            "requerimientos.html",
            ctx(
                request,
                "requerimientos",
                items=paginated_items,
                source="erp",
                filters=filters,
                pagination=pagination,
                tdrs_disponibles=tdrs_disponibles,
                puede_generar_expediente=expedientes_area.puede_iniciar(current_user),
                # Exportar a Excel con los mismos filtros (todas las páginas).
                url_exportar=("/exportar/requerimientos.xlsx?" + urlencode(
                    _params_requerimientos(filters)
                )) if not es_area else None,
                vista_requerimientos=[_item_vista_requerimiento(item, manual_allowed) for item in paginated_items],
            ),
        )
    except Exception as error:
        return templates.TemplateResponse(
            "requerimientos.html",
            ctx(
                request,
                "requerimientos",
                items=[],
                source="error",
                error_message=_mensaje_error_tecnico(
                    "No se pudieron cargar los requerimientos del ERP Spring.", error
                ),
                filters=filters,
                pagination=empty_pagination,
            ),
            status_code=502,
        )


@router.post("/requerimientos/{numero}/crear-expediente")
def create_expediente(
    numero: str,
    request: Request,
    # Form("") y no Form(...): si la compañía llega vacía se avisa con un
    # mensaje en la bandeja en lugar de un error 422 en inglés.
    compania: str = Form(""),
    tdr_firmado_id: Optional[int] = Form(None),
    motivo_vinculacion: str = Form(""),
    # Página de la bandeja desde la que se envió (filtros incluidos): los
    # errores vuelven ahí y a la tarjeta del requerimiento.
    volver: str = Form(""),
    db: Session = Depends(get_db),
):
    current_user = permissions.require_roles(request, db, permissions.ADMIN, permissions.ANALISTA, permissions.USUARIO)
    if not expedientes_area.puede_iniciar(current_user):
        raise HTTPException(403, "No tiene permiso para generar expedientes.")

    numero = numero.strip()
    compania = (compania or "").strip()
    destino_error = _volver_a_requerimientos(volver, numero)

    if not numero or not compania:
        flash(
            request,
            "No se pudo identificar la compañía o el número del requerimiento en el ERP. "
            "Actualice la página e inténtelo de nuevo; si persiste, contacte a TI.",
            "warning",
        )
        return RedirectResponse(destino_error, status_code=303)
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,26}", numero):
        flash(request, "El número del requerimiento no permite formar un código de expediente válido. Consulte a TI.", "warning")
        return RedirectResponse(destino_error, status_code=303)

    # Regla de negocio: ningún expediente nace sin un TDR/EETT firmado que el
    # analista haya verificado CONFORME y que no respalde ya otro expediente.
    if tdr_firmado_id is None:
        flash(
            request,
            "Para generar el expediente debe seleccionar el TDR o EETT firmado "
            "verificado CONFORME que lo respalda.",
            "warning",
        )
        return RedirectResponse(destino_error, status_code=303)

    tdr = db.get(TdrFirmado, tdr_firmado_id)
    if tdr is None or tdr.estado != "CONFORME":
        flash(
            request,
            "El TDR/EETT seleccionado no está verificado CONFORME. "
            "Solo un documento conforme permite generar el expediente.",
            "warning",
        )
        return RedirectResponse(destino_error, status_code=303)
    if not tdr.anexos_confirmados:
        flash(request, "El área usuaria aún debe confirmar si adjuntará proveedores propuestos o documentos adicionales. Espere esa confirmación antes de vincular el TDR/EETT.", "warning")
        return RedirectResponse(destino_error, status_code=303)
    if tdr.expediente_id is not None:
        flash(
            request,
            f"El {tdr.codigo} ya respalda otro expediente. "
            "Seleccione un TDR/EETT conforme que todavía no haya sido usado.",
            "warning",
        )
        return RedirectResponse(destino_error, status_code=303)

    user = _get_or_create_user(db, request)
    requirement = _find_erp_requirement(numero, compania)

    if requirement is None:
        db.rollback()
        raise HTTPException(
            status_code=404,
            detail="Requerimiento no encontrado en el ERP.",
        )
    disponibles = _tdr_conformes_disponibles(db)
    if expedientes_area.es_usuario_area(current_user):
        area_usuario = expedientes_area.area_activa(current_user)
        disponibles = [candidato for candidato in disponibles
                       if expedientes_area.mismo_centro_spring(area_usuario, candidato.area_usuaria)]
    decision_vinculo = expedientes_area.evaluar_vinculacion(
        current_user, requirement, tdr, disponibles
    )
    if not decision_vinculo.permitida:
        raise HTTPException(
            403,
            "Solo un analista puede vincular manualmente un TDR/EETT. "
            "El área usuaria debe usar la coincidencia sugerida automáticamente.",
        )
    if expedientes_area.es_usuario_area(current_user):
        area_requerimiento = requirement.get("area") or requirement.get("departamento") or requirement.get("area_usuaria")
        if requirement.get("estado") != "AP" or not expedientes_area.puede_crear(
            current_user, area_requerimiento, tdr
        ):
            raise HTTPException(403, "El requerimiento y el TDR/EETT deben pertenecer a su área activa en Spring.")

    from app.services import documentos_tecnicos as dt
    datos = dt.cargar(tdr.datos_json)
    if datos:
        esperado = requirement.get("tipo_documento_tecnico")
        if esperado in ("TDR", "EETT") and tdr.tipo_documento != esperado:
            flash(request, f"Este requerimiento corresponde a {esperado}. Seleccione un documento de ese tipo.", "warning")
            return RedirectResponse(destino_error, status_code=303)
        if datos.get("req_numero") and (datos["req_numero"].strip() != numero or datos.get("req_compania", "").strip() != compania):
            flash(request, "El documento aprobado identifica otro requerimiento. Seleccione el documento correspondiente.", "warning")
            return RedirectResponse(destino_error, status_code=303)
    motivo_vinculacion = motivo_vinculacion.strip()
    if len(motivo_vinculacion) > 2000:
        raise HTTPException(422, "El motivo de vinculación admite hasta 2000 caracteres.")
    if not decision_vinculo.automatica and not motivo_vinculacion:
        flash(request, "La vinculación manual requiere un motivo. Explique por qué este TDR/EETT respalda el requerimiento.", "warning")
        return RedirectResponse(destino_error, status_code=303)

    existing = db.scalar(
        select(Expediente).where(
            Expediente.compania_socio == compania,
            Expediente.requisicion_numero == numero,
            Expediente.estado != "CANCELADO",
        )
    )

    if existing is not None:
        db.rollback()
        return _redirigir_expediente_existente(request, current_user, existing, destino_error)
    origen = organizacion_creadores.consultar(user)
    codigo_expediente = _codigo_expediente_requerimiento(numero)
    ocupante = db.scalar(select(Expediente).where(Expediente.codigo == codigo_expediente))
    if ocupante is not None:
        if (ocupante.estado == "CANCELADO" and ocupante.compania_socio == compania
                and ocupante.requisicion_numero == numero):
            # El expediente cancelado conserva su historial por ID. Se libera
            # el código legible para que el nuevo expediente siga siendo
            # exactamente EXP-<número de requerimiento>.
            ocupante.codigo = f"EXP-C{ocupante.id}"
            db.flush()
        else:
            flash(request, f"El código {codigo_expediente} ya pertenece a otro requerimiento. Consulte a TI para evitar duplicarlo.", "warning")
            return RedirectResponse(destino_error, status_code=303)

    # Si lo crea un analista, queda como responsable (si no, el expediente
    # nacía sin analista y nadie podía operarlo). Si lo crea alguien sin
    # rol de analista (p. ej. el administrador), debe asignarle uno.
    es_analista = permissions.ANALISTA in permissions.get_role_codes(user)

    # Nace pendiente de que el analista lo envíe a la aprobación escalonada;
    # recién aprobado se pueden registrar proveedores y cotizar.
    expediente = Expediente(
        codigo=codigo_expediente,
        compania_socio=compania,
        requisicion_numero=numero,
        estado="PENDIENTE_ENVIO_APROBACION",
        creado_por_id=user.id,
        analista_responsable_id=user.id if es_analista else None,
    )
    organizacion_creadores.registrar(expediente, user, origen)
    reserva = db.execute(update(TdrFirmado).where(TdrFirmado.id == tdr.id, TdrFirmado.estado == "CONFORME",
        TdrFirmado.anexos_confirmados == True,
        TdrFirmado.expediente_id.is_(None), TdrFirmado.edicion == tdr.edicion).values(edicion=TdrFirmado.edicion+1)
        .execution_options(synchronize_session=False)).rowcount
    if reserva != 1:
        db.rollback()
        flash(request, "El documento ya fue vinculado o cambió en otra sesión. Actualice la bandeja.", "warning")
        return RedirectResponse(destino_error, status_code=303)
    db.refresh(tdr)
    db.add(expediente)
    db.flush()
    from app.services.analista_predeterminado import asignar_nuevo
    asignar_nuevo(db, expediente, user)
    if motivo_vinculacion.strip():
        db.add(Auditoria(usuario_id=user.id, usuario_correo=user.correo, expediente_id=expediente.id,
            evento="VINCULACION_MANUAL_REVISADA", entidad="TDR_FIRMADO", entidad_id=str(tdr.id),
            detalle=motivo_vinculacion.strip(), resultado="EXITOSO"))

    _vincular_tdr_conforme(db, expediente, tdr, user)

    if es_analista:
        detalle_asignacion = (
            f"Analista anterior: Sin asignar. Nuevo analista: {user.correo}. "
            "Motivo: asignado automáticamente a quien creó el expediente."
        )
        db.add(HistorialEstado(
            expediente_id=expediente.id,
            estado_anterior=expediente.estado,
            estado_nuevo=expediente.estado,
            comentario=detalle_asignacion,
            usuario_id=user.id,
        ))
        db.add(Auditoria(
            usuario_id=user.id,
            usuario_correo=user.correo,
            expediente_id=expediente.id,
            evento="ANALISTA_ASIGNADO",
            entidad="EXPEDIENTE",
            entidad_id=str(expediente.id),
            detalle=detalle_asignacion,
            direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            resultado="EXITOSO",
        ))

    db.add(
        HistorialEstado(
            expediente_id=expediente.id,
            estado_anterior=None,
            estado_nuevo=expediente.estado,
            comentario=(
                "Expediente creado desde un requerimiento del ERP Spring, "
                f"respaldado en el {tdr.codigo} verificado CONFORME."
            ),
            usuario_id=user.id,
        )
    )
    db.add(
        Auditoria(
            usuario_id=user.id,
            usuario_correo=user.correo,
            expediente_id=expediente.id,
            evento="EXPEDIENTE_CREADO",
            entidad="EXPEDIENTE",
            entidad_id=str(expediente.id),
            detalle=(
                f"Creado desde la requisición ERP {numero} "
                f"de la compañía {compania}, con el {tdr.codigo} "
                f"({tdr.tipo_documento}) verificado CONFORME."
            ),
            direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            resultado="EXITOSO",
        )
    )

    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        existing = db.scalar(
            select(Expediente).where(
                Expediente.compania_socio == compania,
                Expediente.requisicion_numero == numero,
                Expediente.estado != "CANCELADO",
            )
        )
        if existing is not None:
            return _redirigir_expediente_existente(request, current_user, existing, destino_error)
        raise HTTPException(
            status_code=409,
            detail="No se pudo crear el expediente por un conflicto de datos.",
        ) from error
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=_mensaje_error_tecnico("No se pudo crear el expediente.", error),
        ) from error

    # La búsqueda de proveedores similares en el SEACE tarda unos minutos:
    # se adelanta para que esté lista al llegar al registro de proveedores.
    sugerencias_seace.lanzar(expediente.id)

    if expedientes_area.es_usuario_area(user):
        flash(request, f"Expediente {expediente.codigo} creado. Compras asignará al analista responsable.")
        return RedirectResponse(f"/expedientes/{expediente.id}", status_code=303)

    if expediente.analista_responsable_id is None:
        flash(
            request,
            f"Expediente {expediente.codigo} creado. Asígnele un analista "
            "responsable para que pueda enviarlo a aprobación y gestionarlo.",
            "warning",
        )
        return RedirectResponse(
            f"/admin/asignaciones?q={quote(expediente.codigo)}", status_code=303
        )

    flash(
        request,
        f"Expediente {expediente.codigo} creado con analista responsable. "
        "El siguiente paso es enviarlo a aprobación.",
    )
    return RedirectResponse(
        f"/expedientes/{expediente.id}#seccion-aprobacion", status_code=303
    )
