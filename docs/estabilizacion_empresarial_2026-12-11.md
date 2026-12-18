# Estabilización empresarial — 11/12/2026

Escenario: 30–70 personas. Esta intervención corrige bloqueos del código encontrados en la auditoría del 10/12; no certifica capacidad, continuidad ni todas las integraciones productivas. No se publicó ni reinició el servicio de la empresa.

## Correcciones aplicadas

| Área | Cambio verificable |
|---|---|
| Dependencias | FastAPI 0.167.0, Starlette 1.10.0 y multipart 0.0.34; actualización conjunta de MSAL/cryptography/pyHanko. Constraints y snapshot de versiones del entorno Windows/Python 3.12. |
| Sesiones | Máximo absoluto de 8 h y 30 min de inactividad; administradores renuevan identidad cada 15 min. El valor heredado cero deja de significar duración ilimitada. Cookies anteriores requieren nuevo login. |
| Revocación | Registro SQL `SesionUsuario`, con hash del identificador, usuario, vencimiento y revocación. Logout invalida la cookie anterior en servidor. Se rechaza una cookie de una identidad Entra anterior aunque conserve el mismo correo local. |
| Roles | Una cookie antigua deja de reponer ADMINISTRADOR. Solo el callback con token recién validado sincroniza ese rol. Los permisos siguen comprobándose contra roles activos locales. Retirar un rol en Entra requiere renovación de identidad; para administradores el límite es 15 min, no una revocación instantánea desde Entra. |
| Configuración | Producción requiere clave explícita de al menos 32 caracteres y URL HTTPS. Se eliminó el valor de muestra; desarrollo sin clave usa una aleatoria del proceso. Los errores de validación ocultan los valores de entrada. |
| Excel | Los textos externos se conservan como texto XLSX, incluidos prefijos `=`, `+`, `-`, `@` y tabulación. Números y fechas conservan sus tipos. Constructor extraído a servicio. |
| Arranque | Un fallo al aplicar una migración obligatoria cancela el arranque. Se comprueba el resultado del candado exclusivo de SQL Server antes de migrar. |
| Disponibilidad | `/api/health` conserva liveness; `/api/ready` devuelve 503 si falla BD, falta una migración o el almacenamiento no permite crear/leer/eliminar un temporal. Las consultas de la sonda tienen límites propios de 3 s. No se publican excepciones ni datos de conexión. |
| Conversión | La admisión de conversiones DOCX/PDF espera como máximo 2 s; conserva el límite de dos conversiones y el timeout del subproceso. No se registra la salida de Writer, que puede contener datos del documento. |
| Directorio | `department` = departamento/área; `officeLocation` = gerencia, según la convención confirmada. Se conserva `ubicacion_oficina` como alias compatible y se añade `gerencia`. No concede roles ni acceso a otras áreas. |
| Logs | Consultas de perfil/jefe y autenticación dejan de registrar correos, cuerpos de respuesta y descripciones externas. No constituye una auditoría exhaustiva de cada mensaje de todos los módulos. |
| Alertas | Fixtures declaran expresamente el rol de aprobación: todos sus titulares activos reciben el aviso. Se conserva la exclusión de personas inactivas o sin el rol. |
| Pruebas | SQL exclusivo terminado en `_Test`, marcado como `synthetic-only`, sin copiar registros de negocio. Usuarios, catálogos, rutas y uploads sintéticos/temporales. Se rechaza una BD existente sin marca. ERP y perfiles corporativos reales no se consultan desde la base común de pruebas. |
| Esquema ORM | Fechas SQL Server representadas como DATETIME2; se incorporan el modelo del resumen semanal y la restricción de acciones del historial, que antes solo estaban en scripts SQL. |
| Compatibilidad | Adaptador único para las llamadas existentes a plantillas con Starlette 1.x. La prueba de rutas de firma inspecciona también los routers anidados de FastAPI. |
| Mantenimiento | El procesador de avisos técnicos deja de importar una función de una ruta y carga roles en lote. La prueba de humo crea expediente y proveedor propios; ya no usa el ID 455. |
| Publicación | Workflow de CI con SQL exclusivo, pytest, pruebas Node, build y verificaciones de dependencias/archivos privados. No se ha ejecutado en GitHub. |
| Carga | El script exige URL explícita de pruebas y BD `_Test`, usa cuentas sintéticas y valida TLS. No se ejecutó una campaña de carga. |

