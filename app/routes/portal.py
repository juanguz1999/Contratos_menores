"""Portal del postor (acceso externo, sin usuario de AMSAC).

El analista invita a cotizar a cada proveedor registrado (ver
`invitar_postulante` en app/routes/web/cotizaciones.py): el proveedor recibe por correo
un enlace único (/postor/<token>) y, para entrar, indica su correo (debe ser
el registrado para él en ese expediente) y el código de 6 dígitos que se le
envía a ese correo. Dentro registra el monto cotizado, adjunta su cotización
en PDF y los documentos que considere (CV, experiencia, certificados...) y
envía su cotización, todo hasta la fecha límite o el cierre de la recepción.
Al enviar recibe una constancia por correo.

Seguridad: el token es aleatorio (32 bytes) y solo identifica a un
participante; el código vale 10 minutos y 5 intentos; la sesión del portal
(cookie firmada) dura 4 horas y solo abre ese expediente; nunca se muestra
información de otros proveedores.

Errores: el proveedor nunca ve la página de error del personal de AMSAC
(error.html, con "Ir a iniciar sesión"). Un enlace inválido muestra
portal_error.html y una sesión vencida vuelve al inicio del portal con un
aviso.
"""

from __future__ import annotations

import hashlib
import html
import secrets
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from app.template_engine import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import cfg
from app.db import get_db
from app.flash import flash, pop_flashes
from app.integrations import graph_mail
from app.integrations.erp import get_requirement_detail
from app.models import Auditoria, Documento, Expediente, OrdenExpediente, ParticipanteExpediente
from app.services import firma_orden as firma_orden_service
from app.routes import web
from app.services import notificaciones
from app.services.archivos import EXTENSIONES_POSTOR, tipo_mime
from app.template_filters import codigo_moneda as _codigo_moneda
from app.template_filters import moneda as _filtro_moneda

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).parents[1] / "templates"))
settings = cfg()

CODIGO_MINUTOS = 10
CODIGO_INTENTOS = 5
REENVIO_SEGUNDOS = 60
SESION_HORAS = 4

_ENLACE_INVALIDO = "Este enlace no corresponde a ninguna invitación: use el botón del correo que recibió."
_SESION_VENCIDA = "Su sesión venció: vuelva a entrar con su correo."
_MONTO_INVALIDO = "El monto debe ser un número mayor a cero con hasta 2 decimales, por ejemplo 15800.50 o 15,800.50."
_NOMBRE_MONEDA = {"S/": "soles", "US$": "dólares"}
_DIRECTORIO_FORMATOS_COTIZACION = Path(__file__).parents[1] / "assets" / "formato_cotizaciones"
_FORMATOS_COTIZACION = {
    "modelo-cotizacion": ("Modelo de cotización", "MODELO DE COTIZACION.docx"),
    "cumplimiento-tdr": ("Declaración jurada de cumplimiento de TDR", "Declaracion jurada de cumplimiento de TDR.docx"),
    "cumplimiento": ("Declaración jurada de cumplimiento", "Declaracion jurada de cumplimiento.docx"),
    "debida-diligencia": ("Ficha de debida diligencia para persona natural", "CUT_36405_E3.5.P1.F3 Ficha Debida Diligencia Proveedores - Persona natural v01.docx"),
    "prohibiciones-impedimentos": ("Declaración jurada de prohibiciones e impedimentos para persona natural", "DJ Prohibiciones e Impedimentos - Persona Natural (8).docx"),
}


# ---- utilidades ------------------------------------------------------------
def _participacion(db: Session, token: str) -> Optional[ParticipanteExpediente]:
    """Participación a la que apunta el enlace, o None si no existe."""
    token = (token or "").strip()
    if not token or len(token) > 64:
        return None
    return db.scalar(
        select(ParticipanteExpediente)
        .options(
            selectinload(ParticipanteExpediente.proveedor),
            selectinload(ParticipanteExpediente.expediente),
        )
        .where(ParticipanteExpediente.token_portal == token)
    )


def _contacto(expediente: Optional[Expediente]) -> Optional[dict[str, str]]:
    """Analista responsable del expediente (nombre y correo) para el pie de
    las pantallas y los correos; None si el expediente no tiene analista."""
    analista = expediente.analista_responsable if expediente is not None else None
    nombre, correo = web._contacto_correo(analista)
    return {"nombre": nombre, "correo": correo} if correo else None


def _error(
    request: Request,
    status_code: int,
    mensaje: str,
    token: Optional[str] = None,
    expediente: Optional[Expediente] = None,
    titulo: str = "No pudimos abrir su portal de cotización",
) -> HTMLResponse:
    """Pantalla de error propia del portal (sin "Ir a iniciar sesión")."""
    return templates.TemplateResponse(
        request,
        "portal_error.html",
        {
            "request": request,
            "status_code": status_code,
            "titulo": titulo,
            "mensaje": mensaje,
            "token": token,
            "e": expediente,
            "contacto": _contacto(expediente),
        },
        status_code=status_code,
    )


def _enlace_invalido(request: Request) -> HTMLResponse:
    return _error(request, 404, _ENLACE_INVALIDO)


def _hash_codigo(token: str, codigo: str) -> str:
    return hashlib.sha256(f"{token}:{codigo}".encode("utf-8")).hexdigest()


