# Recuperación del editor Word

El editor Vue diferencia fallos temporales, errores de sesión/permisos y conflictos de versión. No modifica la configuración del motor ni ofrece disponibilidad si ONLYOFFICE está detenido.

- Al abrir, las respuestas 429, 500, 502, 503 y 504 permiten hasta tres intentos, dentro del límite total de 60 segundos. Las esperas crecen y tienen una pequeña variación para evitar que todos los usuarios repitan a la vez.
- Los reintentos mantienen la misma edición solicitada. El control de versión del servidor sigue vigente; un conflicto detiene el proceso en vez de aceptar una edición distinta automáticamente.
- Una respuesta perdida o una interrupción de red no confirma la operación ni repite automáticamente una escritura.
- El comando de guardado no se reintenta automáticamente. El usuario conserva el editor y puede volver a solicitar el guardado; la interfaz exige confirmación del servidor antes de cerrarlo.
- Si ya se recibió la configuración de apertura y falla la carga del editor, el botón de reintento reutiliza esa configuración. No vuelve a preparar un archivo ni cambia la sesión.
- Las respuestas HTML de un proxy y las redirecciones de inicio de sesión no se aceptan como configuración Word válida. La interfaz muestra un aviso y acciones para recuperarse.
- Mientras haya cambios pendientes, no se destruye el editor para reabrirlo ni se permite volver al formulario desde su control de cierre. Los eventos de instancias anteriores se ignoran y las solicitudes pendientes se cancelan al desmontar la vista.

Ante un fallo persistente, comprobar el estado del proceso de la aplicación, su proxy y el servidor documental por separado. Una prueba de vida de la aplicación no demuestra que ONLYOFFICE funcione. Conservar el código HTTP y la hora para el diagnóstico; no copiar tokens, contenido de documentos ni datos personales a los registros.

Las pruebas de recuperación usan un motor simulado: validan el comportamiento de la aplicación, no la disponibilidad de producción ni su capacidad de edición simultánea.

Si cambia la plantilla después de guardar un borrador, la comprobación de versión puede rechazar la preparación del Word. Ese conflicto se devuelve como HTTP 409 con su mensaje de corrección, sin reservar una nueva edición ni crear una sesión Word. No es una caída del motor: se debe volver al formulario y guardar con la plantilla vigente. Las copias Word manuales conservadas tienen prioridad y no se regeneran por este manejo del conflicto.
