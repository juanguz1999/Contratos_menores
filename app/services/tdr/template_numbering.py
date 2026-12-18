"""Conserva los contadores OOXML al retirar párrafos vacíos de la plantilla."""
from copy import deepcopy
from dataclasses import dataclass, field
from collections.abc import Callable
from uuid import uuid4

from docx.document import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.oxml.numbering import CT_Num
from docx.oxml.text.paragraph import CT_P


@dataclass
class _Sequence:
    original: CT_Num
    starts: dict[int, int]
    counts: dict[int, int] = field(default_factory=dict)
    pending: bool = False
    mapped: int | None = None

    def advance(self, level: int) -> None:
        for parent in range(level):
            self.counts.setdefault(parent, self.starts.get(parent, 1))
        self.counts[level] = self.counts.get(level, self.starts.get(level, 1) - 1) + 1
        for child in list(self.counts):
            if child > level:
                del self.counts[child]


def _sequence(root, num_id: int) -> _Sequence | None:
    original = root.find(f"w:num[@w:numId='{num_id}']", root.nsmap)
    if original is None:
        return None
    reference = original.find(qn("w:abstractNumId"))
    if reference is None:
        return None
    abstract = root.find(f"w:abstractNum[@w:abstractNumId='{reference.get(qn('w:val'))}']", root.nsmap)
    if abstract is None:
        return None
    starts = {}
    for node in abstract.findall(qn("w:lvl")):
        start = node.find(qn("w:start"))
        starts[int(node.get(qn("w:ilvl")))] = int(start.get(qn("w:val"))) if start is not None else 1
    for override in original.findall(qn("w:lvlOverride")):
        start = override.find(qn("w:startOverride"))
        if start is not None:
            starts[int(override.get(qn("w:ilvl")))] = int(start.get(qn("w:val")))
    return _Sequence(original, starts)


def _clone_levels(root, number, counts: dict[int, int]) -> None:
    reference = number.find(qn("w:abstractNumId"))
    source = root.find(f"w:abstractNum[@w:abstractNumId='{reference.get(qn('w:val'))}']", root.nsmap)
    abstract = deepcopy(source)
    new_id = max(int(node.get(qn("w:abstractNumId"))) for node in root.findall(qn("w:abstractNum"))) + 1
    abstract.set(qn("w:abstractNumId"), str(new_id))
    identity = abstract.find(qn("w:nsid"))
    if identity is not None:
        identity.set(qn("w:val"), uuid4().hex[:8].upper())
    for level, value in counts.items():
        node = abstract.find(f"w:lvl[@w:ilvl='{level}']/w:start", abstract.nsmap)
        if node is not None:
            node.set(qn("w:val"), str(value))
    root.find(qn("w:num")).addprevious(abstract)
    reference.set(qn("w:val"), str(new_id))


def _split(root, sequence: _Sequence, num_id: int) -> None:
    number = deepcopy(sequence.original)
    number.set(qn("w:numId"), str(num_id))
    _clone_levels(root, number, sequence.counts)
    for level, value in sequence.counts.items():
        override = number.find(f"w:lvlOverride[@w:ilvl='{level}']", number.nsmap)
        if override is None:
            override = OxmlElement("w:lvlOverride")
            override.set(qn("w:ilvl"), str(level))
            number.append(override)
        start = override.find(qn("w:startOverride"))
        if start is None:
            start = OxmlElement("w:startOverride")
            override.insert(0, start)
        start.set(qn("w:val"), str(value))
    root.append(number)
    sequence.mapped = num_id
    sequence.pending = False


def conservar_contadores(document: Document, vacio: Callable[[CT_P], bool]) -> None:
    """Divide la secuencia después de un vacío y continúa en su número original."""
    root = document.part.numbering_part.element
    next_id = max((int(node.get(qn("w:numId"))) for node in root.findall(qn("w:num"))), default=0) + 1
    sequences: dict[int, _Sequence | None] = {}
    for paragraph in document.element.body.iter(qn("w:p")):
        props = paragraph.find("w:pPr/w:numPr", paragraph.nsmap)
        if props is None:
            continue
        number, level_node = props.find(qn("w:numId")), props.find(qn("w:ilvl"))
        if number is None or number.get(qn("w:val")) == "0":
            continue
        original_id = int(number.get(qn("w:val")))
        if original_id not in sequences:
            sequences[original_id] = _sequence(root, original_id)
        sequence = sequences[original_id]
        if sequence is None:
            continue
        level = int(level_node.get(qn("w:val"))) if level_node is not None else 0
        sequence.advance(level)
        if vacio(paragraph):
            sequence.pending = True
            continue
        if sequence.pending:
            _split(root, sequence, next_id)
            next_id += 1
        if sequence.mapped is not None:
            number.set(qn("w:val"), str(sequence.mapped))
