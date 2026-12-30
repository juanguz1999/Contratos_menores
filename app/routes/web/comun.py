"""Rutas web de Contratos Menores AMSAC: utilidades compartidas por las pantallas: contexto de plantillas, usuario de la sesión, estados y aprobaciones."""

import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Optional
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from app.template_engine import Jinja2Templates
from sqlalchemy import func, select, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session, object_session, selectinload

from app import permissions
from app.config import cfg
from app.db import Session as AppSession
from app.flash import pop_flashes
from app.integrations.erp import (
    ERPConnectionError,
    ERPQueryError,
    get_requerimiento_firmas,
    get_requirement_header,
    get_requirement_headers,
)
from app.models import (
    Documento,
    FichaPresupuestal,
    FirmaOrden,
    Expediente,
    OrdenExpediente,
    RevisionAprobador,
    TdrFirmado,
    TdrFirmadoRevision,
    Usuario,
    UsuarioRol,
)
from app.services import flujos
from app.services.storage_paths import carpeta_expediente
from app.template_filters import LISTO_ENVIO_LABEL, estado_clase, estado_label


router = APIRouter()
settings = cfg()
logger = logging.getLogger("app.routes.web")
templates = Jinja2Templates(
    directory=str(Path(__file__).parents[2] / "templates")
)


def _mensaje_error_tecnico(mensaje: str, error: Optional[BaseException] = None) -> str:
    """Mensaje para el usuario ante un error técnico inesperado.

    Nunca muestra el tipo ni el texto de la excepción (no le sirven al
    usuario y pueden exponer detalles internos): genera un código corto que
    queda en el log junto con el detalle técnico, para que TI lo ubique.
    """
    codigo = uuid4().hex[:8].upper()
    logger.error("[%s] %s", codigo, mensaje, exc_info=error)
    return (
        f"{mensaje} Intente nuevamente en unos minutos; si el problema persiste, "
        f"comuníquese con TI indicando el código {codigo}."
    )


def _mensaje_error_ia(detalle: Optional[str]) -> str:
    """Traduce el error técnico de Groq ("Groq respondió 429: {...}") a un
    mensaje con una acción clara. El detalle técnico va al log."""
    texto = (detalle or "").lower()
    proveedor = "Groq"
    if "401" in texto:
        if "nvidia" in texto and "groq" not in texto:
            proveedor = "NVIDIA"
        return (
            f"{proveedor} rechazó la clave de API (HTTP 401). TI debe renovarla o corregirla en "
            "la configuración segura del servidor; no comparta la clave en esta pantalla."
        )
    if "403" in texto:
        if "nvidia" in texto and "groq" not in texto:
            proveedor = "NVIDIA"
        return (
            f"{proveedor} denegó el acceso (HTTP 403). La cuenta o el proyecto no tiene permiso "
            "para el modelo; se intentaron los modelos de respaldo disponibles."
        )
    if "deshabilitado" in texto or "api key configurada" in texto:
        return (
            "la evaluación con IA no está habilitada en este momento; "
            "comuníquese con TI."
        )
    if "429" in texto or "rate" in texto or "agotaron su cuota" in texto:
        return (
            "se agotó la cuota o el límite de solicitudes de todos los modelos "
            "de evaluación disponibles. Espere a que se renueve la cuota y vuelva a intentarlo."
        )
    if "404" in texto:
        return "Groq no encontró un modelo configurado; TI debe revisar los identificadores de modelos habilitados."
    if "413" in texto or "too large" in texto or "context length" in texto:
        return "Los documentos exceden el tamaño que acepta el modelo; reduzca o divida los archivos y vuelva a evaluar."
    if "evaluación completa" in texto or "lista fija" in texto or "requisitos" in texto and "json" in texto:
        return (
            "los modelos respondieron, pero ninguno devolvió una evaluación completa de todos los requisitos. "
            "No se guardó una evaluación parcial; revise el texto extraído de los documentos y vuelva a intentarlo."
        )
    if "json" in texto:
        return (
            "los modelos disponibles no devolvieron una respuesta JSON válida. "
            "No se guardó una evaluación parcial; revise que los documentos tengan texto legible."
        )
    if "red" in texto or "timeout" in texto:
        if "nvidia" in texto and "timeout" in texto:
            return (
                "NVIDIA NIM no empezó a responder dentro del tiempo permitido. "
                "Se pausó el lote para evitar demoras repetidas; vuelva a intentar "
                "cuando el servicio esté disponible."
            )
        return (
            "no hubo conexión con el servicio de IA. Intente nuevamente en "
            "unos minutos."
        )
    codigo = uuid4().hex[:8].upper()
    logger.error("[%s] Error del servicio de IA: %s", codigo, detalle)
    return (
        "el servicio de IA no respondió correctamente. Intente nuevamente en "
        f"unos minutos; si persiste, comuníquese con TI indicando el código {codigo}."
    )


def _duracion_legible(segundos: int) -> str:
    """300 -> "5 minutos"; 90 -> "90 segundos"."""
    if segundos >= 120 and segundos % 60 == 0:
        return f"{segundos // 60} minutos"
    return f"{segundos} segundos"


def _contar_sin_asignar(db: Session) -> int:
    """Expedientes en curso (ni culminados ni cancelados) sin analista."""
    return db.scalar(
        select(func.count())
        .select_from(Expediente)
        .where(
            Expediente.analista_responsable_id.is_(None),
            Expediente.estado.notin_(["CANCELADO", "CULMINADO"]),
        )
    ) or 0


