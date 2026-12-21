"""Entrega de avisos compartida por los procesadores y rutas existentes."""
import logging
from functools import partial

import anyio

from app.integrations import graph_mail
from app.services import notificaciones

logger = logging.getLogger(__name__)


def enviar(destinatarios: list[str], asunto: str, cuerpo_html: str, *,
           crear_notificacion: bool = True, tipo_correo: str = "") -> bool:
    if crear_notificacion:
        notificaciones.desde_correo(destinatarios, asunto, cuerpo_html)
    try:
        enviar = partial(graph_mail.send_mail, tipo_correo=tipo_correo) if tipo_correo else graph_mail.send_mail
        return bool(anyio.from_thread.run(enviar, destinatarios, asunto, cuerpo_html))
    except Exception:
        logger.warning("No se pudo entregar un aviso; el procesador conservará el pendiente.")
        return False
