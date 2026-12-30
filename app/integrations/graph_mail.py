"""Envío de correos de aviso mediante Microsoft Graph.

Usa una aplicación de Entra ID independiente de la del inicio de sesión
(GRAPH_MAIL_*, no ENTRA_*): permisos de aplicación (Mail.Send, con
consentimiento de administrador), autenticados por client credentials, para
enviar como GRAPH_MAIL_SENDER_EMAIL sin que medie un usuario con sesión
iniciada. Se usa para avisar por correo los eventos del flujo de revisión
del aprobador (enviado a revisión, devuelto con observaciones, aprobado,
rechazado, proveedor seleccionado).
"""

import asyncio
import base64
import html
import re
import logging
import threading
from typing import Any, Optional

import httpx
import msal
from starlette.concurrency import run_in_threadpool

from app.config import cfg

logger = logging.getLogger(__name__)

_GRAPH_SCOPE = ["https://graph.microsoft.com/.default"]
_GRAPH_SEND_MAIL_URL = "https://graph.microsoft.com/v1.0/users/{sender}/sendMail"

# Una sola instancia de MSAL por proceso: guarda en su caché interna el
# token de aplicación (válido ~1 hora) y lo reutiliza en cada correo, en vez
# de pedir uno nuevo a Entra ID por cada aviso.
_msal_app: Optional[msal.ConfidentialClientApplication] = None
_msal_clave: Optional[tuple[str, str, str]] = None
_msal_lock = threading.Lock()


def _cuerpo_con_plantilla(asunto: str, cuerpo_html: str, tipo_correo: str = "otros") -> str:
    """Garantiza la identidad visual institucional en todos los correos.

    Los avisos modernos ya llegan como ``CorreoAviso`` y conservan sus
    metadatos. Los mensajes heredados que solo contienen fragmentos HTML se
    envuelven aquí, en el último punto común antes de Microsoft Graph.
    """
    from app.services.notificaciones import CorreoAviso, texto_plano

    if isinstance(cuerpo_html, CorreoAviso):
        return cuerpo_html
    contenido = str(cuerpo_html or "")
    if re.search(r"<!doctype\s+html|<html(?:\s|>)", contenido, re.IGNORECASE):
        return contenido

    from app.routes.web import _correo_aviso_html

    enlace = re.search(r'href=["\']([^"\']+)["\']', contenido, re.IGNORECASE)
    url = enlace.group(1) if enlace else cfg().app_base_url.rstrip("/")
    titulo = re.sub(r"^\s*\[Contratos Menores\]\s*", "", asunto or "Notificación")
    # Los avisos de la cola TDR llegan como fragmentos <p>. Conservar sus
    # bloques evita mezclar el motivo, la denominación y el enlace en una frase.
    bloques = re.findall(r"<p\b[^>]*>(.*?)</p>", contenido, flags=re.IGNORECASE | re.DOTALL)
    parrafos = []
    for bloque in bloques:
        if re.fullmatch(r"\s*<a\b[^>]*>.*?</a>\s*", bloque, flags=re.IGNORECASE | re.DOTALL):
            continue
        valor = texto_plano(bloque)
        if valor:
            parrafos.append(html.escape(valor))
    if not parrafos:
        detalle = texto_plano(contenido) or "Tiene una notificación pendiente en Contratos Menores."
        detalle = re.sub(r"\s*Ver documento\s*$", "", detalle, flags=re.IGNORECASE).strip()
        parrafos = [html.escape(detalle)]
    texto_enlace = ""
    if enlace:
        etiqueta_enlace = re.search(r"<a\b[^>]*>(.*?)</a>", contenido[enlace.start():], flags=re.IGNORECASE | re.DOTALL)
        texto_enlace = texto_plano(etiqueta_enlace.group(1)) if etiqueta_enlace else ""
    asunto_normalizado = titulo.lower()
    if "observ" in asunto_normalizado or "correcci" in asunto_normalizado:
        tipo, etiqueta = "warning", "Documento observado"
    elif "rechaz" in asunto_normalizado or "error" in asunto_normalizado:
        tipo, etiqueta = "danger", "Atención requerida"
    elif "pendiente de firma" in asunto_normalizado:
        tipo, etiqueta = "info", "Firma pendiente"
    elif "aprobad" in asunto_normalizado or "conforme" in asunto_normalizado:
        tipo, etiqueta = "success", "Proceso completado"
    elif "firma" in asunto_normalizado:
        tipo, etiqueta = "info", "Firma digital"
    elif "revisi" in asunto_normalizado or "verificaci" in asunto_normalizado:
        tipo, etiqueta = "info", "Revisión técnica"
    elif "cotiz" in asunto_normalizado or "proveedor" in asunto_normalizado:
        tipo, etiqueta = "info", "Cotizaciones"
    else:
        tipo, etiqueta = "info", "Notificación del sistema"
    return _correo_aviso_html(
        titulo,
        parrafos,
        texto_enlace or ("Ver documento" if enlace else "Abrir Contratos Menores"),
        url,
        tipo=tipo,
        etiqueta=etiqueta,
        tipo_correo=tipo_correo,
    )


