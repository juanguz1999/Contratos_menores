"""Datos visuales de un aviso, sin dependencias de correo ni del framework."""
from dataclasses import dataclass
import html
import re


@dataclass(frozen=True)
class ColoresCorreo:
    accent: str
    suave: str
    texto_suave: str


PALETAS = {
    "info": ColoresCorreo("#1764a0", "#eaf4ff", "#164b7d"),
    "success": ColoresCorreo("#087f70", "#e6f6f1", "#075e54"),
    "warning": ColoresCorreo("#a96a10", "#fff5df", "#825009"),
    "danger": ColoresCorreo("#b42318", "#fff0ed", "#9b241b"),
}


def colores(tipo: str) -> ColoresCorreo:
    return PALETAS.get(tipo, PALETAS["info"])


@dataclass(frozen=True)
class PresentacionCorreo:
    titulo: str
    referencia: str
    icono: str
    parrafos: tuple[str, ...]


def presentar(titulo: str, parrafos: list[str], tipo: str) -> PresentacionCorreo:
    codigo = re.match(r"^([A-Z]{2,8}-\d{4}-\d+)\s*:\s*(.+)$", titulo, re.S)
    principal = codigo[2].strip() if codigo else titulo
    referencia = (f'<span class="email-reference" style="display:inline-block;padding:7px 11px;'
                  f'border-radius:7px;background-color:#edf2f7;color:#40566c;font-size:12px;'
                  f'font-weight:600;letter-spacing:.025em;">{html.escape(codigo[1])}</span>' if codigo else "")
    normalizar = lambda valor: " ".join(html.unescape(re.sub(r"<[^>]*>", "", valor)).split()).casefold()
    contenido = tuple(parrafo for indice, parrafo in enumerate(parrafos)
                      if len(parrafos) == 1 or indice != 0 or normalizar(parrafo) != normalizar(html.escape(principal)))
    icono = {"success": "&#10003;", "warning": "!", "danger": "!", "info": "&#8594;"}.get(tipo, "&#8594;")
    return PresentacionCorreo(html.escape(principal), referencia, icono, contenido)
