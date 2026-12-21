# Administración de plantillas TDR/EETT

La pantalla **Administración → Plantillas TDR/EETT** está en `/admin/plantillas`. Exige tanto el rol administrador de Entra ID como el rol Administrador del aplicativo. El permiso se comprueba al consultar, cargar, descargar y activar; una versión de Servicios no puede consultarse usando una ruta de Bienes.

## Recorrido del administrador

1. Elegir **Servicios · TDR** o **Bienes · EETT** y descargar la plantilla vigente como base.
2. Actualizar el Word, conservando sus marcadores y los niveles de esquema de títulos. Registrar el motivo y cargarlo.
3. La aplicación valida el DOCX y produce un PDF de prueba con los campos vacíos. La carga queda registrada sin activar. Antes de la primera sustitución también conserva la plantilla instalada.
4. Seleccionar la versión, revisar su PDF, confirmar la revisión e indicar un motivo para activarla. Se puede descargar el Word registrado para compararlo.
5. Para restaurar, seleccionar una versión anterior y activarla con un motivo nuevo. El historial muestra las últimas 20 versiones y activaciones; los archivos y registros anteriores se conservan, aunque no estén en esa lista resumida.

La pantalla Vue usa los colores de ambos temas y adapta sus secciones a móvil. Si hay un archivo o motivo pendiente, cambiar de tipo requiere guardarlo o descartarlo expresamente.

## Validación previa

Se admite DOCX de hasta 25 MB, con límites de entradas y tamaño expandido. Se comprueban XML, marcadores conocidos, ausencia de código de plantilla, macros, objetos activos y recursos externos. Los hipervínculos normales de las cláusulas institucionales se conservan; las imágenes deben estar incorporadas al archivo. Los comandos Word que cargan datos externos tampoco se admiten.

La plantilla debe conservar los marcadores `denominacion` y `area_usuaria` y al menos un título principal. Se verifican los niveles de esquema, los saltos de jerarquía y su correspondencia con la numeración directa. El PDF utiliza el conversor existente de la aplicación; si este está ocupado o falla, la carga no se registra ni se activa.

Agregar campos nuevos requiere una correspondencia compatible en el aplicativo. La carga no crea reglas de negocio ni campos arbitrarios a partir de un marcador desconocido.

## Versiones y publicación

Cada versión recibe un identificador opaco y conserva su SHA-256, tipo, motivo, fecha UTC, identificador del administrador, marcadores y cantidades de títulos. Los archivos DOCX y PDF son copias inmutables; no se sobrescriben versiones registradas.

La activación comprueba la integridad del DOCX y la huella vigente que estaba viendo el administrador. Si otra persona publicó una plantilla distinta, responde 409 y exige revisar el estado actual. No se fuerza la sustitución.

El manifiesto se publica por reemplazo atómico, protegido por un bloqueo entre procesos y guardado antes de anunciar éxito. Un error de disco no se interpreta como publicación confirmada. Archivos que hayan quedado escritos antes de fallar el registro no se consideran versiones activas. No se eliminan automáticamente.

Las versiones, activaciones y sus motivos forman el historial persistente. La auditoría SQL registra la solicitud administrativa validada, con resultado `SOLICITADO`; el resultado definitivo se consulta en el historial del manifiesto. Así un fallo de almacenamiento no deja una auditoría que afirme una publicación exitosa que no ocurrió.

## Efecto sobre los documentos

La plantilla activa se usa en nuevas elaboraciones y al volver a guardar desde el formulario. Un borrador cuya huella corresponde a la anterior puede exigir guardar de nuevo antes de generar Word; ese conflicto debe mostrarse expresamente, no como caída del editor.

No se regeneran automáticamente las copias editadas en Word, documentos aprobados, firmados ni sus archivos históricos. El cambio de plantilla no habilita sobrescribir esos contenidos. Los marcadores disponibles y las vistas del editor se actualizan mediante el mecanismo de invalidación de metadatos existente.

## Almacenamiento y operación

Se usa `plantillas_institucionales` dentro del almacenamiento de archivos configurado de la aplicación. No hay migración de esquema ni cambios en `.env`. Las plantillas incluidas en el proyecto siguen siendo la base hasta la primera activación administrativa.

Con varios procesos o servidores, todos deben usar el mismo almacenamiento con soporte de bloqueo y reemplazo atómico. No se admite que cada servidor publique sobre un disco independiente. Un manifiesto ilegible o una versión activa ausente provocan un error explícito; no se vuelve silenciosamente a otra plantilla.

Una vez publicada una versión administrativa, esa versión tiene prioridad sobre reemplazos manuales de los DOCX incluidos en el código. Las siguientes actualizaciones deben gestionarse desde esta pantalla.

## Pruebas

Las pruebas verifican autorización, aislamiento de tipos, carga sin activar, descarga protegida, integridad, conflicto optimista, restauración, conversión PDF, rechazo de contenido no admitido y publicaciones concurrentes. Las pruebas de navegador utilizan una API simulada para comprobar el flujo Vue y no modifican plantillas de producción.

El 21 de diciembre de 2026 pasaron 703 pruebas y 834 subpruebas en la regresión general, 20 comprobaciones focales finales de esta función, 69 pruebas JavaScript y seis escenarios Edge. Las conversiones focales usaron el conversor PDF real. La compilación se validó en un directorio aislado antes de publicar.

Tras publicar y recargar el pool de la aplicación, readiness, healthcheck de Word y el JavaScript de la pantalla respondieron HTTP 200. La consulta administrativa sin sesión respondió 401. No se cargó ni activó una plantilla de prueba en producción y la supervisión quedó reactivada.
