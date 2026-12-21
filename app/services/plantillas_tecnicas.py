"""Campos y documentos derivados de las plantillas institucionales TDR/EETT."""
from __future__ import annotations

import hashlib
import html
import io
import re
import unicodedata
from functools import lru_cache
from copy import deepcopy
from pathlib import Path
from threading import RLock
from zipfile import ZipFile

import fitz
from docx import Document
from docx.oxml.ns import qn
from docxtpl import DocxTemplate
from jinja2 import Environment, StrictUndefined
from lxml import etree
from app.services.tdr.text_safety import texto_xml_valido
from app.services.tdr.template_metadata_cache import metadatos_plantilla
from app.services.tdr.template_headings import nivel_encabezado, niveles_estilo
from app.integrations.docx_serialization import guardar_documento, guardar_plantilla, clonar_plantilla_publica
from app.services.tdr.render_capacity import limitar_generacion

RAIZ = Path(__file__).resolve().parents[2]
ARCHIVOS = {"TDR": "plantilla_servicios.docx", "EETT": "plantilla_bienes.docx"}
VERSION_ESQUEMA = "plantillas-2026-10-30"
TABLAS = {
    "descripcion_servicio_items": ("Ítem", "Cantidad", "Descripción del servicio"),
    "descripcion_bienes_items": ("Ítem", "Código", "Cantidad", "Descripción del bien"),
    "entregables_descripcion": (),  # Los encabezados dependen de la plantilla.
    "penalidades_otras": ("N.º", "Supuesto de aplicación", "Forma de cálculo", "Procedimiento de verificación"),
}
ETIQUETAS = {
    "area_usuaria": "Área usuaria / órgano y unidad orgánica", "actividad_poi": "Actividad del POI", "denominacion": "Denominación de la contratación", "numero_cmn": "Número de CMN",
    "finalidad_publica": "Finalidad pública", "objetivo": "Objetivo de la contratación", "caracteristicas_condiciones": "Características y condiciones del servicio",
    "descripcion_servicio_items": "Descripción del servicio a contratar", "actividades": "Actividades", "plan_trabajo": "Plan de trabajo",
    "monto_facturado": "Monto facturado acumulado exigido al proveedor", "servicios_similares": "Servicios similares", "bienes_similares": "Bienes similares",
    "normas_reglamentos": "Reglamentos técnicos y normas aplicables", "seguros": "Seguros", "prestaciones_accesorias": "Prestaciones accesorias",
    "lugar_ejecucion": "Lugar de ejecución / entrega", "plazo_ejecucion_detalle": "Plazo de la prestación del servicio (días calendario)", "entregables_descripcion": "Entregables",
    "area_conformidad": "Área que otorga conformidad", "plazo_conformidad": "Plazo para otorgar conformidad (días hábiles)", "forma_pago": "Forma de pago",
    "documentacion_pago": "Documentación adicional para el pago", "presentacion_documentos": "Presentación de documentos",
    "personal_clave_perfil": "Personal / perfil del personal clave", "equipamiento": "Equipamiento", "infraestructura": "Infraestructura",
    "fuente_financiamiento": "Fuente de financiamiento", "centro_costo": "Centro de costo", "clasificador": "Clasificador", "cuenta_contable": "Cuenta contable",
    "cod_proyecto": "Código de proyecto", "componente": "Componente (etapa)", "admin_titular": "Administrador del contrato — titular", "admin_suplente": "Administrador del contrato — suplente",
    "modalidad_pago": "Modalidad de pago", "sistema_entrega": "Sistema de entrega", "obligaciones_contratista": "Otras obligaciones del contratista",
    "obligaciones_entidad": "Otras obligaciones de AMSAC", "medidas_control": "Medidas de control durante la ejecución contractual", "formula_reajuste": "Fórmula de reajuste",
    "penalidades_otras": "Otras penalidades aplicables", "descripcion_bienes_items": "Descripción de los bienes a contratar", "caracteristicas_tecnicas": "Características técnicas",
    "condiciones_operacion": "Condiciones de operación", "embalaje_rotulado_general": "Embalaje y rotulado — condiciones generales", "embalaje": "Embalaje", "rotulado": "Rotulado",
    "transporte": "Transporte", "seguros_bienes": "Seguros de los bienes", "disponibilidad_servicios_repuestos": "Disponibilidad de servicios y repuestos",
    "acondicionamiento": "Acondicionamiento, montaje o instalación", "garantia_comercial": "Garantía comercial", "muestras": "Muestras",
    "plazo": "Plazo de entrega de los bienes (días calendario)", "plazo_entrega_detalle": "Inicio del cómputo del plazo de entrega", "area_recepcion": "Área que recibe los bienes",
    "monto": "Monto estimado en soles", "req_compania": "Compañía del requerimiento ERP", "req_numero": "Número del requerimiento ERP", "referidos_motivo": "Sustento de los proveedores referidos",
}
ETIQUETAS.update({
    "informacion_disponible": "Información disponible", "perfil_proveedor": "Perfil del proveedor",
    "prestaciones_accesorias_principal": "Prestaciones accesorias", "prestaciones_accesorias_mantenimientop": "Mantenimiento preventivo",
    "prestaciones_accesorias_soportet": "Soporte técnico", "prestaciones_accesorias_capacitacion": "Capacitación",
    "inicio_plazo": "Inicio del plazo", "plazo_minimo": "Plazo mínimo",
    "actividades_personalc": "Actividades del personal clave", "perfil_personalc": "Perfil del personal clave",
    "grado_academico_personalc": "Grado académico del personal clave", "constancias_personalc": "Constancias del personal clave",
    "perfil_otropersonal": "Perfil de otro personal", "garantias": "Garantías",
})
GENERALES = ("area_usuaria", "actividad_poi", "denominacion", "numero_cmn")
FINANCIEROS = ("fuente_financiamiento", "centro_costo", "clasificador", "cuenta_contable", "cod_proyecto", "componente")
OTRAS = FINANCIEROS + ("admin_titular", "admin_suplente", "modalidad_pago", "sistema_entrega", "obligaciones_contratista", "obligaciones_entidad", "medidas_control", "formula_reajuste", "penalidades_otras")
SECCIONES = {
    "TDR": (
        ("generales", "Datos generales", GENERALES + ("plazo_ejecucion_detalle",)),
        ("finalidad", "I. Finalidad pública", ("finalidad_publica",)),
        ("objetivo", "II. Objetivo de la contratación", ("objetivo",)),
        ("alcance", "III. Alcance del servicio", ("caracteristicas_condiciones", "descripcion_servicio_items", "actividades", "plan_trabajo", "informacion_disponible")),
        ("proveedor", "IV. Requisitos del proveedor / perfil del consultor", ("perfil_proveedor", "monto_facturado", "servicios_similares")),
        ("normas", "V. Reglamentos técnicos y normas", ("normas_reglamentos",)),
        ("seguros", "VI. Seguros", ("seguros",)),
        ("accesorias", "VII. Prestaciones accesorias", ("prestaciones_accesorias", "prestaciones_accesorias_principal", "prestaciones_accesorias_mantenimientop", "prestaciones_accesorias_soportet", "prestaciones_accesorias_capacitacion")),
        ("lugar", "VIII. Lugar y plazo de la prestación", ("lugar_ejecucion", "inicio_plazo", "plazo_minimo")),
        ("entregables", "IX. Entregables", ("entregables_descripcion",)),
        ("conformidad", "X. Conformidad", ("area_conformidad", "plazo_conformidad")),
        ("pago", "XI. Forma de pago", ("forma_pago", "documentacion_pago", "presentacion_documentos")),
        ("recursos", "XII. Requisitos y recursos del contratista", ("personal_clave_perfil", "actividades_personalc", "perfil_personalc", "grado_academico_personalc", "constancias_personalc", "perfil_otropersonal", "equipamiento", "infraestructura")),
        ("consideraciones", "XIII. Otras consideraciones para la ejecución", OTRAS + ("garantias",)),
    ),
    "EETT": (
        ("generales", "Datos generales", GENERALES + ("plazo",)),
        ("finalidad", "I. Finalidad pública", ("finalidad_publica",)),
        ("objetivo", "II. Objetivo de la contratación", ("objetivo",)),
        ("bienes", "III. Características y condiciones de los bienes", ("descripcion_bienes_items", "caracteristicas_tecnicas", "condiciones_operacion", "embalaje_rotulado_general", "embalaje", "rotulado", "transporte", "seguros_bienes", "disponibilidad_servicios_repuestos")),
        ("normas", "IV. Reglamentos técnicos y normas", ("normas_reglamentos",)),
        ("instalacion", "V. Acondicionamiento, montaje o instalación", ("acondicionamiento",)),
        ("garantia", "VI. Garantía comercial", ("garantia_comercial",)),
        ("muestras", "VII. Muestras", ("muestras",)),
        ("accesorias", "VIII. Prestaciones accesorias", ("prestaciones_accesorias",)),
        ("proveedor", "IX. Requisitos del proveedor", ("monto_facturado", "bienes_similares")),
        ("lugar", "X. Lugar y plazo de ejecución", ("lugar_ejecucion", "plazo_entrega_detalle")),
        ("entregables", "XI. Entregables", ("entregables_descripcion",)),
        ("conformidad", "XII. Conformidad de los bienes", ("area_recepcion", "area_conformidad", "plazo_conformidad")),
        ("pago", "XIII. Forma y condiciones de pago", ("forma_pago", "documentacion_pago", "presentacion_documentos")),
        ("consideraciones", "XIV. Otras consideraciones para la ejecución", OTRAS + ("garantias",)),
    ),
}
OPERATIVOS = ("monto", "req_compania", "req_numero", "referidos_motivo")
CLAVES_POR_TIPO = {tipo: tuple(dict.fromkeys(k for _, _, claves in secciones for k in claves)) for tipo, secciones in SECCIONES.items()}
_union = tuple(dict.fromkeys(k for claves in CLAVES_POR_TIPO.values() for k in claves)) + OPERATIVOS
CAMPOS = tuple((k, ETIQUETAS[k], "ambos" if k in OPERATIVOS or all(k in claves for claves in CLAVES_POR_TIPO.values()) else "TDR" if k in CLAVES_POR_TIPO["TDR"] else "EETT",
    False) for k in _union)
