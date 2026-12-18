# Recursos financieros del editor TDR/EETT

El editor consulta el presupuesto aprobado del año actual de Lima en SPRING. La integración es de solo lectura y usa la conexión ERP configurada. No modifica tablas de SPRING.

Las relaciones se toman de `BU_Presupuesto`, con estado `AP`, y se enlazan con `AC_CostCenterMst`, `accountmst` y `AC_ReferenciaFiscal`. `Referencia02` identifica el clasificador y `ReferenciaFiscal03` la fuente de financiamiento. La consulta exige una compañía única con presupuesto aprobado para el año. Si aparecen varias compañías, devuelve un error controlado para evitar mezclar sus presupuestos.

La verificación del 18 de diciembre de 2026 devolvió 305 combinaciones correspondientes a 47 centros de costo. Esto identifica combinaciones presupuestadas, sin acreditar disponibilidad de saldo ni reemplazar la certificación presupuestal.

La interfaz permite elegir centro de costo, clasificador, fuente y cuenta en ese orden. Cada lista depende de las selecciones anteriores. Un cambio limpia las selecciones posteriores. El servidor valida las combinaciones contra el mismo catálogo. El borrador permite completar la secuencia parcialmente. Al enviar, una combinación nueva con datos debe estar completa. Los campos totalmente vacíos conservan la condición opcional existente.

Los documentos existentes mantienen sus valores históricos. Actualizarlos desde SPRING es una acción explícita y permite restaurar los datos anteriores durante la edición. Los históricos sin cambios no requieren acceso a SPRING para guardarse. Las modificaciones deben pertenecer al presupuesto aprobado actual. Se conservan las protecciones de edición y propiedad del documento del flujo de guardado existente.

El endpoint exige sesión y un rol autorizado a elaborar TDR/EETT. No recibe identificadores de documentos ni expone sus datos. El resultado contiene códigos y descripciones de catálogo. Se guarda en memoria durante cinco minutos por proceso para evitar consultas repetidas. La interfaz solicita el catálogo al visitar el paso correspondiente y limita su espera a quince segundos. Los fallos muestran un aviso y permiten reintentar. No se usa un catálogo vacío como sustituto silencioso de un error.

La integración está dividida en modelos de dominio, adaptador SPRING, servicio de catálogo y validación, endpoint y componente Vue. El formulario sigue enviando los nombres de campos existentes para mantener la generación de Word, PDF y la vista previa.

Las pruebas automatizadas incluyen validación de relaciones, rechazo de combinaciones ajenas, preservación de históricos, caché, errores controlados y permisos del endpoint. Las pruebas de navegador con datos sintéticos cubren escritorio y móvil, habilitación dependiente, limpieza de valores, fallo de SPRING y restauración de históricos. No se crearon documentos en producción durante las pruebas.
