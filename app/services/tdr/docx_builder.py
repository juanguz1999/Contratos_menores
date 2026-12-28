"""Armado del .docx final de TDR/EETT a partir de una plantilla docxtpl.

Portado del generador standalone TDR_AMSAC: mismas plantillas, mismo
formateo (Arial 9.5pt, negritas por patrón de texto, tablas dinámicas por
marcador). La diferencia con el original es que aquí no se escribe a disco:
`generar_documento` devuelve los bytes del .docx en memoria, listos para
enviarse como descarga.
"""

import io
import re
import unicodedata
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor
from docxtpl import DocxTemplate, RichText
from app.services.tdr.word_lists import WordLists, linea_lista
from docx.text.paragraph import Paragraph

_PLANTILLAS_USUARIO = Path(__file__).resolve().parents[3] / "Plantilla"
TEMPLATES_DIR = _PLANTILLAS_USUARIO if _PLANTILLAS_USUARIO.is_dir() else Path(__file__).resolve().parents[2] / "assets" / "tdr_templates"

TEMPLATES = {
    "servicios": TEMPLATES_DIR / "plantilla_servicios.docx",
    "bienes": TEMPLATES_DIR / "plantilla_bienes.docx",
}

# Campos IA que usan RichText (negritas + saltos de línea)
CAMPOS_RICHTEXT = {
    "finalidad_publica", "objetivo",
    "alcance_caracteristicas", "caracteristicas_tecnicas",
    "actividades", "condiciones_operacion",
    "normas_reglamentos", "prestaciones_accesorias",
    "personal_clave_perfil",
    "equipamiento", "infraestructura",
    "embalaje_rotulado_general", "embalaje", "rotulado",
    "transporte", "seguros_bienes", "seguros",
    "disponibilidad_servicios_repuestos",
    "acondicionamiento", "garantia_comercial",
    "muestras", "medidas_control",
    "plan_trabajo",
    "descripcion_bienes_items",
    "servicios_similares",
    "bienes_similares",
    "perfil_proveedor",
    "obligaciones_contratista",
    "obligaciones_entidad",
    "documentacion_pago",
    "presentacion_documentos",
    "lugar_ejecucion",
    "forma_pago",
    "modalidad_pago",
    "sistema_entrega",
    "formula_reajuste",
    "plazo_entrega_detalle",
    "caracteristicas_condiciones", "informacion_disponible",
    "prestaciones_accesorias_principal", "prestaciones_accesorias_mantenimientop",
    "prestaciones_accesorias_soportet", "prestaciones_accesorias_capacitacion",
    "inicio_plazo", "plazo_minimo", "actividades_personalc", "perfil_personalc",
    "constancias_personalc", "perfil_otropersonal", "garantias",
}

# Marcadores internos para tablas dinámicas
MARKER_ENTREGABLE = "___ENTREGABLE___"
MARKER_PENALIDAD = "___PENALIDAD___"
MARKER_SERVICIO = "___SERVICIO___"
MARKER_BIENES = "___BIENES___"

FONT_NAME = "Arial"
FONT_SIZE = 19  # 9.5pt en half-points
FONT_SIZE_STR = "19"
TEXT_COLOR = "000000"


def limpiar_nombre_archivo(texto: str, max_len: int = 30) -> str:
    if not texto:
        return "documento"
    texto_normalizado = unicodedata.normalize("NFKD", str(texto)).encode("ASCII", "ignore").decode("ASCII")
    texto_normalizado = texto_normalizado[:max_len]
    limpio = re.sub(r"[^\w\s-]", "", texto_normalizado)
    limpio = limpio.replace(" ", "_")
    return limpio or "documento"


# ============================================================
# RICHTEXT — NEGRITAS + VIÑETAS + ARIAL 9.5pt
# ============================================================

