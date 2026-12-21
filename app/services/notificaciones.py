"""Avisos dentro del sistema (campana de la cabecera, /notificaciones).

Cada correo de aviso crea además una notificación para cada destinatario que
es usuario del sistema (se busca por correo). La notificación se crea aunque
el correo falle, y un error al crearla nunca interrumpe la acción principal:
se registra en el log y se sigue.

Usa una sesión de base de datos propia: así un fallo (p. ej. la tabla aún no
existe porque falta aplicar la migración) no deja inválida la sesión de la
petición.
"""

from __future__ import annotations

import html
import logging
import re
from collections.abc import Iterable
from typing import Optional

from sqlalchemy import func, select

from app.config import cfg

logger = logging.getLogger(__name__)

TIPOS = {"info", "success", "warning", "danger"}

_ETIQUETAS = re.compile(r"<[^>]+>")
_ESPACIOS = re.compile(r"\s+")
_SALUDO = re.compile(r"^\s*hola\b.*:\s*$", re.IGNORECASE)


class CorreoAviso(str):
    """HTML de un correo de aviso que conserva sus datos de origen (título,
    párrafos, enlace y tipo) para crear la notificación equivalente.

    Es un `str`: se envía por correo igual que antes."""

    titulo: str = ""
    parrafos: tuple[str, ...] = ()
    url: str = ""
    tipo: str = "info"
    valores_plantilla: tuple[tuple[str, str], ...] = ()
    tipo_correo: str = "otros"

    def __new__(cls, contenido: str, *, titulo: str = "", parrafos: Iterable[str] = (),
                url: str = "", tipo: str = "info") -> "CorreoAviso":
        objeto = super().__new__(cls, contenido)
        objeto.titulo = titulo
        objeto.parrafos = tuple(parrafos)
        objeto.url = url
        objeto.tipo = tipo
        return objeto


def texto_plano(valor: Optional[str]) -> str:
    """Quita etiquetas HTML, decodifica entidades y une espacios."""
    sin_etiquetas = _ETIQUETAS.sub(" ", valor or "")
    return _ESPACIOS.sub(" ", html.unescape(sin_etiquetas)).strip()


def _recortar(valor: str, maximo: int) -> str:
    return valor if len(valor) <= maximo else valor[: maximo - 1].rstrip() + "…"


def url_interna(url: Optional[str]) -> Optional[str]:
    """Ruta interna ("/expedientes/5") a partir de la URL del correo. Las
    URL externas (p. ej. amsac.pe en el aviso al proveedor) se descartan."""
    url = (url or "").strip()
    if not url:
        return None
    base = (cfg().app_base_url or "").rstrip("/")
    if base and url.startswith(base):
        url = url[len(base):] or "/"
    if url.startswith("/") and not url.startswith("//"):
        return url[:500]
    return None


def crear(usuario_ids: Iterable[int], titulo: str, mensaje: str = "",
          url: Optional[str] = None, tipo: str = "info") -> int:
    """Crea una notificación por usuario. Devuelve cuántas se crearon (0 si
    falló: nunca lanza excepción)."""
    ids = sorted({int(uid) for uid in usuario_ids if uid})
    if not ids:
        return 0
    from app.db import Session as AppSession
    from app.models import Notificacion

    titulo = _recortar(texto_plano(titulo) or "Aviso", 200)
    mensaje = _recortar(texto_plano(mensaje), 1000)
    tipo = tipo if tipo in TIPOS else "info"
    sesion = AppSession()
    try:
        for uid in ids:
            sesion.add(Notificacion(
                usuario_id=uid, titulo=titulo, mensaje=mensaje or None,
                url=url_interna(url), tipo=tipo, leida=False,
            ))
        sesion.commit()
        return len(ids)
    except Exception:
        sesion.rollback()
        logger.exception("No se pudo crear la notificación «%s» en el sistema.", titulo)
        return 0
    finally:
        sesion.close()


def crear_para_correos(correos: Iterable[str], titulo: str, mensaje: str = "",
                       url: Optional[str] = None, tipo: str = "info") -> int:
    """Igual que `crear`, ubicando a los usuarios activos por su correo. Los
    correos que no son de un usuario del sistema (p. ej. un proveedor) se
    ignoran."""
    buscados = sorted({c.strip().lower() for c in correos if c and c.strip()})
    if not buscados:
        return 0
    from app.db import Session as AppSession
    from app.models import Usuario

    sesion = AppSession()
    try:
        ids = sesion.scalars(
            select(Usuario.id).where(
                func.lower(Usuario.correo).in_(buscados),
                Usuario.activo == True,  # noqa: E712
            )
        ).all()
    except Exception:
        logger.exception("No se pudieron ubicar los destinatarios de la notificación «%s».", titulo)
        return 0
    finally:
        sesion.close()
    return crear(ids, titulo, mensaje, url, tipo)


def desde_correo(correos: Iterable[str], asunto: str, cuerpo_html: str) -> int:
    """Crea la notificación equivalente a un correo de aviso. Si el cuerpo es
    un `CorreoAviso` usa su título, párrafos y enlace; si no, el asunto."""
    try:
        if isinstance(cuerpo_html, CorreoAviso):
            titulo = cuerpo_html.titulo or asunto
            parrafos = [p for p in cuerpo_html.parrafos if not _SALUDO.match(texto_plano(p))]
            mensaje = " ".join(texto_plano(p) for p in parrafos)
            url, tipo = cuerpo_html.url, cuerpo_html.tipo
        else:
            titulo = re.sub(r"^\s*\[Contratos Menores\]\s*", "", asunto or "")
            mensaje, url, tipo = "", None, "info"
        return crear_para_correos(correos, titulo, mensaje, url, tipo)
    except Exception:
        logger.exception("No se pudo preparar la notificación del correo «%s».", asunto)
        return 0
