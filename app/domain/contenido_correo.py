"""Aplicación de la plantilla por evento, conservando el contenido dinámico."""
from dataclasses import dataclass
import html
import re
from app.domain.plantilla_correo import ConfiguracionCorreo, aplicar
from app.domain.tipos_correo import ConfiguracionTipoCorreo
from app.domain.presentacion_correo import presentar
from app.domain.correo_heredado import extraer_contenido


@dataclass(frozen=True)
class ContenidoPreparado:
    asunto: str
    html: str


def _sin_titulo_repetido(asunto: str, contenido: str) -> str:
    primero = re.match(r"\s*<p\b[^>]*>(.*?)</p>(.*)", contenido, re.I | re.S)
    if primero and primero[2].strip():
        visual = presentar(asunto, [primero[1], primero[2]], "info")
        if len(visual.parrafos) == 1:
            return primero[2]
    return contenido


def valores_heredados(asunto: str, cuerpo: str) -> tuple[tuple[str, str], ...]:
    visual = presentar(asunto, [], "info")
    body = re.search(r"<body\b[^>]*>(.*?)</body\s*>", cuerpo, re.I | re.S)
    contenido = body.group(1) if body else cuerpo
    if body:
        extraido = extraer_contenido(cuerpo)
        contenido = extraido if extraido is not None else contenido
    contenido = _sin_titulo_repetido(asunto, contenido)
    enlaces = re.findall(r'href=["\'](https?://[^"\']+)["\']', cuerpo, re.I)
    return (("__TITULO_CORTO__", visual.titulo), ("__REFERENCIA__", visual.referencia), ("__ICONO__", visual.icono),
        ("__LOGO_OSCURO_URL__", "cid:logo-amsac-blanco"),
        ("__TITULO__", html.escape(asunto)), ("__PREHEADER__", html.escape(asunto[:140])),
        ("__PARRAFOS__", contenido), ("__BOTON_TEXTO__", "Ver documento"),
        ("__BOTON_URL__", html.escape(html.unescape(enlaces[0]), quote=True) if enlaces else "#"),
        ("__FIRMA__", ""), ("__PIE__", ""), ("__LOGO_URL__", "cid:logo-amsac"),
        ("__ACCENT__", "#1764a0"), ("__SUAVE__", "#eaf4ff"),
        ("__TEXTO_SUAVE__", "#164b7d"), ("__ETIQUETA__", "Notificación"))


def preparar(asunto: str, cuerpo: str, general: ConfiguracionCorreo,
             evento: ConfiguracionTipoCorreo) -> ContenidoPreparado:
    valores = getattr(cuerpo, "valores_plantilla", ()) or valores_heredados(asunto, str(cuerpo))
    if valores:
        originales = dict(valores)
        titulo = html.unescape(originales.get("__TITULO__", asunto))
        tono = "success" if originales.get("__ACCENT__") == "#087f70" else "info"
        visual = presentar(titulo, [], tono)
        faltantes = (("__TITULO_CORTO__", visual.titulo), ("__REFERENCIA__", visual.referencia),
                     ("__ICONO__", visual.icono), ("__LOGO_OSCURO_URL__", "cid:logo-amsac-blanco"))
        valores = tuple(valores) + tuple((k, v) for k, v in faltantes if k not in originales)
        if "__TITULO_CORTO__" not in originales:
            valores = tuple((k, _sin_titulo_repetido(titulo, v) if k == "__PARRAFOS__" else v)
                            for k, v in valores)
    plantilla = evento.html or general.html
    contenido = aplicar(plantilla, valores) if plantilla else str(cuerpo)
    original = " ".join(asunto.splitlines())
    asunto_final = evento.asunto.replace("__ASUNTO__", original)[:998]
    return ContenidoPreparado(asunto_final, contenido)