def ctx(request: Request, section: str, **kwargs: Any) -> dict[str, Any]:
    """Construye el contexto común y obtiene el rol vigente del usuario."""
    session_user = request.session.get("user")
    database_user = None
    is_admin = False
    user_roles: list[str] = []
    participa_aprobacion = False

    aprobaciones_pendientes = 0
    tdr_por_verificar = 0
    expedientes_sin_asignar = 0
    fichas_pendientes = 0
    rol_revision_ficha = permissions.PRESUPUESTO
    ordenes_por_firmar = 0
    tdr_por_firmar = 0

    if isinstance(session_user, dict):
        # Reutiliza la sesión de la solicitud (get_db la deja en
        # request.state.db): una sola conexión por solicitud. Solo si la
        # ruta no la pidió se abre una propia, que se cierra al final.
        compartida = getattr(request.state, "db", None)
        role_session = compartida if compartida is not None else AppSession()
        try:
            database_user = permissions.resolve_session_user(request, role_session)
            if database_user and database_user.activo:
                # Se materializa aquí, con la sesión aún abierta: la relación
                # `roles` es lazy y `database_user` queda detached al salir
                # del `finally`, así que la plantilla nunca debe leer
                # `database_user.roles` directamente.
                user_roles = permissions.sorted_roles(database_user)
                rol_revision_ficha = flujos.rol_revision_ficha(role_session)
                is_admin = (
                    permissions.ADMIN in user_roles
                    and permissions.has_entra_admin_role(request)
                )
                participa_aprobacion = any(
                    persona.id == database_user.id
                    for persona in flujos.pasos(role_session, "EXPEDIENTE")
                )
                if participa_aprobacion:
                    # Solo cuenta los expedientes cuyo nivel en curso es el
                    # de este aprobador y que aún no aprobó: los demás no
                    # le corresponden todavía (o ya hizo su parte). Se
                    # calcula para todos en un puñado de consultas (no una
                    # serie de consultas por expediente).
                    ids_pendientes = role_session.scalars(
                        select(Expediente.id)
                        .where(Expediente.estado == "PENDIENTE_APROBACION")
                    ).all()
                    estados = _estados_aprobacion(role_session, ids_pendientes)
                    aprobaciones_pendientes = sum(
                        1
                        for aprobacion in estados.values()
                        if _le_toca_aprobar(aprobacion, database_user.id)
                    )
                if is_admin:
                    expedientes_sin_asignar = _contar_sin_asignar(role_session)
                if rol_revision_ficha in user_roles:
                    try:
                        fichas_pendientes = role_session.scalar(
                            select(func.count(FichaPresupuestal.id))
                            .where(FichaPresupuestal.estado == "REVISION")
                        ) or 0
                    except ProgrammingError:  # tabla aún sin migrar
                        role_session.rollback()
                if set(user_roles) & {permissions.ANALISTA, permissions.JEFE_LOGISTICA, permissions.GERENTE, permissions.PRESUPUESTO}:
                    try:
                        ordenes_por_firmar = _contar_ordenes_por_firmar(role_session, database_user, set(user_roles))
                    except ProgrammingError:  # tabla aún sin migrar
                        role_session.rollback()
                if database_user is not None:
                    try:
                        # TDR/EETT validados que le toca firmar (área usuaria o jefe).
                        from app.services import firma_orden as _fo

                        tdr_por_firmar = len(_fo.tdr_por_firmar(role_session, database_user))
                        tdr_por_verificar += tdr_por_firmar
                    except ProgrammingError:  # tabla aún sin migrar
                        role_session.rollback()
                if set(user_roles) & set(flujos.FLUJOS["TDR"]["roles"]):
                    secuencia_tdr = flujos.pasos(role_session, "TDR")
                    pendientes_tdr = role_session.scalars(
                        select(TdrFirmado).options(selectinload(TdrFirmado.revisiones), selectinload(TdrFirmado.revision_pasos))
                        .where(TdrFirmado.estado == "PENDIENTE_VERIFICACION")
                    ).all()
                    tdr_por_verificar += sum(1 for t in pendientes_tdr if flujos.le_toca_verificar(t, database_user, secuencia_tdr))

        finally:
            if compartida is None:
                role_session.close()

    context: dict[str, Any] = {
        "request": request,
        "section": section,
        "user": session_user,
        "database_user": database_user,
        "is_admin": is_admin,
        "user_roles": user_roles,
        "nav_general": bool(set(user_roles) & {
            permissions.ADMIN, permissions.ANALISTA,
            permissions.GERENTE_GENERAL,
        }) or participa_aprobacion,
        "nav_expedientes": bool(set(user_roles) & permissions.EXPEDIENTE_VIEW_ROLES),
        "nav_requerimientos": bool(set(user_roles) & (permissions.EXPEDIENTE_VIEW_ROLES | {permissions.GERENTE_GENERAL})),
        "nav_mis_expedientes": permissions.ANALISTA in user_roles,
        "nav_dashboard_institucional": is_admin or permissions.DASHBOARD in user_roles,
        "nav_aprobaciones": participa_aprobacion,
        "nav_presupuesto": rol_revision_ficha in user_roles,
        "fichas_pendientes": fichas_pendientes,
        "nav_firmas": bool(set(user_roles) & {permissions.JEFE_LOGISTICA, permissions.GERENTE, permissions.PRESUPUESTO})
        or (permissions.ANALISTA in user_roles and ordenes_por_firmar > 0) or tdr_por_firmar > 0,
        "ordenes_por_firmar": ordenes_por_firmar + tdr_por_firmar,
        "nav_tdr": bool(database_user and database_user.activo),
        "nav_cmn": bool(database_user and database_user.activo),
        "aprobaciones_pendientes": aprobaciones_pendientes,
        "tdr_por_verificar": tdr_por_verificar,
        "expedientes_sin_asignar": expedientes_sin_asignar,
        "flashes": pop_flashes(request),
    }
    context.update(kwargs)
    return context


