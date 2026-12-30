"""Recepción de cotizaciones e invitaciones a postores."""

import html
import secrets
from datetime import datetime
from typing import Any, Optional

from fastapi import Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app.services import expedientes_area
from app.db import get_db
from app.flash import flash
from app.integrations import graph_mail
from app.integrations.erp import get_requirement_detail
from app.models import Auditoria, Expediente, ParticipanteExpediente, Usuario, UsuarioRol
from app.services import notificaciones
from app.routes.web.comun import (
    _get_or_create_user,
    logger,
    router,
)
from app.routes.web.expediente import (
    _enlace_portal,
    _estado_recepcion,
    _recepcion_cerrada,
)
from app.routes.web.postulantes import (
    _rechazar_formulario,
    _redirigir_si_no_aprobado,
)
from app.routes.web.evaluacion import (
    _contacto_correo,
    _correo_aviso_html,
)


_RESULTADOS_CRITERIO_VALIDOS = {"CUMPLE", "NO_CUMPLE", "NO_ACREDITADO", "REQUIERE_SUBSANACION"}


# ---- Portal del postor: invitación a cotizar, plazo y cierre de la recepción ----
# Flujo acordado: aprobado el expediente, el analista inscribe a los
# proveedores y los invita a cotizar; cada uno recibe un enlace único y entra
# con su correo registrado (código enviado a ese correo) para registrar su
# cotización y adjuntar sus documentos hasta el plazo. Solo cuando todos los
# invitados cotizaron, venció el plazo o el analista cierra la recepción se
# puede evaluar y seleccionar.
_USUARIO_PORTAL_CORREO = "portal.postor@amsac.pe"


def _usuario_portal(db: Session) -> Usuario:
    """Usuario del sistema con el que quedan registrados los documentos que
    carga el propio postor desde el portal (inactivo: no inicia sesión)."""
    user = db.scalar(select(Usuario).where(func.lower(Usuario.correo) == _USUARIO_PORTAL_CORREO))
    if user is None:
        user = Usuario(
            correo=_USUARIO_PORTAL_CORREO, nombre_completo="Portal del postor",
            activo=False,
        )
        db.add(user)
        db.flush()
        db.add(UsuarioRol(usuario_id=user.id, rol=permissions.USUARIO))
    return user


def _fecha_limite_desde_formulario(texto: Optional[str]) -> Optional[datetime]:
    """"2026-10-20T17:00" (input datetime-local) -> datetime; None si vacío.
    Lanza ValueError si no es una fecha o ya pasó."""
    valor = (texto or "").strip()
    if not valor:
        return None
    try:
        fecha = datetime.fromisoformat(valor)
    except ValueError:
        raise ValueError("La fecha límite no es válida.") from None
    if fecha <= datetime.now():
        raise ValueError("La fecha límite para cotizar debe ser posterior a ahora.")
    return fecha.replace(second=0, microsecond=0)


