"""Formato de Requerimiento en PDF, como lo imprime SAFNET GESTION.

Réplica del formato "Requerimiento N° AAAA-NNNNNN" de SAFNET: logo,
cabecera con área solicitante y moneda, una fila por ítem (línea de
formulación, fuente de financiamiento, P.A.C., año y total con IGV) con su
recuadro presupuestal (centro de costo, proyecto, componente, clasificador
y cuenta contable), finalidad pública con el total, y tres firmas
(elaborado, jefe y gerente) con fecha y hora. Medidas en puntos sobre una
hoja carta vertical, tomadas del formato impreso por SAFNET.
"""

from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

import fitz  # PyMuPDF

PAGE_W, PAGE_H = fitz.paper_size("letter")  # 612 x 792 pt

# Marco general.
X0, X1 = 15, 595
Y0, Y1 = 24, 746

# Logo oficial (copia local de
# https://www.amsac.pe/wp-content/uploads/2023/08/cropped-logo-amsac-1.png)
# para no depender de la web de AMSAC al generar el PDF.
LOGO = Path(__file__).resolve().parent.parent / "static" / "img" / "logo-amsac.png"

_FONT_DIR = Path("C:/Windows/Fonts")
_FONT_REG = _FONT_DIR / "ARIALN.TTF"
_FONT_BOLD = _FONT_DIR / "ARIALNB.TTF"
_FONT_ALTERNATIVES = (
    (_FONT_DIR / "arial.ttf", _FONT_DIR / "arialbd.ttf"),
    (_FONT_DIR / "LiberationSansNarrow-Regular.ttf", _FONT_DIR / "LiberationSansNarrow-Bold.ttf"),
)

GRIS = (0.88, 0.88, 0.88)
GRIS_TEXTO = (0.35, 0.35, 0.35)

# Columnas de la tabla de ítems (x inicial, x final).
COL_ITEM = (X0, 49)
COL_LINEA = (49, 85)
COL_FUENTE = (85, 411)
COL_PAC = (411, 455)
COL_ANIO = (455, 520)
COL_TOTAL = (520, X1)

# Columnas del recuadro presupuestal de cada ítem.
SUB_X0, SUB_X1 = 22, 525
SUB_COLS = [  # (x, ancho, etiqueta, clave código, clave nombre)
    (26, 104, "Centro de Costo", "centro_costo", "centro_costo_nombre"),
    (133, 96, "Proyecto", "proyecto", "proyecto_nombre"),
    (231, 78, "Componente", "componente", "componente_nombre"),
    (311, 112, "Clasificador", "clasificador", "clasificador_nombre"),
    (425, 98, "Cuenta Contable", "cuenta", "cuenta_nombre"),
]

ALTO_ITEM = 62  # fila del ítem + recuadro presupuestal
Y_TABLA = 141
Y_ITEMS = 176
Y_FIRMAS = 686  # línea de firma
LIMITE_ITEMS = 560  # deja sitio a la finalidad pública en la última página

MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]


class _Pagina:
    def __init__(self, page: fitz.Page):
        self.page = page
        self.archivos: dict[str, str] = {}
        fuentes = next(((regular, negrita) for regular, negrita in
            ((_FONT_REG, _FONT_BOLD), *_FONT_ALTERNATIVES)
            if regular.exists() and negrita.exists()), None)
        if fuentes:
            regular, negrita = fuentes
            page.insert_font(fontname="AN", fontfile=str(regular))
            page.insert_font(fontname="ANB", fontfile=str(negrita))
            self.reg, self.bold = "AN", "ANB"
            self.archivos = {"AN": str(regular), "ANB": str(negrita)}
        else:  # Servidores sin Arial Narrow.
            self.reg, self.bold = "helv", "hebo"

    def _cabe(self, rect: fitz.Rect, texto: str, fuente: str, size: float, align: int) -> bool:
        doc = fitz.open()
        p = doc.new_page(width=PAGE_W, height=PAGE_H)
        if fuente in self.archivos:
            p.insert_font(fontname=fuente, fontfile=self.archivos[fuente])
        ok = p.insert_textbox(rect, texto, fontname=fuente, fontsize=size, align=align) >= 0
        doc.close()
        return ok

    def texto(self, x0: float, y0: float, x1: float, y1: float, valor: Any,
              size: float = 7, bold: bool = False, align: str = "left",
              color=(0, 0, 0), min_size: Optional[float] = None) -> None:
        """Escribe dentro del recuadro. Si no entra, reduce la letra hasta
        `min_size`; si aún no entra, recorta con "…"."""
        if valor in (None, ""):
            return
        texto = str(valor)
        fuente = self.bold if bold else self.reg
        alin = {"left": fitz.TEXT_ALIGN_LEFT, "center": fitz.TEXT_ALIGN_CENTER,
                "right": fitz.TEXT_ALIGN_RIGHT}[align]
        rect = fitz.Rect(x0, y0, x1, y1)
        tam = size
        while not self._cabe(rect, texto, fuente, tam, alin):
            if min_size is not None and tam - 0.5 >= min_size:
                tam -= 0.5
                continue
            # Recorte por palabras hasta que entre.
            palabras = texto.rstrip("…").split()
            if len(palabras) <= 1:
                break
            texto = " ".join(palabras[:-1]) + "…"
        self.page.insert_textbox(rect, texto, fontname=fuente, fontsize=tam, align=alin, color=color)

    def linea(self, x0, y0, x1, y1, ancho: float = 0.6) -> None:
        self.page.draw_line(fitz.Point(x0, y0), fitz.Point(x1, y1), width=ancho)

    def caja(self, x0, y0, x1, y1, ancho: float = 0.6, relleno=None) -> None:
        self.page.draw_rect(fitz.Rect(x0, y0, x1, y1), width=ancho, fill=relleno)


