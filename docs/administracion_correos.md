# Administración de correos

La pantalla está en **Administración → Correos** (`/admin/correos`), también enlazada desde Integraciones. Exige el rol Administrador de Entra ID y del aplicativo. El servidor valida ese permiso al consultar, previsualizar y guardar.

## Qué controla

- Permitir o pausar todos los envíos a través de Microsoft Graph. No activa un transporte deshabilitado en el servidor.
- Editar el HTML de la plantilla común de avisos, validar sus marcadores y previsualizar con datos ficticios, sin enviar mensajes.
- Registrar un motivo y publicar una versión. El historial conserva los cambios; la pantalla permite cargar las 20 versiones más recientes. Restaurar publica una versión nueva después de validar y guardar.
- Cargar la plantilla original incluida en el proyecto.

La política se consulta en el adaptador Graph antes de autenticar o enviar. Los procesos comparten una caché de hasta 15 segundos por proceso; el proceso que guarda publica inmediatamente la configuración confirmada en su propia caché. Los envíos que ya estaban en curso pueden terminar.

La generación de HTML utiliza únicamente una instantánea en memoria: no consulta SQL desde una ruta asíncrona. El adaptador carga la política fuera del bucle asíncrono antes de entregar el mensaje y aplica la plantilla vigente a los avisos que conservan sus valores de origen. Después de un guardado confirmado, ese proceso publica la nueva configuración en memoria. Los documentos HTML independientes y los que ya se serializaron completos mantienen el alcance explicado abajo.

La carga del historial consulta únicamente los metadatos de 20 versiones; el HTML de una versión se obtiene al pulsar «Cargar versión». Se evita descargar hasta 20 plantillas completas en cada apertura o guardado.

La caché agrupa las consultas concurrentes. Si el refresco ya está ocupado, los demás lectores esperan como máximo 100 ms antes de devolver una política que no permite enviar; no reutilizan una autorización expirada. Un error SQL también suspende temporalmente los envíos y se conserva durante 15 segundos para evitar consultas repetidas mientras la base no responde. El siguiente refresco puede recuperar la política vigente. Esto no sustituye una cola durable para los envíos directos heredados.

Los fallos SQL al confirmar un guardado devuelven una indicación de recargar y comprobar la versión antes de reintentar; una respuesta perdida no se interpreta como confirmación de que no hubo cambios.

**La pausa también bloquea los códigos de acceso del portal de proveedores.** La cola TDR espera sin consumir intentos al comenzar su ciclo mientras esté pausada. Los envíos directos heredados no tienen recuperación automática. Las notificaciones internas no se desactivan.

## Alcance de la plantilla

La plantilla común sustituye el diseño usado por `_correo_aviso_html`, incluidos los fragmentos que Graph convierte a ese formato. Los mensajes independientes que ya contienen un documento HTML completo conservan su diseño. Los correos en cola ya preparados con HTML completo conservan ese contenido.

Los asuntos, destinatarios, condiciones de envío y datos de negocio permanecen definidos por cada flujo. Esta pantalla no ejecuta Python, Jinja ni JavaScript y no permite cambiar permisos o destinatarios mediante el HTML.

Marcadores obligatorios: `__TITULO__`, `__PARRAFOS__`, `__BOTON_TEXTO__`, `__BOTON_URL__`, `__PIE__`, `__FIRMA__`, `__LOGO_URL__`. Los otros marcadores disponibles controlan el preencabezado, etiqueta y colores. El HTML editado conserva los metadatos del aviso, respuesta al contacto y adjuntos del logo.

La vista previa usa un iframe con sandbox y una política que impide scripts, navegación y recursos externos. La validación del servidor rechaza scripts, formularios, atributos de eventos, destinos externos añadidos y CSS que carga recursos. La presentación puede variar entre clientes de correo.

## Configuración técnica y despliegue

El transporte y la cuenta remitente continúan en la configuración técnica del servidor, mediante Microsoft Graph y permisos de aplicación. Las credenciales no se consultan ni se editan desde esta pantalla. El indicador de transporte muestra únicamente si está habilitado; no prueba conectividad ni consentimiento de Graph.

El despliegue debe aplicar `db/migrations/2026-12-20_configuracion_correos.sql` mediante el proceso habitual de migraciones antes de servir esta versión. La migración es aditiva: crea `ConfiguracionCorreoSistema` y `VersionCorreoSistema`, con la política inicial habilitada y la plantilla original como valor predeterminado. No cambia la configuración técnica del transporte.

Código principal: `app/services/configuracion_correos.py`, `app/domain/plantilla_correo.py`, `app/repositories/correos_config.py` y `frontend/src/CorreosAdmin.vue`.

## Revisión de rendimiento y robustez

Las pruebas de `tests/test_correos_cache.py` comprueban que 25 lectores simultáneos comparten un solo refresco. Incluyen una lectura real sobre la base SQL sintética exclusiva de pruebas y escenarios con fallos simulados. Diez mil lecturas en caché no generan consultas adicionales. Esto mide el lector de configuración, no la capacidad de toda la aplicación ni el transporte Microsoft Graph.

Las pruebas de configuración verifican que el historial no incluye HTML hasta solicitar una versión, el control de versiones evita sobrescrituras, una confirmación fallida no publica cambios parciales y los marcadores obligatorios no quedan únicamente dentro de comentarios. Las rutas de lectura de versiones también exigen permisos administrativos.

Sigue pendiente medir la aplicación completa y el transporte con usuarios reales en un entorno representativo. Los envíos directos heredados y los diseños HTML independientes conservan las limitaciones descritas arriba; esta revisión no los convierte en una cola unificada.