async def _invitar_participante(
    db: Session,
    request: Request,
    expediente: Expediente,
    participation: ParticipanteExpediente,
    user: Usuario,
    objeto: str,
) -> Optional[str]:
    """Genera (si falta) el enlace del portal, marca al proveedor como
    INVITADO y le envía el correo. Devuelve un motivo si no se pudo."""
    proveedor = participation.proveedor
    correo = (proveedor.correo or "").strip()
    if not correo:
        return f"{proveedor.razon_social} no tiene correo registrado: edítelo antes de invitarlo."
    if not participation.token_portal:
        participation.token_portal = secrets.token_urlsafe(32)
    if participation.estado == "REGISTRADO":
        participation.estado = "INVITADO"
    participation.fecha_invitacion = datetime.now()
    enlace = _enlace_portal(participation.token_portal)
    db.add(Auditoria(
        usuario_id=user.id,
        usuario_correo=user.correo,
        expediente_id=expediente.id,
        evento="PROVEEDOR_INVITADO",
        entidad="PARTICIPANTE_EXPEDIENTE",
        entidad_id=str(participation.id),
        detalle=f"Invitación a cotizar enviada a {proveedor.razon_social} ({correo}).",
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        resultado="EXITOSO",
    ))
    db.commit()

    limite = expediente.fecha_limite_cotizacion
    analista = expediente.analista_responsable
    nombre_analista, correo_analista = _contacto_correo(analista)
    # Mismo contenido que la "Solicitud de cotización" que los analistas
    # enviaban a mano, adaptado al portal (la cotización se presenta allí).
    if limite:
        recuadro_plazo = (
            '<div style="margin:4px 0 18px;padding:14px 18px;border-radius:12px;background-color:#fff8e6;'
            'border:1px solid #f5d48a;border-left:4px solid #b7791f;">'
            '<span style="display:block;font-size:11px;font-weight:800;letter-spacing:.05em;text-transform:uppercase;color:#8e6300;">Fecha límite para cotizar</span>'
            f'<span style="display:block;margin-top:4px;font-size:17px;font-weight:800;color:#081d38;">{_fecha_larga(limite)}</span>'
            '</div>'
        )
    elif correo_analista:
        recuadro_plazo = (f"El plazo para cotizar aún no está fijado: {html.escape(nombre_analista)} se lo confirmará "
                          "por correo a esta misma dirección.")
    else:
        recuadro_plazo = "El plazo para cotizar aún no está fijado: se lo confirmaremos por correo a esta misma dirección."

    def _paso(numero: int, texto: str) -> str:
        return (
            '<tr><td valign="top" style="padding:0 10px 10px 0;">'
            f'<span style="display:inline-block;width:22px;height:22px;line-height:22px;border-radius:11px;text-align:center;'
            f'background-color:#eaf4ff;color:#164b7d;font-size:12px;font-weight:800;">{numero}</span></td>'
            f'<td style="padding:0 0 10px;font-size:14px;line-height:1.55;color:#334155;">{texto}</td></tr>'
        )

    pasos = (
        '<div style="margin:0 0 18px;">'
        '<p style="margin:0 0 10px;font-size:14px;font-weight:700;color:#081d38;">Cómo presentar su cotización</p>'
        '<table role="presentation" cellpadding="0" cellspacing="0" style="width:100%;">'
        + _paso(1, f"Pulse <b>«Ingresar al Portal del postor»</b> e ingrese con el correo <b>{html.escape(correo)}</b>; "
                   "recibirá un código de acceso en ese mismo correo.")
        + _paso(2, "Revise los términos de referencia o especificaciones técnicas publicados en el portal.")
        + _paso(3, "Registre el <b>monto total cotizado, incluido IGV</b>, y adjunte su cotización en PDF, los formatos "
                   "solicitados y el sustento de los requisitos del documento técnico (experiencia, CV del personal, "
                   "certificados, brochure).")
        + _paso(4, "Pulse <b>«Enviar cotización»</b>: recibirá una constancia por correo.")
        + '</table></div>'
    )
    recuadro_rnp = (
        '<div style="margin:0 0 18px;padding:12px 16px;border-radius:12px;background-color:#f8fafc;border:1px solid #e2e8f0;">'
        '<p style="margin:0;font-size:13px;line-height:1.55;color:#334155;"><b style="color:#081d38;">Requisito obligatorio:</b> '
        "para contratar con el Estado debe tener vigente el <b>Registro Nacional de Proveedores (RNP)</b> y no estar "
        "impedido, inhabilitado ni suspendido para contratar con el Estado.</p></div>"
    )
    parrafos = [
        f"Señores:<br><b style=\"color:#081d38;\">{html.escape(proveedor.razon_social)}</b>",
        "Tenemos el agrado de dirigirnos a ustedes para saludarlos cordialmente a nombre de "
        "<b>Activos Mineros S.A.C. (AMSAC)</b> y, al mismo tiempo, invitarlos a cotizar "
        + (f"<b>{html.escape(objeto)}</b>" if objeto else "lo requerido")
        + f" (expediente {html.escape(expediente.codigo)}).",
        recuadro_plazo,
        pasos,
        recuadro_rnp,
    ]
    if correo_analista:
        parrafos.append(
            "De haber <b>consultas, observaciones, aclaraciones o solicitudes</b> sobre lo requerido, descríbalas "
            f'claramente a <a href="mailto:{html.escape(correo_analista)}" style="color:#164b7d;">{html.escape(correo_analista)}</a> '
            "para su coordinación con el área usuaria."
        )
    parrafos.append('<span style="font-size:12.5px;color:#68758a;">Este enlace es personal e intransferible: no lo comparta.</span>')
    cuerpo = _correo_aviso_html(
        "Solicitud de cotización", parrafos, "Ingresar al Portal del postor", enlace or "",
        tipo="info", etiqueta="Invitación a cotizar", contacto=analista,
        firma=_firma_analista_html(analista),
    tipo_correo="cotizacion_invitacion")
    await _enviar_aviso_registrado(
        db, request, user, expediente.id, [correo],
        f"Solicitud de cotización · {objeto[:60] + '…' if len(objeto) > 60 else objeto or expediente.codigo} · AMSAC",
        cuerpo,
        f"Invitación a cotizar a {proveedor.razon_social}",
    )
    return None


_DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
          "septiembre", "octubre", "noviembre", "diciembre")


def _fecha_larga(fecha: datetime) -> str:
    """"Lunes 11 de agosto de 2026, hasta las 16:30" (para los proveedores)."""
    dia = _DIAS[fecha.weekday()].capitalize()
    return f"{dia} {fecha.day} de {_MESES[fecha.month - 1]} de {fecha.year}, hasta las {fecha.strftime('%H:%M')}"


def _firma_analista_html(analista: Any) -> str:
    """Firma del analista para los correos a proveedores (como la firma de
    Outlook de AMSAC): nombre, cargo, dirección, teléfono, web, código de
    ética y la franja del Sistema de Gestión Antisoborno."""
    nombre, correo = _contacto_correo(analista)
    if not correo:
        return ""
    return (
        '<tr><td class="fluid-padding" style="padding:4px 40px 28px;font-family:\'Segoe UI\',Arial,sans-serif;">'
        '<p style="margin:0 0 10px;font-size:14px;color:#334155;">Atentamente,</p>'
        '<table role="presentation" cellpadding="0" cellspacing="0"><tr>'
        '<td valign="top" style="padding-right:14px;border-right:2px solid #078776;">'
        f'<img src="__LOGO_URL__" width="54" height="54" alt="AMSAC" style="display:block;width:54px;height:54px;border-radius:27px;">'
        '</td><td valign="top" style="padding-left:14px;">'
        f'<span style="display:block;font-size:14px;font-weight:700;color:#081d38;">{html.escape(nombre)}</span>'
        '<span style="display:block;font-size:12.5px;color:#078776;">Analista de servicios y compras · Jefatura de Administración y Logística</span>'
        '<span style="display:block;margin-top:4px;font-size:12px;color:#68758a;">Calle Domingo Elías 150, Miraflores · Teléfono (511) 204 9000</span>'
        f'<span style="display:block;font-size:12px;"><a href="mailto:{html.escape(correo)}" style="color:#164b7d;">{html.escape(correo)}</a>'
        ' &middot; <a href="https://www.amsac.pe" style="color:#164b7d;">www.amsac.pe</a></span>'
        '<span style="display:block;margin-top:4px;font-size:11.5px;color:#68758a;">Código de Ética: '
        '<a href="https://www.amsac.pe/codigo-de-etica-y-conducta-de-activos-mineros-s-a-c/" style="color:#b42318;">ver código de ética y conducta</a></span>'
        '</td></tr></table>'
        '<div style="margin-top:16px;padding:12px 16px;border-radius:10px;background-color:#6fcfcb;'
        'background:linear-gradient(90deg,#5bc4c0,#8ad8d4);">'
        '<span style="display:block;font-size:14px;color:#ffffff;">En AMSAC, cumplimos con el ISO 37001</span>'
        '<span style="display:block;font-size:15px;font-weight:800;color:#ffffff;">Sistema de Gestión Antisoborno</span>'
        '</div>'
        '</td></tr>'
    )


