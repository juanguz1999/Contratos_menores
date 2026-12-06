"""Configuración específica para EETT de Bienes/Suministros.

Portado tal cual del generador standalone TDR_AMSAC: los prompts ya están
afinados para Ley N.° 32069 y D.S. N.° 009-2025-EF, así que no se
reformulan aquí.
"""

from typing import Any, Mapping

CAMPOS_IA = [
    "finalidad_publica", "objetivo", "caracteristicas_tecnicas",
    "condiciones_operacion", "normas_reglamentos",
    "embalaje_rotulado_general", "embalaje", "rotulado",
    "transporte", "seguros_bienes",
    "disponibilidad_servicios_repuestos",
    "acondicionamiento", "garantia_comercial", "muestras",
    "prestaciones_accesorias", "monto_facturado", "bienes_similares", "perfil_proveedor",
    "entregables_descripcion", "modalidad_pago",
    "medidas_control", "penalidades_otras",
    "descripcion_bienes_items",
    "plazo_entrega_detalle",
    "documentacion_pago", "presentacion_documentos",
    "sistema_entrega",
    "obligaciones_contratista", "obligaciones_entidad",
    "formula_reajuste",
]


def recoger_params(form: Mapping[str, Any], params_comunes: dict[str, Any]) -> dict[str, Any]:
    params = dict(params_comunes)
    params["tipo_documento"] = "bienes"
    params["descripcion_bienes_items"] = form.get("descripcion_bienes_items", "")
    params["embalaje_rotulado_general"] = form.get("embalaje_rotulado_general", "")
    params["embalaje"] = form.get("embalaje", "")
    params["rotulado"] = form.get("rotulado", "")
    params["transporte"] = form.get("transporte", "")
    params["seguros_bienes"] = form.get("seguros_bienes", "")
    params["disponibilidad_servicios_repuestos"] = form.get("disponibilidad_servicios_repuestos", "")
    params["acondicionamiento"] = form.get("acondicionamiento", "")
    params["garantia_comercial"] = form.get("garantia_comercial", "")
    params["muestras"] = form.get("muestras", "")
    params["medidas_control"] = form.get("medidas_control", "")
    params["entregables_descripcion"] = form.get("entregables_descripcion", "")
    return params


def build_prompt_lote1(p: dict[str, Any], reglas_y_datos: str) -> str:
    """Lote 1: campos descriptivos del bien (9 campos)."""
    return (
        f"Redacta una EETT para adquisición de BIENES de AMSAC.\n\n"
        f"{reglas_y_datos}"
        f"JSON (solo estos 10 campos):\n"
        f'{{\n'
        f'    "finalidad_publica": "1-2 párrafos explicando el PROPÓSITO y JUSTIFICACIÓN de la adquisición. Debes considerar internamente la alineación con el Plan Estratégico Institucional (PEI) y Plan Operativo Institucional (POI) de AMSAC para que el contenido esté orientado a los objetivos institucionales, PERO NO mencionar PEI, POI ni instrumentos de planificación en el texto generado. Describir: (i) qué necesidad institucional satisface, (ii) cómo contribuye a la misión de AMSAC en remediación ambiental de pasivos mineros, (iii) qué beneficio operativo o estratégico generará. Redactar en tono institucional formal",\n'
        f'    "objetivo": "1 párrafo claro que describa QUÉ se busca lograr con la adquisición (resultado concreto). Debe responder: ¿para qué se compra este bien? Evitar redundar con la finalidad. Enfocarse en el RESULTADO OPERATIVO",\n'
        f'    "descripcion_bienes_items": ["1 | Cod | Cantidad | Descripción del bien (SE DEBE COMPLETAR ESTA COLUMNA obligatoriamente con características técnicas detalladas, compatibilidad, rendimiento, presentación, y condición NUEVO SIN USO)"],\n'
        f'    "caracteristicas_tecnicas": "Especificaciones DETALLADAS y ESTRUCTURADAS por categorías:\n- Dimensiones\n- Material/textura/color\n- Especificaciones eléctricas\n- Unidad de medida\n- Presentación\n- Accesorios incluidos\n- Compatibilidad\nSolo categorías relevantes al bien",\n'
        f'    "condiciones_operacion": "Requisitos de uso, compatibilidad, software, condiciones ambientales",\n'
        f'    "normas_reglamentos": "Identificar y redactar de manera específica las normas técnicas, metrológicas, sanitarias o reglamentos aplicables al tipo de bien en el Perú. Incluir referencias concretas cuando corresponda (por ejemplo: normas ISO, IEC, ASTM, NTP, o equivalentes). Para consumibles de impresión, considerar normas como ISO/IEC 19752, ISO/IEC 19798 u otras aplicables al rendimiento y calidad. No responder de forma genérica. Si no existen normas específicas aplicables, indicar expresamente “No aplica” con una breve justificación técnica",\n'
        f'    "embalaje_rotulado_general": "Si la prestación comprende embalaje y/o rotulado (1 oración)",\n'
        f'    "embalaje": "Requisitos de embalaje: tipo, protección contra daños",\n'
        f'    "rotulado": "Requisitos de rotulado: etiquetas con marca, modelo, serie, fabricación, origen",\n'
        f'    "transporte": "Quién asume costo, tipo de transporte, cuidados especiales"\n'
        f'}}'
    )


