# Revisión del contenido antes del envío

El botón **Revisar y enviar** abre un modal que lee los valores actuales del formulario en el orden institucional. No llama al servidor ni genera PDF para esta comprobación.

- TDR/EETT y proveedores referidos se recorren por separado hasta el final.
- La confirmación queda bloqueada hasta completar ambos recorridos y marcar la conformidad.
- Se incluyen tablas, empresas seleccionadas, sustento y configuración de revisión y firma.
- Cancelar conserva el formulario; reabrir exige una nueva comprobación.
- El texto se inserta como texto, sin interpretar HTML.
- El servidor rechaza envíos del formulario nuevo sin la confirmación, antes de generar archivos.

Validación: `tests/qa_editor_plantilla.py` pasó las 16 combinaciones de TDR/EETT, temas claro/oscuro y anchos 320, 390, 768 y 1440. Incluye cancelación, bloqueo de avance, confirmación y contenido seguro. La prueba aislada `test_revision_metadata_sin_confirmar_no_genera_archivos` pasó.

Al adjuntar un PDF externo, el resumen muestra su nombre y los datos registrados; no verifica el contenido interno de ese adjunto. Llegar al final acredita el recorrido de la interfaz, no que el usuario haya leído cada palabra.

También pasaron las variantes de borrador guardado, con referidos generados y con PDF adjunto conservado, en los mismos tamaños y temas. Las dos pruebas `test_revision_metadata*` pasaron: envío confirmado TDR/EETT y rechazo sin generar archivos cuando falta la confirmación.

`tests/qa_usabilidad_documentos.py` completó el recorrido real de guardar, revisar metadata, confirmar y enviar TDR/EETT; verificó también el rechazo de cantidades inválidas y de un adjunto dañado sin perder los datos. Artefactos: `C:/Users/gobierno.tic/AppData/Local/Temp/cm_validacion_ux_e62huct9`. Base SQLite aislada, correo simulado y sin firma real.

## SSOMA obligatorio para TDR

La revisión SSOMA se fuerza al recoger el formulario y al preparar la ruta de un TDR. La pantalla de elaboración ya no ofrece esa casilla para TDR; el resumen indica que es obligatoria. EETT conserva su configuración existente. La copia de OS a SSOMA sigue siendo una notificación independiente.

Pasaron las cuatro pruebas filtradas por `ssoma`, incluyendo un TDR con la opción ausente, vacía o con valor cero y la corrección de una EETT observada por SSOMA. También pasó la matriz de 16 combinaciones de interfaz, verificando la visibilidad real de la casilla y el resumen obligatorio de TDR. No se modificaron documentos históricos enviados o firmados.

## Configuración central, manager y copia de OS

- Administración > Flujos de aprobación configura días por especialidad para TDR/EETT y participación de SSOMA en EETT. TDR mantiene SSOMA obligatorio. Se aplican las reglas a próximos envíos/correcciones, sin cambiar plazos de versiones enviadas. El servidor ignora intentos de modificar esas reglas desde el formulario técnico.
- Elaboración y carga de PDF proponen el manager del elaborador en Microsoft 365 y permiten cambiarlo por otra persona activa distinta del elaborador. Se conserva una selección manual guardada; si no hay manager disponible se elige manualmente. Si el manager aún no ingresó, se registra localmente como usuario de área, sin modificar Microsoft 365.
- La copia de notificación de OS a SSOMA se elige en el expediente, al notificar y cerrar. Se conserva la preferencia histórica de expedientes existentes; la elección del cierre prevalece. No se ofrece para órdenes de compra. El formulario técnico ya no modifica esta decisión.
- Migración aditiva: `2026-11-06_configuracion_revision_documentos.sql`. Sin alteración de documentos firmados ni datos del ERP.

Validación: pruebas aisladas de permisos y reglas centralizadas, conservación de plazos, manager presente/ausente/nuevo, conservación de elección manual, copia de OS marcada/desmarcada, expedientes anteriores sin TDR y rechazo de copia en OC. Correo y ERP simulados. Matriz de 16 combinaciones del editor y ocho vistas adicionales en seis anchos y dos temas. Cinco plantillas modificadas compilaron correctamente. El flujo completo real de guardar, revisar metadata y enviar TDR/EETT pasó: `C:/Users/gobierno.tic/AppData/Local/Temp/cm_validacion_ux_7ez6v0vf`.

El manager se validó con respuestas simuladas de Entra; la propuesta real depende de que la cuenta tenga un manager consultable en el tenant. No se realizaron firmas digitales ni envíos de correo reales.
