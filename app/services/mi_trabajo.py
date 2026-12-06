"""
"Mi trabajo": la bandeja de tareas del panel (ruta "/").

Arma, según los roles del usuario (se suman), la lista de cosas que esperan
SU acción, cada una con un enlace al lugar exacto donde se resuelve. No
duplica reglas: reutiliza las del resto del sistema.

  Analista       Cada expediente propio en un estado que depende de él, con
                 su siguiente paso real (`_siguiente_paso_expediente`, el
                 mismo de /mis-expedientes y del detalle); las subsanaciones
                 por vencer o vencidas de sus expedientes (alertas de plazos);
                 los TDR/EETT que le toca verificar (`flujos.le_toca_verificar`,
                 la regla del contador del menú).
  Aprobador      Expedientes en su nivel de aprobación que aún no decidió
                 (`_le_toca_aprobar`), con los días que lleva esperando en el
                 nivel (`_llegada_nivel`, como /aprobaciones).
  Administrador  Expedientes en curso sin analista.
  Cualquiera     Sus TDR/EETT observados por corregir. Si es solo área
                 usuaria y aún no cargó ninguno, la tarea de subirlo.

Las alertas de plazos (app/services/alertas.py) marcan la tarea a la que
corresponden: etiqueta de plazo y urgencia (rojo = danger, ámbar = warning).
Orden: urgentes rojas, urgentes ámbar, devueltas/observadas y el resto, de la
más antigua a la más reciente.

Todo se lee en bloque (sin consultas por expediente). Cada bloque va en su
propio try/except: si uno falla se registra en el log, se marca la bandeja
como incompleta y se muestra lo demás.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Optional
from urllib.parse import quote

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app.models import Expediente, ParticipanteExpediente, TdrFirmado, Usuario

logger = logging.getLogger(__name__)

# Tope de expedientes sin analista listados uno a uno (el resto, en una
# tarea que lleva a la bandeja de asignaciones filtrada).
MAX_SIN_ASIGNAR = 10

_RANGO = {"danger": 0, "warning": 1, "devuelto": 2, "normal": 3}

# Ancla del detalle -> texto del botón.
_BOTON_POR_ANCLA = {
    "seccion-documentos": "Cargar documento",
    "anexos-aprobacion": "Adjuntar",
    "seccion-aprobacion": "Enviar",
    "seccion-proveedores": "Registrar",
    "seccion-seleccion": "Seleccionar",
    "seccion-ficha": "Enviar ficha",
    "seccion-orden": "Registrar orden",
    "seccion-cierre": "Notificar y cerrar",
}

_DIAS_SEMANA = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
_MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
    "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]


def fecha_larga(momento: datetime) -> str:
    """'jueves 9 de octubre'."""
    return f"{_DIAS_SEMANA[momento.weekday()]} {momento.day} de {_MESES[momento.month - 1]}"


def _dias(n: int) -> str:
    return f"{n} día" if n == 1 else f"{n} días"


def _tarea(**datos: Any) -> dict[str, Any]:
    tarea = {
        "tipo": "expediente",      # expediente | documento | asignacion | aprobacion
        "urgencia": "normal",      # danger | warning | devuelto | normal
        "accion": "",
        "etiqueta": "",
        "etiqueta_clase": "info",  # clase de .status
        "codigo": "",
        "objeto": "",
        "url": "/",
        "boton": "Abrir",
        "detalle": "",
        "fecha": None,             # para ordenar por antigüedad
        "dias_alerta": 0,
    }
    tarea.update(datos)
    tarea["grupo"] = "documento" if tarea["tipo"] == "documento" else "expediente"
    tarea["urgente"] = tarea["urgencia"] in ("danger", "warning")
    return tarea


def _con_alerta(tarea: dict[str, Any], alerta: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Aplica una alerta de plazo a la tarea: etiqueta y urgencia."""
    if alerta:
        tarea["urgencia"] = alerta.get("gravedad") or "warning"
        tarea["urgente"] = True
        tarea["etiqueta"] = alerta.get("marca") or tarea["etiqueta"]
        tarea["etiqueta_clase"] = tarea["urgencia"]
        tarea["dias_alerta"] = alerta.get("dias") or 0
    return tarea


