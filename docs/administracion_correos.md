# Administración de correos

La pantalla está en **Administración → Correos** (`/admin/correos`), también enlazada desde Integraciones. Exige el rol Administrador de Entra ID y del aplicativo. El servidor valida ese permiso al consultar, previsualizar y guardar.

## Qué controla

La vista Vue organiza el catálogo en procesos (TDR/EETT, Expedientes, Cotizaciones y portal, Presupuesto, Órdenes, Administración, Alertas y Compatibilidad). Cada tarjeta muestra el nombre y propósito del aviso. La búsqueda recorre todos los procesos y admite palabras sin tildes. Al elegir una tarjeta se abre su configuración y se identifica el proceso al que pertenece.

El recorrido tiene tres pasos: elegir el proceso, ajustar la configuración y revisar/publicar. «Configuración general» reúne el interruptor global y el diseño compartido. El HTML y sus marcadores están dentro de «Edición avanzada»; el asunto y la activación siguen visibles. Los cambios locales deben guardarse o descartarse antes de pasar a otro correo. La vista utiliza los colores del tema del aplicativo y adapta las tarjetas a escritorio y móvil.

- Permitir o pausar todos los envíos a través de Microsoft Graph. No activa un transporte deshabilitado en el servidor.
- Elegir cualquiera de los 38 tipos del catálogo y activar o desactivar solo ese evento.
- Editar el asunto y el HTML de cada tipo, o mantener la herencia del diseño general. El asunto conserva `__ASUNTO__` para no perder los datos del proceso.
- Validar y previsualizar cada tipo con datos ficticios, sin enviar mensajes. El ejemplo del código de acceso utiliza un código ficticio.
- Registrar un motivo y publicar una versión. Cada tipo tiene un historial independiente y control de concurrencia; se muestran sus 20 versiones más recientes. Restaurar publica una versión nueva después de validar y guardar.
- Cargar la plantilla original incluida en el proyecto.

La política se consulta en el adaptador Graph antes de autenticar o enviar. Los procesos comparten una caché de hasta 15 segundos por proceso; el proceso que guarda publica inmediatamente la configuración confirmada en su propia caché. Los envíos que ya estaban en curso pueden terminar.

La generación de HTML utiliza únicamente una instantánea en memoria: no consulta SQL desde una ruta asíncrona. Antes de entregar el mensaje, el adaptador carga la política global y la del evento fuera del bucle asíncrono. La identificación se declara en el productor y se conserva en la cola; no se deduce del asunto. Después de un guardado confirmado, ese proceso publica la nueva configuración en memoria.

La carga del historial consulta únicamente los metadatos de 20 versiones; el HTML de una versión se obtiene al pulsar «Cargar versión». Se evita descargar hasta 20 plantillas completas en cada apertura o guardado.

La caché agrupa las consultas concurrentes. Si el refresco ya está ocupado, los demás lectores esperan como máximo 100 ms antes de devolver una política que no permite enviar; no reutilizan una autorización expirada. Un error SQL también suspende temporalmente los envíos y se conserva durante 15 segundos para evitar consultas repetidas mientras la base no responde. El siguiente refresco puede recuperar la política vigente. Esto no sustituye una cola durable para los envíos directos heredados.

Los fallos SQL al confirmar un guardado devuelven una indicación de recargar y comprobar la versión antes de reintentar; una respuesta perdida no se interpreta como confirmación de que no hubo cambios.

**La pausa también bloquea los códigos de acceso del portal de proveedores.** La cola TDR espera sin consumir intentos al comenzar su ciclo mientras esté pausada. Los envíos directos heredados no tienen recuperación automática. Las notificaciones internas no se desactivan.

El interruptor global tiene prioridad sobre todos los eventos. La desactivación individual omite los avisos de ese tipo en cola, con estado `OMITIDO` y sin consumir reintentos; reactivarlo habilita los próximos avisos. Si no se puede leer la configuración, los avisos permanecen pendientes en vez de omitirse definitivamente. La caché por tipo está acotada al catálogo y solo consulta el tipo solicitado.

