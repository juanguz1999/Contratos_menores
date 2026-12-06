"""Orden de Servicio / Orden de Compra en PDF, con el formato de AMSAC.

Réplica de la "ORDEN DE SERVICIO N° AAAA-NNNN" que emite Logística: logo,
fecha y N° de solicitud (requisición); datos del proveedor, concepto,
solicitante y finalidad; datos de facturación de AMSAC; detalle
(código, cantidad, unidad, descripción, precio unitario y total); importe en
letras; forma de pago y plazo; recuadros para la firma digital del
especialista (analista), del Jefe del Departamento de Administración y
Logística y del Gerente de Administración y Finanzas, y la recepción del
proveedor; notas legales; distribución, afectación
presupuestal y quién la elaboró. Hoja carta vertical, medidas en puntos.

Reutiliza el dibujo de texto/recuadros del Formato de Requerimiento.
"""

from datetime import date, datetime
from typing import Any, Optional

import fitz  # PyMuPDF

from app.services.formato_requerimiento import LOGO, PAGE_H, PAGE_W, _Pagina

X0, X1 = 22, 590
GRIS = (0.9, 0.9, 0.9)
GRIS_TEXTO = (0.35, 0.35, 0.35)
MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]

# Datos fijos de facturación de AMSAC (como en la orden impresa).
AMSAC = {
    "razon_social": "ACTIVOS MINEROS SAC",
    "ruc": "20103030791",
    "telefono": "2049000",
    "direccion": "Calle Domingo Elías 150 - Miraflores",
    "distrito": "Miraflores",
}

NOTAS_LEGALES = (
    "Esta orden es nula sin las firmas reglamentarias o autorizadas.\n"
    "Para el pago del comprobante deberá adjuntarse una copia de la presente orden.\n"
    "Mediante resolución de superintendencia N° 219-2010/SUNAT Activos Mineros SAC ha sido "
    "designado para seguir el procedimiento para el cumplimiento tributario de los proveedores "
    "de las entidades del Estado a que se refiere el Decreto Legislativo N° 931.\n"
    "El contratista (proveedor) deberá cumplir con las obligaciones que le correspondan bajo "
    "sanción de quedar inhabilitado para contratar con el estado en caso de incumplimiento. "
    "Capítulo III \"Incumplimiento de Contrato\", Reglamento de la Ley de Contrataciones, "
    "aprobado mediante D.S 350-2015-EF."
)

# Recuadros de firma digital, en el orden en que firman (ver
# app/services/firma_orden.py), con el nombre exacto de cada cargo.
FIRMANTES_ORDEN = (
    "ESPECIALISTA DE LOGÍSTICA",
    "JEFE DEL DEPARTAMENTO DE\nADMINISTRACIÓN Y LOGÍSTICA",
    "GERENTE DE ADMINISTRACIÓN\nY FINANZAS",
)

TITULOS = {
    "ORDEN_DE_SERVICIO": "ORDEN DE SERVICIO",
    "ORDEN_DE_COMPRA": "ORDEN DE COMPRA",
}

# ------------------------------------------------------------------
# Importe en letras: "TREINTA MIL Y 00/100 SOLES"
# ------------------------------------------------------------------
_UNIDADES = ["", "UNO", "DOS", "TRES", "CUATRO", "CINCO", "SEIS", "SIETE", "OCHO", "NUEVE",
             "DIEZ", "ONCE", "DOCE", "TRECE", "CATORCE", "QUINCE", "DIECISÉIS", "DIECISIETE",
             "DIECIOCHO", "DIECINUEVE", "VEINTE", "VEINTIUNO", "VEINTIDÓS", "VEINTITRÉS",
             "VEINTICUATRO", "VEINTICINCO", "VEINTISÉIS", "VEINTISIETE", "VEINTIOCHO", "VEINTINUEVE"]