CORTOS = set(GENERALES + FINANCIEROS + ("area_conformidad", "area_recepcion", "admin_titular", "admin_suplente", "monto", "monto_facturado", "req_compania", "req_numero", "plazo_ejecucion_detalle"))
NUMERICOS = {"plazo", "plazo_ejecucion_detalle", "plazo_conformidad"}
MARCADORES = {"FILA_SERVICIO": "descripcion_servicio_items", "FILA_BIENES": "descripcion_bienes_items", "FILA_ENTREGABLE": "entregables_descripcion", "FILA_PENALIDAD": "penalidades_otras"}
MARCADORES_EQUIVALENTES = {"TDR": {"días_plazo": "plazo_ejecucion_detalle"}, "EETT": {}}
MARCADORES_CON_ESPACIO = {"TDR": {"grado academico_personalc": "grado_academico_personalc"}, "EETT": {}}
MARCADORES_RICH_LUGAR = {"TDR": ("inicio_plazo", "plazo_minimo"), "EETT": ("plazo_entrega_detalle",)}


def marcadores_para_tipo(tipo):
    """Interpreta la fila según el documento, aunque el Word reutilice su nombre."""
    resultado = dict(MARCADORES)
    resultado["FILA_BIENES"] = "descripcion_servicio_items" if tipo == "TDR" else "descripcion_bienes_items"
    return resultado