La correspondencia corporativa Office/gerencia es una convención de la empresa. Microsoft documenta los atributos sincronizados de AD; Graph devuelve `department` y `officeLocation`. [Microsoft Entra Connect](https://learn.microsoft.com/en-us/entra/identity/hybrid/connect/reference-connect-sync-attributes-synchronized), [recurso user de Graph](https://learn.microsoft.com/en-us/graph/api/resources/user?view=graph-rest-1.0).

La autorización del área usuaria conserva el cruce por correo activo en Spring/Safnet. La gerencia de Entra no sustituye ese cruce ni amplía el acceso a otros departamentos. Si falta el área, se deniega el acceso al recurso, incluso con ERP deshabilitado.

## Preparación de despliegue

1. Instalar los requisitos fijados en un entorno de entrega y validar el conversor y las fuentes de Windows. `requirements-lock.txt` es un snapshot usado como constraints; no es un lock portable con hashes para todas las plataformas.
2. Aplicar `db/migrations/2026-12-11_sesiones_revocables.sql` mediante el mecanismo de migraciones. Las pruebas crean esta tabla en su BD; no se aplicó manualmente a la BD de negocio.
3. Confirmar configuración productiva protegida y acceso del usuario de servicio a SQL/uploads. No se leyeron ni modificaron `.env`, claves ni carpetas de respaldo.
4. Reiniciar la versión en el entorno de entrega y exigir `/api/ready` HTTP 200. Las sesiones anteriores requerirán iniciar sesión nuevamente.
5. Configurar `CI_SQL_PASSWORD` como secreto de GitHub Actions para el SQL efímero del workflow. No debe ser una credencial productiva. La creación de la BD local de prueba usa el servidor configurado, pero una BD distinta; TI debe separar y limitar las credenciales del servicio.

La baseline sintética parte de los modelos actuales y registra las migraciones como `MODELOS_PRUEBA`. Eso permite probar comportamientos sin datos de negocio; **no demuestra** que una instalación vacía o una actualización histórica ejecute correctamente todos los scripts antiguos. Las pruebas de arranque cubren cancelación por error/candado y la sonda; sigue pendiente ensayar la actualización completa sobre una copia autorizada.

## Bloqueos y trabajo que sigue pendiente

| Hallazgo del informe original | Estado |
|---|---|
| S1: material privado/respaldos en Git | La barrera detecta cuatro nombres dentro de `certs_respaldo_pc/`, incluido `servidor.key`, y devuelve error. No se abrió, eliminó ni desversionó su contenido. TI debe verificar la clave, rotarla si corresponde y sanear el historial con un procedimiento acordado. La publicación sigue bloqueada. |
| S2–S5: dependencias, sesiones, configuración y Excel | Correcciones implementadas; verificación detallada al final. Caducidad y logout no sustituyen las políticas corporativas de Entra. |
| S6: logs | Corregidos los puntos señalados de directorio/auth y la salida del conversor; falta revisión global de logs de todos los flujos. |
| R1: disponibilidad/arranque | Implementado. Queda homologación del arranque real y migraciones históricas. |
| R2: conversión | Espera acotada implementada; la conversión todavía se ejecuta en el threadpool web. |
| R3: trabajos IA/SEACE | Pendiente cola general durable con reserva, recuperación y trabajador separado. No se presentan BackgroundTasks como recuperables tras reinicio. |
| R4: correo | La cola técnica existente conserva reintentos y se elimina una dependencia inversa. Sigue pendiente trasladar a una bandeja transaccional los envíos de órdenes/cotizaciones que aún esperan Graph dentro de la petición. |
| R5: recuperación | TI debe demostrar restauración coherente de SQL y documentos, espacio disponible y rollback. No se inspeccionaron respaldos. |
| R6–R7: consultas y contadores | Eliminado un N+1 de roles en avisos. Siguen pendientes búsqueda ERP más allá del tope, exportaciones grandes, planes SQL y medición de contadores. |
| R8: tratamiento por IA | TI debe aprobar proveedor y clases de información permitidas. No se cambió el alcance del interruptor de completado. |
| M1–M2: capas | Extracciones puntuales y servicios nuevos con funciones menores de 60 líneas. No se reescribieron las rutas extensas restantes. |
| Q1: aislamiento | Implementado con datos sintéticos. La suite no ejecuta startup productivo ni prueba todos los DDL históricos. |
| Q2: CI | Archivo preparado; ejecución remota pendiente y bloqueada por S1 y configuración del secreto de SQL de CI. |
| Q3: capacidad | Script protegido; pendiente preparar datos representativos, ejecutarlo hasta el pico acordado y medir p95/errores/recuperación. Las sesiones sintéticas generan escrituras de autenticación, que deben separarse de las escrituras de negocio al interpretar métricas. |

**No se considera cerrada toda la auditoría ni autorizado un despliegue general.** Los trabajos internos pendientes de R3/R4/R6 y las verificaciones de infraestructura siguen siendo trabajo real, aunque las pruebas del código corregido pasen.

## Verificación

Las pasadas completas normal e inversa obtuvieron ambas **376 aprobadas, cero fallidas y 150 subpruebas aprobadas**, con diez advertencias. Tiempos: 371,27 s normal; 368,21 s inversa. Frente a la línea base de 330 aprobadas/3 fallidas, se resuelven los tres fallos y se añaden 43 casos. Ejecución de seguridad: **111 distribuciones Python consultadas, cero paquetes con avisos OSV**; `pip check` sin incompatibilidades; `npm audit` cero vulnerabilidades; **13 pruebas Node aprobadas**; build correcto (12,11 s). Son resultados del registro consultado el 11/12/2026, no una garantía de ausencia de vulnerabilidades.

Después de asegurar uploads temporales desde la importación, se repitió de nuevo la suite completa: **376 aprobadas, cero fallidas, 150 subpruebas aprobadas**, 10 advertencias; 366,33 s. La comprobación dirigida del mismo refuerzo obtuvo 32 aprobadas y 7 subpruebas aprobadas.

La migración nueva de sesiones también se ejecutó dos veces sobre una tabla de verificación en la BD exclusiva, dentro de una transacción: se verificaron sus cuatro columnas y el rollback eliminó esa tabla de verificación. Esto prueba el DDL nuevo y su repetición en ese entorno; no verifica todas las migraciones históricas ni aplica el cambio a negocio.

Se verificaron también la adquisición y liberación reales del candado `cm_migraciones` en la BD exclusiva, usando el mismo driver de la aplicación.

## Archivos de esta intervención

Se conservaron los cambios anteriores del árbol de trabajo. Este listado describe las intervenciones nuevas, no atribuye todos los diffs existentes a esta tarea.

| Grupo | Archivos |
|---|---|
| Configuración y sesiones | `app/config.py`, `app/middleware_session.py`, `app/permissions.py`, `app/routes/auth.py`, `app/services/sesiones.py`, `app/models.py`, `db/migrations/2026-12-11_sesiones_revocables.sql` |
| Arranque y sonda | `app/main.py`, `app/migraciones.py`, `app/services/disponibilidad.py`, `app/repositories/disponibilidad.py` |
| Exportación | `app/routes/exportar.py`, `app/services/exportacion_excel.py` |
| Directorio/conversor/avisos | `app/integrations/graph_directory.py`, `app/services/docx_pdf.py`, `app/services/correo_avisos.py`, `app/services/documentos_tecnicos.py`, `app/routes/tdr_firmado.py` |
| Compatibilidad de plantillas | `app/template_engine.py`; importación del adaptador en `app/routes/admin.py`, `cmn.py`, `portal.py`, `tdr.py`, `tdr_firmado.py` y `app/routes/web/comun.py` |
| Autorización de consulta | `app/routes/web/requerimientos.py`: comprobar el área antes de mostrar la integración deshabilitada |
| Modelo de historial | `app/domain/historial_tdr.py` y `app/models.py`: restricción de acciones y registro del resumen semanal |
| Dependencias y CI | `requirements.txt`, `constraints-seguridad.txt`, `requirements-lock.txt`, `.github/workflows/verificar.yml`, `frontend/package.json`, `.gitignore` |
| Herramientas | `scripts/auditar_dependencias.py`, `scripts/verificar_secretos_versionados.py`, `pruebas_carga/prueba_carga.py`, `pruebas_carga/seguridad.py` |
| Fixtures y pruebas existentes | `tests/conftest.py`, `tests/database_support.py`, `tests/_base.py`, `tests/test_humo.py`, `tests/test_reportes.py`, `tests/test_firma_peru_auth.py` |
| Regresiones nuevas | `tests/test_estabilizacion_seguridad.py`, `test_sesion_segura.py`, `test_sesiones_revocables.py`, `test_disponibilidad.py`, `test_template_engine.py`, `test_perfil_organizacional.py`, `test_barrera_base.py`, `test_barrera_secretos.py`, `test_carga_segura.py`, todos bajo `tests/` |
| Documentación | `README.md`, este informe, `docs/diagnostico_pruebas.md` y avance en la auditoría original |

El build regeneró artefactos bajo `app/static/vue/`. También se actualizaron las dependencias instaladas en `.venv`; el proceso IIS en ejecución no se reinició. No se tocaron documentos de usuarios ni datos de negocio.

## Organización histórica de los creadores (11/12/2026)

Los TDR/EETT elaborados, los PDF subidos y los expedientes creados desde un requerimiento guardan `CreadorGerencia` y `CreadorArea` en sus propias tablas. Son columnas `NVARCHAR(300)` opcionales: Office de Entra/AD corresponde a gerencia y Department al área. El servicio `app/services/organizacion_creadores.py` consulta el perfil corporativo del usuario autenticado y captura una instantánea al crear. No acepta esos valores del formulario. La consulta al directorio precede a la reserva del correlativo y a las escrituras de creación, evitando mantener ese bloqueo mientras responde Graph. Se utiliza la caché y el tiempo límite del adaptador de directorio existente.

El creador del expediente puede ser distinto del autor del TDR: cada registro guarda su propia procedencia. Editar, subir una nueva versión o reasignar responsables no actualiza estos campos. Una corrección del mismo TDR conserva la organización del documento original y su autor, sin atribuirla al analista que solicita la corrección. No cambian `AreaUsuaria`, las reglas de visibilidad por recurso ni la vinculación con Spring/Safnet.

La migración aditiva `db/migrations/2026-12-11_organizacion_creadores.sql` se incorpora al mecanismo existente de arranque. No rellena registros anteriores con la organización actual, porque eso inventaría un dato histórico. Si Graph no está disponible o el perfil carece de un atributo, ese dato queda `NULL` y la creación continúa; no se deduce de un rol, del área del requerimiento ni de otra persona. La consulta real al directorio de la empresa no se verificó en esta tarea: las regresiones sustituyen el servicio externo con perfiles sintéticos.

Archivos de esta ampliación: `app/models.py`, el servicio y la migración indicados, `app/routes/documentos_tecnicos.py`, `app/routes/tdr_firmado.py`, `app/routes/web/requerimientos.py` y `app/services/correccion_tdr_expediente.py`. Pruebas nuevas: `tests/test_organizacion_creadores.py`, `tests/test_organizacion_creadores_servicio.py` y `tests/test_migracion_organizacion.py`; `tests/database_support.py` aplica el DDL aditivo a la baseline sintética ya marcada. No se ejecutó la migración en la base de negocio ni se reinició IIS.

Verificación final: **390 pruebas aprobadas, cero fallidas, cero errores y 152 subpruebas aprobadas**, con diez advertencias de deprecación, en orden inverso (380,08 s). Frente a la baseline anterior de 376 aprobadas/150 subpruebas, se añadieron 14 pruebas y dos subpruebas. La pasada intermedia anterior al último ajuste obtuvo 389 aprobadas y cero fallos (428,55 s). Las regresiones cubren creación elaborada y subida, edición y nueva versión, creador del expediente distinto del autor, datos ausentes/fallos de red, rechazo de atribución a otro usuario, correcciones históricas, consulta sin candado de correlativo y DDL repetible con Unicode. Frontend: **13 aprobadas**, build correcto (16,07 s). Se actualizaron este informe y la sección Avance de `docs/diagnostico_pruebas.md`. Esta ampliación no cierra los pendientes de despliegue descritos anteriormente.

### Presentación del origen en las vistas

Se completó la presentación que faltaba en la ampliación anterior. El bloque Vue «Creado por / Gerencia del creador / Área del creador» aparece siempre visible en la cabecera del expediente, después de los metadatos de Spring y antes de la barra de avance; también está en las dos vistas de TDR/EETT. Los atributos ausentes indican «No registrada al crear». `organizacion_creadores.para_vista` devuelve un dataclass con el nombre del creador y la organización histórica guardada; no llama a Graph ni añade consultas de directorio al mostrar la página. No cambia la autorización ni el origen almacenado.

Archivos: `app/services/organizacion_creadores.py`; las rutas `app/routes/web/expediente.py`, `app/routes/documentos_tecnicos.py` y `app/routes/tdr_firmado.py`; las plantillas `detalle.html`, `documento_tecnico_detalle.html` y `tdr_firmado_detalle.html`; `frontend/src/OrganizacionCreador.vue`, `DocumentoDetalleOverview.vue`, `expediente_resumen.js` y `documento_detalle.js`; `tests/test_organizacion_creadores_vista.py` y `frontend/tests/organizacionCreador.test.mjs`; artefactos regenerados en `app/static/vue/` y ambos informes de seguimiento.

Verificación dirigida: tres pruebas HTTP y cuatro subpruebas aprobadas; 16 pruebas Node aprobadas y build correcto (9,28 s). El componente compilado se comprobó en Edge en una página sintética local, con escritorio de 1400 px y móvil de 390 px, temas claro/oscuro, sin desbordamiento. No se verificó el despliegue autenticado ni se cambiaron datos de negocio.

Suite completa final de esta presentación: **393 aprobadas, cero fallidas, cero errores y 156 subpruebas aprobadas**, 10 advertencias de deprecación (385,56 s). Se añadieron tres pruebas y cuatro subpruebas frente a la verificación anterior. La limpieza de las carpetas temporales de previsualización fue rechazada por la revisión automática (`blocked by policy`); quedaron únicamente los artefactos sintéticos generados para esa comprobación.

### Lectura de expedientes compartida por Department

La nueva autorización solicitada compara el Department actual del lector autenticado con el área del creador conservada en el expediente. Un usuario activo con un rol de consulta puede leer esos expedientes, sus adjuntos y los PDF de ficha/orden. Los permisos anteriores siguen siendo aditivos: administración y gerencia conservan lectura general; el analista conserva lo asignado; el área usuaria conserva su alcance Spring. No se conceden facultades de edición, envío, aprobación o firma por compartir departamento. Office/gerencia por sí solo no concede acceso, y el acceso independiente a los TDR/EETT no se modifica.

`AlcanceLectura` separa la decisión de permisos del filtrado SQL. El repositorio aplica la condición antes de paginar, contar y exportar, evitando filtrar en memoria o consultar Graph por cada fila del listado. Los enlaces de requerimientos utilizan el mismo alcance. La comparación normaliza mayúsculas y espacios exteriores, conserva las tildes y exige el nombre completo, sin alias de Spring ni coincidencias parciales. La presentación sigue mostrando el origen histórico sin sustituirlo por el perfil actual del creador.

El perfil de Graph se conserva como máximo 60 segundos en la caché local. Si una persona cambia de departamento, su nueva consulta deja de obtener el acceso anterior una vez actualizado el directorio y vencida esa caché; no se garantiza sincronización instantánea AD/Entra. El directorio no se consulta para autorizar a administradores o al analista ya asignado. Los fallos del directorio o la ausencia de origen no abren acceso adicional. Esta ampliación reutiliza `CreadorArea`, no exige nuevo DDL y no rellena registros históricos.

Archivos de esta regla: `app/domain/acceso_expedientes.py`, `app/repositories/expedientes_visibles.py`, `app/services/expedientes_area.py`, documentación del servicio `organizacion_creadores.py`, TTL de `app/integrations/graph_directory.py`, rutas `web/expediente.py`, `web/requerimientos.py`, `firma_orden.py`, `presupuesto.py` y texto del alcance en `exportar.py`. Regresiones: `tests/test_expedientes_area_creador.py` y ampliación de `tests/test_perfil_organizacional.py`.

Se reprodujo el 403 inicial del lector con el mismo departamento. Una regresión adicional detectó la incompatibilidad SQL Server de `CASE WHEN 1`; la proyección de alcances global/vacío usa ahora un literal y mantiene `CASE` para las condiciones por recurso. Verificación dirigida: **31 aprobadas y 18 subpruebas aprobadas** (26,68 s). Incluye otros departamentos, gerencia igual sin área igual, origen ausente, mayúsculas/espacios/tildes, cambio de departamento, identidad inactiva, directorio ausente, búsqueda/conteos/exportación, PDF ajeno e identificador de adjunto cruzado, denegación de cambios y conservación de permisos de administrador/analista/Spring. Node: **16 aprobadas**; build correcto (9,60 s). La suite completa está pendiente de finalizar al escribir este avance. No se ha desplegado ni reiniciado IIS, ni consultado perfiles reales o cambiado expedientes de negocio.

La primera suite completa terminó con **409 aprobadas, una fallida y 172 subpruebas aprobadas**, 10 advertencias (373,38 s). Falló únicamente la expectativa antigua del texto del alcance en el Excel. En `tests/test_reportes.py` se actualiza esa comprobación a una igualdad exacta con el alcance nuevo, manteniendo sus verificaciones de datos y auditoría; en la regresión del analista colega se verifica además el contenido de la exportación compartida, incluidos los rechazos de otros departamentos y origen ausente. El resultado de la repetición completa se registra a continuación al finalizar.

**Resultado final:** repetición dirigida de acceso/exportaciones, **32 aprobadas y 20 subpruebas aprobadas** (32,60 s). Suite completa final: **410 aprobadas, cero fallidas, cero errores y 172 subpruebas aprobadas**, 10 advertencias de deprecación (394,35 s), en `tmp/estabilizacion_lectura_area_creador_final.xml`. Se añaden 17 pruebas y 16 subpruebas frente a la baseline inmediata de 393/156. Frontend: **16 aprobadas**, build correcto (9,60 s). Esta tarea no publica los cambios, no reinicia IIS y no modifica datos de negocio; tampoco cierra los pendientes generales de despliegue documentados en este informe.
