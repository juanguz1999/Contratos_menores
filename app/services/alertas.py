"""
Alertas de plazos y resumen semanal por correo.

Cuatro tipos de alerta, con umbrales configurables en el .env (ver
app/config.py):

  DETENIDO     Expediente en curso sin movimiento hace ALERTA_DIAS_DETENIDO
               días o más (el último cambio de estado, acción registrada en
               auditoría o modificación del expediente). No se cuentan los
               cerrados ni los que esperan aprobación (esos son APROBACION).
  APROBACION   Expediente esperando en su nivel de aprobación hace
               ALERTA_DIAS_APROBACION días o más (misma "llegada al nivel"
               que muestra /aprobaciones).
  SUBSANACION  Subsanación sin resolver cuyo plazo vence en
               ALERTA_DIAS_SUBSANACION días o menos, o ya venció.
  TDR          TDR/EETT pendiente de verificación hace ALERTA_DIAS_APROBACION
               días o más (desde la carga o el último paso de verificación).

Quién ve cada alerta (según sus roles; se suman):
  Administrador        todas.
  Analista de compras  DETENIDO y SUBSANACION de sus expedientes; TDR que
                       le toca verificar.
  Gerente General      APROBACION de los expedientes que le toca decidir.
  Cualquier usuario    TDR que él mismo cargó y siguen sin verificar.

Gravedad: "danger" (rojo) si duplica el umbral o el plazo ya venció;
"warning" (ámbar) en los demás casos.

Resumen semanal: `bucle_resumen_semanal` (iniciado en el arranque de la
app, ver app/main.py) envía cada lunes, desde RESUMEN_SEMANAL_HORA, un
correo a cada usuario activo que tenga alertas. Para no enviarlo dos veces
(varios procesos o reinicios) se inserta la fila (Semana ISO, UsuarioId) en
cm.ResumenSemanalEnviado ANTES de enviar: si ya existe, se salta. Está
desactivado salvo RESUMEN_SEMANAL_ACTIVO=true.
"""

from __future__ import annotations

import asyncio
import html
import logging
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Awaitable, Callable, Optional

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app.config import cfg
from app.domain.calendario_laboral import CalendarioLaboral
from app.models import (
    Auditoria,
    CriterioEvaluacion,
    Expediente,
    HistorialEstado,
    Subsanacion,
    TdrFirmado,
    Usuario,
)

logger = logging.getLogger(__name__)

ESTADOS_CERRADOS = {"CULMINADO", "CANCELADO"}

_ORDEN_GRAVEDAD = {"danger": 0, "warning": 1}


def _dias(n: int) -> str:
    return f"{n} día" if n == 1 else f"{n} días"


def _dias_revision(n: int, habiles: bool) -> str:
    return _dias(n) + ((" hábil" if n == 1 else " hábiles") if habiles else "")


def _gravedad(dias: int, umbral: int) -> str:
    return "danger" if dias >= 2 * max(1, umbral) else "warning"


# ------------------------------------------------------------------
# Datos base (una lectura para todos los usuarios)
# ------------------------------------------------------------------

@dataclass
class DatosAlertas:
    """Candidatos a alerta ya filtrados por umbral, sin filtrar por usuario.
    Se cargan una vez y se reparten con `alertas_de_usuario` (el resumen
    semanal los reutiliza para todos los usuarios)."""

    hoy: date
    detenidos: list[dict[str, Any]] = field(default_factory=list)
    aprobaciones: list[dict[str, Any]] = field(default_factory=list)
    subsanaciones: list[dict[str, Any]] = field(default_factory=list)
    tdrs: list[dict[str, Any]] = field(default_factory=list)
    secuencia_tdr: list[Usuario] = field(default_factory=list)
    calendario: CalendarioLaboral = field(default_factory=CalendarioLaboral)


def _max_por_expediente(db: Session, columna_id, columna_fecha, ids: list[int], *condiciones) -> dict[int, datetime]:
    resultado: dict[int, datetime] = {}
    for inicio in range(0, len(ids), 1000):
        lote = ids[inicio:inicio + 1000]
        resultado.update(dict(db.execute(
            select(columna_id, func.max(columna_fecha))
            .where(columna_id.in_(lote), *condiciones)
            .group_by(columna_id)
        ).all()))
    return resultado