def _sesion(request: Request, participation: ParticipanteExpediente) -> bool:
    datos = request.session.get("postor")
    if not isinstance(datos, dict) or datos.get("pid") != participation.id:
        return False
    try:
        return datetime.fromisoformat(str(datos.get("exp"))) > datetime.now()
    except (TypeError, ValueError):
        return False


def _sin_sesion(request: Request, participation: ParticipanteExpediente) -> Optional[RedirectResponse]:
    """Sin sesión vigente: vuelve al inicio del portal (pide el correo) con
    el aviso, en lugar de mostrar un error."""
    if _sesion(request, participation):
        return None
    flash(request, _SESION_VENCIDA, "warning")
    return RedirectResponse(f"/postor/{participation.token_portal}", status_code=303)


def _abierto(expediente: Expediente) -> bool:
    """El postor puede cotizar: expediente en etapa de proveedores (sin
    ganador) y recepción de cotizaciones abierta."""
    return expediente.estado in web._ESTADOS_PROVEEDORES_ABIERTOS and not web._recepcion_cerrada(expediente)


def _requerimiento(expediente: Expediente) -> dict[str, Any]:
    """Objeto y moneda según el ERP (vacíos si no responde)."""
    try:
        detalle = get_requirement_detail(expediente.requisicion_numero, expediente.compania_socio) or {}
    except Exception as error:
        web.logger.warning(
            "ERP: no se obtuvo el detalle del requerimiento %s para el portal (%s).",
            expediente.requisicion_numero, error,
        )
        detalle = {}
    simbolo = str(detalle.get("moneda_simbolo") or "").strip() or "S/"
    return {
        "objeto": str(detalle.get("objeto") or "").strip(),
        "area": str(detalle.get("area") or "").strip(),
        "moneda": str(detalle.get("moneda") or "").strip().upper(),
        "moneda_simbolo": simbolo,
        "moneda_nombre": _NOMBRE_MONEDA.get(simbolo, ""),
    }


def _monto_texto(participation: ParticipanteExpediente, req: dict[str, Any]) -> str:
    """"S/ 1,250.50" (con separador de miles) para pantallas y correos."""
    # La moneda que eligió el proveedor manda; el símbolo del ERP solo si no eligió.
    if participation.moneda_cotizacion:
        return _filtro_moneda(participation.monto_cotizado, participation.moneda_cotizacion)
    return _filtro_moneda(participation.monto_cotizado, req.get("moneda"), req.get("moneda_simbolo"))


def _auditar(
    db: Session, request: Request, participation: ParticipanteExpediente, evento: str, detalle: str,
    resultado: str = "EXITOSO", entidad: str = "PARTICIPANTE_EXPEDIENTE",
) -> None:
    db.add(Auditoria(
        usuario_id=None,
        usuario_correo=(participation.proveedor.correo or "")[:256] or None,
        expediente_id=participation.expediente_id,
        evento=evento,
        entidad=entidad,
        entidad_id=str(participation.id),
        detalle=detalle,
        direccion_ip=request.client.host if request.client else None,
        user_agent=(request.headers.get("user-agent") or "")[:1000],
        resultado=resultado,
    ))


def _documentos(db: Session, participation: ParticipanteExpediente) -> tuple[Optional[Documento], list[Documento]]:
    """(PDF de la cotización, documentos del postor) de este proveedor."""
    docs = db.scalars(
        select(Documento)
        .where(
            Documento.expediente_id == participation.expediente_id,
            Documento.proveedor_id == participation.proveedor_id,
            Documento.tipo_documento.in_(["COTIZACION", "DOC_POSTOR"]),
        )
        .order_by(Documento.id.asc())
    ).all()
    cotizacion = next((d for d in reversed(docs) if d.tipo_documento == "COTIZACION"), None)
    postor = [d for d in docs if d.tipo_documento == "DOC_POSTOR"]
    return cotizacion, postor


def _estado_cotizacion(
    participation: ParticipanteExpediente, cotizacion: Optional[Documento], expediente: Expediente
) -> dict[str, str]:
    """Estado de la cotización tal como lo entiende el proveedor:
    sin cotización -> borrador guardado (falta enviar) -> enviada; con la
    recepción cerrada sin enviar: no enviada; y, decidido el expediente,
    seleccionado / no seleccionado."""
    enviada = participation.fecha_cotizacion_enviada
    enviada_texto = f" el {enviada.strftime('%d/%m/%Y %H:%M')}" if enviada else ""
    if participation.estado == "SELECCIONADO":
        return {"clave": "seleccionado", "clase": "seleccionado", "texto": "Seleccionado"}
    if participation.estado == "NO_SELECCIONADO":
        return {"clave": "no_seleccionado", "clase": "no_seleccionado",
                "texto": f"Enviada{enviada_texto} · no seleccionada" if enviada else "No seleccionado"}
    if participation.estado == "COTIZO":
        return {"clave": "enviada", "clase": "enviada", "texto": f"Enviada{enviada_texto}"}
    if web._recepcion_cerrada(expediente):
        if expediente.recepcion_cotizaciones_cerrada_en is not None:
            return {"clave": "vencida", "clase": "vencida", "texto": "No enviada: recepción cerrada"}
        return {"clave": "vencida", "clase": "vencida", "texto": "No enviada: plazo vencido"}
    if participation.monto_cotizado is not None or cotizacion is not None:
        return {"clave": "borrador", "clase": "borrador", "texto": "Borrador guardado · falta enviar"}
    return {"clave": "sin", "clase": "sin", "texto": "Sin cotización"}


