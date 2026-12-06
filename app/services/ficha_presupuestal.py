"""Ficha de autorización - contratación (ficha presupuestal) en PDF.

Réplica de la «FICHA DE AUTORIZACION - CONTRATACIÓN DE SERVICIOS /
Excluida de la Norma de Contr. - Certificación Presupuestal» que Logística
envía a Presupuesto tras seleccionar al proveedor: datos del proveedor,
importe, descripción, período y N° de proceso; confirmación de la
disponibilidad presupuestal (la marca Presupuesto al aprobar); cadena
presupuestal; afectación del calendario de compromisos (monto por mes);
declaración de contrato menor y firmas. Hoja carta vertical, en puntos.

El calendario va SIN IGV, como en la ficha del ERP (importe 36,939.90 con
IGV -> calendario de 31,305.00). Se toma el cronograma que Logística cargó
en Spring (WH_RequisicionCronograma); si no hay, se reparte el importe sin
IGV en partes iguales entre los meses del plazo, desde el mes de la ficha
(365 días = 12 meses). El analista puede corregirlo antes de enviar.
"""

from __future__ import annotations

import json
import logging
import math
from datetime import date, datetime
from typing import Any, Optional

import fitz  # PyMuPDF

from app.services.formato_requerimiento import LOGO, PAGE_H, PAGE_W, _Pagina

logger = logging.getLogger(__name__)

X0, X1 = 22, 590
GRIS = (0.9, 0.9, 0.9)
GRIS_TEXTO = (0.35, 0.35, 0.35)
AZUL = (0.1, 0.2, 0.55)
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto",
         "Septiembre", "Octubre", "Noviembre", "Diciembre"]

DECLARACION = (
    "Por el presente documento, los que suscriben declaran que la contratación se ha "
    "realizado en aplicación a lo dispuesto en el artículo N° 34 de la ley General de "
    "Contrataciones Publicas N° 32069, la cual la define como un Contrato Menor.\n"
    "Por lo tanto esta ha sido realizada y autorizada por los suscritos"
)


# ------------------------------------------------------------------
# Calendario de compromisos
# ------------------------------------------------------------------
IGV = 0.18


def importe_sin_igv(monto: float, igv_exonerado: bool = False) -> float:
    """Importe del calendario: sin IGV, como lo arma Spring."""
    monto = float(monto or 0)
    return round(monto if igv_exonerado else monto / (1 + IGV), 2)


def meses_del_plazo(plazo_dias: Optional[int]) -> int:
    """Meses que abarca el plazo (120 días -> 4; 365 -> 12; sin plazo -> 1)."""
    try:
        dias = int(plazo_dias or 0)
    except (TypeError, ValueError):
        dias = 0
    # Meses de 365/12 días, redondeados a un decimal antes de subir: así
    # 365 días son 12 meses (no 13, como daría contar meses de 30 días).
    return max(1, math.ceil(round(dias * 12 / 365, 1))) if dias > 0 else 1


def calendario_ajustado(calendario: dict[str, list[float]], monto: float) -> dict[str, list[float]]:
    """El cronograma del ERP, tal cual si ya suma `monto`; si no, con los
    mismos meses y proporciones llevado a `monto` (el redondeo, al último mes)."""
    total = total_calendario(calendario)
    if not calendario or total <= 0 or abs(total - monto) <= 0.01:
        return {anio: list(fila) for anio, fila in calendario.items()}
    ajustado = {anio: [round(v * monto / total, 2) for v in fila] for anio, fila in calendario.items()}
    ultimo = max((anio, i) for anio, fila in ajustado.items() for i, v in enumerate(fila) if v)
    ajustado[ultimo[0]][ultimo[1]] = round(ajustado[ultimo[0]][ultimo[1]] + monto - total_calendario(ajustado), 2)
    return ajustado