def _contar_ordenes_por_firmar(db: Session, usuario: Usuario, roles: set[str]) -> int:
    """Órdenes de servicio y fichas presupuestales (en curso) cuyo paso de
    firma actual le toca al usuario: analista responsable en el paso 1; Jefe
    de Logística, Gerente o Presupuesto después."""
    filas = list(db.execute(
        select(FirmaOrden.orden_id, FirmaOrden.paso, FirmaOrden.rol, Expediente.analista_responsable_id)
        .join(OrdenExpediente, OrdenExpediente.id == FirmaOrden.orden_id)
        .join(Expediente, Expediente.id == OrdenExpediente.expediente_id)
        .where(FirmaOrden.estado == "PENDIENTE")
    ).all())
    filas_ficha = db.execute(
        select(FirmaOrden.ficha_id, FirmaOrden.paso, FirmaOrden.rol, Expediente.analista_responsable_id)
        .join(FichaPresupuestal, FichaPresupuestal.id == FirmaOrden.ficha_id)
        .join(Expediente, Expediente.id == FichaPresupuestal.expediente_id)
        .where(FirmaOrden.estado == "PENDIENTE", FichaPresupuestal.estado == "PENDIENTE")
    ).all()
    actuales: dict[tuple[str, int], tuple[int, str, Optional[int]]] = {}
    for tipo, lista in (("orden", filas), ("ficha", filas_ficha)):
        for doc_id, paso, rol, analista_id in lista:
            clave = (tipo, doc_id)
            if clave not in actuales or paso < actuales[clave][0]:  # solo el primer paso pendiente
                actuales[clave] = (paso, rol, analista_id)
    total = 0
    for (tipo, doc_id), (_paso, rol, analista_id) in actuales.items():
        le_toca = analista_id == usuario.id if rol == permissions.ANALISTA else rol in roles
        if not le_toca:
            continue
        if tipo == "ficha":
            # La bandeja oculta las fichas que ya no coinciden con SPRING;
            # el contador debe aplicar la misma validación.
            from app.models import SeleccionProveedor
            from app.services.ficha_presupuestal import ficha_desde_spring, motivo_ficha_no_respaldada

            ficha = db.get(FichaPresupuestal, doc_id)
            expediente = db.get(Expediente, ficha.expediente_id) if ficha else None
            if expediente is None:
                continue
            seleccion = db.scalar(select(SeleccionProveedor).where(SeleccionProveedor.expediente_id == expediente.id))
            try:
                spring = ficha_desde_spring(expediente.requisicion_numero, expediente.compania_socio)
                if motivo_ficha_no_respaldada(ficha, seleccion, spring):
                    continue
            except Exception:
                logger.exception("No se pudo validar en SPRING la ficha %s para el contador", doc_id)
                continue
        total += 1
    return total


def _session_user(request: Request) -> dict[str, Any]:
    """Devuelve el usuario autenticado o bloquea la operación."""
    user = request.session.get("user")
    if not isinstance(user, dict):
        raise HTTPException(status_code=401, detail="Debe iniciar sesión.")
    return user


def _first_value(data: dict[str, Any], *keys: str) -> Optional[str]:
    """Obtiene el primer valor no vacío de una lista de claves."""
    for key in keys:
        value = data.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return None


def _get_or_create_user(db: Session, request: Request) -> Usuario:
    """Registra o actualiza al usuario autenticado mediante Microsoft Entra."""
    session_user = _session_user(request)
    email = _first_value(
        session_user,
        "email",
        "preferred_username",
        "username",
        "upn",
    )
    if not email:
        raise HTTPException(
            status_code=400,
            detail="La sesión no contiene el correo del usuario.",
        )

    name = _first_value(session_user, "name", "display_name")
    object_id = _first_value(session_user, "oid", "object_id", "id")

    user = db.scalar(
        select(Usuario).where(func.lower(Usuario.correo) == email.lower())
    )

    if user is None:
        user = Usuario(
            correo=email,
            nombre_completo=name,
            entra_object_id=object_id,
            activo=True,
        )
        db.add(user)
        db.flush()
        db.add(UsuarioRol(usuario_id=user.id, rol=permissions.USUARIO))
        db.flush()
    else:
        # No se reactiva aquí una cuenta desactivada por el administrador:
        # solo se actualizan datos de perfil, nunca el estado activo/inactivo.
        if name:
            user.nombre_completo = name
        if object_id:
            user.entra_object_id = object_id

    return user


def _provision_session_user(db: Session, request: Request) -> Usuario:
    """Registra al usuario autenticado en cm.Usuario si es su primer ingreso.

    A diferencia de `_get_or_create_user`, nunca reactiva una cuenta ya
    existente que el administrador haya desactivado.
    """
    session_user = _session_user(request)
    email = _first_value(
        session_user, "email", "preferred_username", "username", "upn"
    )
    if not email:
        raise HTTPException(
            status_code=400,
            detail="La sesión no contiene el correo del usuario.",
        )

    user = db.scalar(
        select(Usuario).where(func.lower(Usuario.correo) == email.lower())
    )
    if not permissions.can_access_app(user, permissions.session_app_roles(request)):
        raise HTTPException(status_code=403, detail="Su cuenta no tiene acceso a esta aplicación.")
    if user is None:
        user = Usuario(
            correo=email,
            nombre_completo=_first_value(session_user, "name", "display_name"),
            entra_object_id=_first_value(session_user, "oid", "object_id", "id"),
            activo=True,
        )
        db.add(user)
        db.flush()
        db.add(UsuarioRol(usuario_id=user.id, rol=permissions.USUARIO))
        db.commit()
    elif not user.activo:
        # Solo revierte bajas realizadas por la sincronización de Entra. Una
        # baja manual del administrador continúa requiriendo su intervención.
        from app.services.sincronizacion_entra import reactivar_al_iniciar_sesion

        reactivar_al_iniciar_sesion(db, user)

    return user