def campos_por_marcador(tipo: str) -> dict[str, str]:
    """Correspondencias de la plantilla para el editor, incluidos sus alias."""
    return {**marcadores_para_tipo(tipo), **MARCADORES_EQUIVALENTES[tipo],
            **MARCADORES_CON_ESPACIO[tipo]}


ALIAS = {"caracteristicas_condiciones": "alcance_caracteristicas", "caracteristicas_tecnicas": "caracteristicas", "garantia_comercial": "garantia", "lugar_ejecucion": "lugar", "area_conformidad": "conformidad", "admin_titular": "administrador", "admin_suplente": "administrador_suplente", "personal_clave_perfil": "personal", "obligaciones_contratista": "obligaciones", "seguros": "seguridad"}


def ruta_plantilla(tipo):
    if tipo not in ARCHIVOS:
        raise ValueError("Tipo de documento no válido.")
    from app.repositories.plantillas_admin import activa
    publicada = activa(tipo)
    if publicada is not None:
        return publicada
    carpeta = RAIZ / "Plantilla"
    ruta = (carpeta if carpeta.is_dir() else RAIZ / "app/assets/tdr_templates") / ARCHIVOS[tipo]
    if not ruta.is_file():
        raise ValueError(f"No se encontró {ARCHIVOS[tipo]} en la carpeta de plantillas.")
    return ruta


@metadatos_plantilla
def variables_plantilla(tipo):
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    textos = []
    with ZipFile(ruta_plantilla(tipo)) as z:
        for nombre in z.namelist():
            if nombre.startswith("word/") and nombre.endswith(".xml"):
                root = etree.fromstring(z.read(nombre))
                textos.append("".join(root.xpath("//w:t/text()", namespaces=ns)))
    return {nombre for texto in textos for contenido in re.findall(r"{{([^{}]+)}}", texto)
            if (nombre := re.sub(r"^r\s+", "", contenido.strip())).isidentifier()}


def verificar_cobertura(tipo):
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with ZipFile(ruta_plantilla(tipo)) as archivo:
        textos = ["".join(etree.fromstring(archivo.read(nombre)).xpath("//w:t/text()", namespaces=ns))
                  for nombre in archivo.namelist() if nombre.startswith("word/") and nombre.endswith(".xml")]
    invalidos = [marcador.strip() for texto in textos for marcador in re.findall(r"{{([^{}]+)}}", texto)
                if not re.sub(r"^r\s+", "", marcador.strip()).isidentifier()
                and marcador.strip() not in MARCADORES_CON_ESPACIO[tipo]]
    pendientes = variables_plantilla(tipo) - set(CLAVES_POR_TIPO[tipo]) - set(MARCADORES) - set(MARCADORES_EQUIVALENTES[tipo])
    problemas = []
    if invalidos:
        problemas.append("marcador con formato incorrecto: " + ", ".join("{{" + valor + "}}" for valor in sorted(set(invalidos))))
    if pendientes:
        problemas.append("marcador sin campo en el formulario: " + ", ".join("{{" + valor + "}}" for valor in sorted(pendientes)))
    if problemas:
        raise ValueError("Revise la plantilla Word: " + "; ".join(problemas) + ".")


def _columnas_tabla_marcador(campo, tipo):
    marcador = next((nombre for nombre, clave in marcadores_para_tipo(tipo).items() if clave == campo and nombre in variables_plantilla(tipo)), None)
    if not marcador:
        return None
    doc = Document(ruta_plantilla(tipo))
    for tabla in doc._element.body.iter(qn("w:tbl")):
        filas = tabla.findall(qn("w:tr"))
        for indice, fila in enumerate(filas):
            texto = "".join(n.text or "" for celda in fila.findall(qn("w:tc")) for n in celda.iter(qn("w:t")))
            if marcador not in texto or indice == 0:
                continue
            celdas = filas[indice - 1].findall(qn("w:tc"))
            columnas = tuple(" ".join("".join(n.text or "" for n in celda.iter(qn("w:t"))).split()) for celda in celdas)
            if len(columnas) >= 2 and all(columnas):
                return columnas
    return None


@metadatos_plantilla
def columnas(campo, tipo):
    extraidas = _columnas_tabla_marcador(campo, tipo)
    if extraidas:
        return extraidas
    if campo == "entregables_descripcion":
        return ("N.º entregable", "Descripción / actividad", "Detalle", "Plazo") if tipo == "TDR" else ("N.º entregable", "Cantidad", "Descripción del bien", "Plazo")
    return TABLAS[campo]


def tabla_numerada(campo, tipo):
    encabezados = columnas(campo, tipo)
    if not encabezados:
        return False
    primero = unicodedata.normalize("NFKD", encabezados[0]).encode("ascii", "ignore").decode().casefold()
    return bool(re.match(r"^(?:item\b|n$|n(?:o|\.)?\s)", primero))


def campo_plazo_total(tipo):
    return "plazo_ejecucion_detalle" if tipo == "TDR" else "plazo"


def dias_calendario(valor):
    coincidencia = re.fullmatch(r"\s*([1-9]\d{0,3})(?:\s+d[ií]as?(?:\s+calendario)?)?\s*", str(valor or ""), re.I)
    return int(coincidencia.group(1)) if coincidencia else None