def _agregar_linea_richtext(rt: RichText, linea: str, es_primera: bool) -> None:
    if not es_primera:
        rt.add("\a")
    prefijo, contenido = linea_lista(linea)
    linea = prefijo + contenido
    formato = re.match(r"^\[\[p:([a-z0-9;,=.]+)\]\]", linea)
    if formato:
        rt.add(formato.group(0), font=FONT_NAME, size=FONT_SIZE, color=TEXT_COLOR)
        linea = linea[formato.end():]
    if linea.startswith("\t"):
        rt.add("\t", font=FONT_NAME, size=FONT_SIZE, color=TEXT_COLOR)
        linea = linea.lstrip("\t")
    if linea.startswith("## "):
        _agregar_fragmentos(rt, linea[3:], bold=True)
        return
    if formato:
        # Una elección explícita del editor prevalece sobre las heurísticas
        # utilizadas para documentos antiguos sin formato de párrafo.
        _agregar_fragmentos(rt, linea)
        return
    is_bullet = linea.startswith("- ") or linea.startswith("• ")
    if is_bullet:
        simbolo = "- " if linea.startswith("- ") else "•  "
        linea = re.sub(r"^[-•]\s*", "", linea)
        rt.add(simbolo, font=FONT_NAME, size=FONT_SIZE, color=TEXT_COLOR)

    # El marcador numerado también va en negrita si todo el elemento lo está.
    numero_negrita = re.match(r"^(\d+\.\s+)\*\*(.+)\*\*$", linea)
    if numero_negrita:
        rt.add(numero_negrita.group(1), bold=True, font=FONT_NAME, size=FONT_SIZE, color=TEXT_COLOR)
        rt.add(numero_negrita.group(2), bold=True, font=FONT_NAME, size=FONT_SIZE, color=TEXT_COLOR)
        return

    # Formato limitado del editor: negritas **texto** y listas numeradas.
    if "**" in linea:
        _agregar_fragmentos(rt, linea)
        return

    if re.match(r"^\d+\.\d+(\.\d+)?\s+", linea):
        rt.add(linea, bold=True, font=FONT_NAME, size=FONT_SIZE, color=TEXT_COLOR)
        return

    m_inciso_solo = re.match(r"^([a-z]\)\s*)(\w+)$", linea)
    if m_inciso_solo:
        rt.add(linea, bold=True, font=FONT_NAME, size=FONT_SIZE, color=TEXT_COLOR)
        return

    patrones = [r"^(\d+\.\s*)(.+?:\s)(.*)", r"^([a-z]\)\s*)(.+?:\s)(.*)", r"^(.+?:\s)(.*)"]
    for patron in patrones:
        m = re.match(patron, linea)
        if m:
            g = m.groups()
            if len(g) == 3:
                rt.add(g[0], font=FONT_NAME, size=FONT_SIZE, color=TEXT_COLOR)
                rt.add(g[1], bold=True, font=FONT_NAME, size=FONT_SIZE, color=TEXT_COLOR)
                rt.add(g[2], font=FONT_NAME, size=FONT_SIZE, color=TEXT_COLOR)
            else:
                rt.add(g[0], bold=True, font=FONT_NAME, size=FONT_SIZE, color=TEXT_COLOR)
                rt.add(g[1], font=FONT_NAME, size=FONT_SIZE, color=TEXT_COLOR)
            return

    rt.add(linea, font=FONT_NAME, size=FONT_SIZE, color=TEXT_COLOR)


def _agregar_fragmentos(rt: RichText, linea: str, bold: bool = False) -> None:
    for fragmento in re.split(r"(\*\*[^*\n]+\*\*)", linea):
        if not fragmento:
            continue
        marcado = fragmento.startswith("**") and fragmento.endswith("**")
        rt.add(fragmento[2:-2] if marcado else fragmento,
               bold=bold or marcado, font=FONT_NAME, size=FONT_SIZE, color=TEXT_COLOR)


def _texto_a_richtext(texto: Any) -> RichText:
    texto = str(texto).strip("\r\n ")
    rt = RichText()
    if not texto:
        return rt
    lineas = texto.split("\n")
    if not lineas:
        rt.add(texto, font=FONT_NAME, size=FONT_SIZE, color=TEXT_COLOR)
        return rt
    for idx, linea in enumerate(lineas):
        _agregar_linea_richtext(rt, linea.rstrip(), es_primera=(idx == 0))
    return rt