def _find_erp_requirement(
    requisition_number: str,
    company: Optional[str],
) -> Optional[dict[str, Any]]:
    """Consulta únicamente la cabecera necesaria para crear el expediente."""
    try:
        return get_requirement_header(requisition_number, company)
    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=_mensaje_error_tecnico(
                "No fue posible consultar el requerimiento en el ERP Spring.", error
            ),
        ) from error


_SIN_CONSULTAR = object()


def _ultimas_decisiones_cierre(db: Session, eids: Iterable[int]) -> dict[int, str]:
    """Última devolución o rechazo del aprobador de cada expediente (una
    consulta por lote de 1000). Distingue un "pendiente de envío" que fue
    devuelto con observaciones y un "cancelado" que fue rechazado."""
    eids = list(dict.fromkeys(eids))
    resultado: dict[int, str] = {}
    for inicio in range(0, len(eids), 1000):
        lote = eids[inicio:inicio + 1000]
        for expediente_id, decision in db.execute(
            select(RevisionAprobador.expediente_id, RevisionAprobador.decision)
            .where(
                RevisionAprobador.expediente_id.in_(lote),
                RevisionAprobador.etapa == "EXPEDIENTE",
                RevisionAprobador.decision.in_(
                    ["DEVUELTO_CON_OBSERVACIONES", "RECHAZADO"]
                ),
            )
            .order_by(RevisionAprobador.id.asc())
        ).all():
            resultado[expediente_id] = decision
    return resultado


def _estado_visible(
    estado: Optional[str],
    decision_cierre: Optional[str],
    tipos_cargados: Optional[set[str]] = None,
) -> tuple[bool, bool, str, str]:
    """(devuelto, rechazado, etiqueta, clase de color) del estado tal como se
    muestra en TODOS los listados y en el detalle: un pendiente de envío
    devuelto por un aprobador se muestra "Devuelto con observaciones"
    (ámbar) y un cancelado por rechazo, "Rechazado" (rojo).

    Mientras el expediente está en preparación (PENDIENTE_ENVIO_APROBACION)
    la etiqueta depende de lo que ya tenga cargado (`tipos_cargados`, los
    tipos de documento con archivo que cuentan para enviar a aprobación):
    "En preparación" si falta algún requisito y "Listo para enviar a
    aprobación" cuando están todos (misma regla que el botón Enviar:
    `_requisitos_envio_aprobacion`). Sin `tipos_cargados` se muestra la
    etiqueta genérica de la etapa ("En preparación")."""
    devuelto = estado == "PENDIENTE_ENVIO_APROBACION" and decision_cierre == "DEVUELTO_CON_OBSERVACIONES"
    rechazado = estado == "CANCELADO" and decision_cierre == "RECHAZADO"
    if devuelto:
        return True, False, estado_label("DEVUELTO_CON_OBSERVACIONES"), estado_clase("DEVUELTO_CON_OBSERVACIONES")
    if rechazado:
        return False, True, estado_label("RECHAZADO"), estado_clase("RECHAZADO")
    if (
        estado == "PENDIENTE_ENVIO_APROBACION"
        and tipos_cargados is not None
        and all(item["cumple"] for item in _requisitos_envio_aprobacion(set(tipos_cargados)))
    ):
        return False, False, LISTO_ENVIO_LABEL, estado_clase(estado)
    return False, False, estado_label(estado), estado_clase(estado)


def _enrich_expediente(
    expediente: Expediente,
    erp_data: Any = _SIN_CONSULTAR,
    decision_cierre: Any = _SIN_CONSULTAR,
    tipos_cargados: Any = _SIN_CONSULTAR,
) -> dict[str, Any]:
    """Combina el expediente local con datos vigentes de BD_SPRING.

    Si quien llama ya tiene la cabecera del ERP (consulta por lotes o el
    detalle completo), la pasa en `erp_data` y no se vuelve a consultar;
    `erp_data=None` indica que la consulta falló. `erp_disponible` queda en
    False cuando no se pudo consultar el ERP (las pantallas muestran un
    único aviso en vez de "Información no disponible" sin explicación).

    `tipos_cargados` (tipos de documento con archivo que cuentan para
    enviar a aprobación) decide, en un expediente en preparación, entre
    "En preparación" y "Listo para enviar a aprobación"; si no se pasa, se
    consulta solo cuando el estado lo necesita (ver `_estado_visible`).
    """
    erp_disponible = True
    if erp_data is _SIN_CONSULTAR:
        try:
            erp_data = get_requirement_header(
                expediente.requisicion_numero,
                expediente.compania_socio,
            ) or {}
        except Exception as error:
            logger.warning(
                "ERP: no se obtuvo la cabecera del requerimiento %s (%s).",
                expediente.requisicion_numero, error,
            )
            erp_data = None
    if erp_data is None:
        erp_disponible = False
        erp_data = {}

    # Devuelto / rechazado: solo hace falta consultar si el estado lo admite.
    if decision_cierre is _SIN_CONSULTAR:
        decision_cierre = None
        sesion = object_session(expediente)
        if sesion is not None and expediente.estado in {"PENDIENTE_ENVIO_APROBACION", "CANCELADO"}:
            decision_cierre = _ultimas_decisiones_cierre(sesion, [expediente.id]).get(expediente.id)
    # En preparación: lo cargado decide si ya está listo para enviar.
    if tipos_cargados is _SIN_CONSULTAR:
        tipos_cargados = None
        sesion = object_session(expediente)
        if sesion is not None and expediente.estado == "PENDIENTE_ENVIO_APROBACION":
            tipos_cargados = _tipos_aprobacion_por_expediente(sesion, [expediente.id]).get(expediente.id, set())
    devuelto, rechazado, estado_texto, estado_color = _estado_visible(
        expediente.estado, decision_cierre, tipos_cargados
    )

    return {
        "id": expediente.id,
        "codigo": expediente.codigo,
        "estado": expediente.estado,
        # Estado tal como se muestra en los listados (ver `_estado_visible`).
        "devuelto": devuelto,
        "rechazado": rechazado,
        "estado_texto": estado_texto,
        "estado_color": estado_color,
        "fecha_modificacion": expediente.fecha_modificacion,
        "compania_socio": expediente.compania_socio,
        "requisicion_numero": expediente.requisicion_numero,
        "analista_responsable_id": expediente.analista_responsable_id,
        "analista_responsable": (
            {
                "id": expediente.analista_responsable.id,
                "nombre": expediente.analista_responsable.nombre_completo,
                "correo": expediente.analista_responsable.correo,
                "roles": permissions.sorted_roles(expediente.analista_responsable),
            }
            if expediente.analista_responsable
            else None
        ),
        "observaciones": expediente.observaciones,
        "fecha_inicio": expediente.fecha_inicio,
        "fecha_cierre": expediente.fecha_cierre,
        "fecha_creacion": expediente.fecha_creacion,
        "requirement": {
            "number": expediente.requisicion_numero,
            "objeto": erp_data.get("objeto")
            or "Información no disponible en el ERP",
            "area": erp_data.get("area") or "Área pendiente de identificar",
            "clasificacion": erp_data.get("clasificacion"),
            "tipo_documento_tecnico": (
                erp_data.get("tipo_documento_tecnico")
                or "DOCUMENTO_TECNICO"
            ),
            "nombre_documento_tecnico": (
                erp_data.get("nombre_documento_tecnico")
                or "Documento técnico"
            ),
            "monto": erp_data.get("monto"),
            "moneda": erp_data.get("moneda"),
            "moneda_simbolo": erp_data.get("moneda_simbolo"),
            "fecha_aprobacion": erp_data.get("fecha_aprobacion"),
            "preparada_por_nombre": erp_data.get("preparada_por_nombre"),
            "preparada_por_email": erp_data.get("preparada_por_email"),
        },
        "tipo_documento_tecnico": (
            erp_data.get("tipo_documento_tecnico")
            or "DOCUMENTO_TECNICO"
        ),
        "nombre_documento_tecnico": (
            erp_data.get("nombre_documento_tecnico")
            or "Documento técnico"
        ),
        "erp": erp_data,
        "erp_disponible": erp_disponible,
    }