def _render(request: Request, db: Session, participation: ParticipanteExpediente, paso: str, **extra: Any) -> HTMLResponse:
    expediente = participation.expediente
    orden = db.scalar(select(OrdenExpediente).where(
        OrdenExpediente.expediente_id == expediente.id,
        OrdenExpediente.proveedor_id == participation.proveedor_id,
    )) if expediente.estado in ("ORDEN_NOTIFICADA", "CULMINADO") else None
    devolucion = db.scalar(select(Documento).where(
        Documento.expediente_id == expediente.id,
        Documento.proveedor_id == participation.proveedor_id,
        Documento.tipo_documento == "ORDEN_FIRMADA_PROVEEDOR",
    ).order_by(Documento.id.desc())) if orden else None
    cotizacion, docs = _documentos(db, participation) if paso == "portal" else (None, [])
    req = _requerimiento(expediente) if paso == "portal" else {}
    contexto = {
        "request": request,
        "paso": paso,
        "token": participation.token_portal,
        "p": participation,
        "proveedor": participation.proveedor,
        "e": expediente,
        "req": req,
        "abierto": _abierto(expediente),
        "recepcion_cerrada": web._recepcion_cerrada(expediente),
        "fecha_limite": expediente.fecha_limite_cotizacion,
        "concluido": participation.estado in ("SELECCIONADO", "NO_SELECCIONADO"),
        "estado": _estado_cotizacion(participation, cotizacion, expediente) if paso == "portal" else None,
        "monto_texto": _monto_texto(participation, req) if participation.monto_cotizado is not None else "",
        "cotizacion": cotizacion,
        "documentos": docs,
        "formatos_cotizacion": [
            {"id": identificador, "nombre": datos[0]}
            for identificador, datos in _FORMATOS_COTIZACION.items()
        ] if paso == "portal" else [],
        "extensiones_postor": EXTENSIONES_POSTOR,
        "codigo_minutos": CODIGO_MINUTOS,
        "contacto": _contacto(expediente),
        "orden_para_firmar": orden if orden and expediente.estado in ("ORDEN_NOTIFICADA", "CULMINADO") else None,
        "correo_orden": (orden.correo_envio_proveedor or participation.proveedor.correo) if orden else None,
        "hoy": date.today(),
        "orden_devuelta": devolucion,
        "flashes": pop_flashes(request),
        "tdr_disponible": paso == "portal" and db.scalar(
            select(Documento.id).where(
                Documento.expediente_id == expediente.id,
                Documento.tipo_documento.in_(list(web._TIPOS_DOC_PRINCIPAL)),
            )
        ) is not None,
    }
    contexto.update(extra)
    return templates.TemplateResponse(request, "portal_orden.html" if orden else "portal_postor.html", contexto)


# ---- acceso ----------------------------------------------------------------
@router.get("/orden-proveedor/{token}", response_class=HTMLResponse)
@router.get("/postor/{token}", response_class=HTMLResponse)
def portal(token: str, request: Request, db: Session = Depends(get_db)):
    participation = _participacion(db, token)
    if participation is None:
        return _enlace_invalido(request)
    if _sesion(request, participation):
        return _render(request, db, participation, "portal")
    if request.session.get("postor_codigo") == participation.id and participation.codigo_portal_hash \
            and participation.codigo_portal_expira and participation.codigo_portal_expira > datetime.now():
        return _render(request, db, participation, "codigo")
    return _render(request, db, participation, "correo")