Si el correo del código de acceso no se entrega, el portal no anuncia un envío exitoso. El código fallido se descarta de forma condicional, sin invalidar uno más reciente, para permitir solicitarlo nuevamente.

## Alcance de la plantilla

La plantilla individual tiene prioridad sobre la general. Los tipos sin HTML propio heredan el diseño general. El adaptador aplica estos controles también a HTML completo heredado; conserva su contenido como bloque dinámico cuando no dispone de valores estructurados. Los avisos nuevos en cola conservan el identificador del evento, sus valores de plantilla y el contacto de respuesta, de modo que la configuración se aplica al entregarlos. Los avisos anteriores se clasifican por su clave de evento, incluida la copia a SSOMA.

Los destinatarios, condiciones de negocio y datos del evento permanecen definidos por cada flujo. La configuración permite modificar el asunto conservando el marcador del asunto original. Esta pantalla no ejecuta Python, Jinja ni JavaScript y no permite cambiar permisos o destinatarios mediante el HTML.

Marcadores obligatorios: `__TITULO__`, `__PARRAFOS__`, `__BOTON_TEXTO__`, `__BOTON_URL__`, `__PIE__`, `__FIRMA__`, `__LOGO_URL__`. Los otros marcadores disponibles controlan el preencabezado, etiqueta y colores. El HTML editado conserva los metadatos del aviso, respuesta al contacto y adjuntos del logo.

La vista previa usa un iframe con sandbox y una política que impide scripts, navegación y recursos externos. La validación del servidor rechaza scripts, formularios, atributos de eventos, destinos externos añadidos y CSS que carga recursos. La presentación puede variar entre clientes de correo.

## Configuración técnica y despliegue

El transporte y la cuenta remitente continúan en la configuración técnica del servidor, mediante Microsoft Graph y permisos de aplicación. Las credenciales no se consultan ni se editan desde esta pantalla. El indicador de transporte muestra únicamente si está habilitado; no prueba conectividad ni consentimiento de Graph.

El despliegue debe aplicar `db/migrations/2026-12-20_configuracion_correos.sql` y `db/migrations/2026-12-20_tipos_correo.sql` mediante el proceso habitual de migraciones antes de servir esta versión. Son aditivas: la segunda crea las tablas de configuración e historial por tipo. Los eventos no personalizados continúan habilitados y heredan la configuración general, por lo que el despliegue no desactiva mensajes. No se modifican las credenciales ni el transporte.

Código principal: `app/services/configuracion_correos.py`, `app/domain/plantilla_correo.py`, `app/repositories/correos_config.py` y `frontend/src/CorreosAdmin.vue`.

## Revisión de rendimiento y robustez

Las pruebas de `tests/test_correos_cache.py` comprueban que 25 lectores simultáneos comparten un solo refresco. Incluyen una lectura real sobre la base SQL sintética exclusiva de pruebas y escenarios con fallos simulados. Diez mil lecturas en caché no generan consultas adicionales. Esto mide el lector de configuración, no la capacidad de toda la aplicación ni el transporte Microsoft Graph.

Las pruebas de configuración verifican que el historial no incluye HTML hasta solicitar una versión, el control de versiones evita sobrescrituras, una confirmación fallida no publica cambios parciales y los marcadores obligatorios no quedan únicamente dentro de comentarios. Las rutas de lectura de versiones también exigen permisos administrativos.

Los tests de tipos comprueban cada evento del catálogo contra el adaptador Graph con HTTP simulado, así como su aislamiento, herencia, asunto, HTML, historial y permisos. Un control de inventario exige que cada productor de HTML declare su tipo. Las comprobaciones de navegador recorren los 38 eventos y verifican la edición independiente en claro y oscuro.