def _enrich_expedientes(
    expedientes: Iterable[Expediente],
    tipos_cargados: Optional[dict[int, set[str]]] = None,
) -> tuple[list[dict[str, Any]], bool]:
    """Enriquece una lista de expedientes con UNA consulta al ERP (por lotes
    y con caché). Devuelve (items, erp_disponible); erp_disponible es False
    si la consulta falló (todos los ítems quedan sin datos del ERP).

    Los documentos que deciden "En preparación" / "Listo para enviar a
    aprobación" se leen en una sola consulta para los expedientes en
    preparación de la lista (o se reciben en `tipos_cargados`, {id: tipos},
    si quien llama ya los tiene): nunca una consulta por fila."""
    expedientes = list(expedientes)
    cabeceras = _cabeceras_erp(expedientes)
    sesion = object_session(expedientes[0]) if expedientes else None
    decisiones = _ultimas_decisiones_cierre(sesion, [
        e.id for e in expedientes
        if e.estado in {"PENDIENTE_ENVIO_APROBACION", "CANCELADO"}
    ]) if sesion is not None else {}
    if tipos_cargados is None:
        en_preparacion = [e.id for e in expedientes if e.estado == "PENDIENTE_ENVIO_APROBACION"]
        tipos_cargados = (
            _tipos_aprobacion_por_expediente(sesion, en_preparacion)
            if sesion is not None and en_preparacion else {}
        )
    items = []
    for expediente in expedientes:
        if cabeceras is None:
            erp_data = None
        else:
            erp_data = cabeceras.get(
                (
                    str(expediente.compania_socio or "").strip(),
                    str(expediente.requisicion_numero or "").strip(),
                ),
                {},
            )
        items.append(_enrich_expediente(
            expediente, erp_data, decisiones.get(expediente.id),
            tipos_cargados.get(expediente.id, set()) if expediente.estado == "PENDIENTE_ENVIO_APROBACION" else None,
        ))
    return items, cabeceras is not None or not expedientes


def _cabeceras_erp(
    expedientes: list[Expediente],
) -> Optional[dict[tuple[str, str], dict[str, Any]]]:
    """Cabeceras del ERP de varios expedientes; None si el ERP no respondió."""
    if not expedientes:
        return {}
    try:
        return get_requirement_headers(
            (e.compania_socio, e.requisicion_numero) for e in expedientes
        )
    except Exception as error:
        logger.warning("No se pudo consultar el ERP Spring para el listado: %s", error)
        return None


_AVISO_ERP_NO_DISPONIBLE = (
    "No se pudo consultar el ERP Spring; el objeto, área y monto pueden "
    "aparecer incompletos."
)


_TIPOS_DOC_PRINCIPAL = {"TDR", "EETT", "DOCUMENTO_TECNICO"}
# Anexos que revisa el gerente al aprobar (llegan con el TDR firmado; el
# analista solo los sube si faltan). Uno por tipo, antes de enviar a aprobación.
_TIPOS_DOC_APROBACION = {"PROVEEDORES_PROPUESTOS", "INFORME_TECNICO_PREVIO"}

