"""Marcadores y validación del HTML editable, sin ejecutar plantillas como código."""
from dataclasses import dataclass
from html.parser import HTMLParser
import re

MARCADORES = ("TITULO", "PREHEADER", "PARRAFOS", "BOTON_TEXTO", "BOTON_URL", "PIE", "FIRMA",
              "LOGO_URL", "LOGO_OSCURO_URL", "ACCENT", "SUAVE", "TEXTO_SUAVE", "ETIQUETA", "ICONO", "REFERENCIA", "TITULO_CORTO")
OBLIGATORIOS = ("TITULO", "PARRAFOS", "BOTON_TEXTO", "BOTON_URL", "PIE", "FIRMA", "LOGO_URL")


@dataclass(frozen=True)
class ConfiguracionCorreo:
    habilitado: bool = True
    html: str = ""
    version: int = 0


def aplicar(html: str, valores: tuple[tuple[str, str], ...]) -> str:
    for marcador, valor in valores:
        html = html.replace(marcador, valor)
    return html


def validar_css(valor: str) -> None:
    compacto = re.sub(r"\s+|/\*.*?\*/", "", valor, flags=re.S).lower()
    if any(p in compacto for p in ("url(", "@import", "expression(", "javascript:", "behavior:", "\\", "<")):
        raise ValueError("El CSS no admite recursos externos ni contenido ejecutable.")


class _Validador(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.en_css = False
        self.marcadores: set[str] = set()

    def handle_starttag(self, tag, attrs):
        permitidos = {"html", "head", "meta", "title", "style", "body", "div", "span", "table", "tbody",
                      "thead", "tfoot", "tr", "td", "th", "p", "a", "img", "h1", "h2", "h3", "h4",
                      "b", "strong", "em", "i", "u", "br", "hr", "ul", "ol", "li", "small", "center"}
        if tag not in permitidos:
            raise ValueError(f"Etiqueta HTML no permitida: {tag}.")
        self.en_css = tag == "style" or self.en_css
        for clave, valor in attrs:
            valor = (valor or "").strip()
            if clave.startswith("on") or clave in ("srcdoc", "formaction", "action", "background", "srcset"):
                raise ValueError("El HTML no admite scripts, formularios ni atributos ejecutables.")
            if clave == "http-equiv" and valor.lower() != "x-ua-compatible":
                raise ValueError("No se permiten redirecciones ni cabeceras activas en el HTML.")
            if clave in ("href", "src") and valor not in ("__BOTON_URL__", "__LOGO_URL__", "__LOGO_OSCURO_URL__"):
                raise ValueError("Use los marcadores de enlace y logo; no agregue destinos externos ni rastreadores.")
            if tag == "a" and clave == "href" and valor == "__BOTON_URL__":
                self.marcadores.add("BOTON_URL")
            if tag == "img" and clave == "src" and valor == "__LOGO_URL__":
                self.marcadores.add("LOGO_URL")
            if clave == "style":
                validar_css(valor)

    handle_startendtag = handle_starttag

    def handle_endtag(self, tag):
        if tag == "style":
            self.en_css = False

    def handle_data(self, data):
        if self.en_css:
            validar_css(data)
        else:
            self.marcadores.update(set(re.findall(r"__([A-Z_]+)__", data)) - {"BOTON_URL", "LOGO_URL"})

    def handle_comment(self, data):
        _Validador().feed(data)


def validar(html: str) -> None:
    if not 100 <= len(html) <= 100000 or "\x00" in html:
        raise ValueError("La plantilla debe tener entre 100 y 100 000 caracteres.")
    faltan = [f"__{m}__" for m in OBLIGATORIOS if f"__{m}__" not in html]
    if faltan:
        raise ValueError("Conserve los marcadores obligatorios: " + ", ".join(faltan))
    desconocidos = set(re.findall(r"__([A-Z_]+)__", html)) - set(MARCADORES)
    if desconocidos or "{{" in html or "{%" in html:
        raise ValueError("Use solo los marcadores documentados. No se ejecuta código de plantillas.")
    parser = _Validador()
    parser.feed(html)
    if set(OBLIGATORIOS) - parser.marcadores:
        raise ValueError("Los marcadores obligatorios deben estar en el contenido, el enlace del botón y la imagen del logo; no en comentarios ni estilos.")