def _aplicar_formatos_parrafo(doc) -> None:
    """Aplica al DOCX las opciones de párrafo guardadas por el editor Vue."""
    patron = re.compile(r"\[\[p:([a-z0-9;,=.]+)\]\]")
    document = getattr(doc, "docx", doc)
    listas = WordLists(document)

    def visitar(paragraph):
        runs = paragraph.runs
        for run in runs:
            run.font.color.rgb = RGBColor.from_string(TEXT_COLOR)
        completo = "".join(run.text for run in runs)
        marcadores = list(patron.finditer(completo))
        if not marcadores:
            listas.apply(paragraph, {})
            return
        formato = dict(item.split("=", 1) for item in marcadores[0].group(1).split(";") if "=" in item)
        listas.apply(paragraph, formato)
        for match in reversed(marcadores):
            inicio, fin = match.span()
            posicion = 0
            for run in runs:
                siguiente = posicion + len(run.text)
                corte_inicio = max(0, inicio - posicion)
                corte_fin = min(len(run.text), fin - posicion)
                if corte_inicio < corte_fin:
                    run.text = run.text[:corte_inicio] + run.text[corte_fin:]
                posicion = siguiente

        alineacion = {
            "left": WD_ALIGN_PARAGRAPH.LEFT,
            "center": WD_ALIGN_PARAGRAPH.CENTER,
            "right": WD_ALIGN_PARAGRAPH.RIGHT,
            "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
        }
        if formato.get("a") in alineacion:
            paragraph.alignment = alineacion[formato["a"]]
        if re.fullmatch(r"[0-9]{1,2}", formato.get("i", "")) and "l" not in formato:
            paragraph.paragraph_format.left_indent = Pt(min(5, int(formato["i"])) * 16.5)
        if formato.get("s") in {"1", "1.5", "2"}:
            paragraph.paragraph_format.line_spacing = float(formato["s"])
        p_pr = paragraph._p.get_or_add_pPr()
        if formato.get("h") == "1":
            sombreado = OxmlElement("w:shd")
            sombreado.set(qn("w:fill"), "E8F6F1")
            p_pr.append(sombreado)
        if formato.get("b") == "1":
            bordes = OxmlElement("w:pBdr")
            for lado in ("top", "left", "bottom", "right"):
                borde = OxmlElement(f"w:{lado}")
                borde.set(qn("w:val"), "single")
                borde.set(qn("w:sz"), "4")
                borde.set(qn("w:color"), "9BB9B3")
                bordes.append(borde)
            p_pr.append(bordes)

    for element in document.element.body.iter(qn("w:p")):
        visitar(Paragraph(element, document))


# ============================================================
# TABLAS DINÁMICAS (post-proceso con python-docx)
# ============================================================

def _crear_run_arial(valor: Any):
    r_elem = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    rfont = OxmlElement("w:rFonts")
    rfont.set(qn("w:ascii"), FONT_NAME)
    rfont.set(qn("w:hAnsi"), FONT_NAME)
    rfont.set(qn("w:cs"), FONT_NAME)
    rpr.append(rfont)
    rcolor = OxmlElement("w:color")
    rcolor.set(qn("w:val"), TEXT_COLOR)
    rpr.append(rcolor)
    rsz = OxmlElement("w:sz")
    rsz.set(qn("w:val"), FONT_SIZE_STR)
    rpr.append(rsz)
    rsz_cs = OxmlElement("w:szCs")
    rsz_cs.set(qn("w:val"), FONT_SIZE_STR)
    rpr.append(rsz_cs)
    r_elem.append(rpr)
    t_elem = OxmlElement("w:t")
    t_elem.text = str(valor)
    t_elem.set(qn("xml:space"), "preserve")
    r_elem.append(t_elem)
    return r_elem