def validar_plazos_entregables(datos, tipo):
    """Admite condiciones en texto; compara con el total solo duraciones simples."""
    filas = datos.get("entregables_descripcion") or []
    if not filas:
        return
    clave = campo_plazo_total(tipo)
    total = dias_calendario(datos.get(clave))
    if total is None:
        raise ValueError("Indique primero el plazo total en días calendario para programar los entregables.")
    for numero, fila in enumerate(filas, 1):
        plazo = str(fila[-1] if isinstance(fila, (list, tuple)) and fila else "").strip()
        dias = dias_calendario(plazo)
        if dias is None:
            if re.fullmatch(r"[+-]?[0-9]+(?:[.,][0-9]+)?(?:\s+d[ií]as?(?:\s+calendario)?)?", plazo, re.I):
                raise ValueError(f"Entregable {numero}: si indica una duración numérica, use días enteros y positivos.")
            continue
        if dias > total:
            raise ValueError(f"Entregable {numero}: el plazo de {dias} días supera el plazo total de {total} días calendario.")


def leer_tabla(form, campo, tipo):
    cols = columnas(campo, tipo)
    numerada = tabla_numerada(campo, tipo)
    if hasattr(form, "getlist") and campo + "__0" in form:
        listas = [form.getlist(campo + "__" + str(i)) for i in range(len(cols))]
        if len({len(col) for col in listas}) != 1:
            raise ValueError("Las filas de la tabla están incompletas.")
        filas = list(zip(*listas))
    else:
        valor = form.get(campo) or []
        filas = valor if isinstance(valor, list) else [[c.strip() for c in fila.split("|")] for fila in str(valor).splitlines() if fila.strip()]
    if len(filas) > 150:
        raise ValueError("La tabla admite hasta 150 filas.")
    resultado = []
    for fila in filas:
        if not isinstance(fila, (list, tuple)) or len(fila) != len(cols):
            raise ValueError("Complete las " + str(len(cols)) + " columnas de cada fila.")
        valores = [str(v).strip().replace("\r\n", "\n") for v in fila]
        if not any(valores):
            continue
        if any(not v for v in valores) or any(len(v) > 1500 for v in valores):
            raise ValueError("Cada fila debe tener todas sus celdas completas, de hasta 1500 caracteres.")
        if any(not texto_xml_valido(v) for v in valores):
            raise ValueError("La tabla contiene caracteres que Word no admite. Revise el texto pegado en las celdas.")
        if numerada:
            if not valores[0].isdigit() or int(valores[0]) < 1:
                raise ValueError("El número de ítem / entregable debe ser un entero positivo.")
            if any(r[0] == valores[0] for r in resultado):
                raise ValueError("No repita el número de ítem / entregable dentro de la tabla.")
        indice_cantidad = next((i for i, titulo in enumerate(cols) if "cantidad" in titulo.casefold()), None) if campo in ("descripcion_servicio_items", "descripcion_bienes_items", "entregables_descripcion") else None
        if indice_cantidad is not None:
            from decimal import Decimal, InvalidOperation
            cantidad = valores[indice_cantidad]
            try:
                if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,3})?", cantidad) or not 0 < Decimal(cantidad) <= 999999999:
                    raise InvalidOperation()
            except InvalidOperation:
                raise ValueError("Indique una cantidad positiva con hasta tres decimales.") from None
        resultado.append(valores)
    return resultado


def normalizar(datos):
    """Adapta borradores anteriores sin modificar versiones aprobadas o firmadas."""
    resultado = dict(datos)
    tipo = resultado.get("tipo", "TDR")
    for nueva, anterior in ALIAS.items():
        if nueva not in resultado and resultado.get(anterior):
            resultado[nueva] = resultado[anterior]
    if "caracteristicas_condiciones" not in resultado and resultado.get("alcance"):
        resultado["caracteristicas_condiciones"] = resultado["alcance"]
    # Los borradores anteriores guardaban el plazo del servicio como texto
    # libre (p. ej. "30 días calendario"). Recuperar el entero cuando sea
    # inequívoco para que pueda editarse con el nuevo control numérico.
    if tipo == "TDR" and resultado.get("plazo_ejecucion_detalle"):
        plazo_anterior = str(resultado["plazo_ejecucion_detalle"]).strip()
        if not plazo_anterior.isdigit():
            numeros = re.findall(r"(?<!\d)([1-9]\d{0,3})(?!\d)", plazo_anterior)
            if len(set(numeros)) == 1:
                resultado["plazo_ejecucion_detalle"] = numeros[0]
    if resultado.get("_esquema") != VERSION_ESQUEMA and resultado.get("items"):
        campo = "descripcion_servicio_items" if tipo == "TDR" else "descripcion_bienes_items"
        filas = []
        for i, linea in enumerate(str(resultado["items"]).splitlines(), 1):
            partes = [p.strip() for p in linea.split("|", 2)]
            if len(partes) == 3:
                cantidad, unidad, descripcion = partes
                fila = [str(i), cantidad, descripcion + " (unidad: " + unidad + ")"] if tipo == "TDR" else [str(i), "Sin código", cantidad, descripcion + " (unidad: " + unidad + ")"]
                filas.append(fila)
        resultado.setdefault(campo, filas)
    for campo in TABLAS:
        if campo not in CLAVES_POR_TIPO.get(tipo, ()):
            continue
        valor = resultado.get(campo)
        if isinstance(valor, str):
            try:
                resultado[campo] = leer_tabla({campo: valor}, campo, tipo)
            except ValueError:
                resultado[campo] = []
        elif not isinstance(valor, list):
            resultado[campo] = []
    return resultado


