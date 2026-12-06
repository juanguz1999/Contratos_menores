"""Normaliza marcadores DOCX importados sin cambiar el texto institucional."""
from __future__ import annotations

import re
from pathlib import Path
from zipfile import ZipFile

from lxml import etree


ROOT = Path(__file__).resolve().parents[1] / "app/assets/tdr_templates"
NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
ALIASES = {
    "caracteristicas_condiciones": "alcance_caracteristicas",
    "dias_plazo": "plazo_ejecucion_detalle",
    "plazo_entrega": "plazo",
    "gradoacademico_personalc": "grado_academico_personalc",
    "FILA_BIENES_TDR": "FILA_SERVICIO",
}


def canonical(raw: str, tipo: str) -> str:
    name = re.sub(r"\s+", "", raw).replace("í", "i").replace("Í", "I")
    if name.startswith("r") and not name.startswith("r_") and raw.lstrip().startswith("r "):
        name = "r " + name[1:]
    if tipo == "TDR" and name == "FILA_BIENES":
        name = "FILA_BIENES_TDR"
    if name.startswith("r "):
        name = "r " + ALIASES.get(name[2:], name[2:])
    else:
        name = ALIASES.get(name, name)
    return "{{" + name + "}}"


def normalize_paragraph(paragraph, tipo: str) -> int:
    nodes = list(paragraph.iter(NS + "t"))
    text = "".join(node.text or "" for node in nodes)
    matches = list(re.finditer(r"\{\{([^{}]+)\}\}", text))
    if not matches:
        return 0
    offsets = []
    position = 0
    for node in nodes:
        end = position + len(node.text or "")
        offsets.append((position, end, node))
        position = end
    for match in reversed(matches):
        replacement = canonical(match.group(1), tipo)
        start, end = match.span()
        first = True
        for left, right, node in offsets:
            if right <= start or left >= end:
                continue
            original = node.text or ""
            a, b = max(0, start - left), min(len(original), end - left)
            node.text = original[:a] + (replacement if first else "") + original[b:]
            first = False
    return len(matches)


def normalize(path: Path, tipo: str) -> int:
    tmp = path.with_suffix(".tmp")
    changed = 0
    with ZipFile(path) as source, ZipFile(tmp, "w") as output:
        for info in source.infolist():
            content = source.read(info.filename)
            if info.filename.startswith("word/") and info.filename.endswith(".xml"):
                root = etree.fromstring(content)
                for paragraph in root.iter(NS + "p"):
                    changed += normalize_paragraph(paragraph, tipo)
                content = etree.tostring(root, encoding="UTF-8", xml_declaration=True, standalone=True)
            output.writestr(info, content)
    tmp.replace(path)
    return changed


if __name__ == "__main__":
    for name, tipo in (("plantilla_servicios.docx", "TDR"), ("plantilla_bienes.docx", "EETT")):
        print(tipo, normalize(ROOT / name, tipo))