def build_prompt_lote2(p: dict[str, Any], reglas_y_datos: str) -> str:
    """Lote 2: campos contractuales y administrativos (13 campos)."""
    return (
        f"Redacta campos contractuales de una EETT para adquisición de BIENES de AMSAC.\n\n"
        f"{reglas_y_datos}"
        f"JSON (solo estos 13 campos):\n"
        f'{{\n'
        f'    "seguros_bienes": "Tipo de seguro requerido o No aplica",\n'
        f'    "disponibilidad_servicios_repuestos": "Período mínimo de repuestos según vida útil o No aplica",\n'
        f'    "acondicionamiento": "Montaje o instalación según fabricante o No aplica",\n'
        f'    "garantia_comercial": "DECIDE: Si son equipos electrónicos, tecnológicos, maquinaria, vehículos, mobiliario o bienes durables → formato: a) Alcance: [defectos diseño/fabricación, averías, fallas]. b) Condiciones: [procedimiento y prestación del proveedor]. c) Período: [meses o años]. d) Inicio del cómputo: [desde conformidad u otra fecha]. Si son consumibles/papel/tóner/útiles → No se requiere garantía comercial para la presente contratación",\n'
        f'    "muestras": "Si se requiere: cantidad y condiciones, o No aplica",\n'
        f'    "prestaciones_accesorias": "Mantenimiento, soporte, capacitación o No aplica",\n'
        f'    "monto_facturado": "OBLIGATORIO. Expresar el monto facturado acumulado hasta 3 veces la cuantía en el siguiente formato exacto: S/ 6,400.00 (Seis mil cuatrocientos con 00/100 soles). No usar palabras adicionales ni cambiar el formato",\n'
        f'    "bienes_similares": "OBLIGATORIO. Listar exactamente de 2 a 3 bienes similares al objeto de la contratación, en una sola línea, separados por comas, sin frases introductorias",\n'
        f'    "plazo_entrega_detalle": "Redactar un párrafo profesional de 3-4 oraciones sobre el plazo y condiciones de entrega de los bienes. Debe seguir esta estructura: (1) Confirmar el plazo de entrega de ' + p.get("plazo", "N/A") + ' indicando que se contabiliza desde el día siguiente de la notificación de la orden de compra, o hasta completar el volumen total, lo que ocurra primero. (2) Indicar que la entrega debe realizarse en el lugar establecido en el documento, coordinada con el especialista responsable designado por AMSAC. (3) Mencionar que el contratista debe garantizar el cumplimiento del plazo, siendo responsable de demoras, perjuicios o incumplimientos por retraso injustificado. NO usar placeholders ni corchetes. Redactar en tono institucional formal y completo",\n'
        f'    "perfil_proveedor": "OBLIGATORIO, NUNCA poner No aplica. Redactar así: El proveedor deberá acreditar un monto facturado acumulado de hasta [indicar máximo 3 veces el monto referencial] en la venta de [indicar bienes iguales o similares específicos], durante los últimos 10 años. Se consideran bienes similares: [listar 2-3 tipos de bienes similares al requerido]. La experiencia se acreditará con comprobantes de pago, contratos u órdenes de compra con su respectiva conformidad",\n'
        f'    "modalidad_pago": "Según Art. 130: suma alzada, precios unitarios o tarifas",\n'
        f'    "medidas_control": "Lista de medidas de control como viñetas con guión. Estructurar así:\\n- Tipo: [programadas/inopinadas]\\n- Quién las realiza: [especialista responsable del área usuaria]\\n- Dónde: [lugar de entrega de los bienes]\\n- Alcance: [verificar calidad, cantidad, características técnicas de los bienes entregados]\\n- Áreas que coordinarán con el contratista: [área usuaria]\\n- Área responsable de las medidas: [área usuaria]\\n- Área que brinda conformidad: [área que otorga conformidad]",\n'
        f'    "entregables_descripcion": ["N°1 | Cantidad del bien | Descripción del bien | Plazo de entrega en días calendario"],\n'
        f'    "penalidades_otras": ["1 | Supuesto | Forma cálculo 0.5%-2% | Verificación", "2 | Supuesto | Forma cálculo | Verificación"],\n'
        f'    "documentacion_pago": "Lista de documentación ADICIONAL requerida para el pago de bienes (NO incluir recepción/verificación, conformidad ni comprobante de pago, ya están fijos en la plantilla). Generar como viñetas con guión según la forma de pago (' + p.get("forma_pago", "N/A") + ') y el tipo de bien. Ejemplo:\\n- Acta de entrega firmada por el contratista y el almacén\\n- Guía de remisión\\n- Certificado de garantía emitido por el fabricante\\n- Manual técnico o ficha técnica del bien\\n- Certificado de origen del bien (si aplica)",\n'
        f'    "presentacion_documentos": "Redactar el párrafo completo de cómo y dónde el contratista debe presentar la documentación restante. Considerar que AMSAC tiene mesa de partes virtual. Incluir: medio de presentación (mesa de partes virtual de Activos Mineros SAC), horario (lunes a viernes de 8:00 am a 4:30 pm), formato (archivo digital en formato PDF y archivos editables/auditables nativos), atención al área solicitante",\n'
        f'    "sistema_entrega": "Determinar el sistema de entrega según el Artículo 129 del Reglamento de la Ley N° 32069 específicamente para BIENES Y SUMINISTROS. Los sistemas posibles son: Llave en mano (instalación + puesta en funcionamiento), Llave en mano con mantenimiento (incluye mantenimiento del equipo), Suministro con comodato (proveedor entrega equipo en comodato), Diseño de la operación y mantenimiento, Gestión de instalaciones. Si ninguno aplica al bien (caso más común en suministros, tóner, papel, útiles): No aplica",\n'
        f'    "obligaciones_contratista": "Lista de obligaciones del contratista como viñetas con guión. SIEMPRE incluir estas obligaciones base y adaptar/agregar específicas según el tipo de bien:\\n- No estar comprendido en ninguno de los impedimentos señalados en la Ley y su Reglamento\\n- El postor o el representante legal del postor, como persona jurídica o natural, o miembro de un consorcio, no debe haber sido denunciado penal o administrativamente por AMSAC por la presentación de documentación falsa, adulterada o inexacta en un proceso de selección\\n- Cumplir con la entrega de los bienes según las características y plazos establecidos en las Especificaciones Técnicas\\n- Garantizar que los bienes entregados sean nuevos, sin uso, en empaque original y libres de defectos\\n- Asumir total responsabilidad por la calidad, originalidad y conformidad de los bienes entregados\\n- [Si aplica entrega/instalación en sitio: Contratar seguros SCTR Salud y Pensión y proveer EPP al personal]\\n- [2-3 obligaciones específicas según el tipo de bien: garantía técnica, soporte post-venta, capacitación, etc.]",\n'
        f'    "obligaciones_entidad": "Lista de obligaciones de AMSAC como viñetas con guión:\\n- Cumplir con los pagos de acuerdo con las condiciones establecidas en las Especificaciones Técnicas\\n- Brindar y proporcionar toda la información relacionada con la adquisición contratada de manera oportuna\\n- Designar al administrador de contrato responsable de velar por la correcta recepción y verificación de los bienes\\n- Vigilar que la entrega se ejecute de acuerdo con las Especificaciones Técnicas y plazos pactados\\n- Recibida la entrega, el administrador de contrato emitirá la conformidad correspondiente para el pago respectivo\\n- Facilitar el acceso a las instalaciones de recepción de bienes en horario establecido",\n'
        f'    "formula_reajuste": "Según el numeral 136.2 del Artículo 136 del Reglamento de la Ley N° 32069, las fórmulas de reajuste solo aplican para contratos de ejecución PERIÓDICA o CONTINUADA (ej: suministros recurrentes, combustible mensual, alimentación periódica). Evaluar si el bien descrito es de adquisición única o periódica. Si es periódica: indicar fórmula de reajuste conforme a la variación del Índice de Precios al Consumidor (IPC) del INEI. Si es adquisición única (caso más común): No aplica"\n'
        f'}}'
    )