@metadatos_plantilla
def clausulas(tipo):
    doc = Document(ruta_plantilla(tipo))
    textos = []
    iniciado = False
    for p in doc._element.body.iter(qn("w:p")):
        texto = "".join(t.text or "" for t in p.iter(qn("w:t"))).strip()
        if re.match(r"^(?:XIV|XV)\.\s*CL[ÁA]USULAS", texto, re.I):
            iniciado = True
        if iniciado and texto:
            textos.append(texto)
    return textos


@metadatos_plantilla
def textos_fijos_por_seccion(tipo):
    """Extrae el texto institucional visible del Word, agrupado como el editor."""
    doc = Document(ruta_plantilla(tipo))
    por_numero = {re.match(r"^([IVXLCDM]+)\.", titulo).group(1): clave
                  for clave, titulo, _ in SECCIONES[tipo] if re.match(r"^([IVXLCDM]+)\.", titulo)}
    resultado = {clave: [] for clave, _, _ in SECCIONES[tipo]}
    actual = "generales"
    for p in doc._element.body.iter(qn("w:p")):
        texto = " ".join("".join(t.text or "" for t in p.iter(qn("w:t"))).split())
        if not texto:
            continue
        titulo = re.match(r"^([IVXLCDM]+)\.\s*", texto, re.I)
        if titulo and titulo.group(1).upper() in por_numero:
            actual = por_numero[titulo.group(1).upper()]
            continue
        # Los marcadores son campos editables; aquí solo se enseña el texto fijo.
        fijo = re.sub(r"{{.*?}}", "", texto).strip(" :;.-")
        if len(fijo) >= 45:
            resultado[actual].append(fijo)
    return resultado


def _linea_vista_editor(parrafo, texto, seccion, niveles: dict[str, int] | None = None):
    """Distingue los subtitulos en negrita de las listas de la plantilla."""
    nivel = nivel_encabezado(parrafo, niveles or {})
    if nivel is not None:
        return '#' * nivel + ' ' + texto
    if "{{" not in texto:
        runs = [n.getparent() for n in parrafo.iter(qn("w:t")) if (n.text or "").strip()]
        if runs and all(
            r.find(qn("w:rPr")) is not None
            and r.find(qn("w:rPr")).find(qn("w:b")) is not None
            and r.find(qn("w:rPr")).find(qn("w:b")).get(qn("w:val")) != "0"
            for r in runs
        ):
            return "## " + texto
    if parrafo.pPr is not None and parrafo.pPr.numPr is not None:
        return ("- " if seccion == "pago" else "* ") + texto
    return texto


def _titulo_vista_editor(texto):
    texto = re.sub(r"^[IVXLCDM]+\.\s*", "", texto.upper())
    return "".join(c for c in unicodedata.normalize("NFD", texto)
                   if unicodedata.category(c) != "Mn").strip()


def _titulos_vista_editor(tipo):
    titulos = {_titulo_vista_editor(titulo): clave for clave, titulo, _ in SECCIONES[tipo]}
    titulos.update({
        "REGLAMENTOS TECNICOS, NORMAS METROLOGICAS Y/O SANITARIAS, REGLAMENTOS Y DEMAS NORMAS": "normas",
        "FINALIDAD PUBLICA": "finalidad", "OBJETIVO DE LA CONTRATACION": "objetivo",
        "ALCANCE DEL SERVICIO": "alcance", "CARACTERISTICAS Y CONDICIONES DE LOS BIENES A CONTRATAR": "bienes",
        "REQUISITOS DEL PROVEEDOR": "proveedor", "REQUISITOS DEL PROVEEDOR/PERFIL DEL PROVEEDOR": "proveedor",
        "LUGAR Y PLAZO DE LA PRESTACION": "lugar", "LUGAR Y PLAZO DE EJECUCION DE LA PRESTACION": "lugar",
        "ENTREGABLES": "entregables", "CONFORMIDAD": "conformidad", "CONFORMIDAD DE LOS BIENES": "conformidad",
        "FORMA DE PAGO": "pago", "OTRAS CONSIDERACIONES PARA LA EJECUCION DE LA PRESTACION": "consideraciones",
    })
    return titulos


@metadatos_plantilla
def vista_editor_por_seccion(tipo):
    """Párrafos del Word en orden, para señalar dónde entra cada dato."""
    from app.services.tdr.editorial_notes import limpiar_notas_elaboracion
    doc = Document(ruta_plantilla(tipo))
    niveles = niveles_estilo(doc.styles.element)
    limpiar_notas_elaboracion(doc)
    filas_cabecera = set()
    for tabla in doc._element.body.iter(qn("w:tbl")):
        filas = tabla.findall(qn("w:tr"))
        for indice, fila in enumerate(filas):
            # Solo el texto directo de la fila: la tabla principal puede
            # contener tablas anidadas y no debe perder sus párrafos.
            texto_fila = "".join(
                t.text or "" for celda in fila.findall(qn("w:tc"))
                for parrafo in celda.findall(qn("w:p"))
                for t in parrafo.iter(qn("w:t"))
            )
            if re.search(r"\{\{\s*FILA_[A-Z_0-9]+\s*\}\}", texto_fila) and indice > 0:
                filas_cabecera.add(filas[indice - 1])
    por_numero = {re.match(r"^([IVXLCDM]+)\.", titulo).group(1): clave
                  for clave, titulo, _ in SECCIONES[tipo] if re.match(r"^([IVXLCDM]+)\.", titulo)}
    resultado = {clave: [] for clave, _, _ in SECCIONES[tipo]}
    actual = "generales"
    duenos = {campo: clave for clave, _, campos in SECCIONES[tipo] for campo in campos}
    duenos.update({"plazo_ejecucion_detalle": "lugar", "plazo": "lugar"})
    titulos_nuevos = _titulos_vista_editor(tipo)
    for p in doc._element.body.iter(qn("w:p")):
        if any(fila in filas_cabecera for fila in p.iterancestors(qn("w:tr"))):
            continue
        texto = " ".join("".join(t.text or "" for t in p.iter(qn("w:t"))).split())
        if not texto:
            continue
        titulo = re.match(r"^([IVXLCDM]+)\.\s*", texto, re.I)
        if titulo and titulo.group(1).upper() in por_numero:
            actual = por_numero[titulo.group(1).upper()]
            continue
        titulo_plano = _titulo_vista_editor(texto)
        if titulo_plano in titulos_nuevos:
            actual = titulos_nuevos[titulo_plano]
            continue
        marcadores_linea = re.findall(r"{{\s*(?:r\s+)?([^{}]+?)\s*}}", texto)
        if marcadores_linea:
            campo = campos_por_marcador(tipo).get(marcadores_linea[0], marcadores_linea[0])
            actual = duenos.get(campo, actual)
        texto = _linea_vista_editor(p, texto, actual, niveles)
        resultado[actual].append(texto)
    return resultado