def _clave_orden(tarea: dict[str, Any]):
    fecha = tarea.get("fecha")
    return (
        _RANGO.get(tarea["urgencia"], 9),
        -(tarea.get("dias_alerta") or 0),
        fecha if isinstance(fecha, datetime) else datetime.max,
    )


def _objeto(item: Optional[dict[str, Any]]) -> str:
    if not item or not item.get("erp_disponible"):
        return "Objeto no disponible (ERP)"
    objeto = (item.get("requirement") or {}).get("objeto") or ""
    if not objeto or objeto == "Información no disponible en el ERP":
        return "Objeto no disponible en el ERP"
    return objeto


def _nombre_documento(tdr: TdrFirmado) -> tuple[str, str]:
    """('el TDR', 'TDR') o ('las EETT', 'EETT')."""
    if (tdr.tipo_documento or "").upper() == "EETT":
        return "las EETT", "EETT"
    return "el TDR", "TDR"


def construir(db: Session, usuario: Usuario, alertas: list[dict[str, Any]]) -> dict[str, Any]:
    """Bandeja del usuario: {"tareas", "conteos", "resumen", "accion_principal",
    "incompleto", "erp_disponible"}."""
    # Import diferido: web.py importa este módulo.
    from app.routes import web
    from app.services import flujos

    roles = permissions.get_role_codes(usuario)
    es_analista = permissions.ANALISTA in roles
    es_aprobador = any(
        persona.id == usuario.id for persona in flujos.pasos(db, "EXPEDIENTE")
    )
    es_admin = permissions.ADMIN in roles
    ve_expedientes = bool(roles & {permissions.ADMIN, permissions.ANALISTA}) or es_aprobador

    alerta_de: dict[tuple[str, Any], dict[str, Any]] = {}
    for alerta in alertas:  # ya vienen de la más grave a la menos grave
        clave = (alerta.get("tipo"), alerta.get("expediente_id") or alerta.get("codigo"))
        alerta_de.setdefault(clave, alerta)

    tareas: list[dict[str, Any]] = []
    incompleto = False
    erp_disponible = True
    ahora = datetime.now()

    def fallo(bloque: str) -> None:
        nonlocal incompleto
        incompleto = True
        logger.exception("Mi trabajo de hoy: no se pudo armar el bloque %s.", bloque)
        try:
            db.rollback()
        except Exception:
            pass

    # Expedientes que hay que enriquecer con el ERP (una sola consulta).
    propios: list[Expediente] = []
    por_aprobar: list[tuple[Expediente, dict[str, Any]]] = []
    sin_asignar: list[Expediente] = []
    total_sin_asignar = 0
    resumen_analista = {"me_toca": 0, "devueltos": 0, "en_aprobacion": 0, "completados": 0}

    # --- Analista: sus expedientes ------------------------------------
    pasos_propios: dict[int, dict[str, Any]] = {}
    if es_analista:
        try:
            propios = db.scalars(
                select(Expediente)
                .where(
                    Expediente.analista_responsable_id == usuario.id,
                    Expediente.estado.in_(web._ESTADOS_ME_TOCA),
                )
                .order_by(Expediente.id.desc())
            ).all()
            ids = [e.id for e in propios]
            tipos_aprobacion = web._tipos_aprobacion_por_expediente(
                db, [e.id for e in propios if e.estado == "PENDIENTE_ENVIO_APROBACION"]
            )
            proveedores: dict[int, int] = {}
            for inicio in range(0, len(ids), 1000):
                proveedores.update(dict(db.execute(
                    select(ParticipanteExpediente.expediente_id, func.count())
                    .where(ParticipanteExpediente.expediente_id.in_(ids[inicio:inicio + 1000]))
                    .group_by(ParticipanteExpediente.expediente_id)
                ).all()))
            decisiones = web._ultimas_decisiones_cierre(
                db, [e.id for e in propios if e.estado == "PENDIENTE_ENVIO_APROBACION"]
            )
            for e in propios:
                devuelto, _r, estado_texto, _c = web._estado_visible(
                    e.estado, decisiones.get(e.id),
                    tipos_aprobacion.get(e.id, set()) if e.estado == "PENDIENTE_ENVIO_APROBACION" else None,
                )
                texto, ancla = web._siguiente_paso_expediente(
                    e.estado or "",
                    devuelto=devuelto,
                    tipos_cargados=tipos_aprobacion.get(e.id, set()),
                    proveedores=proveedores.get(e.id, 0),
                )
                pasos_propios[e.id] = {
                    "devuelto": devuelto, "estado_texto": estado_texto,
                    "texto": texto, "ancla": ancla,
                }
            # Resumen (todos sus expedientes, por estado: una consulta).
            por_estado = dict(db.execute(
                select(Expediente.estado, func.count())
                .where(Expediente.analista_responsable_id == usuario.id)
                .group_by(Expediente.estado)
            ).all())
            resumen_analista = {
                "me_toca": sum(n for est, n in por_estado.items() if est in web._ESTADOS_ME_TOCA),
                "devueltos": sum(1 for p in pasos_propios.values() if p["devuelto"]),
                "en_aprobacion": por_estado.get("PENDIENTE_APROBACION", 0),
                "completados": por_estado.get("CULMINADO", 0),
            }
        except Exception:
            propios, pasos_propios = [], {}
            fallo("expedientes del analista")

    # --- Aprobador: expedientes en su nivel ----------------------------
    if es_aprobador:
        try:
            filas = db.scalars(
                select(Expediente)
                .where(Expediente.estado == "PENDIENTE_APROBACION")
                .order_by(Expediente.fecha_modificacion.desc())
            ).all()
            estados = web._estados_aprobacion(db, [e.id for e in filas])
            por_aprobar = [
                (e, estados[e.id]) for e in filas
                if e.id in estados and web._le_toca_aprobar(estados[e.id], usuario.id)
            ]
        except Exception:
            por_aprobar = []
            fallo("aprobaciones")

    # --- Administrador: expedientes sin analista -------------------------
    if es_admin:
        try:
            condicion = (
                Expediente.analista_responsable_id.is_(None),
                Expediente.estado.notin_(["CANCELADO", "CULMINADO"]),
            )
            total_sin_asignar = db.scalar(
                select(func.count()).select_from(Expediente).where(*condicion)
            ) or 0
            sin_asignar = db.scalars(
                select(Expediente).where(*condicion)
                .order_by(Expediente.id.asc())
                .limit(MAX_SIN_ASIGNAR)
            ).all()
        except Exception:
            sin_asignar, total_sin_asignar = [], 0
            fallo("expedientes sin analista")

    # --- Datos del ERP de todos los expedientes, en una consulta ---------
    items_por_id: dict[int, dict[str, Any]] = {}
    todos = {e.id: e for e in list(propios) + [e for e, _ in por_aprobar] + list(sin_asignar)}
    if todos:
        try:
            items, erp_disponible = web._enrich_expedientes(list(todos.values()))
            items_por_id = {item["id"]: item for item in items}
        except Exception:
            erp_disponible = False
            fallo("datos del ERP")

    # --- Tareas del analista ---------------------------------------------
    for e in propios:
        paso = pasos_propios.get(e.id)
        if not paso:
            continue
        ancla = paso["ancla"]
        if paso["devuelto"] and ancla == "seccion-aprobacion":
            boton, etiqueta, clase, urgencia = "Corregir", paso["estado_texto"], "warning", "devuelto"
        else:
            boton = _BOTON_POR_ANCLA.get(ancla, "Abrir")
            if ancla == "seccion-proveedores" and paso["texto"] != web._SIGUIENTE_PASO["PENDIENTE_REGISTRO_PROVEEDORES"][0]:
                boton = "Evaluar"
            etiqueta, clase = paso["estado_texto"], "info"
            urgencia = "devuelto" if paso["devuelto"] else "normal"
            if ancla == "seccion-documentos":
                etiqueta, clase = "Falta el documento técnico", "neutral"
            elif ancla == "anexos-aprobacion":
                etiqueta, clase = "Faltan los proveedores propuestos", "neutral"
        tarea = _tarea(
            tipo="expediente",
            urgencia=urgencia,
            accion=paso["texto"],
            etiqueta=etiqueta,
            etiqueta_clase=clase,
            codigo=e.codigo,
            objeto=_objeto(items_por_id.get(e.id)),
            url=f"/expedientes/{e.id}" + (f"#{ancla}" if ancla else ""),
            boton=boton,
            detalle="Devuelto por el aprobador: corrija y reenvíe." if paso["devuelto"] else "",
            fecha=e.fecha_modificacion or e.fecha_creacion or e.fecha_inicio,
        )
        tareas.append(_con_alerta(tarea, alerta_de.get(("DETENIDO", e.id))))

        # Subsanación por vencer o vencida (alerta de plazo): tarea propia.
        sub = alerta_de.get(("SUBSANACION", e.id))
        if sub:
            tareas.append(_con_alerta(_tarea(
                tipo="expediente",
                accion="Revisar la subsanación del proveedor",
                codigo=e.codigo,
                objeto=_objeto(items_por_id.get(e.id)),
                url=sub.get("url") or f"/expedientes/{e.id}#seccion-proveedores",
                boton="Revisar",
                detalle=sub.get("detalle") or "",
                fecha=e.fecha_modificacion or e.fecha_creacion,
            ), sub))

    # --- Tareas del aprobador -------------------------------------------
    if por_aprobar:
        try:
            envios = web._fechas_envio_aprobacion(db, [e.id for e, _ in por_aprobar])
            for e, aprobacion in por_aprobar:
                llegada = web._llegada_nivel(aprobacion) or envios.get(e.id) or e.fecha_modificacion or e.fecha_inicio
                dias = max(0, (ahora.date() - llegada.date()).days) if isinstance(llegada, datetime) else None
                if dias is None:
                    espera = "Espera su decisión"
                elif dias == 0:
                    espera = "Llegó hoy a su nivel"
                else:
                    espera = f"Esperando hace {_dias(dias)}"
                tarea = _tarea(
                    tipo="aprobacion",
                    accion="Revisar y decidir la aprobación",
                    etiqueta=espera,
                    etiqueta_clase="info",
                    codigo=e.codigo,
                    objeto=_objeto(items_por_id.get(e.id)),
                    url=f"/expedientes/{e.id}/revision",
                    boton="Revisar",
                    detalle=f"Nivel {aprobacion['nivel_actual']} de {aprobacion['total_niveles']}",
                    fecha=llegada,
                )
                tareas.append(_con_alerta(tarea, alerta_de.get(("APROBACION", e.id))))
        except Exception:
            fallo("tareas del aprobador")

    # --- Tareas del administrador ---------------------------------------
    # Mismo criterio que el panel "Plazos": si el expediente sin analista
    # lleva días sin movimiento, la tarea también cuenta como urgente.
    for e in sin_asignar:
        tareas.append(_con_alerta(_tarea(
            tipo="asignacion",
            accion="Asignar un analista responsable",
            etiqueta="Sin analista",
            etiqueta_clase="neutral",
            codigo=e.codigo,
            objeto=_objeto(items_por_id.get(e.id)),
            url=f"/admin/asignaciones?q={quote(e.codigo)}&analista_id=none#exp-{e.id}",
            boton="Asignar",
            fecha=e.fecha_creacion or e.fecha_inicio,
        ), alerta_de.get(("DETENIDO", e.id))))
    if total_sin_asignar > len(sin_asignar):
        resto = total_sin_asignar - len(sin_asignar)
        tareas.append(_tarea(
            tipo="asignacion",
            accion=f"Asignar analista a {resto} {'expediente más' if resto == 1 else 'expedientes más'}",
            etiqueta="Sin analista",
            etiqueta_clase="neutral",
            objeto="Los más recientes sin analista, en la bandeja de asignaciones.",
            url="/admin/asignaciones?analista_id=none",
            boton="Ver todos",
            fecha=ahora,
        ))

    # --- TDR/EETT: validar (flujo TDR), firmar (área y jefe) y corregir ---
    mis_tdr: list[TdrFirmado] = []
    try:
        if es_analista or roles & set(flujos.FLUJOS["TDR"]["roles"]):
            secuencia = flujos.pasos(db, "TDR")
            pendientes = db.scalars(
                select(TdrFirmado)
                .options(selectinload(TdrFirmado.revisiones))
                .where(TdrFirmado.estado == "PENDIENTE_VERIFICACION")
                .order_by(TdrFirmado.id.asc())
            ).all()
            for tdr in pendientes:
                if not flujos.le_toca_verificar(tdr, usuario, secuencia):
                    continue
                articulo, sigla = _nombre_documento(tdr)
                progreso = flujos.progreso_tdr(tdr, secuencia)
                fechas = [tdr.fecha_carga] + [
                    r.fecha for r in tdr.revisiones if r.version == tdr.version and r.fecha
                ]
                fechas = [f for f in fechas if isinstance(f, datetime)]
                tarea = _tarea(
                    tipo="documento",
                    accion=f"Validar {articulo}" if sigla == "TDR" else "Validar las EETT",
                    etiqueta="Por validar",
                    etiqueta_clase="info",
                    codigo=tdr.codigo,
                    objeto=tdr.denominacion or "",
                    url=f"/tdr-eett/{tdr.id}#form-verificar",
                    boton="Validar",
                    detalle=(
                        f"Paso {progreso['paso_actual']} de {progreso['total']}"
                        if progreso and progreso.get("secuencial") and progreso.get("paso_actual") else ""
                    ),
                    fecha=max(fechas) if fechas else None,
                )
                tareas.append(_con_alerta(tarea, alerta_de.get(("TDR", tdr.codigo))))

        from app.services import firma_orden

        for tdr in firma_orden.tdr_por_firmar(db, usuario):
            articulo, sigla = _nombre_documento(tdr)
            paso_firma = firma_orden.paso_actual(firma_orden.pasos_tdr(db, tdr.id))
            tareas.append(_tarea(
                tipo="documento",
                accion=f"Firmar {articulo}" if sigla == "TDR" else "Firmar las EETT",
                etiqueta="Por firmar",
                etiqueta_clase="info",
                codigo=tdr.codigo,
                objeto=tdr.denominacion or "",
                url=f"/tdr-eett/{tdr.id}#firma-tdr",
                boton="Firmar",
                detalle="Como gerente del área usuaria." if paso_firma and paso_firma.paso == 3 else "Como jefe del área usuaria." if paso_firma and paso_firma.paso == 2 else "Ya fue validado sin observaciones.",
                fecha=tdr.fecha_verificacion or tdr.fecha_carga,
            ))

        mis_tdr = db.scalars(
            select(TdrFirmado).where(TdrFirmado.cargado_por_id == usuario.id)
        ).all()
        for tdr in mis_tdr:
            if tdr.estado != "OBSERVADO":
                continue
            articulo, sigla = _nombre_documento(tdr)
            tareas.append(_tarea(
                tipo="documento",
                urgencia="devuelto",
                accion=f"Corregir y volver a subir {articulo}",
                etiqueta="Observado",
                etiqueta_clase="warning",
                codigo=tdr.codigo,
                objeto=tdr.denominacion or "",
                url=f"/tdr-eett/{tdr.id}#tdrd-archivo",
                boton="Subir corrección",
                detalle="Compras indicó observaciones.",
                fecha=tdr.fecha_verificacion or tdr.fecha_carga,
            ))
    except Exception:
        fallo("documentos TDR/EETT")

    vista_area_usuaria = not ve_expedientes
    # Crear el primer documento es una orientación de inicio, no una tarea
    # asignada. Mantenerla fuera de ``tareas`` evita presentar una deuda
    # inexistente a quien acaba de ingresar por primera vez.
    orientacion_inicio = None
    if vista_area_usuaria and not mis_tdr and not incompleto and permissions.puede_cargar_tdr(usuario):
        orientacion_inicio = {
            "titulo": "Comience su primer documento",
            "detalle": "Prepare su TDR o EETT y el documento de proveedores para iniciar la revisión.",
            "url": "/tdr-eett/subir",
            "boton": "Ir a TDR/EETT",
        }

    tareas.sort(key=_clave_orden)

    conteos = {
        "todas": len(tareas),
        "urgentes": sum(1 for t in tareas if t["urgente"]),
        "expedientes": sum(1 for t in tareas if t["grupo"] == "expediente"),
        "documentos": sum(1 for t in tareas if t["grupo"] == "documento"),
    }

    resumen = _resumen(
        db, roles, es_aprobador, vista_area_usuaria, resumen_analista, len(por_aprobar),
        total_sin_asignar, mis_tdr, fallo,
    )

    # Texto del botón principal: dice qué hace y usa el nombre exacto de la
    # pantalla del menú (dashboard.html lo muestra tal cual).
    if vista_area_usuaria:
        accion_principal = {"texto": "Subir TDR/EETT firmado", "url": "/tdr-eett/subir", "icono": "subir"}
    elif es_analista or es_admin:
        accion_principal = {"texto": "Generar expediente desde un requerimiento", "url": "/requerimientos", "icono": "mas"}
    elif es_aprobador:
        accion_principal = {"texto": "Ver expedientes por aprobar", "url": "/aprobaciones", "icono": "revisar"}
    else:
        accion_principal = {"texto": "Ver expedientes", "url": "/expedientes", "icono": "lista"}

    return {
        "tareas": tareas,
        "conteos": conteos,
        "resumen": resumen,
        "plazos": resumen_plazos(alertas),
        "accion_principal": accion_principal,
        "orientacion_inicio": orientacion_inicio,
        "incompleto": incompleto,
        "erp_disponible": erp_disponible,
        "vista_area_usuaria": vista_area_usuaria,
        "es_analista": es_analista,
        "es_aprobador": es_aprobador,
        "es_admin": es_admin,
    }


