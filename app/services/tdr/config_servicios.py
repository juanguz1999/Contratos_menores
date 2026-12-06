"""Configuración específica para TDR de Servicios/Consultorías.

Portado tal cual del generador standalone TDR_AMSAC: los prompts ya están
afinados para Ley N.° 32069 y D.S. N.° 009-2025-EF, así que no se
reformulan aquí.
"""

from typing import Any, Mapping

CAMPOS_IA = [
    "finalidad_publica", "objetivo", "alcance_caracteristicas",
    "descripcion_servicio_items",
    "actividades", "plan_trabajo", "seguros",
    "normas_reglamentos", "prestaciones_accesorias",
    "monto_facturado", "servicios_similares",
    "personal_clave_perfil",
    "equipamiento", "infraestructura",
    "entregables_descripcion", "modalidad_pago",
    "sistema_entrega", "formula_reajuste",
    "documentacion_pago", "presentacion_documentos",
    "medidas_control", "penalidades_otras",
    "obligaciones_contratista", "obligaciones_entidad",
    "plazo_ejecucion_detalle",
]


def recoger_params(form: Mapping[str, Any], params_comunes: dict[str, Any]) -> dict[str, Any]:
    params = dict(params_comunes)
    params["tipo_documento"] = "servicios"
    params["descripcion_servicio_items"] = form.get("descripcion_servicio_items", "")
    params["plan_trabajo"] = form.get("plan_trabajo", "")
    params["seguros"] = form.get("seguros", "")
    params["equipamiento"] = form.get("equipamiento", "")
    params["infraestructura"] = form.get("infraestructura", "")
    params["entregables_descripcion"] = form.get("entregables_descripcion", "")
    params["medidas_control"] = form.get("medidas_control", "")
    params["monto_facturado"] = form.get("monto_facturado", "")
    params["servicios_similares"] = form.get("servicios_similares", "")
    return params


def build_prompt_lote1(p: dict[str, Any], reglas_y_datos: str) -> str:
    """Lote 1: campos descriptivos del servicio (10 campos)."""
    return (
        f"Redacta un TDR para contratación de SERVICIO/CONSULTORÍA de AMSAC.\n\n"
        f"{reglas_y_datos}"
        f"JSON (solo estos 10 campos):\n"
        f'{{\n'
        f'    "finalidad_publica": "1-2 párrafos explicando el PROPÓSITO y JUSTIFICACIÓN del servicio. Debes considerar internamente la alineación con el Plan Estratégico Institucional (PEI) y Plan Operativo Institucional (POI) de AMSAC para que el contenido esté orientado a los objetivos institucionales, PERO NO mencionar PEI, POI ni instrumentos de planificación en el texto generado. Describir: (i) qué necesidad institucional resuelve, (ii) cómo contribuye a la misión de AMSAC en remediación ambiental de pasivos mineros, (iii) qué beneficio concreto generará. Redactar en tono institucional formal",\n'
        f'    "objetivo": "1 párrafo conciso del propósito GENERAL del servicio. Empieza con verbo infinitivo (Ejecutar, Contratar, Implementar...)",\n'
        f'    "alcance_caracteristicas": "Descripción DETALLADA del servicio estructurada en párrafos:\\n- Alcance general del servicio\\n- Características técnicas basadas en desempeño y funcionalidad\\n- Condiciones de ejecución\\n- Metodología esperada\\nNO incluir requisitos del proveedor ni personal clave aquí",\n'
        f'    "descripcion_servicio_items": ["1 | 1 | Diagnóstico de situación actual e identificación de hallazgos", "2 | 1 | Elaboración del plan de subsanación de observaciones", "3 | 1 | Acompañamiento en la implementación de controles correctivos. IMPORTANTE: generar ítems REALES según el servicio con 3 valores separados por | (Ítem | Cantidad | Descripción), NO copiar este ejemplo"],\n'
        f'    "actividades": ["Actividad 1 con verbo de acción (Elaborar, Analizar, Presentar, Implementar, Evaluar...)", "Actividad 2", "Actividad 3", "Actividad 4", "Actividad 5"],\n'
        f'    "plan_trabajo": "El contratista deberá presentar un plan de trabajo dentro de los [5-10] días calendario posteriores a la notificación de la orden de servicio, el cual deberá incluir como mínimo: (i) cronograma detallado de actividades con hitos y fechas, (ii) metodología de trabajo, (iii) recursos asignados (personal y equipamiento), (iv) entregables parciales con sus plazos. El plan de trabajo deberá ser aprobado por el administrador del contrato antes del inicio de la ejecución del servicio",\n'
        f'    "seguros": "Indicar seguros requeridos según la naturaleza del servicio. Para trabajo presencial o en campo: SCTR Salud y SCTR Pensión vigentes durante toda la ejecución del servicio. Para consultoría remota: No aplica",\n'
        f'    "normas_reglamentos": "Listar normas aplicables como viñetas con guión:\\n- Ley N° 32069 - Ley de Contrataciones del Estado\\n- D.S. N° 009-2025-EF - Reglamento de la Ley de Contrataciones\\n- [Normas técnicas específicas del servicio]\\nSi no hay normas específicas adicionales: No aplica normas técnicas específicas adicionales",\n'
        f'    "prestaciones_accesorias": "Describir prestaciones adicionales a la prestación principal como viñetas con guión:\\n- Capacitación a [X] funcionarios de AMSAC en [tema]\\n- Transferencia de conocimiento y documentación\\n- Soporte técnico post-servicio por [X] días\\nSi no aplica: No se requieren prestaciones accesorias para el presente servicio",\n'
        f'    "equipamiento": "Listar equipamiento que debe proveer el contratista como viñetas con guión, o indicar: No aplica. El contratista utilizará sus propios equipos y herramientas para la ejecución del servicio"\n'
        f'}}'
    )