def _llenar_celda_con_arial(cell, valor: Any) -> None:
    for p in cell.paragraphs:
        p.text = ""
    p_elem = cell.paragraphs[0]._element
    for r in list(p_elem.findall(qn("w:r"))):
        p_elem.remove(r)
    p_elem.append(_crear_run_arial(valor))


def _parsear_filas(texto: str, num_columnas: int) -> list[list[str]]:
    filas: list[list[str]] = []
    if not texto:
        return filas
    texto = str(texto).strip()
    if texto == "[COMPLETAR MANUALMENTE]" or not texto:
        return filas

    textos_basura = [
        "descripción del entregable", "detalle del contenido", "plazo en días calendario",
        "descripción del bien", "cantidad del bien", "plazo de entrega",
        "supuesto concreto", "medio de verificación", "forma de cálculo",
        "otro supuesto", "descripción del servicio",
    ]

    for linea in texto.split("\n"):
        linea = re.sub(r"^\d+\.\s*", "", linea.strip())
        if not linea or "|" not in linea:
            continue
        partes_check = [p.strip().lower() for p in linea.split("|")]
        genericos = sum(1 for p in partes_check if any(t in p for t in textos_basura))
        if genericos >= 2:
            continue
        partes = [p.strip() for p in linea.split("|")]
        while len(partes) < num_columnas:
            partes.append("")
        filas.append(partes[:num_columnas])
    return filas


