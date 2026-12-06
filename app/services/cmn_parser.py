"""Lector del Excel del Cuadro Multianual de Necesidades (Anexo N.° 02).

El Anexo N.° 02 no tiene una plantilla única entre entidades, así que el
mapeo de columnas es por coincidencia de encabezado (normalizado, sin
tildes) en vez de por posición fija: detecta la fila de encabezados dentro
de las primeras filas de la hoja y empareja cada columna conocida
(Código FF, Fuente de financiamiento, Proyecto, Centro gestor, Área
usuaria, Clasificador y descripción, Plan estratégico, Descripción,
Importe) por las palabras clave que la identifican.
"""

import logging
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, BinaryIO, Optional, Union

from openpyxl import load_workbook

logger = logging.getLogger(__name__)

_MAX_FILAS_ENCABEZADO = 20
_MAX_FILAS_VACIAS_SEGUIDAS = 30
# Filas de totales dentro de la tabla ("TOTAL", "TOTAL GENERAL",
# "SUBTOTAL ..."): no son necesidades y su importe ya está en los ítems.
_FILA_TOTAL = re.compile(r"^(SUB[ -]?)?TOTAL(ES)?\b")


def _normalizar(texto: Any) -> str:
    """Mayúsculas, sin tildes y espacios colapsados, para comparar encabezados."""
    texto = str(texto or "")
    texto = unicodedata.normalize("NFD", texto)
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    texto = re.sub(r"\s+", " ", texto).strip().upper()
    return texto


def _identificar_columna(encabezado: str, ya_usados: set[str]) -> Optional[str]:
    """Empareja un encabezado normalizado con un campo canónico, en orden de
    especificidad (los patrones más específicos van primero para no
    confundir, por ejemplo, "CODIGO PROYECTO" con "CODIGO CG")."""
    tokens = encabezado.split()

    candidatos = [
        ("codigo_proyecto", lambda h, t: "CODIGO" in h and "PROYECTO" in h),
        ("proyecto", lambda h, t: "PROYECTO" in h and "CODIGO" not in h),
        ("codigo_centro_gestor", lambda h, t: "CODIGO" in h and "CG" in t),
        ("centro_gestor", lambda h, t: "CENTRO" in h and "GESTOR" in h and "CODIGO" not in h),
        ("codigo_area_usuaria", lambda h, t: "CODIGO" in h and "AREA" in h),
        ("area_usuaria", lambda h, t: "AREA" in h and "USUARIA" in h and "CODIGO" not in h),
        ("codigo_ff", lambda h, t: "CODIGO" in h and "FF" in t),
        ("fuente_financiamiento", lambda h, t: "FUENTE" in h and "FINANCIA" in h),
        ("clasificador_gasto", lambda h, t: "CLASIFICADOR" in h),
        ("plan_estrategico", lambda h, t: "PLAN" in h and "ESTRATEG" in h),
        ("importe", lambda h, t: "IMPORTE" in h or "MONTO" in h or "VALOR ESTIMADO" in h),
        ("descripcion", lambda h, t: "DESCRIPCION" in h and "CLASIFICADOR" not in h),
    ]

    for campo, coincide in candidatos:
        if campo in ya_usados:
            continue
        if coincide(encabezado, tokens):
            return campo
    return None


@dataclass
class CuadroNecesidadesParseado:
    periodo: Optional[int]
    entidad: Optional[str]
    items: list[dict[str, Any]] = field(default_factory=list)
    monto_total: float = 0.0
    # Hoja de la que se leyó el cuadro y hojas que no se usaron (con el
    # motivo), para la vista previa antes de reemplazar el cuadro vigente.
    hoja: Optional[str] = None
    hojas_ignoradas: list[dict[str, str]] = field(default_factory=list)
    # Avisos por fila del Excel ({"fila": n.° de fila, "mensaje": ...}):
    # importes ilegibles que se toman como 0, filas sin descripción
    # omitidas, etc. No impiden registrar el cuadro.
    advertencias: list[dict[str, Any]] = field(default_factory=list)

    @property
    def cantidad_items(self) -> int:
        return len(self.items)


# Columnas que reconoce el lector, en el orden de la plantilla descargable
# (ver `app.routes.cmn.plantilla`). Cada encabezado cumple el patrón de su
# campo en `_identificar_columna`.
COLUMNAS_PLANTILLA = [
    ("codigo_ff", "Código FF"),
    ("fuente_financiamiento", "Fuente de financiamiento"),
    ("codigo_proyecto", "Código proyecto"),
    ("proyecto", "Proyecto"),
    ("codigo_centro_gestor", "Código CG"),
    ("centro_gestor", "Centro gestor"),
    ("codigo_area_usuaria", "Código área usuaria"),
    ("area_usuaria", "Área usuaria"),
    ("clasificador_gasto", "Clasificador y descripción del gasto"),
    ("plan_estrategico", "Plan estratégico"),
    ("descripcion", "Descripción de la necesidad"),
    ("importe", "Importe (S/)"),
]


