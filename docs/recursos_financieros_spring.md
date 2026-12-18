# Recursos financieros del editor TDR/EETT

El editor consulta el presupuesto aprobado del año actual de Lima en SPRING. La integración es de solo lectura y usa la conexión ERP configurada. No modifica tablas de SPRING.

Las relaciones se toman de `BU_Presupuesto`, con estado `AP`, y se enlazan con `AC_CostCenterMst`, `accountmst` y `AC_ReferenciaFiscal`. `Referencia02` identifica el clasificador y `ReferenciaFiscal03` la fuente de financiamiento. La consulta exige una compañía única con presupuesto aprobado para el año. Si aparecen varias compañías, devuelve un error controlado para evitar mezclar sus presupuestos.

La verificación inicial del 18 de diciembre de 2026 devolvió 305 combinaciones correspondientes a 47 centros de costo. Al incorporar proyecto y componente se identificaron 412 combinaciones. Esto identifica combinaciones presupuestadas, sin acreditar disponibilidad de saldo ni reemplazar la certificación presupuestal.

La interfaz permite elegir centro de costo, clasificador, fuente, cuenta, proyecto y componente en ese orden. Cada lista depende de las selecciones anteriores. Un cambio limpia las selecciones posteriores. El servidor valida las combinaciones contra el mismo catálogo. El borrador permite completar la secuencia parcialmente. Al enviar, una combinación nueva con datos debe estar completa. Los campos totalmente vacíos conservan la condición opcional existente.

`BU_Presupuesto.Proyecto` se relaciona con `afemst.Afe`. `BU_Presupuesto.ReferenciaFiscal01` identifica el componente en `AC_ReferenciaFiscal` de tipo `01`, del mismo año y compañía. Ambos campos se conservan con sus nombres de formulario existentes, `cod_proyecto` y `componente`, para alimentar la vista previa y los documentos generados. Si una combinación de SPRING no asigna proyecto o componente, la interfaz informa esa ausencia y el servidor admite los valores vacíos únicamente cuando coinciden con una combinación real. No se asigna un proyecto automáticamente.

Los documentos existentes mantienen sus valores históricos. Actualizarlos desde SPRING es una acción explícita y permite restaurar los datos anteriores durante la edición. Los históricos sin cambios no requieren acceso a SPRING para guardarse. Las modificaciones deben pertenecer al presupuesto aprobado actual. Se conservan las protecciones de edición y propiedad del documento del flujo de guardado existente.

El endpoint exige sesión y un rol autorizado a elaborar TDR/EETT. No recibe identificadores de documentos ni expone sus datos. El resultado contiene códigos y descripciones de catálogo. Se guarda en memoria durante cinco minutos por proceso para evitar consultas repetidas. La interfaz solicita el catálogo al visitar el paso correspondiente y limita su espera a quince segundos. Los fallos muestran un aviso y permiten reintentar. No se usa un catálogo vacío como sustituto silencioso de un error.

La integración está dividida en modelos de dominio, adaptador SPRING, servicio de catálogo y validación, endpoint y componente Vue. El formulario sigue enviando los nombres de campos existentes para mantener la generación de Word, PDF y la vista previa.

Las pruebas automatizadas incluyen validación de relaciones, rechazo de combinaciones ajenas, preservación de históricos, caché, errores controlados y permisos del endpoint. Las pruebas de navegador con datos sintéticos cubren escritorio y móvil, habilitación dependiente, limpieza de valores, fallo de SPRING y restauración de históricos. No se crearon documentos en producción durante las pruebas.