def _ajustar_tabla_entregables(table) -> None:
    """Reserva espacio legible para las condiciones de plazo en texto."""
    grid = table._tbl.tblGrid
    columnas = list(grid)
    if len(columnas) != 4:
        return
    total = sum(int(col.get(qn("w:w"), "0")) for col in columnas)
    if not total:
        return
    cantidad = "cantidad" in table.rows[0].cells[1].text.casefold()
    proporciones = (20, 12, 38, 30) if cantidad else (20, 23, 27, 30)
    anchos = [total * proporcion // 100 for proporcion in proporciones]
    anchos[-1] += total - sum(anchos)
    table.autofit = False
    for columna, ancho in zip(columnas, anchos):
        columna.set(qn("w:w"), str(ancho))
    for indice, fila in enumerate(table.rows):
        for celda, ancho in zip(fila.cells, anchos):
            celda._tc.get_or_add_tcPr().get_or_add_tcW().set(qn("w:w"), str(ancho))
            if indice:
                for parrafo in celda.paragraphs:
                    parrafo.alignment = WD_ALIGN_PARAGRAPH.LEFT


def _llenar_tabla_recursiva(tables, marcador: str, filas_datos: list[list[str]]) -> bool:
    if not tables:
        return False
    for table in tables:
        for row in table.rows:
            found_marker = any(marcador in cell.text for cell in row.cells)
            if found_marker:
                if marcador == MARKER_ENTREGABLE:
                    _ajustar_tabla_entregables(table)
                if not filas_datos:
                    for c in row.cells:
                        for p in c.paragraphs:
                            p.text = ""
                    if row.cells:
                        _llenar_celda_con_arial(row.cells[0], "[COMPLETAR MANUALMENTE]")
                    return True

                template_tr = deepcopy(row._tr)
                for j, valor in enumerate(filas_datos[0]):
                    if j < len(row.cells):
                        _llenar_celda_con_arial(row.cells[j], valor)

                insert_after = row._tr
                for fila in filas_datos[1:]:
                    new_tr = deepcopy(template_tr)
                    insert_after.addnext(new_tr)
                    insert_after = new_tr
                    tc_list = new_tr.findall(qn("w:tc"))
                    for j, valor in enumerate(fila):
                        if j < len(tc_list):
                            p_elem = tc_list[j].find(qn("w:p"))
                            if p_elem is not None:
                                for r in list(p_elem.findall(qn("w:r"))):
                                    p_elem.remove(r)
                                p_elem.append(_crear_run_arial(valor))
                return True
            for cell in row.cells:
                if cell.tables and _llenar_tabla_recursiva(cell.tables, marcador, filas_datos):
                    return True
    return False


# ============================================================
# CONTEXTO PARA DOCXTPL
# ============================================================

def _preparar_contexto(params: dict[str, Any], marcadores: dict[str, str] | None = None,
                       campos_richtext: set[str] | None = None) -> dict[str, Any]:
    contexto: dict[str, Any] = {}
    campos_richtext = CAMPOS_RICHTEXT if campos_richtext is None else campos_richtext
    for key, value in params.items():
        if isinstance(value, str) and key in campos_richtext and value.strip() and value != "[COMPLETAR MANUALMENTE]":
            contexto[key] = _texto_a_richtext(value)
        else:
            contexto[key] = value

    for marcador in (marcadores or {"FILA_ENTREGABLE": "", "FILA_PENALIDAD": "", "FILA_SERVICIO": "", "FILA_BIENES": ""}):
        contexto[marcador] = "___" + marcador.removeprefix("FILA_") + "___"
    return contexto


# ============================================================
# GENERAR DOCUMENTO (TDR / EETT)
# ============================================================

def generar_documento(params: dict[str, Any], tipo: str) -> tuple[bytes, str]:
    """Renderiza la plantilla y devuelve (contenido_docx, nombre_archivo).

    Lanza ValueError si la plantilla no existe o el documento queda vacío.
    """
    params = dict(params)
    params["fecha_elaboracion"] = datetime.now().strftime("%d/%m/%Y")
    params["anio"] = datetime.now().strftime("%Y")

    plantilla = TEMPLATES.get(tipo, TEMPLATES["servicios"])
    if not plantilla.exists():
        raise ValueError(f"No se encontró la plantilla '{plantilla.name}'.")

    entregables_raw = str(params.get("entregables_descripcion", ""))
    penalidades_raw = str(params.get("penalidades_otras", ""))
    servicios_items_raw = str(params.get("descripcion_servicio_items", ""))
    bienes_items_raw = str(params.get("descripcion_bienes_items", ""))

    doc = DocxTemplate(str(plantilla))
    doc.init_docx()
    from app.services.tdr.template_layout import normalizar_disposicion
    normalizar_disposicion(doc.docx)
    contexto = _preparar_contexto(params)
    doc.render(contexto)

    entregables = _parsear_filas(entregables_raw, 4) if entregables_raw and entregables_raw != "[COMPLETAR MANUALMENTE]" else []
    penalidades = _parsear_filas(penalidades_raw, 4) if penalidades_raw and penalidades_raw != "[COMPLETAR MANUALMENTE]" else []
    servicios_items: list[list[str]] = []
    bienes_items: list[list[str]] = []

    if tipo == "servicios" and servicios_items_raw and servicios_items_raw != "[COMPLETAR MANUALMENTE]":
        servicios_items = _parsear_filas(servicios_items_raw, 3)
    elif tipo == "bienes" and bienes_items_raw and bienes_items_raw != "[COMPLETAR MANUALMENTE]":
        bienes_items = _parsear_filas(bienes_items_raw, 4)

    if doc.tables:
        if tipo == "servicios":
            _llenar_tabla_recursiva(doc.tables, MARKER_SERVICIO, servicios_items)
        elif tipo == "bienes":
            _llenar_tabla_recursiva(doc.tables, MARKER_BIENES, bienes_items)
        _llenar_tabla_recursiva(doc.tables, MARKER_ENTREGABLE, entregables)
        _llenar_tabla_recursiva(doc.tables, MARKER_PENALIDAD, penalidades)

    _aplicar_formatos_parrafo(doc)
    normalizar_disposicion(doc.docx)

    prefijo = "TDR" if tipo == "servicios" else "EETT"
    denominacion_limpia = limpiar_nombre_archivo(params.get("denominacion", "documento"))
    nombre = f"{prefijo}_{denominacion_limpia}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"

    buffer = io.BytesIO()
    doc.save(buffer)
    contenido = buffer.getvalue()

    if not contenido:
        raise ValueError("El documento generado quedó vacío.")

    return contenido, nombre
