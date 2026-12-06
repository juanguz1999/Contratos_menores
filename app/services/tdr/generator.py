"""Orquesta el flujo completo: leer el formulario, completar con IA si se
pidió, y armar el .docx final. Es lo único que el router `app.routes.tdr`
necesita llamar.
"""

from dataclasses import dataclass, field
from typing import Any, Mapping

from app.services.tdr import config_bienes, config_servicios, docx_builder, ia

CONFIGS = {
    "servicios": config_servicios,
    "bienes": config_bienes,
}


def _recoger_params_comunes(form: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "area_usuaria": form.get("area_usuaria", ""),
        "actividad_poi": form.get("actividad_poi", ""),
        "denominacion": form.get("denominacion", ""),
        "numero_cmn": form.get("numero_cmn", ""),
        "plazo": form.get("plazo", ""),
        "monto": form.get("monto", ""),
        "forma_pago": form.get("forma_pago", ""),
        "modalidad_pago": form.get("modalidad_pago", ""),
        "lugar_ejecucion": form.get("lugar_ejecucion", ""),
        "area_conformidad": form.get("area_conformidad", ""),
        "plazo_conformidad": form.get("plazo_conformidad", "7"),
        "admin_titular": form.get("admin_titular", ""),
        "admin_suplente": form.get("admin_suplente", ""),
        "fuente_financiamiento": form.get("fuente_financiamiento", ""),
        "centro_costo": form.get("centro_costo", ""),
        "clasificador": form.get("clasificador", ""),
        "cuenta_contable": form.get("cuenta_contable", ""),
        "cod_proyecto": form.get("cod_proyecto", ""),
        "componente": form.get("componente", ""),
        "contexto": form.get("contexto", ""),
        "usar_ia": form.get("usar_ia", "off"),
        "normas_reglamentos": form.get("normas_reglamentos", ""),
        "prestaciones_accesorias": form.get("prestaciones_accesorias", ""),
        "area_recepcion": form.get("area_recepcion", ""),
    }


def _recoger_params(form: Mapping[str, Any], tipo: str) -> dict[str, Any]:
    comunes = _recoger_params_comunes(form)
    return CONFIGS[tipo].recoger_params(form, comunes)


MARCA_PENDIENTE = "[COMPLETAR MANUALMENTE]"

# Nombres legibles de los campos que la IA completa (CAMPOS_IA de
# config_servicios / config_bienes), para avisar al usuario cuáles quedaron
# con la marca de pendiente. Un campo sin etiqueta se muestra por su nombre.
ETIQUETAS_CAMPOS: dict[str, str] = {
    "finalidad_publica": "Finalidad pública",
    "objetivo": "Objetivo de la contratación",
    "alcance_caracteristicas": "Alcance y características del servicio",
    "descripcion_servicio_items": "Descripción del servicio (ítems)",
    "descripcion_bienes_items": "Descripción de bienes (ítems)",
    "actividades": "Actividades",
    "plan_trabajo": "Plan de trabajo",
    "seguros": "Seguros requeridos",
    "seguros_bienes": "Seguros",
    "normas_reglamentos": "Normas y reglamentos aplicables",
    "prestaciones_accesorias": "Prestaciones accesorias",
    "monto_facturado": "Monto facturado (experiencia del postor)",
    "servicios_similares": "Servicios similares",
    "bienes_similares": "Bienes similares",
    "personal_clave_perfil": "Perfil del personal clave",
    "perfil_proveedor": "Perfil del proveedor",
    "equipamiento": "Equipamiento requerido",
    "infraestructura": "Infraestructura requerida",
    "entregables_descripcion": "Entregables",
    "modalidad_pago": "Modalidad de pago",
    "sistema_entrega": "Sistema de entrega",
    "formula_reajuste": "Fórmula de reajuste",
    "documentacion_pago": "Documentación para el pago",
    "presentacion_documentos": "Presentación de documentos",
    "medidas_control": "Medidas de control",
    "penalidades_otras": "Otras penalidades",
    "obligaciones_contratista": "Obligaciones del contratista",
    "obligaciones_entidad": "Obligaciones de la entidad",
    "plazo_ejecucion_detalle": "Detalle del plazo de ejecución",
    "plazo_entrega_detalle": "Detalle del plazo de entrega",
    "caracteristicas_tecnicas": "Características técnicas",
    "condiciones_operacion": "Condiciones de operación",
    "embalaje_rotulado_general": "Embalaje y rotulado (general)",
    "embalaje": "Embalaje",
    "rotulado": "Rotulado",
    "transporte": "Transporte",
    "disponibilidad_servicios_repuestos": "Disponibilidad de servicios y repuestos",
    "acondicionamiento": "Acondicionamiento / instalación",
    "garantia_comercial": "Garantía comercial",
    "muestras": "Muestras",
}