_DECENAS = ["", "", "", "TREINTA", "CUARENTA", "CINCUENTA", "SESENTA", "SETENTA", "OCHENTA", "NOVENTA"]
_CENTENAS = ["", "CIENTO", "DOSCIENTOS", "TRESCIENTOS", "CUATROCIENTOS", "QUINIENTOS",
             "SEISCIENTOS", "SETECIENTOS", "OCHOCIENTOS", "NOVECIENTOS"]


def _hasta_999(n: int) -> str:
    if n == 0:
        return ""
    if n == 100:
        return "CIEN"
    c, resto = divmod(n, 100)
    partes = [_CENTENAS[c]] if c else []
    if resto < 30:
        partes.append(_UNIDADES[resto])
    else:
        d, u = divmod(resto, 10)
        partes.append(_DECENAS[d] + (f" Y {_UNIDADES[u]}" if u else ""))
    return " ".join(p for p in partes if p)


def _entero_en_letras(n: int) -> str:
    if n == 0:
        return "CERO"
    millones, resto = divmod(n, 1_000_000)
    miles, unidades = divmod(resto, 1000)
    partes = []
    if millones:
        partes.append("UN MILLÓN" if millones == 1 else f"{_entero_en_letras(millones)} MILLONES")
    if miles:
        partes.append("MIL" if miles == 1 else f"{_hasta_999(miles)} MIL")
    if unidades:
        partes.append(_hasta_999(unidades))
    texto = " ".join(partes)
    # "VEINTIUNO MIL" -> "VEINTIÚN MIL"; "UNO MILLONES" no ocurre (se trata arriba).
    return texto.replace("VEINTIUNO MIL", "VEINTIÚN MIL").replace("UNO MIL", "UN MIL")


def monto_en_letras(valor: Any, moneda: Optional[str]) -> str:
    """'TREINTA MIL Y 00/100 SOLES' (o DÓLARES AMERICANOS)."""
    try:
        centimos_totales = round(float(valor or 0) * 100)
    except (TypeError, ValueError):
        return ""
    entero, centimos = divmod(centimos_totales, 100)
    nombre = "DÓLARES AMERICANOS" if (moneda or "").upper() == "USD" else "SOLES"
    return f"{_entero_en_letras(entero)} Y {centimos:02d}/100 {nombre}"


def _monto(valor: Any) -> str:
    try:
        return "{:,.2f}".format(float(valor or 0))
    except (TypeError, ValueError):
        return ""


def _fecha(valor: Any) -> str:
    """'06 - Ene - 2026', como en la orden impresa."""
    if isinstance(valor, datetime):
        valor = valor.date()
    if isinstance(valor, date):
        return f"{valor.day:02d} - {MESES[valor.month - 1]} - {valor.year}"
    return str(valor or "")


def _fila(p: _Pagina, y: float, alto: float, etiqueta: str, valor: Any,
          x_valor: float = 112, x_fin: float = X1, bold: bool = False, size: float = 7) -> None:
    p.caja(X0, y, x_fin, y + alto, 0.5)
    p.linea(x_valor - 4, y, x_valor - 4, y + alto, 0.5)
    p.texto(X0 + 3, y + 2, x_valor - 6, y + alto - 1, etiqueta, 6.5, True)
    p.texto(x_valor, y + 2, x_fin - 3, y + alto - 1, valor, size, bold, min_size=5)