def _parsear_importe(valor: Any) -> tuple[float, bool]:
    """Devuelve (importe, legible). Un importe vacío es 0 legible; un texto
    que no es número también se toma como 0, pero `legible` es False para
    advertirlo en la vista previa."""
    if valor is None:
        return 0.0, True
    if isinstance(valor, bool):
        return 0.0, False
    if isinstance(valor, (int, float)):
        return float(valor), True
    texto = str(valor).strip()
    if not texto or texto in {"-", "--"}:
        return 0.0, True
    texto = texto.replace("S/", "").replace("S /", "").strip()
    texto = texto.replace(",", "")
    try:
        return float(texto), True
    except ValueError:
        return 0.0, False


def _valor_celda(valor: Any) -> Optional[str]:
    if valor is None:
        return None
    texto = str(valor).strip()
    return texto or None


def _unmerge_con_valores(hoja) -> None:
    """Reemplaza cada rango combinado por su valor repetido en todas sus
    celdas, para no perder datos que en el Excel solo están en la celda
    superior izquierda del rango (encabezados agrupados, áreas repetidas, etc.)."""
    rangos = list(hoja.merged_cells.ranges)
    for rango in rangos:
        valor = hoja.cell(row=rango.min_row, column=rango.min_col).value
        hoja.unmerge_cells(str(rango))
        for fila in range(rango.min_row, rango.max_row + 1):
            for columna in range(rango.min_col, rango.max_col + 1):
                hoja.cell(row=fila, column=columna).value = valor


def _buscar_encabezado(hoja) -> Optional[tuple[int, dict[int, str]]]:
    """Busca la fila de encabezados entre las primeras filas de la hoja.

    Devuelve (número de fila, {índice de columna: campo canónico}) o None
    si no se reconoce ninguna fila como encabezado válido.
    """
    max_fila = min(hoja.max_row, _MAX_FILAS_ENCABEZADO)
    mejor: Optional[tuple[int, dict[int, str]]] = None

    for fila in range(1, max_fila + 1):
        mapeo: dict[int, str] = {}
        usados: set[str] = set()
        for columna in range(1, hoja.max_column + 1):
            encabezado = _normalizar(hoja.cell(row=fila, column=columna).value)
            if not encabezado:
                continue
            campo = _identificar_columna(encabezado, usados)
            if campo:
                mapeo[columna] = campo
                usados.add(campo)

        # Una fila de encabezados real debe tener, al menos, la descripción
        # y el importe (las dos columnas indispensables para armar un ítem).
        if "descripcion" in mapeo.values() and "importe" in mapeo.values():
            if mejor is None or len(mapeo) > len(mejor[1]):
                mejor = (fila, mapeo)

    return mejor


def _buscar_periodo_y_entidad(hoja, fila_encabezado: int) -> tuple[Optional[int], Optional[str]]:
    """Busca 'PERIODO' y 'ENTIDAD' en las filas de título, antes del encabezado."""
    periodo: Optional[int] = None
    entidad: Optional[str] = None

    for fila in range(1, fila_encabezado):
        valores = [
            _valor_celda(hoja.cell(row=fila, column=columna).value)
            for columna in range(1, hoja.max_column + 1)
        ]
        for i, valor in enumerate(valores):
            if not valor:
                continue
            normalizado = _normalizar(valor)
            if periodo is None and "PERIODO" in normalizado:
                match = re.search(r"\b(20\d{2})\b", valor)
                if match:
                    periodo = int(match.group(1))
                elif i + 1 < len(valores) and valores[i + 1]:
                    match = re.search(r"\b(20\d{2})\b", valores[i + 1])
                    if match:
                        periodo = int(match.group(1))
            if entidad is None and normalizado.startswith("ENTIDAD"):
                resto = valor.split(":", 1)
                if len(resto) == 2 and resto[1].strip():
                    entidad = resto[1].strip()
                elif i + 1 < len(valores) and valores[i + 1]:
                    entidad = valores[i + 1]

    return periodo, entidad