def _obtener_msal_app() -> Optional[msal.ConfidentialClientApplication]:
    """Devuelve (creándola la primera vez) la aplicación MSAL compartida."""
    global _msal_app, _msal_clave
    settings = cfg()
    if not (
        settings.graph_mail_client_id
        and settings.graph_mail_client_secret
        and settings.graph_mail_tenant_id
    ):
        return None

    clave = (
        settings.graph_mail_client_id,
        settings.graph_mail_client_secret,
        settings.graph_mail_tenant_id,
    )
    with _msal_lock:
        if _msal_app is None or _msal_clave != clave:
            _msal_app = msal.ConfidentialClientApplication(
                client_id=settings.graph_mail_client_id,
                client_credential=settings.graph_mail_client_secret,
                authority=f"https://login.microsoftonline.com/{settings.graph_mail_tenant_id}",
                timeout=15,  # segundos por llamada HTTP a Entra ID
            )
            _msal_clave = clave
        return _msal_app


def _acquire_app_token_sync() -> Optional[str]:
    app = _obtener_msal_app()
    if app is None:
        return None
    # acquire_token_for_client consulta primero la caché de MSAL y solo va
    # a Entra ID si el token venció.
    resultado = app.acquire_token_for_client(scopes=_GRAPH_SCOPE)
    token = resultado.get("access_token")
    if not token:
        logger.warning(
            "Graph: Entra ID no otorgó el token de correo (%s: %s).",
            resultado.get("error"),
            resultado.get("error_description"),
        )
    return token


async def acquire_app_token() -> Optional[str]:
    """Obtiene un token de aplicación (no delegado) para Microsoft Graph.

    Devuelve None si el envío de correo está deshabilitado, faltan
    credenciales, Entra ID no otorga el token (p. ej. falta el
    consentimiento de administrador sobre el permiso Mail.Send) o la
    consulta falla. MSAL es síncrono (hace HTTP bloqueante): se ejecuta en
    un hilo aparte para no detener el event loop.
    """
    try:
        return await run_in_threadpool(_acquire_app_token_sync)
    except Exception:
        logger.exception("Graph: no se pudo obtener el token de correo.")
        return None