@metadatos_plantilla
def tablas_fijas_por_seccion(tipo):
    """Cuadros de una fila editable definidos por la propia plantilla Word."""
    doc = Document(ruta_plantilla(tipo))
    lineas = vista_editor_por_seccion(tipo)
    resultado = {seccion: [] for seccion in lineas}
    patron = re.compile(r"\{\{\s*(?:r\s+)?([a-zA-Z_][a-zA-Z_0-9]*)\s*\}\}")
    for tabla in doc._element.body.iter(qn("w:tbl")):
        filas = tabla.findall(qn("w:tr"))
        if len(filas) != 2:
            continue
        encabezados = filas[0].findall(qn("w:tc"))
        valores = filas[1].findall(qn("w:tc"))
        if len(encabezados) < 2 or len(encabezados) != len(valores):
            continue
        columnas = [" ".join("".join(n.text or "" for n in c.iter(qn("w:t"))).split()) for c in encabezados]
        textos = ["".join(n.text or "" for n in c.iter(qn("w:t"))).strip() for c in valores]
        marcadores = [patron.fullmatch(texto) for texto in textos]
        if not all(columnas) or not all(marcadores):
            continue
        campos = [m.group(1) for m in marcadores]
        if any(c.startswith("FILA_") for c in campos) or len(set(campos)) != len(campos):
            continue
        anterior = tabla.getprevious()
        while anterior is not None and not "".join(n.text or "" for n in anterior.iter(qn("w:t"))).strip():
            anterior = anterior.getprevious()
        titulo = " ".join("".join(n.text or "" for n in anterior.iter(qn("w:t"))).split()) if anterior is not None else columnas[0]
        primera = "{{" + campos[0] + "}}"
        seccion = next((clave for clave, partes in lineas.items() if any(p.strip() == primera for p in partes)), None)
        if seccion:
            resultado[seccion].append({"id": campos[0], "titulo": titulo, "columnas": columnas, "campos": campos})
    return resultado


def tablas_variables_por_seccion(tipo):
    """Detecta filas {{FILA_*}} y sus encabezados sin un cat?logo fijo."""
    doc = Document(ruta_plantilla(tipo))
    lineas = vista_editor_por_seccion(tipo)
    resultado = {seccion: [] for seccion in lineas}
    patron = re.compile(r"\{\{\s*(FILA_[A-Z_0-9]+)\s*\}\}")
    for tabla in doc._element.body.iter(qn("w:tbl")):
        filas = tabla.findall(qn("w:tr"))
        for indice, fila in enumerate(filas):
            if indice == 0:
                continue
            celdas = fila.findall(qn("w:tc"))
            textos = ["".join(n.text or "" for n in c.iter(qn("w:t"))).strip() for c in celdas]
            marcador = patron.fullmatch(textos[0]).group(1) if textos and patron.fullmatch(textos[0]) else None
            if not marcador or any(textos[1:]):
                continue
            columnas = [" ".join("".join(n.text or "" for n in c.iter(qn("w:t"))).split())
                        for c in filas[indice - 1].findall(qn("w:tc"))]
            if len(columnas) < 2 or len(columnas) != len(celdas) or not all(columnas):
                continue
            seccion = next((clave for clave, partes in lineas.items()
                            if any(patron.fullmatch(p.strip()) and patron.fullmatch(p.strip()).group(1) == marcador for p in partes)), None)
            if not seccion:
                continue
            campo = marcadores_para_tipo(tipo).get(marcador, "tabla_" + marcador.removeprefix("FILA_").lower())
            resultado[seccion].append({"marcador": marcador, "campo": campo, "columnas": columnas})
    return resultado