def _monto(valor: Any) -> str:
    try:
        return "{:,.2f}".format(float(valor or 0))
    except (TypeError, ValueError):
        return ""


def _fecha_firma(valor: Any) -> str:
    """'24 Jul 2026 10:46', como lo imprime SAFNET."""
    if isinstance(valor, datetime):
        return f"{valor.day:02d} {MESES[valor.month - 1]} {valor.year} {valor:%H:%M}"
    if isinstance(valor, date):
        return f"{valor.day:02d} {MESES[valor.month - 1]} {valor.year}"
    return ""


def _cabecera(p: _Pagina, f: dict) -> None:
    p.caja(X0, Y0, X1, Y1)
    if LOGO.exists():
        # Recuadro cuadrado (el logo es circular): ocupa el alto de la
        # cabecera, entre el marco (y=24) y la línea divisoria (y=75).
        p.page.insert_image(fitz.Rect(26, 28, 70, 72), filename=str(LOGO), keep_proportion=True)
    p.texto(140, 33, 470, 52, f"Requerimiento N° {f.get('numero_formato') or ''}", 13, True, "center")
    p.texto(140, 52, 470, 64, f.get("tipo"), 8, True, "center")
    p.linea(X0, 75, X1, 75)

    p.texto(22, 84, 100, 95, "Area Solicitante:", 7, True)
    p.texto(101, 84, 168, 95, f.get("area_codigo"), 7)
    p.texto(170, 84, 440, 95, f.get("area_nombre"), 7, min_size=5.5)
    p.texto(22, 96, 100, 107, "Detalle Contratación:", 7, True)
    p.texto(101, 96, 440, 136, f.get("detalle_contratacion"), 7, min_size=5.5)

    p.texto(440, 84, 520, 95, "Fecha:", 7, True, "right")
    p.texto(440, 96, 520, 107, "Tipo de Moneda:", 7, True, "right")
    p.texto(523, 96, 594, 107, f.get("moneda"), 7)
    p.texto(440, 108, 520, 119, "Tipo de Cambio:", 7, True, "right")
    p.texto(523, 108, 594, 119, _monto(f.get("tipo_cambio")), 7)

    # Encabezado de la tabla de ítems.
    p.linea(X0, Y_TABLA, X1, Y_TABLA)
    p.caja(COL_FUENTE[0], Y_TABLA, COL_TOTAL[0], Y_TABLA + 33, ancho=0, relleno=GRIS)
    p.linea(X0, Y_TABLA + 33, X1, Y_TABLA + 33)
    for x in (COL_LINEA[0], COL_FUENTE[0], COL_PAC[0], COL_ANIO[0], COL_TOTAL[0]):
        p.linea(x, Y_TABLA, x, Y_TABLA + 33)
    p.texto(COL_ITEM[0] + 4, Y_TABLA + 4, COL_ITEM[1], Y_TABLA + 16, "ITEM", 7)
    p.texto(COL_LINEA[0] + 3, Y_TABLA + 4, COL_LINEA[1], Y_TABLA + 30, "LINEA\nFORM.", 7)
    p.texto(COL_FUENTE[0], Y_TABLA + 4, COL_FUENTE[1], Y_TABLA + 16, "FUENTE DE FINANCIAMIENTO", 7, align="center")
    p.texto(COL_PAC[0], Y_TABLA + 4, COL_PAC[1], Y_TABLA + 16, "P.A.C.", 7, align="center")
    p.texto(COL_ANIO[0], Y_TABLA + 4, COL_ANIO[1], Y_TABLA + 16, "AÑO", 7, align="center")
    p.texto(COL_TOTAL[0], Y_TABLA + 4, COL_TOTAL[1] - 4, Y_TABLA + 16, "TOTAL", 7, align="right")


