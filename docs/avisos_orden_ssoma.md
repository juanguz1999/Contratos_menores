# Aviso de orden de servicio solicitado por SSOMA

El administrador habilita la opción en **Flujos de aprobación → Aviso de orden de servicio a SSOMA**.
La configuración es compartida por todas las instancias y se consulta en SQL, sin caché de proceso.
El control utiliza una versión de configuración: un cambio concurrente devuelve 409 y pide recargar.
La migración inicial habilita la opción, pero ningún revisor queda suscrito automáticamente.

Al elegir dar conformidad a un TDR, el revisor que interviene como SSOMA puede marcar
**Quiero recibir el aviso de la orden de servicio**. El check empieza desmarcado.
No se muestra al observar, a otros roles ni en EETT. El servidor valida estas condiciones.
La elección se guarda en `SolicitudAvisoSSOMA`, con documento, versión, versión de ruta y usuario,
en la misma transacción que la conformidad. El contenido editable del TDR no controla los avisos.

Si el administrador modifica la ruta durante una revisión, la elección se conserva únicamente
cuando se conserva la conformidad de SSOMA del mismo revisor. Una versión corregida requiere
una nueva elección. Las decisiones anteriores quedan como historial.

Cuando se notifica una orden de servicio al proveedor, el caso de uso `avisos_ssoma.encolar_orden`
registra una notificación interna y un evento durable en `TdrAviso` para el solicitante.
No se envía a todas las personas del rol. El analista no dispone de un check que pueda sustituir
esa decisión. Los campos históricos `CopiaSsoma` y `copia_ssoma` no autorizan el envío.
Se rechaza el formulario antiguo que intente modificar esa copia al notificar la orden.

El procesador periódico existente entrega el correo y reintenta los fallos con espera creciente.
La clave única `ssoma:os:{orden_id}` y la reserva de la orden evitan crear avisos repetidos.
Antes de entregar, vuelve a comprobar configuración, vínculo al expediente, versión, ruta,
elección, cuenta activa y rol SSOMA. Un aviso que perdió autorización queda `OMITIDO`.
Deshabilitar no borra decisiones ni notificaciones internas ya registradas; impide nuevos
avisos y detiene los correos pendientes que aún no fueron procesados.

Rendimiento: la interfaz no consulta directorios ni hace sondeos; la configuración se carga con
la vista y se guarda con una sola petición. Los documentos que no corresponde revisar como
SSOMA no consultan esta configuración. Las consultas usan claves de documento/versión/ruta,
orden y usuario. La búsqueda de destinatarios de la cola filtra en SQL en lugar de cargar a
toda la empresa. El aviso SSOMA no añade llamadas de correo a la petición de envío de la orden.
El envío principal al proveedor conserva su flujo existente.

Verificaciones reproducibles, con datos sintéticos y sin enviar correos reales:

```powershell
.venv\Scripts\python.exe -m pytest tests/test_avisos_ssoma.py tests/test_revision_tdr_paralela.py tests/test_asignacion_revision_tdr.py tests/test_ruta_revision_unificada.py tests/test_orden_devolucion.py -q
cd frontend
npm run build
cd ..
.venv\Scripts\python.exe frontend/tests/ssoma_notification_browser.py
```

La prueba de navegador utiliza los artefactos compilados e intercepta las peticiones con
respuestas sintéticas. Comprueba ambos formularios, configuración, conflicto entre administradores,
fallo de conexión, contraste y ausencia de desbordamiento en 1440, 390 y 320 px, en claro y oscuro.