def _adjuntos_graph(adjuntos: Optional[list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """Adjuntos en línea (logo incrustado) al formato de Graph. Cada uno:
    {"nombre", "contenido" (bytes), "tipo" (MIME), "content_id"}; el HTML
    los referencia con src="cid:<content_id>"."""
    resultado = []
    for adjunto in adjuntos or []:
        contenido = adjunto.get("contenido")
        if not contenido:
            continue
        resultado.append({
            "@odata.type": "#microsoft.graph.fileAttachment",
            "name": str(adjunto.get("nombre") or "adjunto"),
            "contentType": str(adjunto.get("tipo") or "application/octet-stream"),
            "contentBytes": base64.b64encode(contenido).decode("ascii"),
            "contentId": str(adjunto.get("content_id") or adjunto.get("nombre") or "adjunto"),
            "isInline": True,
        })
    return resultado


async def send_mail(
    destinatarios: list[str],
    asunto: str,
    cuerpo_html: str,
    responder_a: Optional[list[str]] = None,
    adjuntos_en_linea: Optional[list[dict[str, Any]]] = None,
    tipo_correo: str = "",
    copias: Optional[list[str]] = None,
) -> bool:
    """Envía un correo mediante Microsoft Graph como GRAPH_MAIL_SENDER_EMAIL.

    `responder_a` (opcional) va en el replyTo de Graph: las respuestas del
    destinatario llegan a esa dirección (p. ej. el analista a cargo) y no
    al buzón técnico remitente. `adjuntos_en_linea` (opcional) son imágenes
    incrustadas por contentId (ver `_adjuntos_graph`). Si no se pasan, se
    toman de los atributos homónimos del cuerpo cuando es un `CorreoAviso`
    (app/services/notificaciones.py), que `_correo_aviso_html` ya rellena.

    Nunca lanza excepción: un correo que falla no debe interrumpir el flujo
    de negocio que lo dispara (p. ej. una devolución del aprobador), que
    normalmente ya hizo commit. Devuelve True solo si Graph aceptó el envío.
    """
    try:
        settings = cfg()
        destinatarios = [correo for correo in destinatarios if correo]
        if not settings.graph_mail_enabled or not destinatarios:
            return False

        from app.repositories.correos_config import vigente
        politica = await run_in_threadpool(vigente)
        if not politica.habilitado:
            return False

        from app.domain.tipos_correo import obtener
        from app.repositories.tipos_correo import vigente as tipo_vigente
        codigo = tipo_correo or getattr(cuerpo_html, "tipo_correo", "otros")
        obtener(codigo)
        evento = await run_in_threadpool(tipo_vigente, codigo)
        if not evento.habilitado:
            return False

        cuerpo_html = _cuerpo_con_plantilla(asunto, cuerpo_html, codigo)

        if responder_a is None:
            responder_a = getattr(cuerpo_html, "responder_a", None)
        if adjuntos_en_linea is None:
            adjuntos_en_linea = getattr(cuerpo_html, "adjuntos_en_linea", None)
        responder_a = [correo for correo in (responder_a or []) if correo]

        token = await acquire_app_token()
        if not token:
            return False

        from app.services.contenido_correo import preparar
        preparado = preparar(asunto, cuerpo_html, politica, evento)
        from app.integrations.logo_correo import adjuntos_para_html
        adjuntos_en_linea = list(adjuntos_en_linea or [])
        existentes = {a.get("content_id") for a in adjuntos_en_linea}
        adjuntos_en_linea.extend(a for a in adjuntos_para_html(preparado.html) if a["content_id"] not in existentes)
        mensaje: dict[str, Any] = {
            "subject": preparado.asunto,
            "body": {"contentType": "HTML", "content": preparado.html},
            "toRecipients": [
                {"emailAddress": {"address": correo}} for correo in destinatarios
            ],
        }
        if copias:
            mensaje["ccRecipients"] = [
                {"emailAddress": {"address": correo}} for correo in copias if correo
            ]
        if responder_a:
            mensaje["replyTo"] = [{"emailAddress": {"address": correo}} for correo in responder_a]
        adjuntos = _adjuntos_graph(adjuntos_en_linea)
        if adjuntos:
            mensaje["attachments"] = adjuntos
        payload = {"message": mensaje, "saveToSentItems": "false"}
        url = _GRAPH_SEND_MAIL_URL.format(sender=settings.graph_mail_sender_email)

        timeout = httpx.Timeout(30.0, connect=10.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            for intento in range(2):
                try:
                    response = await client.post(
                        url,
                        json=payload,
                        headers={"Authorization": f"Bearer {token}"},
                    )
                except (httpx.TimeoutException, httpx.TransportError):
                    if intento == 0:
                        logger.warning(
                            "Graph demoró al enviar «%s»; se hará un segundo intento.",
                            asunto,
                        )
                        await asyncio.sleep(1)
                        continue
                    raise

                if response.status_code == 202:
                    return True
                if response.status_code == 429 or response.status_code >= 500:
                    if intento == 0:
                        espera = response.headers.get("Retry-After", "1")
                        try:
                            segundos = min(max(float(espera), 1.0), 5.0)
                        except ValueError:
                            segundos = 1.0
                        logger.warning(
                            "Graph respondió %s al enviar «%s»; se reintentará.",
                            response.status_code,
                            asunto,
                        )
                        await asyncio.sleep(segundos)
                        continue
                logger.warning(
                    "Graph rechazó el correo «%s» (%s): %s",
                    asunto, response.status_code, response.text[:300],
                )
                return False
        return False
    except Exception:
        logger.exception("Graph: falló el envío del correo «%s».", asunto)
        return False