def build_prompt_lote2(p: dict[str, Any], reglas_y_datos: str) -> str:
    """Lote 2: campos contractuales (10 campos)."""
    return (
        f"Redacta campos contractuales de un TDR para SERVICIO/CONSULTORÍA de AMSAC.\n\n"
        f"{reglas_y_datos}"
        f"INSTRUCCIONES PARA personal_clave_perfil:\n"
        f"- SIEMPRE generar al menos 1 personal clave, sin excepciones\n"
        f"- Estructura: número (12.1.1, 12.1.2...), cargo, a) Actividades (viñetas), b) Perfil (carreras, título, experiencia), c) Acreditación (SUNEDU con mismas carreras, capacitación, experiencia)\n"
        f"- Si hay más de 1 personal clave, repetir estructura completa con 12.1.2, 12.1.3, etc.\n"
        f"- NO copiar estas instrucciones en el texto generado\n\n"
        f"JSON (solo estos 10 campos):\n"
        f'{{\n'
        f'    "monto_facturado": "Calcular máximo 3 veces el monto referencial ({p.get("monto", "N/A")}). Formato EXACTO: S/ [número con comas] ([número en letras] con 00/100 soles). Ejemplo si monto es 35,000: S/ 105,000.00 (ciento cinco mil con 00/100 soles). Si no hay monto: [COMPLETAR MONTO EN NÚMEROS Y LETRAS]",\n'
        f'    "servicios_similares": "Lista de 3-5 servicios similares al contratado, como viñetas con guión:\\n- [Servicio similar 1 específico y concreto]\\n- [Servicio similar 2]\\n- [Servicio similar 3]\\n- [Servicio similar 4]",\n'
        f'    "personal_clave_perfil": "12.1.1 Personal 1 – Consultor Senior TI\\na) Actividades\\n- Realizar el diagnóstico de brechas del SGSI\\n- Elaborar el plan de implementación\\n- Acompañar al equipo durante la ejecución\\n- Presentar informes de avance\\nb) Perfil\\nProfesional Titulado o Bachiller en Ingeniería de Sistemas, Ingeniería Informática, Ingeniería Electrónica o Ingeniería de Software.\\nLa profesión requerida se acreditará con copia del título profesional o bachiller. De corresponder, la colegiatura y la habilitación será presentada para inicio efectivo del servicio.\\nContar con experiencia mínima de 3 años como Consultor responsable de implementación de sistemas de gestión relacionados a Servicio de implementación ISO 27001 y/o Consultorías en SGSI y/o Servicios de Seguridad de la Información.\\nc) Acreditación\\nEl título profesional o grado de Bachiller en Ingeniería de Sistemas, Ingeniería Informática, Ingeniería Electrónica o Ingeniería de Software será verificado por los evaluadores en el Registro Nacional de Grados Académicos y Títulos Profesionales en el portal web de la Superintendencia Nacional de Educación Superior Universitaria - SUNEDU.\\nLa capacitación se acreditará con copia simple de constancias, certificados u otros documentos, según corresponda.\\nLa experiencia del personal clave se acreditará con cualquiera de los siguientes documentos: (i) copia simple de contratos y su respectiva conformidad o (ii) constancias o (iii) certificados o (iv) cualquier otra documentación que, de manera fehaciente demuestre la experiencia del personal propuesto.",\n'
        f'    "infraestructura": "Describir infraestructura requerida, o indicar: No aplica. AMSAC proporcionará los espacios necesarios para reuniones de coordinación en sus instalaciones",\n'
        f'    "modalidad_pago": "Según Art. 130 del Reglamento de la Ley N° 32069, las modalidades de pago para bienes y servicios son ÚNICAMENTE: a) Suma alzada, b) Precios unitarios, c) Esquema mixto, d) Tarifas, e) En base a porcentajes, f) En base a un honorario fijo y una comisión de éxito, g) Pago por consumo. NO confundir con los sistemas de entrega del Art. 129 (Llave en mano NO es modalidad de pago). Responder SOLO con el nombre de la modalidad que corresponda",\n'
        f'    "sistema_entrega": "Determinar el sistema de entrega según el Artículo 129 del Reglamento de la Ley N° 32069 (D.S. N° 009-2025-EF) específicamente para BIENES Y SERVICIOS (NO confundir con el artículo de obras). Los sistemas posibles incluyen: Llave en mano, Llave en mano con mantenimiento, Suministro con comodato, Diseño de la operación y mantenimiento, Gestión de instalaciones. Si ninguno de estos sistemas aplica al servicio descrito: No aplica",\n'
        f'    "formula_reajuste": "Según el numeral 136.2 del Artículo 136 del Reglamento de la Ley N° 32069 (D.S. N° 009-2025-EF), las fórmulas de reajuste solo aplican para contratos de ejecución PERIÓDICA o CONTINUADA. Evaluar si el servicio descrito es de ejecución periódica o continuada. Si lo es: indicar la fórmula de reajuste conforme a la variación del Índice de Precios al Consumidor según corresponda. Si NO es periódico ni continuado (que es lo más común en servicios puntuales y consultorías): No aplica",\n'
        f'    "entregables_descripcion": ["1 | Informe de diagnóstico | Análisis de situación actual y hallazgos identificados | 10 días calendario", "2 | Informe final | Resultados, conclusiones y recomendaciones | 30 días calendario. IMPORTANTE: generar entregables REALES según el servicio con 4 valores separados por |, NO copiar este ejemplo"],\n'
        f'    "penalidades_otras": ["1 | Supuesto concreto de incumplimiento según el servicio | Porcentaje entre 0.5% y 2% del monto del contrato por cada día de retraso | Informe del administrador del contrato", "2 | Otro supuesto concreto | Porcentaje entre 0.5% y 2% | Medio de verificación. SIEMPRE generar al menos 2 penalidades REALES según el servicio, NO copiar este ejemplo"],\n'
        f'    "plazo_ejecucion_detalle": "Redactar un párrafo profesional de 3-4 oraciones sobre el plazo y condiciones de ejecución del servicio. Debe seguir esta estructura: (1) Confirmar el plazo de ejecución de ' + p.get("plazo", "N/A") + ' indicando que se contabiliza desde el día siguiente de la notificación de la orden de servicio. (2) Indicar que el servicio debe ejecutarse en el lugar establecido, coordinado con el administrador del contrato designado por AMSAC. (3) Mencionar que el contratista debe garantizar el cumplimiento del plazo establecido, siendo responsable de las demoras o incumplimientos por retraso injustificado. NO usar placeholders ni corchetes. Redactar en tono institucional formal y completo"\n'
        f'}}'
    )


