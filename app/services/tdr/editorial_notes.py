"""Retira únicamente las notas de elaboración conocidas de las plantillas."""
import re

from docx.oxml.ns import qn

_NOTE = re.compile(r"\s*\(seg[uú]n corresponda,\s*en caso contrario eliminar este numeral\)", re.IGNORECASE)


def limpiar_notas_elaboracion(document) -> None:
    for paragraph in document.element.body.iter(qn("w:p")):
        nodes = list(paragraph.iter(qn("w:t")))
        text = "".join(node.text or "" for node in nodes)
        for match in reversed(list(_NOTE.finditer(text))):
            offset = 0
            for node in nodes:
                value = node.text or ""
                end = offset + len(value)
                left, right = max(0, match.start() - offset), min(len(value), match.end() - offset)
                if left < right:
                    node.text = value[:left] + value[right:]
                offset = end