@router.post("/orden-proveedor/{token}/codigo")
@router.post("/postor/{token}/codigo")
async def enviar_codigo(token: str, request: Request, correo: str = Form(""), db: Session = Depends(get_db)):
    """Comprueba que el correo sea el registrado y le envía un código."""
    participation = _participacion(db, token)
    if participation is None:
        return _enlace_invalido(request)
    orden = db.scalar(select(OrdenExpediente).where(
        OrdenExpediente.expediente_id == participation.expediente_id,
        OrdenExpediente.proveedor_id == participation.proveedor_id,
    ))
    registrado = ((orden.correo_envio_proveedor if orden and orden.correo_envio_proveedor and participation.expediente.estado in ("ORDEN_NOTIFICADA", "CULMINADO") else participation.proveedor.correo) or "").strip().lower()
    escrito = (correo or "").strip().lower()
    if not escrito or not registrado or escrito != registrado:
        _auditar(db, request, participation, "PORTAL_CORREO_RECHAZADO", f"Intento de acceso con el correo «{escrito[:120]}».")
        db.commit()
        flash(request, "Ese correo no es el registrado para su empresa en este expediente. Use el correo al que llegó la invitación.", "error")
        return _render(request, db, participation, "correo", correo=escrito)

    ahora = datetime.now()
    enviado = participation.codigo_portal_enviado_en
    if enviado and (ahora - enviado).total_seconds() < REENVIO_SEGUNDOS and participation.codigo_portal_hash \
            and participation.codigo_portal_expira and participation.codigo_portal_expira > ahora:
        request.session["postor_codigo"] = participation.id
        flash(request, "Ya le enviamos un código hace menos de un minuto. Revise su correo (también la carpeta de no deseados).", "info")
        return _render(request, db, participation, "codigo")

    codigo = f"{secrets.randbelow(10 ** 6):06d}"
    participation.codigo_portal_hash = _hash_codigo(participation.token_portal, codigo)
    participation.codigo_portal_expira = ahora + timedelta(minutes=CODIGO_MINUTOS)
    participation.codigo_portal_intentos = 0
    participation.codigo_portal_enviado_en = ahora
    _auditar(db, request, participation, "PORTAL_CODIGO_PREPARADO", "Se preparó un código de acceso para su entrega.")
    db.commit()
    request.session["postor_codigo"] = participation.id

    expediente = participation.expediente
    contacto = _contacto(expediente)
    parrafos = [
        f"Código de acceso para firmar la orden de servicio del expediente <b>{html.escape(expediente.codigo)}</b>:" if orden and expediente.estado in ("ORDEN_NOTIFICADA", "CULMINADO") else f"Código de acceso al Portal del postor para el expediente <b>{html.escape(expediente.codigo)}</b>:",
        f'<span style="display:inline-block;font-size:28px;letter-spacing:8px;font-weight:700;color:#0b1f3a;padding:6px 12px;'
        f'background:#eaf4ff;border-radius:8px;">{codigo}</span>',
        f"Vale {CODIGO_MINUTOS} minutos. Si usted no solicitó este código, ignore este correo.",
    ]
    if contacto:
        parrafos.append(
            f"Consultas: <b>{html.escape(contacto['nombre'])}</b> &middot; "
            f'<a href="mailto:{html.escape(contacto["correo"])}" style="color:#164b7d;">{html.escape(contacto["correo"])}</a>.'
        )
    cuerpo = web._correo_aviso_html(
        "Su código de acceso", parrafos,
        "Abrir orden de servicio" if orden and participation.expediente.estado == "ORDEN_NOTIFICADA" else "Ir al Portal del postor",
        f"{settings.app_base_url.rstrip('/')}/orden-proveedor/{participation.token_portal}" if orden and participation.expediente.estado == "ORDEN_NOTIFICADA" else web._enlace_portal(participation.token_portal) or "",
        tipo="info", etiqueta="Código de acceso", contacto=expediente.analista_responsable,
    tipo_correo="portal_codigo")
    huella_enviada = participation.codigo_portal_hash
    enviado = await graph_mail.send_mail([registrado], f"Código de acceso · {expediente.codigo} · AMSAC", cuerpo)
    if not enviado:
        from app.services import correo_portal
        correo_portal.fallo(db, participation.id, huella_enviada)
        request.session.pop("postor_codigo", None)
        flash(request, "No se pudo enviar el código de acceso. Solicite un nuevo código o consulte al responsable del proceso.", "warning")
        return _render(request, db, participation, "correo")
    _auditar(db, request, participation, "PORTAL_CODIGO_ENVIADO", "El servicio de correo aceptó el código de acceso.")
    db.commit()
    flash(request, f"Le enviamos un código de 6 dígitos a {registrado}. Escríbalo abajo (vale {CODIGO_MINUTOS} minutos).")
    return _render(request, db, participation, "codigo")


@router.post("/orden-proveedor/{token}/entrar")
@router.post("/postor/{token}/entrar")
def entrar(token: str, request: Request, codigo: str = Form(""), db: Session = Depends(get_db)):
    participation = _participacion(db, token)
    if participation is None:
        return _enlace_invalido(request)
    ahora = datetime.now()
    escrito = "".join(ch for ch in (codigo or "") if ch.isdigit())
    valido = (
        participation.codigo_portal_hash
        and participation.codigo_portal_expira
        and participation.codigo_portal_expira > ahora
        and participation.codigo_portal_intentos < CODIGO_INTENTOS
        and len(escrito) == 6
        and secrets.compare_digest(_hash_codigo(participation.token_portal, escrito), participation.codigo_portal_hash)
    )
    if not valido:
        if participation.codigo_portal_hash:
            participation.codigo_portal_intentos = (participation.codigo_portal_intentos or 0) + 1
            agotado = participation.codigo_portal_intentos >= CODIGO_INTENTOS
            if agotado:
                participation.codigo_portal_hash = None
                participation.codigo_portal_expira = None
            _auditar(db, request, participation, "PORTAL_CODIGO_RECHAZADO",
                     f"Código incorrecto (intento {participation.codigo_portal_intentos}).")
            db.commit()
            if agotado:
                request.session.pop("postor_codigo", None)
                flash(request, "Demasiados intentos. Solicite un nuevo código con su correo.", "error")
                return _render(request, db, participation, "correo")
        flash(request, "El código no es correcto o ya venció. Revise su correo o solicite uno nuevo.", "error")
        return _render(request, db, participation, "codigo")

    participation.codigo_portal_hash = None
    participation.codigo_portal_expira = None
    participation.codigo_portal_intentos = 0
    _auditar(db, request, participation, "PORTAL_INGRESO", "Ingreso al portal del postor.")
    db.commit()
    request.session.pop("postor_codigo", None)
    request.session["postor"] = {"pid": participation.id, "exp": (ahora + timedelta(hours=SESION_HORAS)).isoformat()}
    return RedirectResponse(f"/orden-proveedor/{token}" if participation.expediente.estado in ("ORDEN_NOTIFICADA", "CULMINADO") else f"/postor/{token}", status_code=303)


