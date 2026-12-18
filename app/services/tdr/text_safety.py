"""Restricciones de texto compartidas por formularios, tablas y asistencia IA."""
import re

_NON_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def texto_xml_valido(value: str) -> bool:
    return not _NON_XML.search(value)


def entero_en_rango(value: str, minimum: int, maximum: int) -> bool:
    return bool(re.fullmatch(r"[0-9]{1,12}", value)) and minimum <= int(value) <= maximum
