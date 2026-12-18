"""Contrato de las propuestas de IA antes de mostrarlas en el formulario."""
import re

from app.services import plantillas_tecnicas as pt
from app.services.tdr.text_safety import entero_en_rango, texto_xml_valido

_INVALID = re.compile(
    r"{{|}}|\[\[p:|```|</?[a-z][^>]*>"
    r"|\[(?:completar|indicar|describir)[^\]]*\]|___[A-Z_0-9]+___",
    re.IGNORECASE,
)
_NUMERO_DURACION = (
    r"(?:un[oa]?|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|"
    r"dieci\w+|veinti\w+|veinte|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien\w*|"
    r"doscientos|trescientos|cuatrocientos|quinientos|seiscientos|setecientos|ochocientos|novecientos|mil|y)"
)
_DURACION_SOLA = re.compile(
    r"(?:(?:hasta|en|por|durante)\s+)?"
    rf"(?:\d+|{_NUMERO_DURACION}(?:\s+{_NUMERO_DURACION})*)"
    r"\s*(?:\(\d+\)\s*)?(?:d[ií]as?|mes(?:es)?|a[nñ]os?)(?:\s+(?:calendario|h[aá]biles))?\.?",
    re.IGNORECASE,
)


def texto_valido(value: str, limit: int) -> bool:
    return bool(value.strip()) and len(value) <= limit and texto_xml_valido(value) and not _INVALID.search(value)


def propuesta_valida(campo: str, value: object, tipo: str) -> str | list[list[str]] | None:
    if campo in pt.TABLAS:
        if not isinstance(value, list) or len(value) > 12:
            return None
        if any(not isinstance(row, list) or any(not isinstance(cell, str) or not texto_valido(cell, 1500)
                                               for cell in row) for row in value):
            return None
        try:
            return pt.leer_tabla({campo: value}, campo, tipo)
        except (ValueError, TypeError):
            return None
    if campo in pt.NUMERICOS and isinstance(value, int) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not texto_valido(value, 500 if campo in pt.CORTOS else 3000):
        return None
    if campo in pt.NUMERICOS and not entero_en_rango(value, 1, 3650):
        return None
    if campo in {"inicio_plazo", "plazo_entrega_detalle"} and _DURACION_SOLA.fullmatch(value):
        return None
    return value
