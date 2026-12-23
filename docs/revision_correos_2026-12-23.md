# Revisión del diseño de correos — 23/12/2026

Se revisó la generación, la cola TdrAviso, la recuperación de metadatos, las
plantillas globales e individuales, la vista previa y el contenido preparado
para Microsoft Graph. Las pruebas usan destinatarios ficticios y HTTP simulado;
no se enviaron correos reales.

## Problemas reproducidos y corregidos

- Las copias guardadas del marco institucional anterior podían conservar su
  prioridad. Se reconoce también el mismo marco con espacios, saltos de línea
  y diferencias de mayúsculas en el estilo de sus franjas.
- Los metadatos antiguos de la cola carecían de título corto, referencia, icono
  y logo oscuro. Se completan al preparar la entrega, sin modificar la cola.
- Un correo institucional ya renderizado podía insertarse dentro de otra
  plantilla. Se recupera su contenido, conservando tablas, códigos y entidades.
- El primer párrafo podía repetir el título. Solo se retira cuando coincide y
  existe contenido adicional; un mensaje de un único párrafo se conserva.
- Las vistas administrativas podían mostrar el marco anterior aunque la entrega
  usara el nuevo. Ahora muestran el diseño efectivo; el historial se conserva.

Se mantienen el asunto configurado, el enlace, la dirección de respuesta,
los adjuntos, los controles de habilitación y las plantillas personalizadas
ajenas al marco institucional anterior.

## Comprobación del despliegue

El HTML nuevo incluye `data-email-design="amsac-ejecutivo-2026-12-v2"` para
identificar su versión en el código fuente del mensaje.

La aplicación carga la plantilla en memoria al importar el servicio. La cola
periódica corre dentro de la aplicación (`app/main.py`). Para activar el cambio
en producción deben desplegarse los archivos y reiniciarse todas las instancias
que atienden la aplicación o envían sus avisos. Actualizar solo los archivos
estáticos no actualiza la plantilla del correo.

No se inspeccionaron secretos, configuración privada, correos reales ni la base
de producción. No se ha confirmado qué versión ejecuta el servidor remoto.
La captura demuestra un diseño anterior, pero no permite determinar por sí sola
si procede de una instancia sin actualizar o de una plantilla guardada.

Las capturas de navegador comprueban cuatro estados, modo claro y oscuro,
escritorio y móvil. No sustituyen una comprobación en Outlook real tras desplegar.
Los mensajes ya entregados conservan su HTML original.

## Ampliación de cobertura

- 28 llamadas al constructor de avisos identificadas mediante AST: todas
  incluyen el tipo de correo explícitamente.
- La búsqueda de transportes en `app` y `scripts` encontró un único adaptador
  de entrega: Microsoft Graph. Las rutas y servicios identificados lo usan.
- Matriz de 456 entregas HTTP simuladas: 38 tipos × 4 orígenes (aviso moderno,
  fragmento, HTML completo y metadatos antiguos de cola) × 3 políticas
  (predeterminada, general antigua e individual antigua).
- Se comprueban el identificador del diseño, una sola plantilla HTML, ausencia
  de marcadores pendientes y franjas antiguas, contenido, enlace, asunto y
  adjuntos únicos de los dos logos.
- Resultado conjunto: 216 pruebas y 547 subpruebas correctas. Build correcto.
- El editor administrativo pasó seis escenarios de navegador; la edición de
  los 38 tipos pasó otros seis; la vista previa real pasó ocho escenarios con
  aislamiento y bloqueo de scripts y recursos externos. Se actualizó su prueba
  para exigir dos variantes de logo y una sola visible según el tema.
- La prueba unitaria JavaScript de aislamiento de la vista previa pasó.
- Se consultó por HTTPS el CSS público del sitio: coincide byte por byte con
  el archivo local actualizado. Esto acredita ese recurso estático, no la
  versión Python ni las plantillas en memoria del emisor de correos.

No se identificó de forma concluyente el proceso de producción que envía los
avisos; no se reinició ningún proceso ni se enviaron mensajes de prueba reales.