# Tipo de documento (cm.Documento.TipoDocumento) -> nombre legible para los
# mensajes y el historial (el mismo criterio que `tipos_doc_label` de
# detalle.html). Lo que no figure aquí se humaniza en `_etiqueta_documento`.
_ETIQUETAS_TIPO_DOCUMENTO = {
    "TDR": "TDR",
    "EETT": "EETT",
    "DOCUMENTO_TECNICO": "Documento técnico general",
    "PROVEEDORES_PROPUESTOS": "Documento de proveedores propuestos o referidos",
    "INFORME_TECNICO_PREVIO": "Documento adicional",
    "CV": "CV",
    "FICHA_TECNICA": "Ficha técnica",
    "CATALOGO": "Catálogo",
    "CERTIFICADO": "Certificado",
    "COTIZACION": "Cotización",
    "FICHA_RUC": "Ficha RUC",
    "RNP": "Constancia RNP",
    "DECLARACION_JURADA": "Declaración jurada",
    "SUBSANACION": "Subsanación",
    "ORDEN_DE_COMPRA": "Orden de compra",
    "ORDEN_DE_SERVICIO": "Orden de servicio",
    "CONTRATO": "Contrato",
    "DOC_POSTOR": "Documento del postor",
    "OTRO": "Otro documento",
}
# Para concordar los mensajes ("Cotización eliminada", "CV eliminado").
_TIPOS_DOC_FEMENINO = {
    "FICHA_TECNICA", "COTIZACION", "FICHA_RUC", "RNP", "DECLARACION_JURADA",
    "SUBSANACION", "ORDEN_DE_COMPRA", "ORDEN_DE_SERVICIO",
}


def _etiqueta_documento(tipo: Optional[str]) -> str:
    """"ORDEN_DE_SERVICIO" -> "Orden de servicio"."""
    codigo = (tipo or "").strip().upper()
    return _ETIQUETAS_TIPO_DOCUMENTO.get(
        codigo, codigo.replace("_", " ").capitalize() or "Documento"
    )


def _documento_con_articulo(tipo: Optional[str]) -> str:
    """Para usar dentro de una frase: "el TDR", "la cotización", "el
    documento técnico general" (las siglas se mantienen en mayúsculas)."""
    codigo = (tipo or "").strip().upper()
    etiqueta = _etiqueta_documento(codigo)
    primera = etiqueta.split(" ", 1)[0]
    if not primera.isupper():
        etiqueta = etiqueta[:1].lower() + etiqueta[1:]
    return f"{'la' if codigo in _TIPOS_DOC_FEMENINO else 'el'} {etiqueta}"


def _requisito_formato_requerimiento(expediente: Optional[Expediente]) -> dict[str, Any]:
    etiqueta = "Formato de requerimiento con 3 firmas"
    falta = "el formato de requerimiento con sus tres firmas"
    if expediente is None:
        return {
            "codigo": "formato_requerimiento", "etiqueta": etiqueta,
            "cumple": False, "falta": falta,
            "aviso": "No se pudo identificar la requisición. No se puede enviar a aprobación.",
        }

    try:
        firmas = get_requerimiento_firmas(
            expediente.requisicion_numero, expediente.compania_socio
        )
    except (ERPConnectionError, ERPQueryError) as error:
        detalle = _mensaje_error_tecnico(
            "No se pudo verificar el formato del requerimiento en ERP Spring/SAFNET.",
            error,
        )
        return {
            "codigo": "formato_requerimiento", "etiqueta": etiqueta,
            "cumple": False, "falta": falta,
            "aviso": f"{detalle} No se enviará a aprobación hasta confirmar las tres firmas.",
        }

    primeras_tres = firmas[:3]
    completas = sum(
        bool(firma.get("persona") and firma.get("fecha") and firma.get("cerrado"))
        for firma in primeras_tres
    )
    cumple = len(primeras_tres) == 3 and completas == 3
    aviso = None if cumple else (
        f"El formato tiene {completas} de 3 firmas completas. "
        "Complete y apruebe el formato en ERP Spring o SAFNET y vuelva a intentar."
    )
    return {
        "codigo": "formato_requerimiento", "etiqueta": etiqueta,
        "cumple": cumple, "falta": falta, "aviso": aviso,
    }


def _requisitos_envio_aprobacion_db(
    db: Session,
    eid: int,
    expediente: Optional[Expediente] = None,
    verificar_formato: bool = True,
) -> list[dict[str, Any]]:
    """`_requisitos_envio_aprobacion` con los documentos del expediente que
    cuentan como cargados para el aprobador (`_documentos_aprobacion_cargados`:
    solo con archivo). Así "falta" significa lo mismo al enviar y al aprobar."""
    principal, anexos = _documentos_aprobacion_cargados(db, eid)
    tipos = set(anexos)
    if principal is not None:
        tipos.add(principal.tipo_documento)
    requisitos = _requisitos_envio_aprobacion(tipos)
    if verificar_formato:
        expediente = expediente or db.get(Expediente, eid)
        requisitos.append(_requisito_formato_requerimiento(expediente))
    return requisitos


def _requisitos_envio_aprobacion(tipos_cargados: set[str]) -> list[dict[str, Any]]:
    """Lo que debe tener el expediente para enviarlo a aprobación.
    El documento de proveedores y el documento adicional son opcionales.

    Regla única: la usan el POST de envío (para rechazar) y el detalle (para
    la lista de verificación y el botón deshabilitado), así no se
    desincronizan. Cada ítem: {"etiqueta", "cumple", "falta"}."""
    principal = next(
        (t for t in ("TDR", "EETT", "DOCUMENTO_TECNICO") if t in tipos_cargados), None
    )
    return [
        {
            "codigo": "documento_tecnico",
            "etiqueta": (
                f"Documento técnico ({_etiqueta_documento(principal)})"
                if principal
                else "Documento técnico (TDR, EETT o documento técnico general)"
            ),
            "cumple": principal is not None,
            "falta": "el documento técnico (TDR, EETT o documento técnico general)",
        },
    ]


def _tdr_conformes_disponibles(db: Session) -> list[TdrFirmado]:
    """TDR/EETT firmados ya verificados CONFORME y aún sin expediente: los
    únicos que habilitan crear un expediente desde un requerimiento."""
    return db.scalars(
        select(TdrFirmado)
        .where(
            TdrFirmado.estado == "CONFORME",
            TdrFirmado.anexos_confirmados == True,
            TdrFirmado.expediente_id.is_(None),
        )
        .order_by(TdrFirmado.id.desc())
    ).all()


