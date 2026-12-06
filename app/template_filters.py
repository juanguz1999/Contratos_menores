"""
Filtros Jinja compartidos por todas las plantillas.

Concentran en un solo lugar cómo se muestran al usuario los estados, los
montos y las fechas, para que cada pantalla no reimplemente (de forma
distinta) la misma conversión.

Uso en plantillas:
    {{ e.estado | estado_label }}            -> "Pendiente de aprobación"
    <span class="status {{ e.estado | estado_clase }}">
    {{ monto | moneda(codigo_moneda) }}       -> "S/ 1,500.00" / "No disponible"
    {{ fecha | fecha }}  /  {{ fecha | fecha_hora }}
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any

# Estados de expediente, TDR, revisión y proveedor -> etiqueta legible.
ESTADO_LABELS: dict[str, str] = {
    # Expediente. PENDIENTE_ENVIO_APROBACION es la etapa "Preparación": en
    # los listados y el detalle se afina según lo que ya tenga el expediente
    # (web._estado_visible): "En preparación" mientras falte algún requisito
    # y LISTO_ENVIO_LABEL cuando ya se puede enviar a aprobación.
    "PENDIENTE_ENVIO_APROBACION": "En preparación",
    "PENDIENTE_APROBACION": "Pendiente de aprobación",
    "PENDIENTE_REGISTRO_PROVEEDORES": "Registro de proveedores",
    "PENDIENTE_EVALUACION": "Pendiente de evaluación",
    "EN_EVALUACION": "En evaluación",
    "PENDIENTE_CUADRO_COMPARATIVO": "Pendiente de cuadro comparativo",
    "PENDIENTE_VALIDACION_TECNICA": "Pendiente de validación técnica",
    "PENDIENTE_DEBIDA_DILIGENCIA": "Pendiente de debida diligencia",
    "DEBIDA_DILIGENCIA_OBSERVADA": "Debida diligencia observada",
    "PENDIENTE_FICHA_PRESUPUESTAL": "Pendiente de ficha presupuestal",
    "FICHA_PRESUPUESTAL_APROBADA": "Ficha presupuestal aprobada",
    "PROVEEDOR_SELECCIONADO": "Proveedor seleccionado",
    "DOCUMENTOS_INCOMPLETOS": "Documentos incompletos",
    "PENDIENTE_ORDEN": "Pendiente de orden",
    "ORDEN_EMITIDA": "Orden emitida",
    "ORDEN_NOTIFICADA": "Orden notificada",
    "CULMINADO": "Culminado",
    "CANCELADO": "Cancelado",
    "PENDIENTE": "Pendiente",
    "BORRADOR": "Borrador",
    # TDR / EETT firmado
    "PENDIENTE_VERIFICACION": "Pendiente de validación",
    "PENDIENTE_FIRMA": "Validado, en firma",
    "CONFORME": "Conforme",
    "SUSTITUIDO": "Sustituido por corrección",
    "OBSERVADO": "Observado",
    # Decisiones del aprobador
    "APROBADO": "Aprobado",
    "DEVUELTO_CON_OBSERVACIONES": "Devuelto con observaciones",
    "RECHAZADO": "Rechazado",
    # Proveedores
    "REGISTRADO": "Registrado",
    "INVITADO": "Invitado a cotizar",
    "COTIZO": "Cotizó",
    "SELECCIONADO": "Seleccionado",
    "NO_SELECCIONADO": "No seleccionado",
    # Evaluación de criterios
    "CUMPLE": "Cumple",
    "NO_CUMPLE": "No cumple",
    "REQUIERE_VALIDACION": "Requiere validación",
    "REQUIERE_SUBSANACION": "Requiere subsanación",
    "NO_ACREDITADO": "No acreditado",
}

# Texto del expediente en preparación que ya tiene todo lo necesario para
# enviarse a aprobación (misma redacción en el chip de los listados, la
# cabecera y la pestaña Aprobación del detalle).
LISTO_ENVIO_LABEL = "Listo para enviar a aprobación"

# Códigos del registro de auditoría (evento, entidad y resultado de
# cm.Auditoria). Al registrar un evento nuevo, agregarlo aquí; si falta,
# se muestra el código humanizado (sin tildes).
AUDITORIA_LABELS: dict[str, str] = {
    # Eventos: expediente
    "EXPEDIENTE_CREADO": "Expediente creado",
    "EXPEDIENTE_ENVIADO_APROBACION": "Expediente enviado a aprobación",
    "EXPEDIENTE_ENVIADO_GERENTE_GENERAL": "Expediente enviado a aprobación",  # código anterior
    "APROBACION_EXPEDIENTE_REGISTRADA": "Decisión del aprobador registrada",
    "REVISION_APROBADOR_REGISTRADA": "Decisión del aprobador registrada",  # código anterior
    "EXPEDIENTE_CULMINADO": "Expediente culminado",
    "ESTADO_CORREGIDO": "Estado corregido",
    "ANALISTA_ASIGNADO": "Analista asignado",
    "ANALISTA_REASIGNADO": "Analista reasignado",
    "ANALISTA_RETIRADO": "Analista retirado",
    # Eventos: documentos, proveedores y evaluación
    "DOCUMENTO_CARGADO": "Documento cargado",
    "DOCUMENTO_ELIMINADO": "Documento eliminado",
    "PROVEEDOR_REGISTRADO": "Proveedor registrado",
    "PROVEEDOR_ACTUALIZADO": "Proveedor actualizado",
    "PROVEEDOR_ELIMINADO": "Proveedor eliminado",
    "PROVEEDOR_SELECCIONADO_REGISTRADO": "Selección de proveedor registrada",
    "EVALUACION_IA_EJECUTADA": "Evaluación con IA ejecutada",
    "CRITERIO_ACTUALIZADO": "Criterio de evaluación actualizado",
    "SUBSANACION_RESUELTA": "Subsanación resuelta",
    "ORDEN_REGISTRADA": "Orden registrada",
    "CORREO_ENVIADO": "Correo enviado",
    "CORREO_FALLIDO": "Correo no enviado",
    # Eventos: documentos del requerimiento (TDR/EETT)
    "TDR_FIRMADO_CARGADO": "TDR/EETT cargado",
    "TDR_FIRMADO_CONFORME": "TDR/EETT validado conforme",
    "TDR_FIRMADO_VALIDADO": "TDR/EETT validado y enviado a firma",
    "TDR_FIRMADO_FIRMA": "TDR/EETT firmado en el aplicativo",
    "TDR_FIRMADO_FIRMA_PRUEBA": "TDR/EETT firmado en modo prueba",
    "TDR_FIRMADO_JEFE": "Jefe que firma el TDR/EETT indicado",
    "TDR_FIRMADO_OBSERVADO": "TDR/EETT observado",
    "TDR_FIRMADO_NUEVA_VERSION": "Nueva versión de TDR/EETT cargada",
    "TDR_FIRMADO_FIRMA_REVALIDADA": "Firma digital del TDR/EETT revalidada",
    "TDR_FIRMADO_ANEXOS": "Anexos del TDR/EETT actualizados",
    # Eventos: Cuadro Multianual de Necesidades
    "CMN_REGISTRADO": "Cuadro de Necesidades registrado",
    "CMN_REEMPLAZADO": "Cuadro de Necesidades reemplazado",
    "CMN_ELIMINADO": "Cuadro de Necesidades eliminado",
    # Eventos: administración
    "ROL_USUARIO_MODIFICADO": "Roles de usuario modificados",
    "SINCRONIZACION_ENTRA": "Sincronización con Microsoft 365",
    "ROL_ASIGNADO_POR_CARGO": "Rol de firma asignado por cargo",
    "ROL_QUITADO_POR_CARGO": "Rol de firma retirado por cargo",
    "USUARIO_DESACTIVADO_ENTRA": "Usuario desactivado (dejó Microsoft 365)",
    "TDR_JEFE_REASIGNADO": "Jefe que firma el TDR reasignado",
    "CARGO_FIRMA_MODIFICADO": "Cargo de firma modificado",
    "NIVEL_APROBACION_MODIFICADO": "Nivel de aprobación modificado",
    "USUARIO_ACTIVADO": "Usuario activado",
    "USUARIO_DESACTIVADO": "Usuario desactivado",
    "FLUJO_APROBACION_MODIFICADO": "Flujo de aprobación modificado",
    # Eventos: reportes
    "EXPORTACION_EXCEL": "Exportación a Excel",
    # Entidades
    "EXPEDIENTE": "Expediente",
    "DOCUMENTO": "Documento",
    "PARTICIPANTE_EXPEDIENTE": "Proveedor del expediente",
    "CRITERIO_EVALUACION": "Criterio de evaluación",
    "ORDEN_EXPEDIENTE": "Orden de compra/servicio",
    "CORREO": "Correo",
    "TDR_FIRMADO": "Documento del requerimiento (TDR/EETT)",
    "CUADRO_NECESIDADES": "Cuadro Multianual de Necesidades",
    "USUARIO": "Usuario",
    "FLUJO": "Flujo de aprobación",
    "REPORTE": "Reporte",
    # Resultados
    "EXITOSO": "Exitoso",
    "FALLIDO": "Fallido",
    "SIN_RESULTADO": "Sin resultado",
}

# Clase de color (.status.ok / .info / .danger; sin clase = ámbar).
# Regla única para todos los listados:
#   verde (ok)    = completado: la etapa o el expediente terminó bien.
#   azul (info)   = en curso o esperando a otros: el trámite avanza por su
#                   flujo normal (aprobadores, verificación, siguiente etapa).
#   ámbar (vacío) = requiere acción o corrección: está detenido hasta que
#                   alguien corrija u observe algo (devuelto, observado, aún
#                   no enviado a aprobación).
#   rojo (danger) = terminal negativo: cancelado, rechazado, no cumple.
# Los estados que no figuran aquí se muestran en ámbar.
_ESTADOS_OK = {
    "CULMINADO",
    "FICHA_PRESUPUESTAL_APROBADA", "PROVEEDOR_SELECCIONADO",
    "CONFORME", "APROBADO", "SELECCIONADO", "CUMPLE", "COTIZO",
}
_ESTADOS_DANGER = {
    "CANCELADO", "RECHAZADO", "NO_CUMPLE", "NO_ACREDITADO",
}
_ESTADOS_INFO = {
    "PENDIENTE_APROBACION",
    "PENDIENTE_REGISTRO_PROVEEDORES", "EN_EVALUACION",
    "PENDIENTE_VALIDACION_TECNICA", "PENDIENTE_CUADRO_COMPARATIVO",
    "PENDIENTE_DEBIDA_DILIGENCIA", "PENDIENTE_FICHA_PRESUPUESTAL",
    "PENDIENTE_ORDEN", "PENDIENTE_EVALUACION", "REGISTRADO",
    # Aún falta notificar y cerrar: no está completado.
    "ORDEN_EMITIDA", "ORDEN_NOTIFICADA",
    # TDR/EETT esperando la verificación del analista.
    "PENDIENTE_VERIFICACION", "PENDIENTE_FIRMA", "PENDIENTE",
}
# Ámbar explícito (documentación; caen en el valor por defecto):
# PENDIENTE_ENVIO_APROBACION (le toca al analista), DEVUELTO_CON_OBSERVACIONES,
# OBSERVADO, DEBIDA_DILIGENCIA_OBSERVADA, DOCUMENTOS_INCOMPLETOS,
# REQUIERE_VALIDACION, REQUIERE_SUBSANACION.

_MONEDAS_SOLES = {"PEN", "LO", "SO", "MN", "S/", "S/."}
_MONEDAS_DOLARES = {"USD", "EX", "DO", "ME", "US$", "$"}


def estado_label(valor: Any) -> str:
    """Etiqueta legible de un código de estado ("PENDIENTE_ORDEN" ->
    "Pendiente de orden"). Si no está en el catálogo, lo humaniza."""
    codigo = str(valor or "").strip().upper()
    if not codigo:
        return "Sin estado"
    if codigo in ESTADO_LABELS:
        return ESTADO_LABELS[codigo]
    if codigo in AUDITORIA_LABELS:
        return AUDITORIA_LABELS[codigo]
    return codigo.replace("_", " ").capitalize()


# Rutas de archivo del servidor dentro de un texto: unidad (C:\...), red
# (\\servidor\...) o la carpeta de cargas (uploads\...), también con las
# barras duplicadas del JSON. El grupo 1 es el nombre del archivo.
_RUTA_ARCHIVO = re.compile(
    r"(?:[A-Za-z]:[\\/]{1,2}|\\{2,4}|(?:\.[\\/]{1,2})?uploads[\\/]{1,2})"
    r"(?:[^\\/\"'|<>\r\n]+[\\/]{1,2})*"
    r"([^\\/\"'|<>\r\n]+?\.[A-Za-z0-9]{2,5})\b"
)


def sin_rutas(valor: Any) -> str:
    """Quita las rutas internas de archivo de un texto (deja solo el nombre
    del archivo): no aportan al usuario y exponen la estructura del servidor."""
    return _RUTA_ARCHIVO.sub(lambda m: m.group(1), str(valor or ""))


# Códigos de estado compuestos (con "_") como palabra completa dentro de un
# texto libre; los más largos primero para no cortar "PENDIENTE_ORDEN" en
# "PENDIENTE". Las palabras sueltas ("PENDIENTE", "CONFORME") no se tocan:
# podrían ser texto normal escrito en mayúsculas.
_CODIGO_ESTADO = re.compile(
    r"(?<![A-Za-z0-9_])("
    + "|".join(sorted((re.escape(c) for c in ESTADO_LABELS if "_" in c), key=len, reverse=True))
    + r")(?![A-Za-z0-9_])"
)


def estados_legibles(valor: Any) -> str:
    """Reemplaza en un texto los códigos de estado conocidos por su etiqueta
    ("de PENDIENTE_EVALUACION a PENDIENTE_ENVIO_APROBACION" -> "de Pendiente de
    evaluación a En preparación"). Solo para mostrar: el
    texto guardado no cambia."""
    return _CODIGO_ESTADO.sub(lambda m: ESTADO_LABELS[m.group(1)], str(valor or ""))


def estado_clase(valor: Any) -> str:
    """Modificador de color para .status según el estado."""
    codigo = str(valor or "").strip().upper()
    if codigo in _ESTADOS_OK:
        return "ok"
    if codigo in _ESTADOS_DANGER:
        return "danger"
    if codigo in _ESTADOS_INFO:
        return "info"
    return ""


def simbolo_moneda(codigo: Any = None, simbolo: Any = None) -> str:
    """Símbolo a mostrar: el que trae el ERP o el deducido del código.
    Sin código se asume soles (moneda funcional de AMSAC)."""
    if simbolo:
        return str(simbolo)
    cod = str(codigo or "").strip().upper()
    if not cod or cod in _MONEDAS_SOLES:
        return "S/"
    if cod in _MONEDAS_DOLARES:
        return "US$"
    return cod


def codigo_moneda(codigo: Any = None, defecto: str = "PEN") -> str:
    """Código estándar de la moneda ("PEN" o "USD") para lo que elige el
    usuario (cotización, orden). Acepta los códigos del ERP ("LO", "EX"…);
    lo desconocido o vacío queda en `defecto`."""
    cod = str(codigo or "").strip().upper()
    if cod in _MONEDAS_DOLARES:
        return "USD"
    if cod in _MONEDAS_SOLES:
        return "PEN"
    return defecto


def moneda(monto: Any, codigo: Any = None, simbolo: Any = None,
           vacio: str = "No disponible") -> str:
    """"S/ 1,500.00". Si no hay monto devuelve `vacio` (nunca "S/ 0.00"
    inventado, que se confunde con un requerimiento de costo cero)."""
    if monto is None or monto == "":
        return vacio
    try:
        valor = float(monto)
    except (TypeError, ValueError):
        return vacio
    return f"{simbolo_moneda(codigo, simbolo)} {valor:,.2f}"


def _a_fecha(valor: Any) -> datetime | date | None:
    if valor is None or valor == "":
        return None
    if isinstance(valor, (datetime, date)):
        return valor
    texto = str(valor).strip()
    for formato in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto[:19], formato)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(texto)
    except ValueError:
        return None


def fecha(valor: Any, vacio: str = "—") -> str:
    """dd/mm/aaaa."""
    f = _a_fecha(valor)
    return f.strftime("%d/%m/%Y") if f else (vacio if not valor else str(valor))


def fecha_hora(valor: Any, vacio: str = "—") -> str:
    """dd/mm/aaaa hh:mm (solo fecha si el valor no trae hora)."""
    f = _a_fecha(valor)
    if not f:
        return vacio if not valor else str(valor)
    if isinstance(f, datetime):
        return f.strftime("%d/%m/%Y %H:%M")
    return f.strftime("%d/%m/%Y")


def rol_label(valor: Any) -> str:
    """Etiqueta legible de un rol ("ANALISTA_COMPRAS" -> "Analista de compras")."""
    # Import diferido: permissions importa los modelos de BD.
    from app.permissions import role_label

    return role_label(valor)


FILTROS = {
    "estado_label": estado_label,
    "rol_label": rol_label,
    "sin_rutas": sin_rutas,
    "estados_legibles": estados_legibles,
    "estado_clase": estado_clase,
    "simbolo_moneda": simbolo_moneda,
    "codigo_moneda": codigo_moneda,
    "moneda": moneda,
    "fecha": fecha,
    "fecha_hora": fecha_hora,
}


def formato_archivo(nombre: Any) -> str:
    """"informe.docx" -> "DOCX" (insignia de los documentos del postor)."""
    from app.services.archivos import etiqueta_formato

    return etiqueta_formato(str(nombre or ""))


FILTROS["formato_archivo"] = formato_archivo


def registrar(env) -> None:
    """Registra los filtros y las variables globales comunes en un entorno Jinja."""
    from app.config import cfg

    env.filters.update(FILTROS)
    # Tamaño máximo de PDF (MB): para los textos "máx. N MB" y el atributo
    # data-max-mb que valida base.html antes de enviar.
    env.globals["max_pdf_mb"] = cfg().max_pdf_mb
    env.globals["max_excel_mb"] = cfg().max_excel_mb