def parsear_cmn(archivo: Union[str, BinaryIO]) -> CuadroNecesidadesParseado:
    """Lee el Excel del Cuadro Multianual de Necesidades y devuelve sus
    ítems ya estructurados.

    Lanza ValueError si el archivo no es un Excel válido o no se reconoce
    ninguna fila de encabezados en ninguna de sus hojas.
    """
    try:
        libro = load_workbook(archivo, data_only=True, read_only=False)
    except Exception:
        # El detalle técnico (zipfile, XML...) va al log, no al usuario.
        logger.exception("No se pudo abrir el Excel del CMN")
        raise ValueError(
            "No se pudo abrir el archivo como Excel. Verifique que sea un .xlsx o "
            ".xlsm que abra sin errores en Excel (no protegido con contraseña) y "
            "vuelva a intentarlo."
        ) from None

    hojas_ignoradas: list[dict[str, str]] = []
    for posicion, hoja in enumerate(libro.worksheets):
        if hoja.max_row < 2:
            hojas_ignoradas.append({"hoja": hoja.title, "motivo": "Está vacía."})
            continue

        _unmerge_con_valores(hoja)
        encontrado = _buscar_encabezado(hoja)
        if not encontrado:
            hojas_ignoradas.append({
                "hoja": hoja.title,
                "motivo": "No tiene una fila de encabezados con descripción e importe.",
            })
            continue

        fila_encabezado, mapeo_columnas = encontrado
        periodo, entidad = _buscar_periodo_y_entidad(hoja, fila_encabezado)

        items: list[dict[str, Any]] = []
        advertencias: list[dict[str, Any]] = []
        filas_vacias_seguidas = 0
        anio_desde_importe: Optional[int] = None

        for columna, campo in mapeo_columnas.items():
            if campo == "importe":
                texto_encabezado = _valor_celda(hoja.cell(row=fila_encabezado, column=columna).value) or ""
                match = re.search(r"\b(20\d{2})\b", texto_encabezado)
                if match:
                    anio_desde_importe = int(match.group(1))

        for fila in range(fila_encabezado + 1, hoja.max_row + 1):
            valores_fila = {
                campo: hoja.cell(row=fila, column=columna).value
                for columna, campo in mapeo_columnas.items()
            }

            descripcion = _valor_celda(valores_fila.get("descripcion"))
            if not descripcion:
                filas_vacias_seguidas += 1
                if filas_vacias_seguidas >= _MAX_FILAS_VACIAS_SEGUIDAS:
                    break
                # Una fila totalmente vacía no se advierte; una con datos
                # pero sin descripción sí (p. ej. un importe suelto).
                otros = [
                    _valor_celda(v) for c, v in valores_fila.items() if c != "descripcion"
                ]
                if any(otros):
                    advertencias.append({
                        "fila": fila,
                        "mensaje": "Tiene datos pero no descripción de la necesidad: se omitió "
                                   "(su importe no suma al total).",
                    })
                continue
            if _FILA_TOTAL.match(_normalizar(descripcion)):
                advertencias.append({
                    "fila": fila,
                    "mensaje": f"Fila de totales («{descripcion[:60]}»): se omitió para no sumarla dos veces.",
                })
                continue
            filas_vacias_seguidas = 0

            importe, legible = _parsear_importe(valores_fila.get("importe"))
            if not legible:
                advertencias.append({
                    "fila": fila,
                    "mensaje": f"Importe ilegible («{str(valores_fila.get('importe'))[:40]}»): "
                               "se tomará como S/ 0.00.",
                })
            elif _valor_celda(valores_fila.get("importe")) is None:
                advertencias.append({
                    "fila": fila,
                    "mensaje": "Sin importe: se tomará como S/ 0.00.",
                })

            item = {
                "codigo_ff": _valor_celda(valores_fila.get("codigo_ff")),
                "fuente_financiamiento": _valor_celda(valores_fila.get("fuente_financiamiento")),
                "codigo_proyecto": _valor_celda(valores_fila.get("codigo_proyecto")),
                "proyecto": _valor_celda(valores_fila.get("proyecto")),
                "codigo_centro_gestor": _valor_celda(valores_fila.get("codigo_centro_gestor")),
                "centro_gestor": _valor_celda(valores_fila.get("centro_gestor")),
                "codigo_area_usuaria": _valor_celda(valores_fila.get("codigo_area_usuaria")),
                "area_usuaria": _valor_celda(valores_fila.get("area_usuaria")),
                "clasificador_gasto": _valor_celda(valores_fila.get("clasificador_gasto")),
                "plan_estrategico": _valor_celda(valores_fila.get("plan_estrategico")),
                "descripcion": descripcion,
                "importe": importe,
            }
            items.append(item)

        if not items:
            hojas_ignoradas.append({
                "hoja": hoja.title,
                "motivo": "Tiene encabezados pero ninguna fila con descripción.",
            })
            continue

        # Solo se lee la primera hoja con el cuadro; las siguientes se avisan.
        hojas_ignoradas.extend(
            {"hoja": otra.title, "motivo": f"No se leyó: el cuadro se tomó de la hoja «{hoja.title}»."}
            for otra in libro.worksheets[posicion + 1:]
        )
        return CuadroNecesidadesParseado(
            periodo=periodo or anio_desde_importe,
            entidad=entidad,
            items=items,
            monto_total=round(sum(item["importe"] for item in items), 2),
            hoja=hoja.title,
            hojas_ignoradas=hojas_ignoradas,
            advertencias=advertencias,
        )

    raise ValueError(
        "No se reconoció ninguna tabla de Cuadro de Necesidades en el Excel "
        "(se esperaba, al menos, una columna de descripción y una de importe)."
    )