def cargar_datos(db: Session, ahora: Optional[datetime] = None) -> DatosAlertas:
    """Lee de la BD (solo lectura) los candidatos a alerta."""
    # Import diferido: web.py importa este módulo.
    from app.routes.web import (
        _estados_aprobacion,
        _fechas_envio_aprobacion,
        _llegada_nivel,
    )
    from app.services import flujos
    from app.template_filters import estado_label

    settings = cfg()
    ahora = ahora or datetime.now()
    hoy = ahora.date()
    from app.services.calendario_laboral import calendario
    datos = DatosAlertas(hoy=hoy, calendario=calendario(db, datetime(2024, 1, 1)))
    n_detenido = settings.alerta_dias_detenido
    n_aprobacion = settings.alerta_dias_aprobacion
    n_subsanacion = settings.alerta_dias_subsanacion

    # --- Expedientes en curso -------------------------------------
    en_curso = db.execute(
        select(
            Expediente.id, Expediente.codigo, Expediente.estado,
            Expediente.analista_responsable_id, Expediente.fecha_modificacion,
            Expediente.fecha_creacion, Expediente.fecha_inicio,
        ).where(Expediente.estado.notin_(ESTADOS_CERRADOS))
    ).all()

    sin_aprobacion = [fila for fila in en_curso if fila.estado != "PENDIENTE_APROBACION"]
    ids = [fila.id for fila in sin_aprobacion]
    ultimo_historial = _max_por_expediente(db, HistorialEstado.expediente_id, HistorialEstado.fecha_cambio, ids)
    ultima_accion = _max_por_expediente(db, Auditoria.expediente_id, Auditoria.fecha_evento, ids)
    for fila in sin_aprobacion:
        fechas = [
            f for f in (
                fila.fecha_modificacion, fila.fecha_creacion, fila.fecha_inicio,
                ultimo_historial.get(fila.id), ultima_accion.get(fila.id),
            ) if isinstance(f, datetime)
        ]
        if not fechas:
            continue
        dias = (hoy - max(fechas).date()).days
        if dias < n_detenido:
            continue
        datos.detenidos.append({
            "tipo": "DETENIDO",
            "gravedad": _gravedad(dias, n_detenido),
            "expediente_id": fila.id,
            "codigo": fila.codigo,
            "analista_id": fila.analista_responsable_id,
            "dias": dias,
            "titulo": f"{fila.codigo} sin movimiento",
            "detalle": f"Sin movimiento hace {_dias(dias)} ({estado_label(fila.estado)}).",
            "marca": f"Sin movimiento hace {_dias(dias)}",
            "dias_texto": _dias(dias),
            "url": f"/expedientes/{fila.id}",
        })

    # --- Aprobaciones esperando en su nivel -----------------------
    en_aprobacion = [fila for fila in en_curso if fila.estado == "PENDIENTE_APROBACION"]
    if en_aprobacion:
        ids_aprob = [fila.id for fila in en_aprobacion]
        estados = _estados_aprobacion(db, ids_aprob)
        envios = _fechas_envio_aprobacion(db, ids_aprob)
        for fila in en_aprobacion:
            aprobacion = estados.get(fila.id)
            if not aprobacion or aprobacion["nivel_actual"] is None:
                continue
            referencia = (
                _llegada_nivel(aprobacion) or envios.get(fila.id)
                or fila.fecha_modificacion or fila.fecha_inicio
            )
            if not isinstance(referencia, datetime):
                continue
            dias = (hoy - referencia.date()).days
            if dias < n_aprobacion:
                continue
            nivel = aprobacion["nivel_actual"]
            datos.aprobaciones.append({
                "tipo": "APROBACION",
                "gravedad": _gravedad(dias, n_aprobacion),
                "expediente_id": fila.id,
                "codigo": fila.codigo,
                "analista_id": fila.analista_responsable_id,
                "aprobacion": aprobacion,
                "dias": dias,
                "titulo": f"{fila.codigo} esperando aprobación",
                "detalle": (
                    f"Espera en el nivel {nivel} de {aprobacion['total_niveles']} "
                    f"hace {_dias(dias)}."
                ),
                "marca": f"Esperando en su nivel hace {_dias(dias)}",
                "dias_texto": _dias(dias),
                "url": f"/expedientes/{fila.id}/revision",
            })

    # --- Subsanaciones por vencer o vencidas ----------------------
    for sub_id, plazo, eid, codigo, analista_id in db.execute(
        select(
            Subsanacion.id, Subsanacion.plazo_subsanacion, Expediente.id,
            Expediente.codigo, Expediente.analista_responsable_id,
        )
        .join(CriterioEvaluacion, CriterioEvaluacion.id == Subsanacion.criterio_evaluacion_id)
        .join(Expediente, Expediente.id == CriterioEvaluacion.expediente_id)
        .where(
            Subsanacion.resultado_revision.is_(None),
            Subsanacion.plazo_subsanacion.is_not(None),
            CriterioEvaluacion.resultado == "REQUIERE_SUBSANACION",
            Expediente.estado.notin_(ESTADOS_CERRADOS),
        )
    ).all():
        plazo = plazo.date() if isinstance(plazo, datetime) else plazo
        restantes = (plazo - hoy).days
        if restantes > n_subsanacion:
            continue
        if restantes < 0:
            texto = f"El plazo venció hace {_dias(-restantes)}"
        elif restantes == 0:
            texto = "El plazo vence hoy"
        else:
            texto = f"El plazo vence en {_dias(restantes)}"
        datos.subsanaciones.append({
            "tipo": "SUBSANACION",
            "gravedad": "danger" if restantes < 0 else "warning",
            "expediente_id": eid,
            "codigo": codigo,
            "analista_id": analista_id,
            # Para ordenar: lo vencido hace más tiempo, primero.
            "dias": -restantes,
            "titulo": f"Subsanación de {codigo}",
            "detalle": f"{texto} ({plazo.strftime('%d/%m/%Y')}).",
            "marca": "Subsanación: " + texto[0].lower() + texto[1:],
            "dias_texto": "Vencida" if restantes < 0 else ("Hoy" if restantes == 0 else _dias(restantes)),
            "url": f"/expedientes/{eid}#subsanacion-{sub_id}",
        })

    # --- TDR/EETT pendientes de verificación ----------------------
    datos.secuencia_tdr = flujos.pasos(db, "TDR")
    from app.services import documentos_tecnicos as dt
    for tdr in db.scalars(
        select(TdrFirmado)
        .options(selectinload(TdrFirmado.revisiones))
        .where(TdrFirmado.estado == "PENDIENTE_VERIFICACION")
    ).all():
        pendientes = [p for p in dt.pasos_vigentes(tdr) if p.estado == "PENDIENTE"]
        fechas = ([p.inicio for p in pendientes] if pendientes else [tdr.fecha_carga] + [
            r.fecha for r in tdr.revisiones if r.version == tdr.version and r.fecha
        ])
        fechas = [f for f in fechas if isinstance(f, datetime)]
        if not fechas:
            continue
        dias = (hoy - min(fechas).date()).days if pendientes else (hoy - max(fechas).date()).days
        habiles = bool(pendientes) and all(p.tipo_plazo == "HABILES_PE" for p in pendientes)
        if habiles:
            dias = datos.calendario.transcurridos(min(fechas).date(), hoy)
        dias_texto = _dias_revision(dias, habiles)
        if dias < n_aprobacion:
            continue
        datos.tdrs.append({
            "tipo": "TDR",
            "gravedad": _gravedad(dias, n_aprobacion),
            "tdr": tdr,
            "cargado_por_id": tdr.cargado_por_id,
            "expediente_id": None,
            "codigo": tdr.codigo,
            "dias": dias,
            "umbral": n_aprobacion,
            "hoy": hoy,
            "titulo": f"{tdr.codigo} por verificar",
            "detalle": f"{tdr.tipo_documento} pendiente de verificación hace {dias_texto}.",
            "marca": f"Por verificar hace {dias_texto}",
            "dias_texto": dias_texto,
            "url": f"/tdr-eett/{tdr.id}",
        })
    return datos