def resumen_plazos(alertas: list[dict[str, Any]]) -> dict[str, int]:
    """Cuántas alertas rojas hay y de qué clase, para la insignia del panel
    "Plazos": "vencido" solo cuando hay una fecha límite incumplida (la
    subsanación); lo demás (expediente sin movimiento, aprobación o TDR que
    esperan de más) es "atrasado", porque no tiene fecha límite."""
    rojas = [a for a in alertas if a.get("gravedad") == "danger"]
    vencidos = sum(1 for a in rojas if a.get("tipo") == "SUBSANACION")
    return {"rojas": len(rojas), "vencidos": vencidos, "atrasados": len(rojas) - vencidos}


def _kpi(etiqueta: str, valor: int, url: str, ayuda: str, tono: str = "") -> dict[str, Any]:
    """Una tarjeta del resumen. Sin enlace cuando la cifra es cero (no hay
    lista que abrir); `tono` "ok" = resalta porque requiere su acción,
    "neutral" = informativo, en gris."""
    return {"etiqueta": etiqueta, "valor": valor, "url": url if valor else "", "ayuda": ayuda, "tono": tono}


def _resumen(db, roles, es_aprobador, vista_area_usuaria, analista, por_decidir, sin_asignar, mis_tdr, fallo) -> dict[str, Any]:
    """Contadores del rol principal, cada uno enlace a su lista (ver `_kpi`).
    `ayuda` del bloque explica qué cuentan las cifras."""
    if vista_area_usuaria:
        cuenta = {"PENDIENTE_VERIFICACION": 0, "OBSERVADO": 0, "PENDIENTE_FIRMA": 0, "CONFORME": 0, "USADO": 0}
        for tdr in mis_tdr:
            if tdr.estado == "CONFORME" and tdr.expediente_id:
                cuenta["USADO"] += 1
            elif tdr.estado in cuenta:
                cuenta[tdr.estado] += 1
        return {
            "titulo": "Mis documentos TDR/EETT",
            "ayuda": "Sus documentos según el punto en que está su revisión. Pulse una cifra para ver la lista.",
            "items": [
                _kpi("En validación", cuenta["PENDIENTE_VERIFICACION"], "/tdr-eett", "Aún los revisan analista, contabilidad y presupuesto"),
                _kpi("Observados", cuenta["OBSERVADO"], "/tdr-eett", "Le toca corregir y volver a subir", "ok"),
                _kpi("En firma", cuenta["PENDIENTE_FIRMA"], "/tdr-eett", "Validados; faltan su firma o la de su jefe", "ok"),
                _kpi("Conformes", cuenta["CONFORME"], "/tdr-eett", "Firmados; falta el expediente"),
                _kpi("Con expediente", cuenta["USADO"], "/tdr-eett", "Ya respaldan un expediente"),
            ],
        }

    if permissions.ANALISTA in roles:
        return {
            "titulo": "Mis expedientes",
            "ayuda": "Sus expedientes según lo que les falta. Pulse una cifra para ver la lista.",
            "items": [
                _kpi("Me toca avanzar", analista["me_toca"], "/mis-expedientes?vista=me_toca", "Falta algo que debe hacer usted", "ok"),
                _kpi("Devueltos", analista["devueltos"], "/mis-expedientes?vista=devueltos", "Vueltos por el aprobador con observaciones", "ok"),
                _kpi("En aprobación", analista["en_aprobacion"], "/mis-expedientes?vista=en_aprobacion", "Esperan la decisión de los aprobadores", "neutral"),
                _kpi("Completados", analista["completados"], "/mis-expedientes?vista=completados", "Con orden notificada o culminados", "neutral"),
            ],
        }

    por_estado: dict[str, int] = {}
    tdr_pendientes = 0
    try:
        por_estado = dict(db.execute(
            select(Expediente.estado, func.count()).group_by(Expediente.estado)
        ).all())
        if permissions.ADMIN in roles and not es_aprobador:
            tdr_pendientes = db.scalar(
                select(func.count(TdrFirmado.id)).where(TdrFirmado.estado == "PENDIENTE_VERIFICACION")
            ) or 0
    except Exception:
        fallo("resumen")

    def url_estado(estado: str) -> str:
        return f"/expedientes?anio=todos&estado={estado}"

    if es_aprobador:
        en_aprobacion = por_estado.get("PENDIENTE_APROBACION", 0)
        # Solo la primera cifra es trabajo suyo; las otras dos son del
        # analista o de otros aprobadores y van en gris.
        return {
            "titulo": "Aprobaciones",
            "ayuda": "Expedientes de todo el sistema. Solo «Esperan su decisión» requiere su acción.",
            "items": [
                _kpi("Esperan su decisión", por_decidir, "/aprobaciones", "Le toca decidir a usted", "ok"),
                _kpi("En otros niveles", max(0, en_aprobacion - por_decidir), url_estado("PENDIENTE_APROBACION"),
                     "Ya aprobó o aún no le toca; no requiere su acción", "neutral"),
                _kpi("En preparación por el analista", por_estado.get("PENDIENTE_ENVIO_APROBACION", 0),
                     url_estado("PENDIENTE_ENVIO_APROBACION"), "Los prepara el analista; no requiere su acción", "neutral"),
            ],
        }
    if permissions.ADMIN in roles:
        return {
            "titulo": "Resumen",
            "ayuda": "Cifras de todo el sistema. Pulse una para ver la lista.",
            "items": [
                _kpi("Sin analista", sin_asignar, "/admin/asignaciones?analista_id=none", "Falta asignarles analista", "ok"),
                _kpi("En aprobación", por_estado.get("PENDIENTE_APROBACION", 0), url_estado("PENDIENTE_APROBACION"),
                     "Esperan la decisión de los aprobadores", "neutral"),
                _kpi("TDR/EETT por verificar", tdr_pendientes, "/tdr-eett?estado=PENDIENTE_VERIFICACION",
                     "Esperan la verificación de compras", "neutral"),
                _kpi("Expedientes en total", sum(por_estado.values()), "/expedientes?anio=todos", "Todos los años y estados", "neutral"),
            ],
        }
    return {
        "titulo": "Expedientes",
        "ayuda": "Cifras de todo el sistema. Pulse una para ver la lista.",
        "items": [
            _kpi("En total", sum(por_estado.values()), "/expedientes?anio=todos", "Todos los años y estados", "neutral"),
            _kpi("En aprobación", por_estado.get("PENDIENTE_APROBACION", 0), url_estado("PENDIENTE_APROBACION"),
                 "Esperan la decisión de los aprobadores", "neutral"),
            _kpi("Orden por registrar", por_estado.get("PENDIENTE_ORDEN", 0), url_estado("PENDIENTE_ORDEN"),
                 "Aprobados y con proveedor elegido; lo registra el analista", "neutral"),
            _kpi("Culminados", por_estado.get("CULMINADO", 0), url_estado("CULMINADO"), "Ya pasaron a ejecución", "neutral"),
        ],
    }