def _item(p: _Pagina, it: dict, y: float) -> None:
    p.texto(COL_ITEM[0] + 12, y, COL_ITEM[1], y + 10, f"{int(it.get('item') or 0):02d}", 6.5)
    p.texto(COL_LINEA[0] + 2, y, COL_LINEA[1] - 2, y + 10, it.get("linea_formulacion"), 5, min_size=4.5)
    fuente = " ".join(v for v in (it.get("fuente"), it.get("fuente_nombre")) if v)
    p.texto(COL_FUENTE[0] + 3, y, COL_FUENTE[1] - 3, y + 10, fuente, 6.5)
    p.texto(COL_PAC[0], y, COL_PAC[1], y + 10, it.get("paac"), 6.5, align="center")
    p.texto(COL_ANIO[0], y, COL_ANIO[1], y + 10, it.get("anio"), 6.5, align="center")
    p.texto(COL_TOTAL[0], y, COL_TOTAL[1] - 4, y + 10, _monto(it.get("total")), 6.5, align="right")

    # Recuadro presupuestal.
    y_box = y + 12
    p.caja(SUB_X0, y_box, SUB_X1, y_box + 36, ancho=0.5)
    for x, ancho, etiqueta, codigo, nombre in SUB_COLS:
        p.texto(x, y_box + 3, x + ancho, y_box + 12, etiqueta, 5, color=GRIS_TEXTO)
        valor = " ".join(v for v in (it.get(codigo), it.get(nombre)) if v)
        p.texto(x, y_box + 15, x + ancho, y_box + 35, valor, 5.5, min_size=4.5)


def _firmas(p: _Pagina, firmantes: list[Optional[dict]]) -> None:
    centros = (85, 300, 520)
    for centro, firmante in zip(centros, firmantes):
        p.linea(centro - 65, Y_FIRMAS, centro + 65, Y_FIRMAS, 0.8)
        if not firmante:
            continue
        p.texto(centro - 85, Y_FIRMAS + 5, centro + 85, Y_FIRMAS + 15, firmante.get("nombre"), 7, align="center", min_size=6)
        p.texto(centro - 85, Y_FIRMAS + 17, centro + 85, Y_FIRMAS + 27, firmante.get("cargo"), 6.5, align="center", min_size=5.5)
        p.texto(centro - 85, Y_FIRMAS + 29, centro + 85, Y_FIRMAS + 39, _fecha_firma(firmante.get("fecha")), 6.5, True, "center")


def _pie(p: _Pagina, pagina: int, total: int, impresion: str) -> None:
    p.texto(470, Y1 + 12, X1, Y1 + 22, f"Página {pagina} de {total}", 6, align="right")
    p.texto(430, Y1 + 24, 535, Y1 + 34, "Fecha de impresión:", 6, align="right")
    p.texto(537, Y1 + 24, X1, Y1 + 34, impresion, 6, align="right")


def construir_pdf(formato: dict) -> bytes:
    """Genera el PDF a partir de `erp.get_formato_requerimiento`."""
    items = list(formato.get("items") or [])
    for it in items:
        it.setdefault("paac", formato.get("paac"))
    hoy = datetime.now()
    impresion = f"{hoy.day}/{hoy.month}/{hoy.year}"

    # Ítems por página; la finalidad pública va tras el último ítem.
    por_pagina = max(1, int((LIMITE_ITEMS - Y_ITEMS) // ALTO_ITEM))
    paginas = [items[i:i + por_pagina] for i in range(0, len(items), por_pagina)] or [[]]

    doc = fitz.open()
    for numero, filas in enumerate(paginas, start=1):
        p = _Pagina(doc.new_page(width=PAGE_W, height=PAGE_H))
        _cabecera(p, formato)
        y = Y_ITEMS
        for it in filas:
            _item(p, it, y)
            y += ALTO_ITEM - 10
        if numero == len(paginas):
            p.linea(X0, y + 4, X1, y + 4)
            y += 12
            p.texto(22, y, 92, y + 11, "FINALIDAD PÚBLICA:", 7, True, min_size=5)
            p.texto(98, y, 445, Y_FIRMAS - 60, formato.get("finalidad_publica"), 7, min_size=5)
            p.texto(470, y, 590, y + 14, _monto(formato.get("total")), 10, True, "right")
        _firmas(p, formato.get("firmantes") or [])
        _pie(p, numero, len(paginas), impresion)

    contenido = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return contenido