# ------------------------------------------------------------------
# Reparto por usuario
# ------------------------------------------------------------------

_CLAVES_PUBLICAS = (
    "tipo", "gravedad", "expediente_id", "codigo", "dias", "titulo", "detalle", "marca", "dias_texto", "url",
)


def _publica(alerta: dict[str, Any]) -> dict[str, Any]:
    return {clave: alerta.get(clave) for clave in _CLAVES_PUBLICAS}


def alertas_de_usuario(datos: DatosAlertas, usuario: Usuario) -> list[dict[str, Any]]:
    """Alertas que le corresponden a `usuario` según sus roles, de la más
    grave a la menos grave (y, dentro de cada gravedad, la más antigua)."""
    # Import diferido: web.py importa este módulo.
    from app.routes.web import _le_toca_aprobar
    from app.services import flujos, documentos_tecnicos as dt

    if usuario is None or not usuario.activo:
        return []
    roles = permissions.get_role_codes(usuario)
    es_admin = permissions.ADMIN in roles
    es_analista = permissions.ANALISTA in roles

    elegidas: list[dict[str, Any]] = []
    for alerta in datos.detenidos + datos.subsanaciones:
        if es_admin or (es_analista and alerta["analista_id"] == usuario.id):
            elegidas.append(alerta)
    for alerta in datos.aprobaciones:
        if es_admin or _le_toca_aprobar(alerta["aprobacion"], usuario.id):
            elegidas.append(alerta)
    for alerta in datos.tdrs:
        revisor = flujos.le_toca_verificar(alerta["tdr"], usuario, datos.secuencia_tdr)
        if not (es_admin or alerta["cargado_por_id"] == usuario.id or revisor):
            continue
        paso = dt.paso_para_usuario(alerta["tdr"], usuario) if revisor else None
        if paso and paso.inicio:
            dias = (alerta["hoy"] - paso.inicio.date()).days
            habiles = paso.tipo_plazo == "HABILES_PE"
            if habiles:
                dias = datos.calendario.transcurridos(paso.inicio.date(), alerta["hoy"])
            dias_texto = _dias_revision(dias, habiles)
            if dias < alerta["umbral"]:
                continue
            elegidas.append({**alerta, "dias": dias,
                "gravedad": _gravedad(dias, alerta["umbral"]),
                "detalle": f"{alerta['tdr'].tipo_documento} pendiente de su especialidad hace {dias_texto}.",
                "marca": f"Por verificar hace {dias_texto}", "dias_texto": dias_texto})
        else:
            elegidas.append(alerta)

    elegidas.sort(key=lambda a: (_ORDEN_GRAVEDAD.get(a["gravedad"], 9), -(a["dias"] or 0)))
    return [_publica(a) for a in elegidas]