def _registrar_campos_de_tablas():
    """Incorpora columnas nuevas de cuadros simples al formulario y al DOCX."""
    global CLAVES_POR_TIPO, CAMPOS
    SECCIONES.update(_SECCIONES_BASE)
    ETIQUETAS.clear()
    ETIQUETAS.update(_ETIQUETAS_BASE)
    CORTOS.clear()
    CORTOS.update(_CORTOS_BASE)
    TABLAS.clear()
    TABLAS.update(_TABLAS_BASE)
    MARCADORES.clear()
    MARCADORES.update(_MARCADORES_BASE)
    CLAVES_POR_TIPO = {tipo: tuple(dict.fromkeys(k for _, _, claves in secciones for k in claves))
                       for tipo, secciones in SECCIONES.items()}
    for tipo in SECCIONES:
        for seccion, tablas in tablas_variables_por_seccion(tipo).items():
            for tabla in tablas:
                campo = tabla["campo"]
                MARCADORES[tabla["marcador"]] = campo
                TABLAS.setdefault(campo, tuple(tabla["columnas"]))
                if campo not in CLAVES_POR_TIPO[tipo]:
                    SECCIONES[tipo] = tuple((clave, titulo, claves + (campo,) if clave == seccion else claves)
                                            for clave, titulo, claves in SECCIONES[tipo])
                    ETIQUETAS.setdefault(campo, "Tabla de " + tabla["marcador"].removeprefix("FILA_").replace("_", " ").title())
        for seccion, tablas in tablas_fijas_por_seccion(tipo).items():
            nuevos = [(campo, columna) for tabla in tablas for campo, columna in zip(tabla["campos"], tabla["columnas"])
                      if campo not in CLAVES_POR_TIPO[tipo]]
            if not nuevos:
                continue
            SECCIONES[tipo] = tuple((clave, titulo, claves + tuple(campo for campo, _ in nuevos) if clave == seccion else claves)
                                    for clave, titulo, claves in SECCIONES[tipo])
            for campo, columna in nuevos:
                ETIQUETAS.setdefault(campo, columna)
                CORTOS.add(campo)
    for tipo, secciones in SECCIONES.items():
        usados = variables_plantilla(tipo)
        usados.update(MARCADORES_EQUIVALENTES[tipo].values())
        usados.update(MARCADORES_CON_ESPACIO[tipo].values())
        usados.update(marcadores_para_tipo(tipo).get(m, m) for m in tuple(usados))
        SECCIONES[tipo] = tuple((clave, titulo, tuple(c for c in claves if c in usados))
                                for clave, titulo, claves in secciones)
    CLAVES_POR_TIPO = {tipo: tuple(dict.fromkeys(k for _, _, claves in secciones for k in claves))
                           for tipo, secciones in SECCIONES.items()}
    union = tuple(dict.fromkeys(k for claves in CLAVES_POR_TIPO.values() for k in claves)) + OPERATIVOS
    CAMPOS = tuple((k, ETIQUETAS[k], "ambos" if k in OPERATIVOS or all(k in claves for claves in CLAVES_POR_TIPO.values())
                    else "TDR" if k in CLAVES_POR_TIPO["TDR"] else "EETT", False) for k in union)


_SECCIONES_BASE = {tipo: tuple(secciones) for tipo, secciones in SECCIONES.items()}
_ETIQUETAS_BASE = dict(ETIQUETAS)
_CORTOS_BASE = set(CORTOS)
_TABLAS_BASE = dict(TABLAS)
_MARCADORES_BASE = dict(MARCADORES)
_registrar_campos_de_tablas()


_ESQUEMA_LOCK = RLock()


def actualizar_esquema_si_cambio():
    """Actualiza campos de cuadros cuando se reemplaza un DOCX en ejecuci?n."""
    global _HUELLA_PLANTILLAS
    with _ESQUEMA_LOCK:
        huella = tuple((tipo, ruta_plantilla(tipo).stat().st_mtime_ns, ruta_plantilla(tipo).stat().st_size)
                       for tipo in SECCIONES)
        if huella != _HUELLA_PLANTILLAS:
            _registrar_campos_de_tablas()
            _HUELLA_PLANTILLAS = huella
            return True
        return False


_HUELLA_PLANTILLAS = tuple((tipo, ruta_plantilla(tipo).stat().st_mtime_ns, ruta_plantilla(tipo).stat().st_size)
                           for tipo in SECCIONES)


_RENDER_LOCK = RLock()


def _plantilla_para_render(tipo, campos_richtext=()):
    from app.services.tdr.docx_builder import CAMPOS_RICHTEXT
    path = ruta_plantilla(tipo)
    stat = path.stat()
    schema = repr((CLAVES_POR_TIPO[tipo], MARCADORES_CON_ESPACIO[tipo], MARCADORES_RICH_LUGAR[tipo], sorted(CAMPOS_RICHTEXT)))
    signature = (str(path), stat.st_mtime_ns, stat.st_size, schema)
    with _RENDER_LOCK:
        raw = _plantilla_preparada(tipo, tuple(sorted(set(campos_richtext) - CAMPOS_RICHTEXT)), signature)
    return io.BytesIO(raw)


@lru_cache(maxsize=4)
def _plantilla_preparada(tipo, campos_richtext, signature):
    """Corrige en memoria marcadores mal escritos; el archivo Word queda intacto."""
    from app.services.tdr.docx_builder import CAMPOS_RICHTEXT
    ricos = {campo: "r " + campo for campo in CAMPOS_RICHTEXT | set(campos_richtext)
             if campo in CLAVES_POR_TIPO[tipo] and campo not in TABLAS}
    reparaciones = {**ricos, **MARCADORES_CON_ESPACIO[tipo],
                    **{campo: "r " + campo for campo in MARCADORES_RICH_LUGAR[tipo]}}
    if not reparaciones:
        return ruta_plantilla(tipo).read_bytes()
    documento = Document(ruta_plantilla(tipo))
    from app.services.tdr.editorial_notes import limpiar_notas_elaboracion
    from app.services.tdr.template_layout import normalizar_disposicion
    limpiar_notas_elaboracion(documento)
    normalizar_disposicion(documento)
    for parrafo in documento._element.body.iter(qn("w:p")):
        nodos = list(parrafo.iter(qn("w:t")))
        for anterior, nuevo in reparaciones.items():
            texto = "".join(nodo.text or "" for nodo in nodos)
            buscado = "{{" + anterior + "}}"
            inicio = texto.find(buscado)
            if inicio < 0:
                continue
            fin = inicio + len(buscado)
            posiciones = []
            cursor = 0
            for nodo in nodos:
                siguiente = cursor + len(nodo.text or "")
                posiciones.append((cursor, siguiente))
                cursor = siguiente
            primero = next(i for i, (_, limite) in enumerate(posiciones) if limite > inicio)
            ultimo = next(i for i, (_, limite) in enumerate(posiciones) if limite >= fin)
            prefijo = (nodos[primero].text or "")[:inicio - posiciones[primero][0]]
            sufijo = (nodos[ultimo].text or "")[fin - posiciones[ultimo][0]:]
            nodos[primero].text = prefijo + "{{" + nuevo + "}}" + (sufijo if primero == ultimo else "")
            for i in range(primero + 1, ultimo + 1):
                nodos[i].text = sufijo if i == ultimo else ""
    buffer = io.BytesIO()
    guardar_documento(documento, buffer)
    return buffer.getvalue()