Sigue pendiente medir la aplicación completa y el transporte con usuarios reales en un entorno representativo. Los envíos directos heredados conservan la limitación de no tener una cola unificada; todos pasan por los controles globales e individuales del adaptador.

## Catálogo de eventos

<!-- TIPOS_CORREO -->

| Grupo | Tipo | Identificador |
|---|---|---|
| Administración | Expediente asignado | `expediente_asignado` |
| Administración | Asignación de expediente retirada | `expediente_retiro` |
| TDR/EETT | TDR/EETT pendiente de revisión | `tdr_revision` |
| TDR/EETT | Nueva versión de TDR/EETT | `tdr_nueva_version` |
| TDR/EETT | Anexos de TDR/EETT actualizados | `tdr_anexos_actualizados` |
| TDR/EETT | TDR/EETT validado | `tdr_validado` |
| TDR/EETT | TDR/EETT observado | `tdr_observado` |
| TDR/EETT | TDR/EETT pendiente de firma | `tdr_firma` |
| TDR/EETT | TDR/EETT firmado y conforme | `tdr_firmado` |
| TDR/EETT | Ruta de revisión de TDR/EETT actualizada | `tdr_ruta` |
| TDR/EETT | Documentos opcionales por confirmar | `tdr_documentos_pendientes` |
| TDR/EETT | Documentos opcionales confirmados | `tdr_anexos_confirmados` |
| TDR/EETT | Jefe firmante designado por Administración | `tdr_jefe` |
| Expedientes | Expediente pendiente de aprobación | `expediente_aprobacion` |
| Expedientes | Expediente aprobado | `expediente_aprobado` |
| Expedientes | Expediente devuelto con observaciones | `expediente_observado` |
| Expedientes | Expediente rechazado | `expediente_rechazado` |
| Cotizaciones y portal | Invitación a cotizar | `cotizacion_invitacion` |
| Cotizaciones y portal | Plazo para cotizar actualizado | `cotizacion_plazo` |
| Cotizaciones y portal | Código de acceso al portal | `portal_codigo` |
| Cotizaciones y portal | Constancia de cotización recibida | `cotizacion_constancia` |
| Cotizaciones y portal | Nueva cotización recibida | `cotizacion_recibida` |
| Cotizaciones y portal | Cotización actualizada | `cotizacion_actualizada` |
| Cotizaciones y portal | Proveedor no seleccionado | `proveedor_no_seleccionado` |
| Presupuesto | Ficha presupuestal por revisar | `ficha_revision` |
| Presupuesto | Ficha conforme y lista para firmar | `ficha_conforme` |
| Presupuesto | Ficha presupuestal aprobada | `ficha_aprobada` |
| Presupuesto | Ficha presupuestal observada | `ficha_observada` |
| Presupuesto | Ficha presupuestal pendiente de firma | `ficha_firma` |
| Presupuesto | Ficha lista para registrar la orden | `ficha_completa` |
| Órdenes | Proveedor seleccionado | `orden_seleccionado` |
| Órdenes | Orden para firma del proveedor | `orden_proveedor` |
| Órdenes | Orden emitida para el área usuaria | `orden_emitida` |
| Órdenes | Orden pendiente de firma interna | `orden_firma` |
| Órdenes | Orden con todas sus firmas internas | `orden_firmada` |
| Órdenes | Copia de orden de servicio a SSOMA | `orden_ssoma` |
| Alertas | Resumen semanal de alertas | `resumen_semanal` |
| Compatibilidad | Otros avisos y mensajes heredados | `otros` |

## Previsualización aislada

La vista previa incorpora el logo PNG institucional en el propio documento para
evitar imágenes rotas y dependencias de red. Si falta el recurso local, muestra
una inicial institucional como respaldo. El marco ajusta su ancho al panel y a
pantallas pequeñas; este ajuste no modifica el HTML que se publica o se envía.
Se mantienen el sandbox y la política que bloquea scripts e imágenes externas.
La previsualización usa datos ficticios y no envía correos.