def calendario_automatico(fecha: date, plazo_dias: Optional[int], monto: float) -> dict[str, list[float]]:
    """{"2026": [ene..dic], ...}: el importe en partes iguales entre los
    meses del plazo desde el mes de `fecha`; el redondeo va al último mes."""
    n = meses_del_plazo(plazo_dias)
    cuota = round(float(monto) / n, 2)
    calendario: dict[str, list[float]] = {}
    anio, mes = fecha.year, fecha.month
    for i in range(n):
        valor = cuota if i < n - 1 else round(float(monto) - cuota * (n - 1), 2)
        fila = calendario.setdefault(str(anio), [0.0] * 12)
        fila[mes - 1] = round(fila[mes - 1] + valor, 2)
        mes += 1
        if mes > 12:
            mes, anio = 1, anio + 1
    return calendario


def calendario_sugerido(
    requisicion: Optional[str], compania: Optional[str], fecha: date,
    plazo_dias: Optional[int], monto: float,
) -> tuple[dict[str, list[float]], float, bool]:
    """(calendario, importe sin IGV, viene_del_erp): el cronograma de Spring
    llevado al importe sin IGV o, si no hay (o el ERP no responde), el
    reparto automático."""
    from app.integrations.erp import get_cronograma_requisicion

    datos: dict[str, Any] = {}
    try:
        datos = get_cronograma_requisicion(requisicion, compania) if requisicion else {}
    except Exception:
        logger.warning("Ficha: sin cronograma del ERP para %s", requisicion, exc_info=True)
    base = importe_sin_igv(monto, bool(datos.get("igv_exonerado")))
    # Un cronograma del ERP con todos los meses en 0 no sirve de guía: se
    # reparte el importe como si no hubiera cronograma.
    if total_calendario(datos.get("calendario") or {}) > 0:
        return calendario_ajustado(datos["calendario"], base), base, True
    return calendario_automatico(fecha, plazo_dias, base), base, False


