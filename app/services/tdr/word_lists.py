"""Listas OOXML de los campos editables; no altera la numeración institucional."""
import re
from dataclasses import dataclass, field

from docx.document import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.shared import Pt


def _element(name: str, **attributes: str):
    node = OxmlElement(f"w:{name}")
    for key, value in attributes.items():
        node.set(qn(f"w:{key}"), value)
    return node


def linea_lista(text: str) -> tuple[str, str]:
    """Introduce metadatos de lista solo en el contenido dinámico del usuario."""
    marker = re.match(r"^\[\[p:([a-z0-9;,=.]+)\]\]", text)
    attrs = dict(pair.split("=", 1) for pair in marker[1].split(";") if "=" in pair) if marker else {}
    body = text[marker.end():] if marker else text
    number = re.match(r"^(\d{1,9})[.)]\s+", body)
    bullet = re.match(r"^([•-])\s+", body)
    if number or bullet:
        attrs["l"] = "n" if number else "b" if bullet[1] == "•" else "d"
        if number:
            attrs["n"] = str(max(1, int(number[1])))
        body = body[(number or bullet).end():]
    prefix = "[[p:" + ";".join(f"{key}={value}" for key, value in attrs.items()) + "]]" if attrs else ""
    return prefix, body


def _sangria_base(paragraph: Paragraph) -> float:
    """Resuelve la sangría del apartado antes de añadir la de la lista."""
    indent = paragraph.paragraph_format.left_indent
    style = paragraph.style
    while indent is None and style is not None:
        indent = style.paragraph_format.left_indent
        style = style.base_style
    return indent.pt if indent is not None else 0


@dataclass
class WordLists:
    document: Document
    active: dict[int, tuple[str, int]] = field(default_factory=dict)
    last: dict[int, int] = field(default_factory=dict)

    def apply(self, paragraph: Paragraph, attrs: dict[str, str]) -> None:
        kind = attrs.get("l", "")
        if kind not in {"n", "b", "d"}:
            self.active.clear()
            self.last.clear()
            return
        level = min(5, int(attrs["d"])) if re.fullmatch(r"[0-9]{1,2}", attrs.get("d", "")) else 0
        number = max(1, int(attrs["n"])) if re.fullmatch(r"[0-9]{1,9}", attrs.get("n", "")) else 1
        current = self.active.get(level)
        if current is None or current[0] != kind or (kind == "n" and level in self.last and number != self.last[level] + 1):
            parent = self.active.get(level - 1)
            num_id = parent[1] if parent and parent[0] == kind and number == 1 else self._new_numbering(kind, level, number)
            self.active[level] = (kind, num_id)
        self.last[level] = number
        for key in list(self.last):
            if key > level:
                del self.last[key]
                self.active.pop(key, None)
        props = paragraph._p.get_or_add_pPr().get_or_add_numPr()
        props.get_or_add_ilvl().val = level
        props.get_or_add_numId().val = self.active[level][1]
        extra = min(5, int(attrs["i"])) if re.fullmatch(r"[0-9]{1,2}", attrs.get("i", "")) else 0
        base = _sangria_base(paragraph)
        paragraph.paragraph_format.left_indent = Pt(base + 18 * (level + 1) + 16.5 * extra)
        paragraph.paragraph_format.first_line_indent = Pt(-12)

    def _new_numbering(self, kind: str, first_level: int, start: int) -> int:
        root = self.document.part.numbering_part.element
        abstract_id = max((int(n.get(qn("w:abstractNumId"))) for n in root.findall(qn("w:abstractNum"))), default=-1) + 1
        num_id = max((int(n.get(qn("w:numId"))) for n in root.findall(qn("w:num"))), default=0) + 1
        abstract = _element("abstractNum", abstractNumId=str(abstract_id))
        abstract.append(_element("multiLevelType", val="multilevel"))
        for level in range(6):
            node = _element("lvl", ilvl=str(level))
            node.append(_element("start", val=str(start if level == first_level else 1)))
            node.append(_element("numFmt", val="decimal" if kind == "n" else "bullet"))
            node.append(_element("lvlText", val=f"%{level + 1}." if kind == "n" else "•" if kind == "b" else "–"))
            node.append(_element("lvlJc", val="left"))
            ppr = _element("pPr")
            ppr.append(_element("ind", left=str(360 * (level + 1)), hanging="240"))
            node.append(ppr)
            rpr = _element("rPr")
            rpr.append(_element("rFonts", ascii="Arial", hAnsi="Arial"))
            rpr.append(_element("b", val="0"))
            rpr.append(_element("i", val="0"))
            rpr.append(_element("color", val="000000"))
            rpr.append(_element("sz", val="19"))
            node.append(rpr)
            abstract.append(node)
        first_num = root.find(qn("w:num"))
        if first_num is not None:
            first_num.addprevious(abstract)
        else:
            root.append(abstract)
        num = _element("num", numId=str(num_id))
        num.append(_element("abstractNumId", val=str(abstract_id)))
        root.append(num)
        return num_id