@router.post("/orden-proveedor/{token}/salir")
@router.post("/postor/{token}/salir")
def salir(token: str, request: Request, db: Session = Depends(get_db)):
    participation = _participacion(db, token)
    if participation is None:
        return _enlace_invalido(request)
    request.session.pop("postor", None)
    request.session.pop("postor_codigo", None)
    flash(request, "Sesión cerrada. Puede volver a entrar con su correo cuando lo necesite.", "info")
    return RedirectResponse(f"/orden-proveedor/{token}" if participation.expediente.estado in ("ORDEN_NOTIFICADA", "CULMINADO") else f"/postor/{token}", status_code=303)


# ---- descargas -------------------------------------------------------------
@router.get("/postor/{token}/tdr")
def descargar_tdr(token: str, request: Request, db: Session = Depends(get_db)):
    """El documento técnico (TDR/EETT) que respalda el expediente."""
    participation = _participacion(db, token)
    if participation is None:
        return _enlace_invalido(request)
    bloqueo = _sin_sesion(request, participation)
    if bloqueo is not None:
        return bloqueo
    documento = db.scalars(
        select(Documento)
        .where(
            Documento.expediente_id == participation.expediente_id,
            Documento.tipo_documento.in_(list(web._TIPOS_DOC_PRINCIPAL)),
        )
        .order_by(Documento.id.desc())
    ).first()
    if documento is None or not documento.url_archivo or not Path(documento.url_archivo).exists():
        return _error(request, 404, "El documento técnico aún no está disponible. Consulte al analista a cargo.",
                      token=participation.token_portal, expediente=participation.expediente,
                      titulo="No pudimos abrir el documento técnico")
    nombre = Path(documento.nombre_archivo).name.replace('"', "")
    return FileResponse(documento.url_archivo, media_type="application/pdf",
                        headers={"Content-Disposition": f'inline; filename="{nombre}"'})


@router.get("/postor/{token}/formatos/{formato_id}")
def descargar_formato_cotizacion(token: str, formato_id: str, request: Request, db: Session = Depends(get_db)):
    participation = _participacion(db, token)
    if participation is None:
        return _enlace_invalido(request)
    bloqueo = _sin_sesion(request, participation)
    if bloqueo is not None:
        return bloqueo
    formato = _FORMATOS_COTIZACION.get(formato_id)
    if formato is None:
        return _error(request, 404, "No encontramos ese formato referencial.",
                      token=participation.token_portal, expediente=participation.expediente,
                      titulo="No encontramos el formato")
    nombre = formato[1]
    archivo = _DIRECTORIO_FORMATOS_COTIZACION / nombre
    if not archivo.is_file():
        return _error(request, 404, "El formato referencial aún no está disponible. Consulte al analista a cargo.",
                      token=participation.token_portal, expediente=participation.expediente,
                      titulo="No encontramos el formato")
    return FileResponse(
        archivo,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=nombre,
    )


@router.get("/postor/{token}/documentos/{doc_id}")
def descargar_propio(token: str, doc_id: int, request: Request, db: Session = Depends(get_db)):
    participation = _participacion(db, token)
    if participation is None:
        return _enlace_invalido(request)
    bloqueo = _sin_sesion(request, participation)
    if bloqueo is not None:
        return bloqueo
    documento = db.get(Documento, doc_id)
    if (
        documento is None
        or documento.expediente_id != participation.expediente_id
        or documento.proveedor_id != participation.proveedor_id
        or documento.tipo_documento not in ("COTIZACION", "DOC_POSTOR")
        or not documento.url_archivo
        or not Path(documento.url_archivo).exists()
    ):
        return _error(request, 404, "Ese archivo ya no está en su portal: puede haberlo eliminado o reemplazado.",
                      token=participation.token_portal, expediente=participation.expediente,
                      titulo="No encontramos el archivo")
    media = tipo_mime(documento.nombre_archivo)
    nombre = Path(documento.nombre_archivo).name.replace('"', "")
    disposicion = "inline" if media == "application/pdf" or media.startswith("image/") else "attachment"
    return FileResponse(documento.url_archivo, media_type=media,
                        headers={"Content-Disposition": f'{disposicion}; filename="{nombre}"'})


# ---- cotización y documentos ----------------------------------------------
@router.get("/orden-proveedor/{token}/pdf")
@router.get("/postor/{token}/orden/pdf")
def descargar_orden_para_firma(token: str, request: Request, db: Session = Depends(get_db)):
    participation = _participacion(db, token)
    if participation is None:
        return _enlace_invalido(request)
    bloqueo = _sin_sesion(request, participation)
    if bloqueo is not None:
        return bloqueo
    orden = db.scalar(select(OrdenExpediente).where(
        OrdenExpediente.expediente_id == participation.expediente_id,
        OrdenExpediente.proveedor_id == participation.proveedor_id,
    ))
    if not orden or participation.expediente.estado not in ("ORDEN_NOTIFICADA", "CULMINADO"):
        return _error(request, 404, "La orden todavía no está disponible para este proveedor.", token=token)
    documento = firma_orden_service.documento_actual(db, orden)
    if documento is None or not documento.url_archivo or not Path(documento.url_archivo).is_file():
        return _error(request, 404, "No se encontró el PDF de la orden.", token=token)
    return FileResponse(documento.url_archivo, media_type="application/pdf",
                        headers={"Content-Disposition": f'inline; filename="orden-{orden.numero_orden}.pdf"'})