def _objeto_expediente(expediente: Expediente) -> str:
    """Objeto de la contratación según el ERP (vacío si no responde)."""
    try:
        detalle = get_requirement_detail(expediente.requisicion_numero, expediente.compania_socio) or {}
        return str(detalle.get("objeto") or "").strip()
    except Exception as error:
        logger.warning(
            "ERP: no se obtuvo el objeto del requerimiento %s (%s).",
            expediente.requisicion_numero, error,
        )
        return ""


@router.post("/expedientes/{eid}/cotizaciones/plazo")
async def fijar_plazo_cotizacion(
    eid: int,
    request: Request,
    fecha_limite: str = Form(""),
    justificacion: str = Form(""),
    db: Session = Depends(get_db),
):
    """Fija o amplía la fecha límite para cotizar (reabre la recepción si
    estaba cerrada por plazo vencido o por cierre manual) y avisa por
    correo a cada proveedor ya invitado."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA, permissions.ADMIN)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_gestionar_proveedores(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    bloqueo = _redirigir_si_no_aprobado(request, expediente)
    if bloqueo is not None:
        return bloqueo
    try:
        fecha = _fecha_limite_desde_formulario(fecha_limite)
    except ValueError as error:
        return _rechazar_formulario(request, eid, "seccion-cotizacion", str(error), "plazo", {"fecha_limite": fecha_limite}, "fecha_limite")
    if fecha is None:
        return _rechazar_formulario(request, eid, "seccion-cotizacion", "Indique la fecha y hora límite para cotizar.", "plazo", {}, "fecha_limite")
    user = _get_or_create_user(db, request)
    reabre = _recepcion_cerrada(expediente)
    modifica_plazo = reabre or expediente.fecha_limite_cotizacion is not None
    justificacion = justificacion.strip()
    if modifica_plazo and (len(justificacion) < 10 or len(justificacion) > 2000):
        return _rechazar_formulario(
            request, eid, "seccion-cotizacion",
            "Indique una justificación de 10 a 2000 caracteres para ampliar o reabrir el plazo.",
            "plazo", {"fecha_limite": fecha_limite, "justificacion": justificacion},
            "justificacion",
        )
    expediente.fecha_limite_cotizacion = fecha
    expediente.recepcion_cotizaciones_cerrada_en = None
    detalle = f"Plazo para cotizar fijado hasta el {fecha.strftime('%d/%m/%Y %H:%M')}"
    if modifica_plazo:
        detalle += f". Justificación: {justificacion}"
    detalle += " (recepción reabierta)." if reabre else "."
    db.add(Auditoria(
        usuario_id=user.id, usuario_correo=user.correo, expediente_id=expediente.id,
        evento="PLAZO_COTIZACION", entidad="EXPEDIENTE", entidad_id=str(expediente.id),
        detalle=detalle,
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"), resultado="EXITOSO",
    ))
    db.commit()
    fecha_texto = fecha.strftime('%d/%m/%Y a las %H:%M')
    flash(request, f"Plazo para cotizar: hasta el {fecha_texto}." + (" La recepción de cotizaciones vuelve a estar abierta." if reabre else ""))
    await _avisar_plazo_a_invitados(db, request, user, expediente, fecha, reabre, justificacion)
    return RedirectResponse(f"/expedientes/{eid}#seccion-cotizacion", status_code=303)


async def _avisar_plazo_a_invitados(
    db: Session, request: Request, user: Usuario, expediente: Expediente,
    fecha: datetime, reabre: bool = False, justificacion: str = "",
) -> None:
    """Avisa del plazo por correo a cada proveedor ya invitado (con su propio
    enlace al portal) y deja en pantalla cuántos se avisaron."""
    eid = expediente.id
    fecha_texto = fecha.strftime('%d/%m/%Y a las %H:%M')
    invitados = db.scalars(
        select(ParticipanteExpediente)
        .options(selectinload(ParticipanteExpediente.proveedor))
        .where(
            ParticipanteExpediente.expediente_id == eid,
            ParticipanteExpediente.estado.in_(["INVITADO", "COTIZO"]),
            ParticipanteExpediente.token_portal.isnot(None),
        )
        .order_by(ParticipanteExpediente.id)
    ).all()
    objeto = _objeto_expediente(expediente) if invitados else ""
    analista = expediente.analista_responsable
    avisados, sin_correo = 0, 0
    for participation in invitados:
        correo = (participation.proveedor.correo or "").strip()
        if not correo:
            sin_correo += 1
            continue
        parrafos = [
            f"Estimado proveedor <b>{html.escape(participation.proveedor.razon_social)}</b>:",
            (f"{'Se amplió' if reabre else 'Ya está fijado'} el plazo para cotizar en el expediente <b>{html.escape(expediente.codigo)}</b>"
             + (f" ({html.escape(objeto)})" if objeto else "") + "."),
            f"Plazo para cotizar: hasta el <b>{fecha_texto}</b>."
            + (" La recepción de cotizaciones vuelve a estar abierta." if reabre else ""),
            *([f"Justificación de la ampliación o reapertura: {html.escape(justificacion)}."] if justificacion else []),
            (
                "Su cotización ya fue enviada; si lo desea, puede actualizarla en el portal hasta esa fecha."
                if participation.estado == "COTIZO"
                else "Ingrese al portal con este mismo correo, registre el monto total cotizado (incluido IGV), adjunte su "
                     "cotización en PDF y pulse «Enviar cotización» antes de esa fecha."
            ),
        ]
        cuerpo = _correo_aviso_html(
            "Plazo para cotizar", parrafos, "Ingresar al Portal del postor",
            _enlace_portal(participation.token_portal) or "", tipo="info", etiqueta="Plazo", contacto=analista,
        tipo_correo="cotizacion_plazo")
        enviado = await _enviar_aviso_registrado(
            db, request, user, expediente.id, [correo],
            f"Plazo para cotizar: hasta el {fecha.strftime('%d/%m/%Y %H:%M')} · {expediente.codigo} · AMSAC", cuerpo,
            f"Aviso del plazo para cotizar a {participation.proveedor.razon_social}",
        )
        if enviado:
            avisados += 1
    if avisados == 1:
        flash(request, "Se avisó por correo del plazo a 1 proveedor invitado.", "info")
    elif avisados:
        flash(request, f"Se avisó por correo del plazo a {avisados} proveedores invitados.", "info")
    if sin_correo == 1:
        flash(request, "1 proveedor invitado no tiene correo registrado: avísele del plazo por otro medio.", "warning")
    elif sin_correo:
        flash(request, f"{sin_correo} proveedores invitados no tienen correo registrado: avíseles del plazo por otro medio.", "warning")
    elif invitados and not avisados:
        flash(request, "No se pudo enviar el correo del plazo a los proveedores invitados; avíseles por otro medio.", "warning")


async def _plazo_para_invitar(
    db: Session, request: Request, expediente: Expediente, fecha_limite: str, ancla: str
) -> Optional[RedirectResponse]:
    """Nadie se invita sin plazo: el plazo es uno para todos los proveedores
    del expediente. Si aún no hay, se toma el del formulario de invitación
    (se guarda y se avisa a los ya invitados sin plazo). Devuelve la
    redirección de rechazo si falta o no es válido; None si se puede invitar."""
    if expediente.fecha_limite_cotizacion is not None:
        return None
    try:
        fecha = _fecha_limite_desde_formulario(fecha_limite)
    except ValueError as error:
        return _rechazar_formulario(request, expediente.id, ancla, str(error), "plazo",
                                    {"fecha_limite": fecha_limite}, "fecha_limite")
    if fecha is None:
        return _rechazar_formulario(
            request, expediente.id, ancla,
            "Antes de invitar, indique hasta cuándo pueden cotizar: el plazo es el mismo para todos los proveedores.",
            "plazo", {}, "fecha_limite",
        )
    user = _get_or_create_user(db, request)
    expediente.fecha_limite_cotizacion = fecha
    db.add(Auditoria(
        usuario_id=user.id, usuario_correo=user.correo, expediente_id=expediente.id,
        evento="PLAZO_COTIZACION", entidad="EXPEDIENTE", entidad_id=str(expediente.id),
        detalle=f"Plazo para cotizar fijado al invitar: hasta el {fecha.strftime('%d/%m/%Y %H:%M')}.",
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"), resultado="EXITOSO",
    ))
    db.commit()
    # Invitados antes de exigir el plazo: se les avisa ahora.
    await _avisar_plazo_a_invitados(db, request, user, expediente, fecha)
    return None


@router.post("/expedientes/{eid}/cotizaciones/cerrar")
def cerrar_recepcion_cotizaciones(eid: int, request: Request, db: Session = Depends(get_db)):
    """Cierra la recepción de cotizaciones antes del plazo: los invitados que
    no cotizaron ya no pueden hacerlo y se habilita la evaluación."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA, permissions.ADMIN)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_gestionar_proveedores(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    bloqueo = _redirigir_si_no_aprobado(request, expediente)
    if bloqueo is not None:
        return bloqueo
    if expediente.fecha_limite_cotizacion is None:
        flash(request, "Fije primero el plazo para cotizar antes de cerrar la recepción.", "warning")
        return RedirectResponse(f"/expedientes/{eid}#recepcion-cotizaciones", status_code=303)
    if _recepcion_cerrada(expediente):
        flash(request, "La recepción de cotizaciones ya está cerrada.", "info")
        return RedirectResponse(f"/expedientes/{eid}#seccion-cotizacion", status_code=303)
    user = _get_or_create_user(db, request)
    recepcion = _estado_recepcion(db, expediente)
    expediente.recepcion_cotizaciones_cerrada_en = datetime.now()
    db.add(Auditoria(
        usuario_id=user.id, usuario_correo=user.correo, expediente_id=expediente.id,
        evento="RECEPCION_COTIZACIONES_CERRADA", entidad="EXPEDIENTE", entidad_id=str(expediente.id),
        detalle=f"Recepción de cotizaciones cerrada: {recepcion['cotizaron']} de {recepcion['invitados']} invitado(s) cotizaron.",
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"), resultado="EXITOSO",
    ))
    db.commit()
    flash(request, "Recepción de cotizaciones cerrada. Ya puede evaluar a los proveedores que cotizaron.")
    return RedirectResponse(f"/expedientes/{eid}#seccion-cotizacion", status_code=303)