def _agrupar_tdrs_por_area(
    tdrs: list[TdrFirmado], area: Any
) -> tuple[list[TdrFirmado], list[TdrFirmado]]:
    """Separa los TDR/EETT conformes en (los del área usuaria del
    requerimiento, los de otras áreas), comparando sin tildes ni mayúsculas
    y resolviendo siglas/sinónimos con el catálogo de áreas."""
    from app import areas as catalogo_areas

    propios = [t for t in tdrs if catalogo_areas.misma_area(t.area_usuaria, area)]
    ids_propios = {t.id for t in propios}
    return propios, [t for t in tdrs if t.id not in ids_propios]


def _vincular_tdr_conforme(
    db: Session,
    expediente: Expediente,
    tdr: TdrFirmado,
    user: Usuario,
) -> None:
    """Deja el TDR CONFORME como respaldo del expediente recién creado y lo
    adjunta como su documento técnico (copia propia del PDF, para que
    eliminar el documento del expediente no toque el archivo del TDR)."""
    if tdr.datos_json:
        from app.services.documentos_tecnicos import cargar
        expediente.datos_tecnicos_json = tdr.datos_json
        expediente.copia_ssoma = bool(cargar(tdr.datos_json).get("copia_ssoma"))
    tdr.expediente_id = expediente.id
    db.add(
        TdrFirmadoRevision(
            tdr_id=tdr.id,
            version=tdr.version,
            accion="USADO_EN_EXPEDIENTE",
            comentario=f"Expediente {expediente.codigo} creado con este documento.",
            usuario_id=user.id,
        )
    )

    carpeta = carpeta_expediente(expediente.codigo, expediente.fecha_creacion)
    carpeta.mkdir(parents=True, exist_ok=True)

    # El documento técnico y sus anexos (proveedores propuestos, informe
    # técnico previo) se copian al expediente: es lo que revisa el gerente.
    archivos = [
        (tdr.tipo_documento, tdr.nombre_archivo, tdr.url_archivo, tdr.hash_sha256),
        ("PROVEEDORES_PROPUESTOS", tdr.proveedores_nombre_archivo,
         tdr.proveedores_url_archivo, tdr.proveedores_hash_sha256),
        ("INFORME_TECNICO_PREVIO", tdr.informe_nombre_archivo,
         tdr.informe_url_archivo, tdr.informe_hash_sha256),
    ]
    for tipo, nombre, url, sha in archivos:
        if not url or not Path(url).exists():
            continue
        origen = Path(url)
        destino = carpeta / f"{tipo.lower()}_{(sha or 'doc')[:10]}.pdf"
        destino.write_bytes(origen.read_bytes())
        db.add(
            Documento(
                expediente_id=expediente.id,
                tipo_documento=tipo,
                nombre_archivo=nombre or origen.name,
                url_archivo=str(destino),
                hash_sha256=sha,
                mime_type="application/pdf",
                tamano_bytes=destino.stat().st_size,
                estado_documento="VIGENTE",
                cargado_por_id=user.id,
            )
        )


def _reservar_correlativo(db: Session, recurso: str) -> None:
    """Pone en fila a quienes calculan el mismo correlativo (máximo + 1).

    Con READ_COMMITTED_SNAPSHOT la lectura del último número ya no espera a
    otra transacción que está insertando: dos personas a la vez obtendrían el
    mismo número. Este candado de SQL Server dura hasta el commit/rollback de
    la transacción actual, así que el segundo lee el número ya confirmado.
    """
    resultado = db.execute(
        text(
            "DECLARE @r int; "
            "EXEC @r = sp_getapplock @Resource = :recurso, @LockMode = 'Exclusive', "
            "@LockOwner = 'Transaction', @LockTimeout = 30000; "
            "SELECT @r"
        ),
        {"recurso": f"cm.correlativo.{recurso}"},
    ).scalar()
    if resultado is None or resultado < 0:
        raise HTTPException(
            status_code=503,
            detail="El sistema está ocupado generando otro número. Intente de nuevo en unos segundos.",
        )


def _codigo_expediente_requerimiento(numero_requerimiento: str) -> str:
    """Código visible del expediente derivado del requerimiento del ERP."""
    return f"EXP-{numero_requerimiento}"


def _documentos_aprobacion_cargados(
    db: Session, eid: int
) -> tuple[Optional[Documento], dict[str, Documento]]:
    """(documento técnico principal, {tipo: anexo}) del expediente, solo los
    que tienen archivo. Un registro sin archivo cuenta como "falta" tanto en
    la vista del aprobador como al registrar su decisión."""
    documentos = db.scalars(
        select(Documento)
        .where(
            Documento.expediente_id == eid,
            Documento.tipo_documento.in_(_TIPOS_DOC_PRINCIPAL | _TIPOS_DOC_APROBACION),
            Documento.estado_documento == "VIGENTE",
            Documento.url_archivo.is_not(None),
            Documento.url_archivo != "",
        )
        .order_by(Documento.id.desc())
    ).all()
    principal = next((d for d in documentos if d.tipo_documento in _TIPOS_DOC_PRINCIPAL), None)
    anexos: dict[str, Documento] = {}
    for documento in documentos:
        if documento.tipo_documento in _TIPOS_DOC_APROBACION:
            anexos.setdefault(documento.tipo_documento, documento)
    return principal, anexos


def _pasos_aprobacion(db: Session) -> list[tuple[int, list[Usuario]]]:
    """Niveles por rol; conserva la ruta histórica hasta configurar roles."""
    por_roles = flujos.niveles_aprobacion_por_roles(db)
    if por_roles:
        return por_roles
    return [
        (orden, [persona])
        for orden, persona in enumerate(flujos.pasos(db, "EXPEDIENTE"), 1)
    ]


