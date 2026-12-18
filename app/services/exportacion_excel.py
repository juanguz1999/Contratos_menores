"""Construcción de exportaciones XLSX: los datos externos se guardan como texto."""
from datetime import datetime
from io import BytesIO
from typing import Any, Iterable, Optional
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from app.models import Usuario
from app.template_filters import _a_fecha

_FILA_ENCABEZADO = 5

_COLOR_TITULO = "0C2340"
_FILL_ENCABEZADO = PatternFill("solid", fgColor="E8EEF5")
_BORDE_ENCABEZADO = Border(bottom=Side(style="thin", color="8593A7"))
_FORMATO = {
    "monto": "#,##0.00",
    "fecha": "dd/mm/yyyy",
    "fecha_hora": "dd/mm/yyyy hh:mm",
    "entero": "0",
}


# ------------------------------------------------------------------
# Construcción del libro
# ------------------------------------------------------------------

def _valor(valor: Any, tipo: str) -> Any:
    """Convierte el valor a lo que Excel debe guardar: número, fecha o texto."""
    if valor is None or valor == "":
        return None
    if tipo == "monto":
        try:
            return float(valor)
        except (TypeError, ValueError):
            return None
    if tipo == "entero":
        try:
            return int(valor)
        except (TypeError, ValueError):
            return None
    if tipo in {"fecha", "fecha_hora"}:
        f = _a_fecha(valor)
        if f is None:
            return str(valor)
        if tipo == "fecha" and isinstance(f, datetime):
            return f.date()
        return f
    # Los textos del ERP pueden traer caracteres de control que Excel no
    # admite (p. ej. saltos de línea antiguos): se reemplazan por un espacio.
    return ILLEGAL_CHARACTERS_RE.sub(" ", str(valor))


def construir_libro(
    titulo: str,
    columnas: list[tuple[str, int, str]],
    filas: Iterable[list[Any]],
    usuario: Usuario,
    filtros_texto: str,
    nota: Optional[str] = None,
) -> tuple[bytes, int]:
    """Libro de una hoja: título, fecha de generación y filtros arriba;
    encabezado congelado con autofiltro; números y fechas con formato.
    `columnas` = [(encabezado, ancho, tipo)], tipo: texto | monto | fecha |
    fecha_hora | entero. Devuelve (contenido, cantidad de filas)."""
    libro = Workbook()
    hoja = libro.active
    hoja.title = titulo[:31]

    hoja["A1"] = titulo
    hoja["A1"].font = Font(size=14, bold=True, color=_COLOR_TITULO)
    hoja["A2"] = (
        f"Generado el {datetime.now():%d/%m/%Y %H:%M} por "
        f"{usuario.nombre_completo or usuario.correo} · Contratos Menores AMSAC"
    )
    hoja["A2"].font = Font(size=10, color="475569")
    hoja["A3"] = f"Filtros: {filtros_texto}" if filtros_texto else "Filtros: ninguno (todos los registros)"
    hoja["A3"].font = Font(size=10, color="475569")
    if nota:
        hoja["A4"] = nota
        hoja["A4"].font = Font(size=10, bold=True, color="8A5A00")

    for indice, (encabezado, ancho, _tipo) in enumerate(columnas, 1):
        celda = hoja.cell(row=_FILA_ENCABEZADO, column=indice, value=encabezado)
        celda.font = Font(bold=True, color="0F172A")
        celda.fill = _FILL_ENCABEZADO
        celda.border = _BORDE_ENCABEZADO
        celda.alignment = Alignment(vertical="center", wrap_text=True)
        hoja.column_dimensions[get_column_letter(indice)].width = ancho

    cantidad = 0
    for fila in filas:
        cantidad += 1
        numero_fila = _FILA_ENCABEZADO + cantidad
        for indice, ((_enc, _ancho, tipo), valor) in enumerate(zip(columnas, fila), 1):
            celda = hoja.cell(row=numero_fila, column=indice, value=_valor(valor, tipo))
            # Conservar el tipo texto sin interpretar fórmulas ni alterar el dato.
            if isinstance(celda.value, str):
                celda.data_type = "s"
            if tipo in _FORMATO:
                celda.number_format = _FORMATO[tipo]
            elif tipo == "texto_largo":
                celda.alignment = Alignment(wrap_text=True, vertical="top")

    ultima_columna = get_column_letter(len(columnas))
    hoja.freeze_panes = hoja.cell(row=_FILA_ENCABEZADO + 1, column=1)
    hoja.auto_filter.ref = f"A{_FILA_ENCABEZADO}:{ultima_columna}{_FILA_ENCABEZADO + max(cantidad, 1)}"
    hoja.row_dimensions[_FILA_ENCABEZADO].height = 30
    hoja.sheet_view.zoomScale = 100
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue(), cantidad