def construir_orden_pdf(d: dict) -> bytes:
    """Genera el PDF de la orden a partir de los datos reunidos por la app.

    Claves de `d`: tipo_orden, numero, fecha, numero_solicitud, proveedor
    (razon_social, ruc, direccion, telefono, correo), concepto, solicitado_por,
    finalidad, items (codigo, cantidad, unidad, descripcion, precio_unitario,
    total), monto, moneda (PEN/USD), plazo, forma_pago, proceso_ref, notas,
    documento_tecnico (TDR/EETT), afectacion (fuente, cuenta, centro_costo,
    proyecto, clasificador, total), elaborado_por, borrador (bool).
    """
    if d.get("spring_source") and d.get("tipo_orden") == "ORDEN_DE_SERVICIO":
        return _construir_orden_servicio_spring(d)
    moneda = (d.get("moneda") or "PEN").upper()
    simbolo = "US$" if moneda == "USD" else "S/"
    titulo = TITULOS.get(d.get("tipo_orden"), "ORDEN DE SERVICIO")
    proveedor = d.get("proveedor") or {}

    doc = fitz.open()
    p = _Pagina(doc.new_page(width=PAGE_W, height=PAGE_H))

    # --- Cabecera -----------------------------------------------------
    if LOGO.exists():
        p.page.insert_image(fitz.Rect(X0 + 6, 22, X0 + 76, 92), filename=str(LOGO), keep_proportion=True)
    # Ojo: el recuadro de cada texto debe medir ~1.5 veces el tamaño de
    # letra; si no, PyMuPDF no lo escribe.
    p.texto(130, 32, 470, 56, titulo, 15, True, "center")
    p.texto(130, 54, 470, 76, f"N° {d.get('numero') or '—'}", 13, True, "center")
    # Recuadros de fecha y N° de solicitud.
    for y, etiqueta, valor in ((22, "FECHA", _fecha(d.get("fecha"))),
                               (56, "N° SOLICITUD", d.get("numero_solicitud"))):
        p.caja(480, y, X1, y + 28, 0.6)
        p.linea(480, y + 12, X1, y + 12, 0.5)
        p.texto(480, y + 2, X1, y + 12, etiqueta, 6.5, align="center")
        p.texto(480, y + 14, X1, y + 27, valor, 7.5, align="center")
    if d.get("borrador"):
        p.texto(150, 78, 450, 90, "VISTA PREVIA — sin validez hasta su registro", 7, True, "center", color=(0.7, 0.1, 0.1))

    # --- Proveedor y contratación --------------------------------------
    y = 98
    _fila(p, y, 13, "SEÑOR(ES):", proveedor.get("razon_social"), x_fin=470, bold=True)
    p.caja(470, y, X1, y + 13, 0.5)
    p.texto(473, y + 2, X1 - 3, y + 12, f"RUC : {proveedor.get('ruc') or ''}", 7)
    y += 13
    _fila(p, y, 13, "DIRECCIÓN:", proveedor.get("direccion"), x_fin=470, size=6.5)
    p.caja(470, y, X1, y + 13, 0.5)
    p.texto(473, y + 2, X1 - 3, y + 12, f"TEL. : {proveedor.get('telefono') or ''}", 7)
    y += 13
    _fila(p, y, 13, "C. ELECTRÓNICO:", proveedor.get("correo"))
    y += 13
    _fila(p, y, 24, "CONCEPTO:", d.get("concepto"))
    y += 30
    _fila(p, y, 13, "SOLICITADO POR:", d.get("solicitado_por"))
    y += 19
    _fila(p, y, 30, "FINALIDAD:", d.get("finalidad"), size=6.5)
    y += 36

    # --- Facturación a nombre de AMSAC ---------------------------------
    p.caja(X0, y, X1, y + 26, 0.5)
    p.linea(X0, y + 13, X1, y + 13, 0.4)
    p.texto(X0 + 3, y + 2, 300, y + 12, f"FACTURAR A NOMBRE DE : {AMSAC['razon_social']}", 7, True)
    p.texto(300, y + 2, 450, y + 12, f"RUC : {AMSAC['ruc']}", 7)
    p.texto(470, y + 2, X1 - 3, y + 12, f"Teléfono {AMSAC['telefono']}", 7)
    p.texto(X0 + 3, y + 15, 300, y + 25, f"DIRECCIÓN:  {AMSAC['direccion']}", 7)
    p.texto(300, y + 15, 450, y + 25, AMSAC["distrito"], 7)
    y += 32

    # --- Detalle --------------------------------------------------------
    cols = [(X0, 70, "CÓDIGO", "center"), (70, 100, "CANT.", "center"), (100, 128, "UND", "center"),
            (128, 470, "DESCRIPCIÓN", "center"), (470, 530, f"P.UNIT {simbolo}", "right"),
            (530, X1, f"TOTAL {simbolo}", "right")]
    y_tabla = y
    alto_cuerpo = 128
    p.caja(X0, y, X1, y + 12, 0.5, relleno=GRIS)
    for x0, x1, rotulo, alin in cols:
        p.texto(x0 + 2, y + 2, x1 - 3, y + 11, rotulo, 6.5, True, alin)
    y += 12
    items = list(d.get("items") or [])[:8]
    for it in items:
        p.texto(X0 + 2, y + 2, 68, y + 11, it.get("codigo"), 6.5, align="center")
        p.texto(72, y + 2, 98, y + 11, "{:.2f}".format(float(it.get("cantidad") or 0)), 6.5, align="center")
        p.texto(102, y + 2, 126, y + 11, it.get("unidad"), 6.5, align="center")
        p.texto(131, y + 2, 467, y + 11, it.get("descripcion"), 6.5, min_size=5.5)
        p.texto(472, y + 2, 527, y + 11, _monto(it.get("precio_unitario")), 6.5, align="right")
        p.texto(532, y + 2, X1 - 3, y + 11, _monto(it.get("total")), 6.5, align="right")
        y += 11
    # Documentos que forman parte de la orden.
    tecnico = "Especificaciones Técnicas" if d.get("documento_tecnico") == "EETT" else "Términos de Referencia"
    p.texto(140, y + 8, 467, y + 40,
            "Forman parte de la presente orden:\n"
            f"- Requerimiento y {tecnico}.\n"
            "- Propuesta del Contratista.", 6, color=GRIS_TEXTO)
    y_fin = y_tabla + 12 + alto_cuerpo
    subtotal = sum(float(it.get("total") or 0) for it in items)
    impuesto = round(float(d.get("monto") or 0) - subtotal, 2)
    if impuesto > 0.01 and len(items) <= 6:
        p.texto(420, y_fin - 24, 527, y_fin - 14, "SUBTOTAL", 6.5, True, "right")
        p.texto(532, y_fin - 24, X1 - 3, y_fin - 14, _monto(subtotal), 6.5, align="right")
        p.texto(420, y_fin - 12, 527, y_fin - 2, "IGV", 6.5, True, "right")
        p.texto(532, y_fin - 12, X1 - 3, y_fin - 2, _monto(impuesto), 6.5, align="right")
    p.caja(X0, y_tabla, X1, y_fin, 0.5)
    for x in (70, 100, 128, 470, 530):
        p.linea(x, y_tabla, x, y_fin, 0.4)
    y = y_fin

    # --- Importe en letras y total ---------------------------------------
    p.caja(X0, y, X1, y + 16, 0.5)
    p.linea(470, y, 470, y + 16, 0.4)
    p.linea(530, y, 530, y + 16, 0.4)
    p.texto(X0 + 3, y + 3, 466, y + 15, f"SON: {monto_en_letras(d.get('monto'), moneda)}", 7, True, min_size=5.5)
    p.texto(472, y + 3, 527, y + 15, "TOTAL", 7, True, "right")
    p.texto(532, y + 3, X1 - 3, y + 16, _monto(d.get("monto")), 7.5, True, "right")
    y += 24

    # --- Condiciones y recepción del proveedor -----------------------------
    condiciones = [
        ("Forma de Pago", d.get("forma_pago") or "ABONO EN CUENTA - CCI"),
        ("Plazo de Entrega", d.get("plazo")),
        ("Proceso Ref.", d.get("proceso_ref")),
        ("Notas", d.get("notas")),
    ]
    for i, (etiqueta, valor) in enumerate(condiciones):
        yy = y + i * 12
        p.texto(X0 + 3, yy, 92, yy + 10, etiqueta, 6.5)
        p.texto(92, yy, 340, yy + 10, f": {valor or ''}", 6.5, min_size=5.5)
    p.linea(400, y + 34, 560, y + 34, 0.6)
    p.texto(400, y + 37, 560, y + 46, proveedor.get("razon_social"), 6.5, align="center", min_size=5)
    p.texto(400, y + 47, 560, y + 56, "Recepcionado: ____/____/______", 6.5, align="center")
    y += 64

    # --- Firmas (firma digital, en el orden en que firman) -----------------------
    ancho = (X1 - X0) / len(FIRMANTES_ORDEN)
    p.caja(X0, y, X1, y + 92, 0.6)
    p.linea(X0, y + 26, X1, y + 26, 0.5)
    for i, rotulo in enumerate(FIRMANTES_ORDEN):
        xa, xb = X0 + i * ancho, X0 + (i + 1) * ancho
        if i:
            p.linea(xa, y, xa, y + 92, 0.5)
        p.texto(xa, y + 2, xb, y + 26, rotulo, 7, align="center", min_size=5.5)
        p.texto(xa, y + 76, xb, y + 90, "Firma digital", 6, align="center", color=GRIS_TEXTO)
    y += 98

    # --- Notas legales ----------------------------------------------------------
    p.caja(X0, y, X1, y + 50, 0.5)
    p.linea(60, y, 60, y + 50, 0.4)
    p.texto(X0 + 3, y + 20, 58, y + 32, "NOTA :", 6.5, True)
    p.texto(63, y + 2, X1 - 3, y + 49, NOTAS_LEGALES, 5.3, min_size=4.5)
    y += 56

    # --- Distribución y afectación presupuestal --------------------------------
    p.caja(X0, y, 230, y + 44, 0.5)
    p.linea(X0, y + 13, 230, y + 13, 0.4)
    p.texto(X0, y + 2, 230, y + 14, "DISTRIBUCIÓN", 6.5, True, "center")
    p.texto(X0 + 4, y + 15, 228, y + 44,
            "ORIGINAL Proveedor\nCOPIA 1 Contab/Tesorería\nCOPIA 2 Esp. Contratación", 6)
    af = d.get("afectacion") or {}
    p.caja(300, y, X1, y + 26, 0.5)
    p.linea(300, y + 13, X1, y + 13, 0.4)
    p.texto(300, y + 2, X1, y + 14, "AFECTACIÓN PRESUPUESTAL", 6, True, "center")
    partes = [af.get("fuente"), af.get("cuenta"), af.get("centro_costo"), af.get("proyecto"),
              af.get("clasificador")]
    p.texto(303, y + 15, 525, y + 26, "   ".join(str(x) for x in partes if x), 5.8, min_size=4.5)
    p.texto(525, y + 15, X1 - 3, y + 26, _monto(af.get("total") if af.get("total") is not None else d.get("monto")), 5.8, align="right")
    y += 50

    p.caja(X0, y, X1, y + 13, 0.5)
    p.texto(X0 + 3, y + 3, X1 - 3, y + 12, f"ELABORADO POR : {d.get('elaborado_por') or ''}", 6.5)

    contenido = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return contenido