def calcular_alertas(db: Session, usuario: Usuario, ahora: Optional[datetime] = None) -> list[dict[str, Any]]:
    """Alertas de plazos del usuario (solo lectura)."""
    return alertas_de_usuario(cargar_datos(db, ahora), usuario)


def alertas_seguras(db: Session, usuario: Usuario) -> list[dict[str, Any]]:
    """`calcular_alertas` que nunca rompe la página: ante un error lo deja
    en el log y devuelve una lista vacía."""
    try:
        return calcular_alertas(db, usuario)
    except Exception:
        logger.exception("No se pudieron calcular las alertas de plazos.")
        try:
            db.rollback()
        except Exception:
            pass
        return []


def por_expediente(alertas: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    """La alerta más grave de cada expediente (para marcar filas)."""
    resultado: dict[int, dict[str, Any]] = {}
    for alerta in alertas:  # ya vienen de la más grave a la menos grave
        eid = alerta.get("expediente_id")
        if eid and eid not in resultado:
            resultado[eid] = alerta
    return resultado


def resumen_conteo(alertas: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "total": len(alertas),
        "danger": sum(1 for a in alertas if a["gravedad"] == "danger"),
        "warning": sum(1 for a in alertas if a["gravedad"] == "warning"),
    }


# ------------------------------------------------------------------
# Resumen semanal por correo
# ------------------------------------------------------------------

def semana_iso(momento: datetime) -> str:
    """'2026-W41' (año y semana ISO)."""
    anio, semana, _ = momento.isocalendar()
    return f"{anio}-W{semana:02d}"


def toca_enviar(momento: datetime, hora: int) -> bool:
    """True el lunes desde la hora configurada (hasta el final del día)."""
    return momento.weekday() == 0 and momento.hour >= max(0, min(int(hora), 23))


def ya_enviado(db: Session, semana: str, usuario_id: int) -> bool:
    return bool(db.execute(
        text("SELECT 1 FROM cm.ResumenSemanalEnviado WHERE Semana = :s AND UsuarioId = :u"),
        {"s": semana, "u": usuario_id},
    ).first())


def reservar_envio(db: Session, semana: str, usuario_id: int, cantidad: int) -> bool:
    """Inserta (Semana, UsuarioId) ANTES de enviar. False si otro proceso
    (o un arranque anterior) ya lo hizo: la clave primaria lo impide."""
    try:
        db.execute(
            text(
                "INSERT INTO cm.ResumenSemanalEnviado (Semana, UsuarioId, CantidadAlertas) "
                "VALUES (:s, :u, :c)"
            ),
            {"s": semana, "u": usuario_id, "c": cantidad},
        )
        db.commit()
        return True
    except IntegrityError:
        db.rollback()
        return False


def marcar_resultado(db: Session, semana: str, usuario_id: int, enviado: bool) -> None:
    try:
        db.execute(
            text("UPDATE cm.ResumenSemanalEnviado SET Enviado = :e WHERE Semana = :s AND UsuarioId = :u"),
            {"e": 1 if enviado else 0, "s": semana, "u": usuario_id},
        )
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("No se pudo anotar el resultado del resumen semanal.")


_TITULOS_TIPO = {
    "APROBACION": "Esperan su aprobación",
    "SUBSANACION": "Subsanaciones por vencer o vencidas",
    "TDR": "Documentos del requerimiento por verificar",
    "DETENIDO": "Expedientes sin movimiento",
}


def cuerpo_resumen(usuario: Usuario, alertas: list[dict[str, Any]]) -> tuple[str, str]:
    """(asunto, cuerpo HTML) del resumen semanal, con la plantilla de correo
    de los avisos del sistema."""
    from app.routes.web import _correo_aviso_html

    settings = cfg()
    base = settings.app_base_url
    nombre = (usuario.nombre_completo or "").split(" ")[0] if usuario.nombre_completo else ""
    conteo = resumen_conteo(alertas)
    parrafos = [
        (f"Hola, {html.escape(nombre)}. " if nombre else "")
        + f"Tiene <b>{conteo['total']}</b> "
        + ("alerta de plazo" if conteo["total"] == 1 else "alertas de plazos")
        + (f", <b>{conteo['danger']}</b> de ellas urgentes" if conteo["danger"] else "")
        + ".",
    ]
    for tipo, titulo in _TITULOS_TIPO.items():
        del_tipo = [a for a in alertas if a["tipo"] == tipo]
        if not del_tipo:
            continue
        lineas = "".join(
            f'<br>&bull; <a href="{base}{html.escape(a["url"])}" style="color:#164b7d;">'
            f'{html.escape(a["titulo"])}</a>: {html.escape(a["detalle"])}'
            for a in del_tipo[:15]
        )
        extra = f"<br>&hellip; y {len(del_tipo) - 15} más." if len(del_tipo) > 15 else ""
        parrafos.append(f"<b>{titulo}</b>{lineas}{extra}")
    parrafos.append(
        "Este resumen se envía los lunes. Las alertas se actualizan al momento en el panel del sistema."
    )
    cuerpo = _correo_aviso_html(
        "Resumen semanal de alertas de plazos",
        parrafos,
        "Abrir el panel",
        f"{base}/",
        tipo="danger" if conteo["danger"] else "warning",
        etiqueta="Resumen semanal",
    tipo_correo="resumen_semanal")
    asunto = f"[Contratos Menores] Resumen semanal: {conteo['total']} " + (
        "alerta de plazo" if conteo["total"] == 1 else "alertas de plazos"
    )
    return asunto, cuerpo


async def enviar_resumen_semanal(
    ahora: Optional[datetime] = None,
    enviar: Optional[Callable[[list[str], str, str], Awaitable[bool]]] = None,
    session_factory: Optional[Callable[[], Session]] = None,
    notificar: Optional[Callable[..., int]] = None,
) -> dict[str, int]:
    """Envía el resumen de la semana a cada usuario activo con alertas y
    crea el aviso equivalente en la campana (app/services/notificaciones).
    Devuelve los conteos (para el log y las pruebas). `enviar`,
    `session_factory` y `notificar` se pueden sustituir en las pruebas."""
    if notificar is None:
        from app.services import notificaciones

        notificar = notificaciones.crear
    if enviar is None:
        from app.integrations import graph_mail

        enviar = graph_mail.send_mail
    if session_factory is None:
        from app.db import Session as AppSession

        session_factory = AppSession

    ahora = ahora or datetime.now()
    semana = semana_iso(ahora)
    resultado = {"enviados": 0, "fallidos": 0, "omitidos": 0, "sin_alertas": 0}
    db = session_factory()
    try:
        usuarios = db.scalars(
            select(Usuario).options(selectinload(Usuario.roles)).where(Usuario.activo == True)  # noqa: E712
        ).all()
        pendientes = [u for u in usuarios if u.correo and not ya_enviado(db, semana, u.id)]
        if not pendientes:
            return resultado
        # La lectura (varias consultas) va en un hilo para no detener las
        # peticiones web mientras tanto.
        datos = await asyncio.to_thread(cargar_datos, db, ahora)
        for usuario in pendientes:
            alertas = alertas_de_usuario(datos, usuario)
            if not alertas:
                resultado["sin_alertas"] += 1
                continue
            if not reservar_envio(db, semana, usuario.id, len(alertas)):
                resultado["omitidos"] += 1
                continue
            asunto, cuerpo = cuerpo_resumen(usuario, alertas)
            enviado = await enviar([usuario.correo], asunto, cuerpo)
            marcar_resultado(db, semana, usuario.id, bool(enviado))
            # Mismo resumen en la campana de avisos (tolerante a fallos).
            conteo = resumen_conteo(alertas)
            await asyncio.to_thread(
                notificar,
                [usuario.id],
                f"Resumen semanal: {conteo['total']} "
                + ("alerta de plazo" if conteo["total"] == 1 else "alertas de plazos"),
                (f"{conteo['danger']} urgentes. " if conteo["danger"] else "")
                + "Revise el bloque «Alertas de plazos» del panel.",
                "/",
                "danger" if conteo["danger"] else "warning",
            )
            resultado["enviados" if enviado else "fallidos"] += 1
            try:
                db.add(Auditoria(
                    usuario_id=None,
                    usuario_correo="Proceso automático",
                    evento="CORREO_ENVIADO" if enviado else "CORREO_FALLIDO",
                    entidad="CORREO",
                    detalle=(
                        f"Resumen semanal de alertas ({semana}). Para: {usuario.correo}. "
                        f"Asunto: {asunto}"
                    ),
                    # CK_Auditoria_Resultado solo admite EXITOSO, DENEGADO o ERROR.
                    resultado="EXITOSO" if enviado else "ERROR",
                ))
                db.commit()
            except Exception:
                db.rollback()
                logger.exception("No se pudo registrar en Auditoría el resumen semanal.")
        return resultado
    finally:
        db.close()


# Semana ya procesada por ESTE proceso (evita recalcular cada 15 minutos
# durante todo el lunes; la tabla es la que impide duplicados entre procesos).
_semana_procesada: Optional[str] = None
INTERVALO_SEGUNDOS = 15 * 60


async def revisar_resumen_semanal(ahora: Optional[datetime] = None, **kwargs: Any) -> Optional[dict[str, int]]:
    """Un ciclo del bucle: envía si es lunes desde la hora configurada y esta
    semana no se procesó aún en este proceso."""
    global _semana_procesada
    settings = cfg()
    ahora = ahora or datetime.now()
    if not settings.resumen_semanal_activo or not toca_enviar(ahora, settings.resumen_semanal_hora):
        return None
    semana = semana_iso(ahora)
    if _semana_procesada == semana:
        return None
    resultado = await enviar_resumen_semanal(ahora, **kwargs)
    _semana_procesada = semana
    logger.warning(
        "[RESUMEN SEMANAL] %s: enviados %s, fallidos %s, ya enviados por otro proceso %s.",
        semana, resultado["enviados"], resultado["fallidos"], resultado["omitidos"],
    )
    return resultado


async def bucle_resumen_semanal() -> None:
    """Tarea en segundo plano iniciada en el arranque. Nunca termina por un
    error: lo registra y vuelve a intentar en el siguiente ciclo (p. ej. si
    la tabla aún no existe)."""
    while True:
        try:
            await revisar_resumen_semanal()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("[RESUMEN SEMANAL] Falló el envío; se reintentará en el siguiente ciclo.")
        await asyncio.sleep(INTERVALO_SEGUNDOS)