@limitar_generacion
def generar_docx(datos, *, borrador=False):
    from app.services.tdr.docx_builder import CAMPOS_RICHTEXT, _preparar_contexto, _llenar_tabla_recursiva, _aplicar_formatos_parrafo
    tipo = datos["tipo"]
    verificar_cobertura(tipo)
    huella = hashlib.sha256(ruta_plantilla(tipo).read_bytes()).hexdigest()
    if not borrador and datos.get("_plantilla_sha256") and datos["_plantilla_sha256"] != huella:
        raise ValueError("La plantilla cambió mientras se preparaba el documento. Guarde de nuevo para usar la versión vigente.")
    params = {k: datos.get(k) or "" for k in CLAVES_POR_TIPO[tipo] if k not in TABLAS}
    for marcador, campo in MARCADORES_EQUIVALENTES[tipo].items():
        params[marcador] = params.get(campo, "")
    if tipo == "TDR" and str(params.get("plazo_ejecucion_detalle") or "").isdigit():
        params["plazo_ejecucion_detalle"] = f'{params["plazo_ejecucion_detalle"]} días calendario'
    campos_editor = {campo for campo, valor in params.items() if isinstance(valor, str)
                    and ("[[p:" in valor or "**" in valor or "\n" in valor)}
    preparada = _plantilla_para_render(tipo, campos_editor)
    doc = DocxTemplate(preparada)
    doc.docx = clonar_plantilla_publica(preparada.getvalue())
    with ZipFile(ruta_plantilla(tipo)) as plantilla_zip:
        xml_plantilla = etree.fromstring(plantilla_zip.read("word/document.xml"))
    texto_plantilla = "".join(xml_plantilla.itertext())
    campos_richtext = set(re.findall(r"\{\{\s*r\s+([a-z_][a-z_0-9]*)\s*\}\}", texto_plantilla))
    campos_richtext.update(MARCADORES_RICH_LUGAR[tipo])
    campos_richtext.update(CAMPOS_RICHTEXT & set(params))
    campos_richtext.update(campos_editor)
    marcadores = marcadores_para_tipo(tipo)
    doc.render(_preparar_contexto(params, marcadores, campos_richtext), jinja_env=Environment(undefined=StrictUndefined), autoescape=True)
    from app.services.tdr.template_layout import normalizar_disposicion, restaurar_grids_xml
    restaurar_grids_xml(xml_plantilla.find(qn('w:body')), doc.docx)
    for marcador, campo in marcadores.items():
        if campo not in CLAVES_POR_TIPO[tipo]:
            continue
        filas = datos.get(campo) or []
        if not isinstance(filas, list):
            filas = leer_tabla({campo: filas}, campo, tipo)
        texto = "No aplica" if campo == "penalidades_otras" else ""
        _llenar_tabla_recursiva(doc.tables, "___" + marcador.removeprefix("FILA_") + "___", filas or [[texto] + [""] * (len(columnas(campo, tipo))-1)])
    _aplicar_formatos_parrafo(doc.docx)
    normalizar_disposicion(doc.docx)
    # docxtpl puede emitir propiedades de run fuera del orden OOXML.
    # Writer lo tolera, pero Microsoft Word puede rechazar el archivo.
    orden_run = (
        "rStyle", "rFonts", "b", "bCs", "i", "iCs", "caps", "smallCaps",
        "strike", "dstrike", "outline", "shadow", "emboss", "imprint",
        "noProof", "snapToGrid", "vanish", "webHidden", "color",
        "spacing", "w", "kern", "position", "sz", "szCs", "highlight",
        "u", "effect", "bdr", "shd", "fitText", "vertAlign", "rtl",
        "cs", "em", "lang", "eastAsianLayout", "specVanish", "oMath",
    )
    posiciones = {qn(f"w:{nombre}"): indice for indice, nombre in enumerate(orden_run)}
    for rpr in doc.docx._element.iter(qn("w:rPr")):
        rpr[:] = sorted(rpr, key=lambda elemento: posiciones.get(elemento.tag, len(posiciones)))
    buffer = io.BytesIO()
    guardar_plantilla(doc, buffer)
    raw = buffer.getvalue()
    _validar_marcadores_resueltos(raw)
    return raw


def _validar_marcadores_resueltos(raw: bytes) -> None:
    with ZipFile(io.BytesIO(raw)) as z:
        for nombre in z.namelist():
            if nombre.startswith("word/") and nombre.endswith(".xml"):
                texto = "".join(etree.fromstring(z.read(nombre)).itertext())
                if re.search(r"{{|___[A-Z_0-9]+___|\[\[p:[^\]]*\]\]", texto):
                    raise ValueError("El documento contiene un marcador sin resolver.")


def pdf_desde_docx(raw, codigo, version):
    """Convierte el mismo Word que se conserva; no añade cabeceras ni estilos propios."""
    from app.services.docx_pdf import convertir_docx_a_pdf
    return convertir_docx_a_pdf(raw)