@router.post("/orden-proveedor/{token}/devolver")
@router.post("/postor/{token}/orden/devolver")
def devolver_orden_firmada(token: str, request: Request, background_tasks: BackgroundTasks,
                          file: UploadFile = File(...), db: Session = Depends(get_db)):
    participation = _participacion(db, token)
    if participation is None:
        return _enlace_invalido(request)
    bloqueo = _sin_sesion(request, participation)
    if bloqueo is not None:
        return bloqueo
    expediente = participation.expediente
    orden = db.scalar(select(OrdenExpediente).where(
        OrdenExpediente.expediente_id == expediente.id,
        OrdenExpediente.proveedor_id == participation.proveedor_id,
    ))
    if not orden or expediente.estado != "ORDEN_NOTIFICADA":
        flash(request, "La devolución de esta orden no está disponible.", "error")
        return RedirectResponse(f"/orden-proveedor/{token}#orden-firma", status_code=303)
    if _plazo_orden_vencido(orden.fecha_limite_devolucion):
        flash(request, "El plazo para devolver la orden terminó. Solicite al analista una nueva fecha límite.", "warning")
        return RedirectResponse(f"/orden-proveedor/{token}#orden-firma", status_code=303)
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        flash(request, "Adjunte la orden firmada en formato PDF.", "error")
        return RedirectResponse(f"/orden-proveedor/{token}#orden-firma", status_code=303)
    try:
        documento = web._registrar_documento_pdf(db, request, expediente, web._usuario_portal(db), file,
                                                 "ORDEN_FIRMADA_PROVEEDOR", participation.proveedor_id)
        from app.services import avisos_orden_devuelta
        avisos_orden_devuelta.encolar(db, expediente, orden, documento)
        _auditar(db, request, participation, "ORDEN_FIRMADA_DEVUELTA", "Proveedor devolvió la orden firmada en PDF; pendiente de confirmación del analista.")
        db.commit()
    except ValueError as error:
        db.rollback()
        flash(request, str(error), "error")
        return RedirectResponse(f"/orden-proveedor/{token}#orden-firma", status_code=303)
    from app.services import documentos_tecnicos
    background_tasks.add_task(documentos_tecnicos.procesar_avisos)
    flash(request, "Recibimos su orden firmada. El analista revisará el PDF y confirmará la culminación del expediente.")
    return RedirectResponse(f"/orden-proveedor/{token}#orden-firma", status_code=303)


def _plazo_orden_vencido(fecha_limite: date | None, hoy: date | None = None) -> bool:
    """El día límite aún permite recibir la orden; al día siguiente se bloquea."""
    return fecha_limite is not None and (hoy or date.today()) > fecha_limite


def _exigir_abierto(request: Request, participation: ParticipanteExpediente) -> Optional[RedirectResponse]:
    if _abierto(participation.expediente):
        return None
    flash(request, "La recepción de cotizaciones de este expediente está cerrada: ya no se pueden hacer cambios.", "warning")
    return RedirectResponse(f"/postor/{participation.token_portal}", status_code=303)


def _bloqueo(request: Request, participation: ParticipanteExpediente) -> Optional[RedirectResponse]:
    """Sesión vigente y recepción abierta; si no, adónde volver."""
    return _sin_sesion(request, participation) or _exigir_abierto(request, participation)