def _estados_aprobacion(
    db: Session,
    eids: Iterable[int],
    niveles_config: Optional[list[tuple[int, list[Usuario]]]] = None,
) -> dict[int, dict[str, Any]]:
    """`_estado_aprobacion_expediente` para varios expedientes a la vez, con
    un número fijo de consultas (no unas cuantas por expediente): los
    niveles se leen una sola vez y las revisiones de todos los expedientes
    en una misma consulta. Usado por el contador del menú y la bandeja de
    aprobaciones."""
    eids = list(dict.fromkeys(eids))
    if not eids:
        return {}
    if niveles_config is None:
        niveles_config = _pasos_aprobacion(db)
    ruta_roles = flujos.ruta_aprobacion_roles(db)
    por_roles = bool(ruta_roles)
    etiquetas_roles = {paso.orden: permissions.role_label(paso.rol) for paso in ruta_roles}

    inicio_ronda: dict[int, int] = {}
    analistas: dict[int, Optional[int]] = {}
    revisiones: list[RevisionAprobador] = []
    for inicio in range(0, len(eids), 1000):
        lote = eids[inicio:inicio + 1000]
        # Equivale a `_inicio_ronda_revision_id` para cada expediente.
        inicio_ronda.update(dict(db.execute(
            select(RevisionAprobador.expediente_id, func.max(RevisionAprobador.id))
            .where(
                RevisionAprobador.expediente_id.in_(lote),
                RevisionAprobador.etapa == "EXPEDIENTE",
                RevisionAprobador.decision.in_(
                    ["DEVUELTO_CON_OBSERVACIONES", "RECHAZADO"]
                ),
            )
            .group_by(RevisionAprobador.expediente_id)
        ).all()))
        analistas.update(dict(db.execute(
            select(Expediente.id, Expediente.analista_responsable_id)
            .where(Expediente.id.in_(lote))
        ).all()))
        revisiones.extend(db.scalars(
            select(RevisionAprobador)
            .where(
                RevisionAprobador.expediente_id.in_(lote),
                RevisionAprobador.etapa == "EXPEDIENTE",
                RevisionAprobador.decision == "APROBADO",
            )
            .order_by(RevisionAprobador.id.asc())
        ).all())

    aprobaciones_por_expediente: dict[int, dict[tuple[int, int], RevisionAprobador]] = {
        eid: {} for eid in eids
    }
    for revision in revisiones:
        if revision.id > (inicio_ronda.get(revision.expediente_id) or 0):
            aprobaciones_por_expediente[revision.expediente_id][(revision.nivel or 1, revision.aprobador_id)] = revision

    resultado: dict[int, dict[str, Any]] = {}
    for eid in eids:
        aprobaciones = aprobaciones_por_expediente[eid]
        analista_id = analistas.get(eid)
        niveles = []
        nivel_actual = None
        for nivel, personas in niveles_config:
            detalle = [
                {
                    "aprobador": persona,
                    "aprobado": (nivel, persona.id) in aprobaciones,
                    "revision": aprobaciones.get((nivel, persona.id)),
                    "excluido": False,
                }
                for persona in personas
            ]
            habilitados = [fila for fila in detalle if not fila["excluido"]]
            sin_aprobadores = not habilitados
            completo = bool(habilitados) and (
                any(fila["aprobado"] for fila in habilitados) if por_roles
                else all(fila["aprobado"] for fila in habilitados)
            )
            if not completo and nivel_actual is None:
                nivel_actual = nivel
            niveles.append({
                "nivel": nivel,
                "rol_nombre": etiquetas_roles.get(nivel, "Aprobador"),
                "detalle": detalle,
                "completo": completo,
                "sin_aprobadores": sin_aprobadores,
            })

        for item in niveles:
            item["situacion"] = (
                "aprobado" if item["completo"]
                else "en_curso" if item["nivel"] == nivel_actual
                else "en_espera"
            )

        nivel_bloqueado = next(
            (item["nivel"] for item in niveles if item["sin_aprobadores"]), None
        )
        resultado[eid] = {
            "niveles": niveles,
            "nivel_actual": nivel_actual,
            "total_niveles": len(niveles),
            "completa": bool(niveles) and nivel_actual is None,
            "analista_responsable_id": analista_id,
            # Primer nivel cuyo único integrante es el analista responsable:
            # el expediente no puede completar la aprobación sin que un
            # administrador intervenga.
            "nivel_sin_aprobadores": nivel_bloqueado,
        }
    return resultado


def _le_toca_aprobar(aprobacion: dict[str, Any], usuario_id: int) -> bool:
    """Autoriza al integrante del nivel en curso que todavía no decidió."""
    for item in aprobacion["niveles"]:
        if item["nivel"] == aprobacion["nivel_actual"]:
            return any(
                fila["aprobador"].id == usuario_id and not fila["aprobado"]
                for fila in item["detalle"]
            )
    return False


def _tipos_aprobacion_por_expediente(db: Session, ids: list[int]) -> dict[int, set[str]]:
    """{expediente_id: tipos cargados con archivo} de los documentos que
    cuentan para enviar a aprobación (mismo criterio que
    `_documentos_aprobacion_cargados`), en una consulta por lote de 1000."""
    tipos: dict[int, set[str]] = {}
    for inicio in range(0, len(ids), 1000):
        lote = ids[inicio:inicio + 1000]
        for eid, tipo in db.execute(
            select(Documento.expediente_id, Documento.tipo_documento)
            .where(
                Documento.expediente_id.in_(lote),
                Documento.tipo_documento.in_(_TIPOS_DOC_PRINCIPAL | _TIPOS_DOC_APROBACION),
                Documento.url_archivo.is_not(None),
                Documento.url_archivo != "",
            )
            .distinct()
        ).all():
            tipos.setdefault(eid, set()).add(tipo)
    return tipos