@dataclass
class ResumenGeneracion:
    """Lo que el usuario debe saber del documento recién generado."""

    usar_ia: bool = False
    lotes_ia: int = 0
    lotes_ia_fallidos: int = 0
    campos_pendientes: list[str] = field(default_factory=list)

    @property
    def ia_fallida(self) -> bool:
        return self.lotes_ia_fallidos > 0

    @property
    def etiquetas_pendientes(self) -> list[str]:
        return [ETIQUETAS_CAMPOS.get(c, c) for c in self.campos_pendientes]


def _asegurar_campos(params: dict[str, Any], tipo: str) -> dict[str, Any]:
    for campo in CONFIGS[tipo].CAMPOS_IA:
        valor = params.get(campo)
        if not valor or (isinstance(valor, str) and not valor.strip()):
            params[campo] = MARCA_PENDIENTE
    return params


def _campos_pendientes(params: dict[str, Any], tipo: str) -> list[str]:
    """Campos de CAMPOS_IA que quedaron con la marca [COMPLETAR MANUALMENTE]."""
    return [
        campo for campo in CONFIGS[tipo].CAMPOS_IA
        if isinstance(params.get(campo), str) and MARCA_PENDIENTE in params[campo]
    ]


async def _procesar_ia_completo(params: dict[str, Any], tipo: str) -> tuple[int, int]:
    """Consulta la IA por lotes. Devuelve (lotes consultados, lotes fallidos).

    Un lote falla cuando ningún proveedor respondió (`consultar_ia_json`
    devuelve {"error": ...}); sus campos se quedan con la marca de pendiente.
    """
    config = CONFIGS[tipo]
    reglas = ia.build_reglas_y_datos(params)

    constructores = [config.build_prompt_lote1, config.build_prompt_lote2]
    if hasattr(config, "build_prompt_lote3"):
        constructores.append(config.build_prompt_lote3)

    fallidos = 0
    for construir in constructores:
        respuesta = await ia.consultar_ia_json(construir(params, reglas))
        if not isinstance(respuesta, dict) or "error" in respuesta:
            fallidos += 1
            continue
        ia.aplicar_ia(params, respuesta, tipo)
    return len(constructores), fallidos


async def generar_tdr_o_eett_con_resumen(
    form: Mapping[str, Any], tipo: str,
) -> tuple[bytes, str, ResumenGeneracion]:
    """form -> (bytes, nombre_archivo, resumen de IA y campos pendientes)."""
    if tipo not in CONFIGS:
        raise ValueError(f"Tipo de documento no válido: {tipo}")

    params = _recoger_params(form, tipo)
    params = _asegurar_campos(params, tipo)
    resumen = ResumenGeneracion(usar_ia=params.get("usar_ia") == "on")

    if resumen.usar_ia:
        resumen.lotes_ia, resumen.lotes_ia_fallidos = await _procesar_ia_completo(params, tipo)
        # La IA pudo devolver campos vacíos: vuelven a quedar como pendientes.
        params = _asegurar_campos(params, tipo)

    resumen.campos_pendientes = _campos_pendientes(params, tipo)
    contenido, nombre = docx_builder.generar_documento(params, tipo)
    return contenido, nombre, resumen


async def generar_tdr_o_eett(form: Mapping[str, Any], tipo: str) -> tuple[bytes, str]:
    """Compatibilidad: form -> (bytes, nombre_archivo), sin el resumen."""
    contenido, nombre, _resumen = await generar_tdr_o_eett_con_resumen(form, tipo)
    return contenido, nombre