@router.post("/expedientes/{eid}/postulantes/{pid}/invitar")
async def invitar_postulante(
    eid: int, pid: int, request: Request, fecha_limite: str = Form(""), db: Session = Depends(get_db)
):
    """Invita (o vuelve a invitar) a un proveedor a cotizar por el portal.
    Si aún no hay plazo para cotizar, se fija con `fecha_limite`."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA, permissions.ADMIN)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_gestionar_proveedores(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    bloqueo = _redirigir_si_no_aprobado(request, expediente)
    if bloqueo is not None:
        return bloqueo
    participation = db.scalar(
        select(ParticipanteExpediente)
        .options(selectinload(ParticipanteExpediente.proveedor))
        .where(ParticipanteExpediente.id == pid, ParticipanteExpediente.expediente_id == eid)
    )
    if participation is None:
        raise HTTPException(status_code=404, detail="Proveedor no encontrado en este expediente.")
    if _recepcion_cerrada(expediente):
        flash(request, "La recepción de cotizaciones está cerrada: fije un nuevo plazo para volver a invitar.", "warning")
        return RedirectResponse(f"/expedientes/{eid}#seccion-cotizacion", status_code=303)
    sin_plazo = await _plazo_para_invitar(db, request, expediente, fecha_limite, f"proveedor-{pid}")
    if sin_plazo is not None:
        return sin_plazo
    user = _get_or_create_user(db, request)
    motivo = await _invitar_participante(db, request, expediente, participation, user, _objeto_expediente(expediente))
    if motivo:
        flash(request, motivo, "warning")
    else:
        flash(request, f"Invitación a cotizar enviada a {participation.proveedor.razon_social} ({participation.proveedor.correo}).")
    return RedirectResponse(f"/expedientes/{eid}#proveedor-{pid}", status_code=303)


@router.post("/expedientes/{eid}/postulantes/reenviar-todos")
async def reenviar_invitacion_a_todos(
    eid: int, request: Request, fecha_limite: str = Form(""), db: Session = Depends(get_db)
):
    """Vuelve a enviar la invitación a todos los invitados que aún no
    cotizan (con el plazo vigente). Si aún no hay plazo, se fija con
    `fecha_limite`."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA, permissions.ADMIN)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_gestionar_proveedores(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    bloqueo = _redirigir_si_no_aprobado(request, expediente)
    if bloqueo is not None:
        return bloqueo
    if _recepcion_cerrada(expediente):
        flash(request, "La recepción de cotizaciones está cerrada: fije un nuevo plazo para volver a invitar.", "warning")
        return RedirectResponse(f"/expedientes/{eid}#seccion-cotizacion", status_code=303)
    pendientes = db.scalars(
        select(ParticipanteExpediente)
        .options(selectinload(ParticipanteExpediente.proveedor))
        .where(ParticipanteExpediente.expediente_id == eid, ParticipanteExpediente.estado.in_(["INVITADO"]))
        .order_by(ParticipanteExpediente.id)
    ).all()
    if not pendientes:
        flash(request, "No hay invitados pendientes de cotizar a quienes reenviar la invitación.", "info")
        return RedirectResponse(f"/expedientes/{eid}#seccion-cotizacion", status_code=303)
    # Sin plazo, se fija aquí; el aviso de plazo no hace falta: la
    # invitación reenviada ya lo lleva.
    if expediente.fecha_limite_cotizacion is None:
        try:
            fecha = _fecha_limite_desde_formulario(fecha_limite)
        except ValueError as error:
            return _rechazar_formulario(request, eid, "recepcion-cotizaciones", str(error), "plazo",
                                        {"fecha_limite": fecha_limite}, "fecha_limite")
        if fecha is None:
            return _rechazar_formulario(
                request, eid, "recepcion-cotizaciones",
                "Antes de reenviar, indique hasta cuándo pueden cotizar: el plazo es el mismo para todos los proveedores.",
                "plazo", {}, "fecha_limite",
            )
        expediente.fecha_limite_cotizacion = fecha
        usuario_plazo = _get_or_create_user(db, request)
        db.add(Auditoria(
            usuario_id=usuario_plazo.id, usuario_correo=usuario_plazo.correo, expediente_id=expediente.id,
            evento="PLAZO_COTIZACION", entidad="EXPEDIENTE", entidad_id=str(expediente.id),
            detalle=f"Plazo para cotizar fijado al reenviar la invitación: hasta el {fecha.strftime('%d/%m/%Y %H:%M')}.",
            direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"), resultado="EXITOSO",
        ))
        db.commit()
    user = _get_or_create_user(db, request)
    objeto = _objeto_expediente(expediente)
    enviados, motivos = 0, []
    for participation in pendientes:
        motivo = await _invitar_participante(db, request, expediente, participation, user, objeto)
        if motivo:
            motivos.append(motivo)
        else:
            enviados += 1
    if enviados == 1:
        flash(request, "Se reenvió la invitación a cotizar a 1 proveedor.")
    elif enviados:
        flash(request, f"Se reenvió la invitación a cotizar a {enviados} proveedores.")
    for motivo in motivos:
        flash(request, motivo, "warning")
    return RedirectResponse(f"/expedientes/{eid}#seccion-cotizacion", status_code=303)