def cadena_desde_cotizacion(items: list[dict[str, Any]], lineas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Agrupa la cotizacion asignada por cadena presupuestal del requerimiento."""
    importes = {int(linea["secuencia"]): round(float(linea["monto"]), 2) for linea in lineas}
    grupos: dict[tuple[str, ...], dict[str, Any]] = {}
    for item in items:
        secuencia = int(item.get("item") or 0)
        if secuencia not in importes:
            continue
        normalizado = {
            **item,
            "centro_costo": item.get("centro_costo_erp") or item.get("centro_costo"),
            "centro_costo_nombre": item.get("centro_costo_erp_nombre") or item.get("centro_costo_nombre"),
        }
        clave = tuple(str(normalizado.get(campo) or "") for campo in (
            "fuente", "centro_costo", "cuenta", "macro_proyecto", "proyecto", "clasificador"
        ))
        if clave not in grupos:
            grupos[clave] = {**normalizado, "importe": 0.0}
        grupos[clave]["importe"] = round(grupos[clave]["importe"] + importes[secuencia], 2)
    return sorted(grupos.values(), key=lambda grupo: (
        str(grupo.get("fuente") or ""), str(grupo.get("centro_costo") or "")
    ))


def ficha_desde_spring(requisicion: Optional[str], compania: Optional[str]) -> Optional[dict[str, Any]]:
    """Datos de la ficha tal como los imprime el ERP, todos de Spring: la
    cotización asignada (proveedor, importe, moneda, periodo, observaciones,
    N° de proceso, elaborado por, fecha de aprobación) y el cronograma
    (WH_RequisicionCronograma). La consulta de la cotización en SPRING solo
    devuelve requisiciones aprobadas. None si aún no tiene cotización asignada;
    si el ERP falla, lanza la excepción."""
    from app.integrations.erp import get_cotizacion_asignada, get_cronograma_requisicion

    if not requisicion:
        return None
    cotizacion = get_cotizacion_asignada(requisicion, compania)
    if not cotizacion:
        return None
    calendario = get_cronograma_requisicion(requisicion, compania).get("calendario") or {}
    if total_calendario(calendario) <= 0:  # cronograma vacío o todo en 0
        calendario = {}
    if not calendario:
        raise ValueError("SPRING no tiene un cronograma de compromisos para esta cotización.")
    cotizacion["calendario_erp"] = True
    cotizacion["calendario"] = calendario
    return cotizacion


def motivo_ficha_no_respaldada(ficha: Any, seleccion: Any, spring: Optional[dict[str, Any]]) -> Optional[str]:
    """Indica por qué una ficha pendiente no puede seguir a firma con la regla SPRING."""
    if spring is None:
        return "SPRING aún no tiene una cotización asignada a este requerimiento. La ficha anterior no puede firmarse."
    if abs(float(spring["monto"]) - float(ficha.monto or 0)) > 0.01:
        return "El monto de la ficha anterior no coincide con SPRING. Genere una nueva ficha."
    if ficha.fecha != spring.get("fecha") or ficha.plazo_dias != spring.get("plazo_dias"):
        return "La fecha o el plazo de la ficha anterior no coinciden con SPRING. Genere una nueva ficha."
    if calendario_desde_json(ficha.calendario_json) != spring.get("calendario"):
        return "El cronograma de la ficha anterior no coincide con SPRING. Genere una nueva ficha."
    return None


def importe_calendario(requisicion: Optional[str], compania: Optional[str], monto: float) -> float:
    """Importe sin IGV que debe sumar el calendario."""
    from app.integrations.erp import get_cronograma_requisicion

    try:
        exonerado = bool(get_cronograma_requisicion(requisicion, compania).get("igv_exonerado")) if requisicion else False
    except Exception as error:
        # Se asume afecto a IGV: queda en el log para revisar el importe.
        logger.warning(
            "ERP: no se pudo saber si el requerimiento %s está exonerado de IGV (%s); se asume afecto.",
            requisicion, error,
        )
        exonerado = False
    return importe_sin_igv(monto, exonerado)


def calendario_desde_json(valor: Optional[str]) -> dict[str, list[float]]:
    try:
        datos = json.loads(valor or "{}")
    except (TypeError, ValueError):
        return {}
    limpio: dict[str, list[float]] = {}
    for anio, fila in (datos or {}).items():
        if isinstance(fila, list) and len(fila) == 12:
            limpio[str(anio)] = [round(float(x or 0), 2) for x in fila]
    return dict(sorted(limpio.items()))


def total_calendario(calendario: dict[str, list[float]]) -> float:
    return round(sum(sum(fila) for fila in calendario.values()), 2)


# ------------------------------------------------------------------
# PDF
# ------------------------------------------------------------------
def _monto(valor: Any) -> str:
    try:
        return "{:,.2f}".format(float(valor or 0))
    except (TypeError, ValueError):
        return ""


def _fecha(valor: Any) -> str:
    if isinstance(valor, datetime):
        valor = valor.date()
    if isinstance(valor, date):
        return f"{valor.day:02d}-{valor.month:02d}-{valor.year}"
    return str(valor or "")


def _casilla(p: _Pagina, x: float, y: float, marcada: bool, lado: float = 11) -> None:
    p.caja(x, y, x + lado, y + lado, 0.8)
    if marcada:
        p.texto(x, y - 1, x + lado, y + lado + 2, "X", 9, True, "center")


def _codigo_nombre(codigo: Any, nombre: Any) -> str:
    return " - ".join(str(v) for v in (codigo, nombre) if v)


def construir_ficha_pdf(d: dict) -> bytes:
    """Claves de `d`: es_servicio, fecha, proveedor (razon_social, ruc),
    monto, moneda (PEN/USD), descripcion, plazo_dias, observaciones,
    numero_proceso, numero_requerimiento, cadena (lista de dict con
    clasificador, clasificador_nombre, fuente, fuente_nombre, centro_costo,
    centro_costo_nombre, cuenta, cuenta_nombre, macro_proyecto,
    macro_proyecto_nombre, proyecto,
    proyecto_nombre, importe), calendario ({año: [12]}), elaborado_por,
    aprobacion (None, o dict con aprobado, fecha, ejercicio, revisor),
    borrador."""
    moneda_txt = "Dólares" if (d.get("moneda") or "").upper() == "USD" else "Soles"
    es_servicio = d.get("es_servicio", True)
    monto = float(d.get("monto") or 0)

    doc = fitz.open()
    p = _Pagina(doc.new_page(width=PAGE_W, height=PAGE_H))

    # --- Cabecera ------------------------------------------------------
    if LOGO.exists():
        p.page.insert_image(fitz.Rect(X0 + 10, 26, X0 + 70, 86), filename=str(LOGO), keep_proportion=True)
    titulo = "FICHA DE AUTORIZACION - CONTRATACIÓN DE SERVICIOS" if es_servicio else "FICHA DE AUTORIZACION - ADQUISICIÓN DE BIENES"
    p.texto(110, 36, X1 - 10, 52, titulo, 11, True, "center")
    p.texto(110, 52, X1 - 10, 66, "Excluida de la Norma de Contr. - Certificación Presupuestal", 10, True, "center")
    if d.get("borrador"):
        p.texto(110, 68, X1 - 10, 80, "VISTA PREVIA — sin validez hasta su envío", 7, True, "center", color=(0.7, 0.1, 0.1))
    p.linea(X0, 92, X1, 92, 0.8)
    p.texto(X0 + 6, 95, X1 - 6, 106,
            "La empresa ACTIVOS MINEROS SAC, ha efectuado la adquisición y contratación de los bienes "
            "y/o servicios que se detallan a continuación:", 6.8)

    # --- Datos de la contratación -----------------------------------------
    y = 112
    etiqueta_x, dos_x, valor_x = 50, 140, 150

    def campo(etiqueta: str, valor: Any, alto: float = 12, size: float = 7, x_fin: float = 330) -> None:
        p.texto(etiqueta_x, y, dos_x, y + 11, etiqueta, 7, True)
        p.texto(dos_x, y, valor_x, y + 11, ":", 7, True)
        p.texto(valor_x, y, x_fin, y + alto, valor, size, min_size=5.5)

    campo("FECHA", _fecha(d.get("fecha")))
    p.texto(340, y, 420, y + 11, "ADQUISICIÓN", 7, True)
    _casilla(p, 425, y, not es_servicio)
    p.texto(455, y, 535, y + 11, "CONTRATACIÓN", 7, True)
    _casilla(p, 540, y, es_servicio)
    y += 14
    campo("PROVEEDOR", (d.get("proveedor") or {}).get("razon_social"), x_fin=X1 - 10)
    y += 14
    campo("RUC", (d.get("proveedor") or {}).get("ruc"), x_fin=300)
    p.texto(310, y, 370, y + 11, "IMPORTE :", 7, True)
    p.texto(370, y, 440, y + 11, _monto(monto), 7, align="right")
    p.texto(455, y, 500, y + 11, "MONEDA :", 7, True)
    p.texto(500, y, X1 - 10, y + 11, moneda_txt, 7)
    y += 14
    campo("DESCRIPCIÓN", d.get("descripcion"), alto=26, x_fin=X1 - 10)
    y += 30
    campo("PERIODO", f"{d.get('plazo_dias')}  dias" if d.get("plazo_dias") else "", x_fin=300)
    y += 14
    campo("OBSERVACIONES", d.get("observaciones"), alto=22, x_fin=400)
    p.texto(410, y, 480, y + 11, "No. Proceso :", 7, True)
    p.texto(482, y, X1 - 10, y + 11, d.get("numero_proceso"), 7)
    y += 30
    p.linea(X0, y, X1, y, 0.8)

    # --- Confirmación de la disponibilidad presupuestal -----------------------
    aprobacion = d.get("aprobacion") or {}
    y += 3
    p.texto(X0 + 6, y, X1, y + 12, "CONFIRMACION DE LA DISPONIBILIDAD PRESUPUESTAL", 7.5, True)
    y += 16
    p.texto(60, y + 1, 180, y + 12, "Proceso de contratación", 7, True)
    p.texto(185, y + 1, 195, y + 12, ":", 7, True)
    p.texto(205, y + 1, 250, y + 12, "Aprobado", 7)
    _casilla(p, 250, y - 1, bool(aprobacion.get("aprobado")), 14)
    p.texto(380, y + 1, 430, y + 12, "No Aprobado", 7)
    _casilla(p, 433, y - 1, aprobacion and not aprobacion.get("aprobado"), 14)
    y += 18
    p.texto(60, y, 180, y + 11, "Fecha", 7, True)
    p.texto(185, y, 195, y + 11, ":", 7, True)
    p.texto(205, y, 330, y + 11, _fecha(aprobacion.get("fecha")) if aprobacion else "........................................................", 7)
    y += 13
    p.texto(60, y, 180, y + 11, "Ejercicio presupuestal", 7, True)
    p.texto(185, y, 195, y + 11, ":", 7, True)
    p.texto(205, y, 330, y + 11, str(aprobacion.get("ejercicio") or "") if aprobacion else "........................................................", 7)
    y += 16

    # --- Cadena presupuestal ------------------------------------------------
    cadena = list(d.get("cadena") or [])[:4]
    p.texto(X0 + 3, y, 300, y + 11, "Cadena Presupuestal", 7, True)
    y += 12
    clasificadores = {c.get("clasificador") for c in cadena if c.get("clasificador")}
    clasif = cadena[0] if len(clasificadores) == 1 else {}
    p.texto(X0 + 3, y, 470, y + 11,
            f"Clasificación Presupuestal : {_codigo_nombre(clasif.get('clasificador'), clasif.get('clasificador_nombre')) or 'Varios'}", 6.8, True)
    p.texto(470, y, X1 - 25, y + 11, _monto(monto), 6.8, True, "right")
    y += 12
    cols = [(X0, 36, "N°"), (36, 120, "FUENTE\nFINANCIAMIENTO"), (120, 220, "CENTRO\nCOSTO"),
            (220, 330, "CUENTA\nCONTABLE"), (330, 410, "MACRO\nPROYECTO"), (410, 500, "PROYECTO"),
            (500, 555, "IMPORTE"), (555, X1, "%")]
    p.caja(X0, y, X1, y + 20, 0.5, relleno=GRIS)
    for x0, x1, rotulo in cols:
        p.texto(x0 + 1, y + 1, x1 - 1, y + 20, rotulo, 6, True, "center")
    y += 22
    for i, c in enumerate(cadena, start=1):
        importe = float(c.get("importe") or 0)
        p.texto(X0 + 2, y, 36, y + 20, str(i), 6)
        p.texto(37, y, 119, y + 20, _codigo_nombre(c.get("fuente"), c.get("fuente_nombre")), 5.8, min_size=4.8)
        p.texto(121, y, 219, y + 20, _codigo_nombre(c.get("centro_costo"), c.get("centro_costo_nombre")), 5.8, min_size=4.8)
        p.texto(221, y, 329, y + 20, _codigo_nombre(c.get("cuenta"), c.get("cuenta_nombre")), 5.8, min_size=4.8)
        p.texto(331, y, 409, y + 20, _codigo_nombre(c.get("macro_proyecto"), c.get("macro_proyecto_nombre")), 5.8, min_size=4.8)
        p.texto(411, y, 499, y + 20, _codigo_nombre(c.get("proyecto"), c.get("proyecto_nombre")), 5.8, min_size=4.8)
        p.texto(501, y, 553, y + 10, _monto(importe), 6, align="right")
        p.texto(556, y, X1 - 3, y + 10, "{:.2f}".format(importe * 100 / monto) if monto else "", 6, align="right")
        y += 22
    p.linea(X0, y, X1, y, 0.5)
    y += 3
    p.texto(X0 + 3, y, 300, y + 11, f"Nro.Requerimiento :   {d.get('numero_requerimiento') or ''}", 6.8, True)
    p.texto(400, y, 480, y + 11, "TOTAL", 6.8, True, "right")
    p.texto(480, y, 553, y + 11, _monto(monto), 6.8, True, "right")
    p.texto(556, y, X1 - 3, y + 11, "100.00", 6.8, True, "right")
    y += 14
    p.linea(X0, y, X1, y, 0.8)

    # --- Afectación del calendario de compromisos -------------------------------
    y += 3
    p.texto(X0 + 3, y, X1, y + 12, "AFECTACION DEL CALENDARIO DE COMPROMISOS", 7.5, True)
    y += 14
    calendario = d.get("calendario") or {}
    x_anio, x_ini, ancho_mes, x_total = X0 + 4, 60, 37.5, 510
    encabezado = ["AÑO"] + [m if len(m) <= 8 else m[:9] for m in MESES] + ["TOTAL"]
    p.texto(x_anio, y, x_ini, y + 10, encabezado[0], 6, align="left")
    for i, mes in enumerate(MESES):
        p.texto(x_ini + i * ancho_mes, y, x_ini + (i + 1) * ancho_mes, y + 10, mes, 5.6, align="right", min_size=4.5)
    p.texto(x_total, y, X1 - 4, y + 10, "TOTAL", 6, align="right")
    y += 11
    p.linea(X0, y, X1, y, 0.4)
    totales = [0.0] * 12
    for anio, fila in calendario.items():
        y += 2
        p.texto(x_anio, y, x_ini, y + 10, anio, 6, True)
        for i, valor in enumerate(fila):
            totales[i] += valor
            p.texto(x_ini + i * ancho_mes, y, x_ini + (i + 1) * ancho_mes, y + 10, _monto(valor), 5.6, align="right")
        p.texto(x_total, y, X1 - 4, y + 10, _monto(sum(fila)), 5.8, align="right")
        y += 10
    p.linea(X0, y + 1, X1, y + 1, 0.4)
    y += 3
    p.texto(x_anio, y, x_ini, y + 10, "TOTAL", 6, True)
    for i, valor in enumerate(totales):
        p.texto(x_ini + i * ancho_mes, y, x_ini + (i + 1) * ancho_mes, y + 10, _monto(valor), 5.6, True, "right")
    p.texto(x_total, y, X1 - 4, y + 10, _monto(sum(totales)), 5.8, True, "right")
    y += 13
    p.linea(X0, y, X1, y, 0.8)

    # --- Confirmación de presupuesto -------------------------------------------
    y += 4
    p.texto(X0 + 20, y, X1 - 10, y + 11,
            "Por la presente se confirma que existe presupuesto para la contratación descrita en el "
            "rubro anterior, en lo que corresponde al ejercicio en curso", 6.8)
    y += 54  # espacio para el sello de la firma digital de Presupuesto
    p.texto(200, y, 330, y + 11, "AREA DE PRESUPUESTO:", 7)
    p.linea(330, y + 10, 520, y + 10, 0.5)
    y += 18
    p.linea(X0, y, X1, y, 0.8)

    # --- Declaración y firmas -------------------------------------------------
    y += 4
    p.texto(X0 + 6, y, X1 - 6, y + 34, DECLARACION, 6.8)
    y += 60  # espacio para los sellos digitales, encima de las líneas de firma
    p.texto(X0 + 6, y + 12, 200, y + 24, f"San Juan de Miraflores, LIMA, {_fecha(d.get('fecha'))}", 6.8)
    for x0, x1, rotulo in ((200, 395, "ESPECIALISTA DE LOGÍSTICA"),
                           (395, X1 - 5, "JEFE DEL DEPARTAMENTO DE ADMINISTRACIÓN Y LOGÍSTICA")):
        p.linea(x0 + 15, y + 50, x1 - 15, y + 50, 0.6)
        # El cargo completo se achica para caber en una línea antes de recortarse.
        p.texto(x0, y + 52, x1, y + 64, rotulo, 7, True, "center", min_size=5)
    y += 70
    p.linea(X0, y, X1, y, 0.8)
    p.texto(X0 + 6, y + 3, X1 - 6, y + 14, f"ELABORADO POR :   {d.get('elaborado_por') or ''}", 6.8, True)
    y += 16
    p.linea(X0, y, X1, y, 0.5)
    fuentes = list(dict.fromkeys(
        ", ".join(v for v in (fila.get("fuente"), fila.get("fuente_nombre")) if v)
        for fila in cadena
    ))
    pie = ", ".join(fuentes)
    p.texto(X0, y + 3, X1, y + 18, pie, 10, True, "center", color=AZUL)
    p.caja(X0, 20, X1, y + 22, 0.8)  # marco hasta el final del contenido

    contenido = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return contenido