@router.post("/postor/{token}/cotizacion")
def guardar_cotizacion(
    token: str,
    request: Request,
    monto_cotizado: str = Form(""),
    moneda: str = Form(""),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
):
    participation = _participacion(db, token)
    if participation is None:
        return _enlace_invalido(request)
    bloqueo = _bloqueo(request, participation)
    if bloqueo is not None:
        return bloqueo
    expediente = participation.expediente
    texto_monto = (monto_cotizado or "").strip()
    hay_archivo = file is not None and bool(file.filename)
    if not texto_monto and not hay_archivo:
        flash(request, "Indique el monto total cotizado (incluido IGV) o adjunte el PDF de su cotización.", "error")
        return RedirectResponse(f"/postor/{token}#cotizacion", status_code=303)
    monto_valor = None
    if texto_monto:
        monto_valor = web._monto_valido(texto_monto)
        if monto_valor is None:
            flash(request, _MONTO_INVALIDO, "error")
            return RedirectResponse(f"/postor/{token}#cotizacion", status_code=303)
    if hay_archivo and not file.filename.lower().endswith(".pdf"):
        flash(request, "La cotización debe ser un archivo PDF.", "error")
        return RedirectResponse(f"/postor/{token}#cotizacion", status_code=303)

    usuario = web._usuario_portal(db)
    archivos_reemplazados: list[Path] = []
    try:
        if monto_valor is not None:
            participation.monto_cotizado = monto_valor
            # La elige el proveedor (soles o dólares); sin elección, la del requerimiento.
            participation.moneda_cotizacion = _codigo_moneda(moneda or _requerimiento(expediente)["moneda"])
        if hay_archivo:
            anteriores = db.scalars(
                select(Documento).where(
                    Documento.expediente_id == expediente.id,
                    Documento.tipo_documento == "COTIZACION",
                    Documento.proveedor_id == participation.proveedor_id,
                )
            ).all()
            web._registrar_documento_pdf(db, request, expediente, usuario, file, "COTIZACION", participation.proveedor_id)
            for anterior in anteriores:
                if anterior.url_archivo:
                    archivos_reemplazados.append(Path(anterior.url_archivo))
                db.delete(anterior)
        _auditar(db, request, participation, "PORTAL_COTIZACION",
                 (f"Monto cotizado {participation.moneda_cotizacion} {monto_valor:,.2f}. " if monto_valor is not None else "") + ("PDF de cotización adjuntado." if hay_archivo else ""))
        db.commit()
    except ValueError as error:
        db.rollback()
        flash(request, f"{error} Vuelva a adjuntar su cotización en un PDF válido.", "error")
        return RedirectResponse(f"/postor/{token}#cotizacion", status_code=303)
    for ruta in archivos_reemplazados:
        try:
            ruta.unlink(missing_ok=True)
        except OSError:
            pass
    if participation.estado == "COTIZO":
        flash(request, "Cambios guardados. Para que AMSAC los reciba, pulse «Volver a enviar la cotización actualizada» en el paso 3.")
    else:
        flash(request, "Borrador guardado. Falta el paso 3: pulse «Enviar cotización» para presentarla a AMSAC.")
    return RedirectResponse(f"/postor/{token}#cotizacion", status_code=303)


