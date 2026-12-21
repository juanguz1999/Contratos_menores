# Administración de correos

La pantalla está en **Administración → Correos** (`/admin/correos`), también enlazada desde Integraciones. Exige el rol Administrador de Entra ID y del aplicativo. El servidor valida ese permiso al consultar, previsualizar y guardar.

## Qué controla

- Permitir o pausar todos los envíos a través de Microsoft Graph. No activa un transporte deshabilitado en el servidor.
- Editar el HTML de la plantilla común de avisos, validar sus marcadores y previsualizar con datos ficticios, sin enviar mensajes.
- Registrar un motivo y publicar una versión. El historial conserva los cambios; la pantalla permite cargar las 20 versiones más recientes. Restaurar publica una versión nueva después de validar y guardar.
- Cargar la plantilla original incluida en el proyecto.

La política se consulta en el adaptador Graph antes de autenticar o enviar. Los procesos comparten una caché de hasta 15 segundos por proceso; el proceso que guarda invalida su propia caché inmediatamente. Los envíos que ya estaban en curso pueden terminar.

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