@router.post("/expedientes/{eid}/postulantes/invitar-todos")
async def invitar_todos_los_postulantes(
    eid: int, request: Request, fecha_limite: str = Form(""), db: Session = Depends(get_db)
):
    """Invita a cotizar a todos los proveedores registrados que aún no fueron
    invitados. Si aún no hay plazo para cotizar, se fija con `fecha_limite`."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA, permissions.ADMIN)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_gestionar_proveedores(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    bloqueo = _redirigir_si_no_aprobado(request, expediente)
    if bloqueo is not None:
        return bloqueo
    if _recepcion_cerrada(expediente):
        flash(request, "La recepción de cotizaciones está cerrada: fije un nuevo plazo para volver a invitar.", "warning")
        return RedirectResponse(f"/expedientes/{eid}#seccion-cotizacion", status_code=303)
    pendientes = db.scalars(
        select(ParticipanteExpediente)
        .options(selectinload(ParticipanteExpediente.proveedor))
        .where(ParticipanteExpediente.expediente_id == eid, ParticipanteExpediente.estado.in_(["REGISTRADO"]))
        .order_by(ParticipanteExpediente.id)
    ).all()
    if not pendientes:
        flash(request, "Todos los proveedores registrados ya fueron invitados.", "info")
        return RedirectResponse(f"/expedientes/{eid}#seccion-cotizacion", status_code=303)
    sin_plazo = await _plazo_para_invitar(db, request, expediente, fecha_limite, "recepcion-cotizaciones")
    if sin_plazo is not None:
        return sin_plazo
    user = _get_or_create_user(db, request)
    objeto = _objeto_expediente(expediente)
    enviados, motivos = 0, []
    for participation in pendientes:
        motivo = await _invitar_participante(db, request, expediente, participation, user, objeto)
        if motivo:
            motivos.append(motivo)
        else:
            enviados += 1
    if enviados == 1:
        flash(request, "Se envió 1 invitación a cotizar.")
    elif enviados:
        flash(request, f"Se enviaron {enviados} invitaciones a cotizar.")
    for motivo in motivos:
        flash(request, motivo, "warning")
    return RedirectResponse(f"/expedientes/{eid}#seccion-cotizacion", status_code=303)


async def _enviar_aviso_registrado(
    db: Session,
    request: Request,
    usuario: Usuario,
    expediente_id: Optional[int],
    destinatarios: list[str],
    asunto: str,
    cuerpo_html: str,
    motivo: str,
) -> Optional[bool]:
    """Envía un correo de aviso y deja constancia en Auditoría
    (CORREO_ENVIADO / CORREO_FALLIDO). Devuelve True/False según el envío, o
    None si no había a quién escribir. Nunca lanza excepción: se usa después
    del commit de la operación de negocio, que ya quedó registrada."""
    destinatarios = [correo for correo in destinatarios if correo]
    if not destinatarios:
        return None
    # Aviso en la campana del sistema, aunque el correo falle (nunca lanza).
    notificaciones.desde_correo(destinatarios, asunto, cuerpo_html)
    enviado = await graph_mail.send_mail(destinatarios, asunto, cuerpo_html)
    try:
        db.add(Auditoria(
            usuario_id=usuario.id,
            usuario_correo=usuario.correo,
            expediente_id=expediente_id,
            evento="CORREO_ENVIADO" if enviado else "CORREO_FALLIDO",
            entidad="CORREO",
            entidad_id=str(expediente_id) if expediente_id else None,
            detalle=f"{motivo}. Para: {', '.join(destinatarios)}. Asunto: {asunto}",
            direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            # CK_Auditoria_Resultado solo admite EXITOSO, DENEGADO o ERROR.
            resultado="EXITOSO" if enviado else "ERROR",
        ))
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("No se pudo registrar en Auditoría el envío del correo «%s».", asunto)
    return enviado