def build_prompt_lote3(p: dict[str, Any], reglas_y_datos: str) -> str:
    """Lote 3: obligaciones, medidas, documentación de pago (5 campos)."""
    return (
        f"Redacta obligaciones, medidas de control y documentación de pago de un TDR para SERVICIO/CONSULTORÍA de AMSAC.\n\n"
        f"{reglas_y_datos}"
        f"Forma de pago: {p.get('forma_pago', 'N/A')}\n"
        f"NO copiar estas instrucciones en el texto generado. Generar contenido REAL y ESPECÍFICO según el servicio.\n\n"
        f"JSON (solo estos 5 campos):\n"
        f'{{\n'
        f'    "documentacion_pago": "Lista de documentación ADICIONAL requerida para el pago (NO incluir conformidad ni comprobante de pago, ya están fijos en la plantilla). Generar como viñetas con guión según la forma de pago ({p.get("forma_pago", "N/A")}) y la naturaleza del servicio:\\n- Informe del administrador del contrato sobre la prestación ejecutada\\n- [Documentos técnicos específicos según el servicio: informes, actas, reportes, manuales, etc.]\\n- [Si pagos parciales: Informe parcial correspondiente a cada entregable]\\n- [Si pagos mensuales: Informe mensual de actividades realizadas]",\n'
        f'    "presentacion_documentos": "Redactar el párrafo completo de cómo y dónde el contratista debe presentar la documentación restante. Considerar que AMSAC tiene mesa de partes virtual. Incluir: medio de presentación (mesa de partes virtual de Activos Mineros SAC), horario (lunes a viernes de 8:00 am a 4:30 pm), formato (archivo digital en formato PDF y archivos editables/auditables nativos), atención al área solicitante. Si el servicio genera documentos extensos o técnicos, incluir también: El PDF completo deberá estar debidamente foliado, así como contar con una codificación para el control de revisión; sin perjuicio de entregar el informe físico, previa coordinación con el administrador del contrato",\n'
        f'    "obligaciones_contratista": "Lista de obligaciones del contratista como viñetas con guión. Incluir estas obligaciones base Y agregar 2-3 específicas del servicio:\\n- No estar comprendido en ninguno de los impedimentos señalados en la Ley y su Reglamento\\n- Cumplir con las actividades que exigen los Términos de Referencia, de acuerdo con el plazo establecido\\n- Presentar los entregables según el cronograma aprobado\\n- Designar un coordinador del servicio que sirva como punto de contacto con AMSAC\\n- Mantener comunicación permanente con el área usuaria y el administrador del contrato\\n- Asumir total responsabilidad por la calidad del servicio prestado\\n- Guardar confidencialidad de toda la información proporcionada por AMSAC\\n- [2-3 obligaciones específicas según el tipo de servicio]",\n'
        f'    "obligaciones_entidad": "Lista de obligaciones de AMSAC como viñetas con guión:\\n- Cumplir con los pagos de acuerdo con las condiciones establecidas en los Términos de Referencia\\n- Brindar y proporcionar toda la información relacionada con el servicio contratado de manera oportuna\\n- Designar al administrador de contrato responsable de velar por la correcta ejecución del servicio\\n- Facilitar el acceso a las instalaciones, sistemas e información necesaria para la ejecución del servicio\\n- Vigilar que el servicio se ejecute de acuerdo con los Términos de Referencia\\n- Concluido el servicio, el administrador de contrato emitirá la conformidad correspondiente para el pago respectivo",\n'
        f'    "medidas_control": "Describir las medidas de control durante la ejecución del servicio:\\n- Tipo de control: El administrador del contrato realizará controles programados [semanales/quincenales] y controles inopinados durante la ejecución del servicio\\n- Alcance: Verificar el cumplimiento del plan de trabajo, cronograma de actividades y calidad de los entregables\\n- Coordinación: El contratista deberá coordinar permanentemente con el área usuaria y reportar cualquier incidencia\\n- Informes de seguimiento: El administrador del contrato elaborará informes de seguimiento que serán remitidos al área usuaria\\n- Conformidad: La conformidad será otorgada por [indicar área] previa verificación del cumplimiento de los Términos de Referencia"\n'
        f'}}'
    )