def _construir_orden_servicio_spring(d: dict) -> bytes:
    """Distribución de la orden de servicio impresa por SPRING."""
    doc = fitz.open()
    p = _Pagina(doc.new_page(width=PAGE_W, height=PAGE_H))
    x0, x1 = 25, 590
    proveedor = d.get("proveedor") or {}
    numero = str(d.get("numero") or "")
    numero_visible = f"{numero[:4]}-{numero[-4:]}" if len(numero) >= 8 else numero

    if LOGO.exists():
        p.page.insert_image(fitz.Rect(43, 31, 103, 91), filename=str(LOGO), keep_proportion=True)
    p.texto(190, 38, 475, 60, "ORDEN DE SERVICIO", 14, True, "center")
    p.texto(190, 58, 475, 80, f"N° {numero_visible}", 13, True, "center")
    for y, etiqueta, valor in ((30, "FECHA", _fecha(d.get("fecha"))),
                               (58, "N° SOLICITUD", d.get("numero_solicitud"))):
        p.caja(510, y, x1, y + 26, 0.5)
        p.linea(510, y + 11, x1, y + 11, 0.5)
        p.texto(512, y + 1, 588, y + 11, etiqueta, 7, align="center")
        p.texto(512, y + 13, 588, y + 25, valor, 7.5, align="center")

    def fila(y: float, h: float, label: str, value: Any, value_x: float = 87) -> None:
        p.caja(x0, y, x1, y + h, 0.5)
        p.linea(value_x, y, value_x, y + h, 0.5)
        p.texto(x0 + 4, y + 2, value_x - 3, y + h - 1, label, 5.8, min_size=4.2)
        p.texto(value_x + 5, y + 2, x1 - 4, y + h - 1, value, 7, min_size=5.5)

    fila(102, 13, "SEÑOR(ES):", proveedor.get("razon_social"))
    p.linea(505, 102, 505, 115, 0.5)
    p.texto(509, 104, 588, 114, f"RUC: {proveedor.get('ruc') or ''}", 6.5)
    fila(115, 13, "DIRECCIÓN:", proveedor.get("direccion"))
    p.linea(505, 115, 505, 128, 0.5)
    p.texto(509, 117, 588, 127, f"TEL.: {proveedor.get('telefono') or ''}", 6.5)
    fila(128, 13, "C. ELECTRÓNICO:", proveedor.get("correo"))
    fila(141, 30, "CONCEPTO:", d.get("concepto"))
    fila(171, 14, "SOLICITADO POR:", d.get("solicitado_por"))
    fila(185, 29, "FINALIDAD:", d.get("finalidad"))

    p.caja(x0, 214, x1, 240, 0.5)
    for x_factura in (355, 477):
        p.linea(x_factura, 214, x_factura, 240, 0.5)
    p.texto(29, 216, 340, 226, f"FACTURAR A NOMBRE DE:  {AMSAC['razon_social']}", 7)
    p.texto(365, 216, 475, 226, f"RUC: {AMSAC['ruc']}", 7)
    p.texto(480, 216, 588, 226, f"Teléfono {AMSAC['telefono']}", 7)
    p.texto(29, 228, 340, 239, f"DIRECCIÓN: {AMSAC['direccion']}", 7)
    p.texto(365, 228, 475, 239, AMSAC["distrito"], 7)

    columnas = (25, 86, 122, 151, 474, 533, 590)
    etiquetas = ("CÓDIGO", "CANT.", "UND", "DESCRIPCIÓN", "P.UNIT S/.", "TOTAL S/.")
    p.caja(x0, 240, x1, 256, 0.5)
    for x_columna in columnas[1:-1]:
        p.linea(x_columna, 240, x_columna, 256, 0.5)
    for i, etiqueta in enumerate(etiquetas):
        p.texto(columnas[i] + 2, 243, columnas[i + 1] - 2, 254, etiqueta, 7, align="center")
    items = list(d.get("items") or [])[:6]
    if len(items) > 1 and len({(str(it.get("codigo") or "").strip(), str(it.get("descripcion") or "").strip()) for it in items}) == 1:
        # El formato impreso agrupa el mismo servicio en una sola fila;
        # las afectaciones contables siguen separadas más abajo.
        cantidad = float(items[0].get("cantidad") or 1)
        items = [{**items[0], "cantidad": cantidad,
                  "precio_unitario": float(d.get("monto") or 0) / cantidad,
                  "total": float(d.get("monto") or 0)}]
    y = 256
    for item in items:
        p.caja(x0, y, x1, y + 15, 0.5)
        valores = (item.get("codigo"), f"{float(item.get('cantidad') or 0):.2f}",
                   item.get("unidad"), item.get("descripcion"),
                   f"{float(item.get('precio_unitario') or 0):,.4f}", _monto(item.get("total")))
        for i, valor in enumerate(valores):
            if i:
                p.linea(columnas[i], y, columnas[i], y + 15, 0.5)
            p.texto(columnas[i] + 2, y + 2, columnas[i + 1] - 2, y + 14,
                    valor, 6.5, align="right" if i >= 4 else "center" if i < 3 else "left")
        y += 15
    p.caja(x0, y, x1, 343, 0.5)
    p.texto(195, y + 8, 480, y + 35,
            "Forman parte de la presente orden:\n-Requerimiento y Términos de Referencia/Especificaciones Técnicas.\n-Propuesta del Contratista.", 6.2)
    p.caja(x0, 343, x1, 359, 0.5)
    p.linea(463, 343, 463, 359, 0.5)
    p.linea(530, 343, 530, 359, 0.5)
    p.texto(29, 346, 460, 357, f"SON: {monto_en_letras(d.get('monto'), d.get('moneda'))}", 7, True)
    p.texto(467, 346, 527, 357, "TOTAL", 7, True, "right")
    p.texto(533, 346, 588, 357, _monto(d.get("monto")), 7, True, "right")

    p.caja(x0, 359, x1, 491, 0.5)
    p.texto(30, 367, 370, 379, f"Forma de Pago       : {d.get('forma_pago') or ''}", 7)
    p.texto(30, 382, 260, 394, f"Plazo de Entrega   : {d.get('plazo') or ''}", 7)
    p.texto(265, 382, 540, 394, f"Proceso Ref.: {d.get('proceso_ref') or ''}", 7)
    p.texto(30, 400, 565, 440, f"Notas                    : {d.get('notas') or ''}", 7)

    p.caja(x0, 554, x1, 636, 0.6)
    p.linea(310, 554, 310, 636, 0.5)
    p.linea(x0, 580, x1, 580, 0.5)
    p.texto(30, 556, 305, 578, "GERENTE DE ADMINISTRACIÓN\nY FINANZAS", 8, align="center")
    p.texto(315, 556, 586, 578, "JEFE DEL DEPARTAMENTO DE\nADMINISTRACIÓN Y LOGÍSTICA", 8, align="center")
    p.caja(x0, 636, x1, 705, 0.5)
    p.linea(51, 636, 51, 705, 0.5)
    p.texto(27, 665, 50, 680, "NOTA:", 6.5, True)
    p.texto(54, 640, 586, 701, NOTAS_LEGALES, 6, min_size=5)

    p.caja(x0, 709, 148, 751, 0.5)
    p.linea(x0, 721, 148, 721, 0.5)
    p.texto(30, 710, 144, 720, "DISTRIBUCIÓN", 7, True, "center")
    p.texto(29, 724, 145, 750, "ORIGINAL Proveedor\nCOPIA 1 Contab/Tesorería\nCOPIA 2 Exp. Contratación", 6)
    p.caja(370, 710, x1, 721, 0.5)
    p.texto(373, 710, 587, 721, "AFECTACIÓN PRESUPUESTAL", 7, align="center", min_size=6)
    columnas_af = (370, 389, 432, 459, 510, 552, 590)
    for x_af in columnas_af:
        p.linea(x_af, 721, x_af, 743, 0.4)
    afectaciones = sorted(d.get("afectaciones") or [], key=lambda af: af.get("fuente") or "")
    for i, af in enumerate(afectaciones[:2]):
        y_af = 721 + 11 * i
        valores_af = (af.get("fuente"), af.get("cuenta"), af.get("centro_costo"),
                      af.get("proyecto"), af.get("clasificador"), _monto(af.get("monto")))
        for j, valor_af in enumerate(valores_af):
            p.texto(columnas_af[j] + 2, y_af + 1, columnas_af[j + 1] - 2, y_af + 11,
                    valor_af, 6.2, align="right" if j == 5 else "left", min_size=5.2)
    p.caja(x0, 756, x1, 772, 0.5)
    p.texto(28, 759, 586, 770, f"ELABORADO POR: {d.get('elaborado_por') or ''}", 7)
    contenido = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return contenido