@router.post("/postor/{token}/documentos")
def subir_documentos(
    token: str,
    request: Request,
    archivos: list[UploadFile] = File(...),
    descripcion: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    participation = _participacion(db, token)
    if participation is None:
        return _enlace_invalido(request)
    bloqueo = _bloqueo(request, participation)
    if bloqueo is not None:
        return bloqueo
    con_contenido = [a for a in archivos if a is not None and a.filename]
    if not con_contenido:
        flash(request, "Elija al menos un archivo para adjuntar.", "error")
        return RedirectResponse(f"/postor/{token}#documentos", status_code=303)
    if len(con_contenido) > 10:
        flash(request, "Adjunte como máximo 10 archivos por vez.", "error")
        return RedirectResponse(f"/postor/{token}#documentos", status_code=303)
    texto = " ".join((descripcion or "").split())[:300]
    try:
        nombres = web._guardar_documentos_postor(
            db, request, participation.expediente, participation, web._usuario_portal(db),
            con_contenido, texto, origen="(desde el portal del postor)",
        )
        db.commit()
    except ValueError as error:
        db.rollback()
        flash(request, f"{error} Vuelva a adjuntar los archivos.", "error")
        return RedirectResponse(f"/postor/{token}#documentos", status_code=303)
    flash(request, f"{len(nombres)} archivos adjuntados." if len(nombres) > 1 else f"Archivo adjuntado: {nombres[0]}.")
    return RedirectResponse(f"/postor/{token}#documentos", status_code=303)


@router.post("/postor/{token}/documentos/{doc_id}/eliminar")
def eliminar_documento(token: str, doc_id: int, request: Request, db: Session = Depends(get_db)):
    participation = _participacion(db, token)
    if participation is None:
        return _enlace_invalido(request)
    bloqueo = _bloqueo(request, participation)
    if bloqueo is not None:
        return bloqueo
    documento = db.get(Documento, doc_id)
    if (
        documento is None
        or documento.expediente_id != participation.expediente_id
        or documento.proveedor_id != participation.proveedor_id
        or documento.tipo_documento not in ("COTIZACION", "DOC_POSTOR")
    ):
        flash(request, "Ese archivo ya no está en su portal.", "warning")
        return RedirectResponse(f"/postor/{token}#documentos", status_code=303)
    ruta = Path(documento.url_archivo) if documento.url_archivo else None
    nombre = documento.nombre_archivo
    db.delete(documento)
    _auditar(db, request, participation, "PORTAL_DOCUMENTO_ELIMINADO", f"{nombre} eliminado por el postor.")
    db.commit()
    if ruta is not None:
        try:
            ruta.unlink(missing_ok=True)
        except OSError:
            pass
    flash(request, f"«{nombre}» eliminado.")
    return RedirectResponse(f"/postor/{token}#documentos", status_code=303)


@router.post("/postor/{token}/enviar")
async def enviar_cotizacion(token: str, request: Request, db: Session = Depends(get_db)):
    """Marca la cotización como presentada (COTIZO), envía la constancia al
    proveedor y avisa al analista."""
    participation = _participacion(db, token)
    if participation is None:
        return _enlace_invalido(request)
    bloqueo = _bloqueo(request, participation)
    if bloqueo is not None:
        return bloqueo
    expediente = participation.expediente
    cotizacion, docs = _documentos(db, participation)
    if participation.monto_cotizado is None:
        flash(request, "Registre el monto total cotizado (incluido IGV) en el paso 1 antes de enviar su cotización.", "error")
        return RedirectResponse(f"/postor/{token}#cotizacion", status_code=303)
    if cotizacion is None:
        flash(request, "Adjunte el PDF de su cotización en el paso 1 antes de enviarla.", "error")
        return RedirectResponse(f"/postor/{token}#cotizacion", status_code=303)
    ahora = datetime.now()
    primera_vez = participation.estado != "COTIZO"
    participation.estado = "COTIZO"
    participation.fecha_cotizacion_enviada = ahora
    _auditar(db, request, participation, "PORTAL_COTIZACION_ENVIADA",
             f"Cotización enviada por el postor: monto {participation.monto_cotizado:,.2f}, {len(docs)} documentos adjuntos.")
    db.commit()

    req = _requerimiento(expediente)
    monto = _monto_texto(participation, req)
    fecha_texto = ahora.strftime("%d/%m/%Y %H:%M")
    razon = participation.proveedor.razon_social
    enlace = web._enlace_portal(participation.token_portal) or ""
    contacto = _contacto(expediente)

    # Constancia al proveedor: qué se recibió, cuándo y a quién consultar.
    correo_proveedor = (participation.proveedor.correo or "").strip()
    constancia_enviada = False
    if correo_proveedor:
        archivos = [f"{html.escape(cotizacion.nombre_archivo)} (cotización)"] + [html.escape(d.nombre_archivo) for d in docs]
        limite = expediente.fecha_limite_cotizacion
        parrafos = [
            f"Estimado proveedor <b>{html.escape(razon)}</b>:",
            f"AMSAC recibió su cotización para el expediente <b>{html.escape(expediente.codigo)}</b>"
            + (f": {html.escape(req['objeto'])}." if req["objeto"] else "."),
            f"Monto total cotizado (incluido IGV): <b>{html.escape(monto)}</b>"
            + (f" ({req['moneda_nombre']})" if req["moneda_nombre"] else "") + ".",
            f"Archivos recibidos ({len(archivos)}): {'; '.join(archivos)}.",
            f"Fecha y hora de envío: <b>{fecha_texto}</b>.",
            "Puede volver a entrar al portal y actualizar su cotización mientras la recepción siga abierta"
            + (f" (hasta el {limite.strftime('%d/%m/%Y %H:%M')})" if limite else "") + ".",
        ]
        if contacto:
            parrafos.append(
                f"Consultas: <b>{html.escape(contacto['nombre'])}</b> &middot; "
                f'<a href="mailto:{html.escape(contacto["correo"])}" style="color:#164b7d;">{html.escape(contacto["correo"])}</a>.'
            )
        cuerpo = web._correo_aviso_html(
            "Constancia de cotización recibida", parrafos, "Ver mi cotización", enlace,
            tipo="success", etiqueta="Constancia", contacto=expediente.analista_responsable,
        tipo_correo="cotizacion_constancia")
        asunto = f"Constancia de cotización recibida · {expediente.codigo} · AMSAC"
        constancia_enviada = bool(await graph_mail.send_mail([correo_proveedor], asunto, cuerpo))
        _auditar(db, request, participation, "CORREO_ENVIADO" if constancia_enviada else "CORREO_FALLIDO",
                 f"Constancia de cotización recibida. Para: {correo_proveedor}. Asunto: {asunto}",
                 resultado="EXITOSO" if constancia_enviada else "ERROR", entidad="CORREO")
        db.commit()

    # Aviso al analista responsable (campana y correo).
    analista = expediente.analista_responsable
    if analista is not None:
        titulo = f"{razon} {'envió' if primera_vez else 'actualizó'} su cotización · {expediente.codigo}"
        url = f"/expedientes/{expediente.id}#proveedor-{participation.id}"
        notificaciones.crear([analista.id], titulo, f"Monto cotizado {monto}; {len(docs)} documentos del proveedor.", url=url, tipo="success")
        recepcion = web._estado_recepcion(db, expediente)
        parrafos = [
            f"<b>{html.escape(razon)}</b> {'envió' if primera_vez else 'actualizó'} su cotización para el expediente <b>{html.escape(expediente.codigo)}</b>.",
            f"Monto cotizado (incluido IGV): <b>{html.escape(monto)}</b>. Documentos adjuntos: {len(docs)}.",
            f"Cotizaron {recepcion['cotizaron']} de {recepcion['invitados']} proveedores invitados."
            + (" Ya puede evaluar y seleccionar." if not recepcion["pendientes"] else ""),
        ]
        cuerpo = web._correo_aviso_html("Cotización recibida", parrafos, "Ver expediente",
                                        (settings.app_base_url or "").rstrip("/") + url, tipo="success", etiqueta="Cotización", tipo_correo="cotizacion_recibida" if primera_vez else "cotizacion_actualizada")
        await graph_mail.send_mail([analista.correo], titulo, cuerpo)
    mensaje = f"Su cotización fue enviada el {fecha_texto}."
    if constancia_enviada:
        mensaje += f" Le enviamos la constancia a {correo_proveedor}."
    mensaje += " Puede volver a entrar para actualizarla mientras la recepción siga abierta."
    flash(request, mensaje)
    return RedirectResponse(f"/postor/{token}", status_code=303)

