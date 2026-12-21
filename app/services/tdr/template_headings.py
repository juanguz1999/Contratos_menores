"""Lee la jerarquía OOXML sin confundir títulos con niveles de lista."""
from collections.abc import Mapping

from docx.oxml.ns import qn
from lxml.etree import _Element


def _valor_nivel(node: _Element | None) -> int | None:
    if node is None:
        return None
    raw = node.get(qn('w:val'), '')
    return int(raw) + 1 if raw in {'0', '1', '2'} else None


def niveles_estilo(styles: _Element) -> dict[str, int]:
    nodes = {node.get(qn('w:styleId')): node for node in styles.findall(qn('w:style'))}
    result: dict[str, int] = {}
    for style_id, source in nodes.items():
        visited: set[str] = set()
        current = style_id
        while source is not None and current not in visited:
            visited.add(current)
            outline = source.find('w:pPr/w:outlineLvl', source.nsmap)
            if outline is not None:
                level = _valor_nivel(outline)
                if level is not None:
                    result[style_id] = level
                break
            parent = source.find(qn('w:basedOn'))
            current = parent.get(qn('w:val')) if parent is not None else ''
            source = nodes.get(current)
    return result


def nivel_encabezado(paragraph: _Element, styles: Mapping[str, int]) -> int | None:
    outline = paragraph.find('w:pPr/w:outlineLvl', paragraph.nsmap)
    if outline is not None:
        return _valor_nivel(outline)
    style = paragraph.find('w:pPr/w:pStyle', paragraph.nsmap)
    return styles.get(style.get(qn('w:val'))) if style is not None else None
