# Evaluación para despliegue empresarial — 10/12/2026

**Dictamen:** todavía no aprobaría la apertura general a toda la empresa. Hay una base funcional y pruebas útiles, pero quedan bloqueos de seguridad, operación y verificación. El escenario indicado es de **30 a 70 personas**; no se confirmó cuántas estarían conectadas simultáneamente. No hay evidencia suficiente para prometer capacidad o ausencia de errores.

Un monolito modular con IIS, SQL Server y un trabajador de tareas puede ser adecuado para este tamaño. No hace falta empezar con microservicios, Kubernetes ni una reescritura. Tener un único proceso no demuestra que 70 personas vayan a saturarlo; esa capacidad debe medirse con los flujos reales.

| Dimensión | Puntuación orientativa / 10 | Motivo principal |
|---|---:|---|
| Seguridad | 4 | Dependencias afectadas por avisos publicados; sesiones y revocación necesitan endurecimiento; metadatos de una clave versionada pendientes de revisión por TI. |
| Mantenibilidad | 4 | Rutas muy extensas, responsabilidades mezcladas e importaciones desde servicios hacia rutas. |
| Robustez operativa | 5 | Hay validaciones, reservas atómicas y algunas colas persistentes; faltan readiness real, trabajos recuperables y evidencia de restauración. |
| Escalabilidad | 4 | Pool SQL y límites de conversión existentes; trabajos dentro del proceso, búsquedas amplias y dependencia del filesystem dificultan crecer. |

Las puntuaciones expresan juicio técnico sobre la copia revisada; no son una certificación ni resultados de un benchmark.

**Alcance y ejecución real**

- Revisión transversal de autenticación/autorización, TDR/EETT, expedientes, proveedores, portal, firmas, alertas, integraciones, archivos y despliegue. Inventario: 101 archivos Python en `app`, 63 componentes Vue y 179 declaraciones de rutas contando alias. Estos recuentos no significan que cada combinación funcional esté probada.
- No se leyeron `.env`, `.env.*`, contenido de certificados/claves ni carpetas de respaldo. El hallazgo sobre un `.key` proviene exclusivamente de nombres rastreados por Git.
- No se modificaron código de aplicación, pruebas, configuración de producción ni datos de negocio para esta auditoría. Se ejecutó el build solicitado por las reglas; sus artefactos se generan en `app/static/vue/`.
- No se ejecutó carga sobre el servicio de la empresa, ni se simularon aprobaciones reales. Tampoco se probaron restauración, caída del servidor o todas las integraciones externas en vivo.
- El análisis corresponde al árbol de trabajo actual, que contiene cambios y archivos nuevos sin confirmar en Git. No equivale a validar el commit remoto ni el despliegue que esté publicado.

| Comprobación | Resultado de esta ejecución |
|---|---|
| `.venv\Scripts\python.exe -m pytest -q --tb=no --disable-warnings` | **330 aprobadas, 3 fallidas, 150 subpruebas aprobadas**, 282 advertencias; 322,95 s. Sin errores de recolección. |
| `npm run build` en `frontend/` | Correcto; 10,82 s. |
| Pruebas Node del formato enriquecido y propuestas de IA | **13 aprobadas, 0 fallidas**. |
| `python -m pip check` | Sin incompatibilidades declaradas. No es una auditoría de seguridad. |
| `npm audit --json` | 0 vulnerabilidades reportadas por el registro consultado. No demuestra que el frontend carezca de defectos. |
| Consulta OSV de las distribuciones Python instaladas | 109 paquetes consultados; 9 con avisos asociados. Hay duplicados/alias y dependencias transitivas: no son nueve fallos de explotación confirmada. Se verificaron avisos concretos de Starlette y python-multipart con sus mantenedores. |
| Prueba inocua de exportación Excel | El valor textual `=1+1` termina con `cell.data_type == 'f'`: se interpreta como fórmula. |

Los tres fallos de pytest son los mismos de la ejecución anterior:

| Prueba | Evidencia y alcance de la conclusión |
|---|---|
| `tests/test_humo.py:19`, `Humo.test_evaluacion_proveedores_vue_serializa_requisitos` | En `:23` depende del expediente fijo `455` y en `:24` exige HTTP 200; recibe 404. Hay dependencia de datos preexistentes. Este fallo no demuestra por sí solo que la pantalla falle para expedientes válidos. |
| `tests/test_reportes.py:230`, `AlertasPlazos.test_por_rol` | La expectativa de `:236` recibe una alerta adicional de aprobación. Debe trazarse la configuración de roles/pasos efectiva y contrastarla con la regla vigente. No se clasifica automáticamente como envío indebido. |
| `tests/test_reportes.py:299`, `AlertasPlazos.test_resumen_semanal` | En `:306` falta un destinatario esperado en el conjunto capturado. Puede involucrar configuración y datos de la prueba; hay que demostrar quién debe recibir cada aviso antes de cerrar el fallo. |

No se eliminaron ni relajaron estas comprobaciones. La cobertura porcentual no se midió. Los siete archivos apartados anteriormente siguen documentados en `tests/_pendientes/README.md:3`; `pytest.ini:3` excluye esa carpeta.

**Los cinco asuntos que resolvería primero**

1. Actualizar de forma compatible las dependencias Python afectadas y aclarar con TI el archivo de clave rastreado por Git.
2. Poner caducidad real y revocación a las sesiones; impedir configuraciones inseguras al arrancar en producción.
3. Disponer de pruebas aisladas y una ejecución verde; cerrar específicamente los casos de alertas y destinatarios.
4. Comprobar restauración de SQL y documentos, y hacer que el estado de disponibilidad detecte fallos de BD/esquema/almacenamiento.
5. Sacar conversión/OCR y envíos pendientes del tiempo de petición, y validar carga representativa hasta el pico acordado antes del despliegue general.

**Hallazgos de seguridad**

| ID | Severidad / prioridad | Evidencia exacta | Impacto y corrección propuesta |
|---|---|---|---|
| S1 | **Alta / P0** | `git ls-files -- '*.key' '*.pfx' '*.p12'` identifica `certs_respaldo_pc/servidor.key`. `.gitignore:2` excluye `certs/`, pero eso no retira otros archivos ya rastreados. | Se rastrea un nombre de clave privada. No se abrió, por lo que no se verificaron contenido, validez o uso productivo. TI debe determinar si corresponde a una clave real; si es así, tratarla como potencialmente expuesta, reemplazar el certificado/clave y sanear repositorio e historial con un procedimiento controlado. Borrar un archivo del último commit no revoca una clave. |
| S2 | **Alta / P0** | `requirements.txt:1` fija FastAPI 0.116.1 y `:6` python-multipart 0.0.20. Metadatos instalados: Starlette 0.47.3. `app/main.py:243` monta StaticFiles; se usan FileResponse en las descargas, por ejemplo `app/routes/portal.py:463`. | Avisos verificados: Starlette permite DoS por Range y tiene un aviso de SSRF/NTLM en StaticFiles de Windows; python-multipart tiene DoS al analizar formularios. El uso de Windows y de archivos estáticos hace especialmente relevante el segundo aviso de Starlette. No se ejecutaron exploits ni se comprobó que el proxy permita todos los vectores. Actualizar FastAPI/Starlette y multipart como conjunto compatible, repetir firmas, cargas y descargas, y fijar dependencias transitivas. FastAPI instalado exige `starlette>=0.40.0,<0.48.0`; subir únicamente Starlette puede romper la compatibilidad declarada. |
| S3 | **Alta / P0** | `app/config.py:38` define por defecto `session_max_age_seconds=0`; `app/middleware_session.py:11` convierte ese valor en ausencia de límite de validación y `:23` añade persistencia de 400 días al navegador. Los roles Entra se guardan al login en `app/routes/auth.py:335` y `:341`. `app/permissions.py:149` sincroniza el rol administrador usando los claims conservados en esa cookie. | Con el valor cero, el servidor no impone caducidad temporal a una cookie firmada. Retirar `admin.cm` en Entra no revalida por sí mismo una sesión existente; un claim antiguo puede seguir reponiendo el rol local mientras la cuenta local permanezca activa. Configurar vencimiento absoluto e inactividad, revalidación de privilegios y revocación mediante versión/registro de sesión. La desactivación local sí se comprueba en `app/permissions.py:145`. No se inspeccionó el valor productivo del entorno. |
| S4 | **Alta / P0; riesgo de configuración** | `app/config.py:34` tiene entorno de desarrollo por defecto y `:35` un valor literal no vacío para la clave de sesión. `app/main.py:226` condiciona Secure de la cookie al entorno de producción. No se transcribe el literal. | No debe ser posible publicar por accidente con el valor de muestra o con el entorno incorrecto. Validar al inicio que producción tenga una clave apropiada y cookies seguras; obtener secretos de la configuración protegida del servidor. La existencia del fallback está verificada; no se afirma que el servidor publicado lo esté usando. |
| S5 | **Media / P1** | `app/routes/exportar.py:58`, especialmente `:81`, limpia caracteres ilegales pero mantiene un `=` inicial; `:126` entrega ese texto directamente a openpyxl. | Confirmado con `=1+1`: un texto exportado se convierte en fórmula de Excel. Aplicar una política de celdas de texto que preserve el dato como texto y probar entradas con prefijos de fórmula. Se confirmó la conversión, no una ejecución maliciosa en el equipo de un usuario. |
| S6 | **Alta / P1** | `app/integrations/graph_directory.py:110` registra el identificador de consulta y `:115` también un fragmento de respuesta externa. `app/routes/auth.py:187`, `:265` contienen prints de errores externos. | Los identificadores de Graph pueden ser correos y las respuestas externas pueden incluir información personal. Adoptar logs estructurados con códigos, IDs internos y referencia de solicitud; redactar identificadores, tokens y respuestas sensibles. La revisión fue estática: no se leyeron logs de usuarios. |

Avisos primarios contrastados para S2:

- [Starlette: SSRF y credenciales NTLM en Windows, GHSA-wqp7-x3pw-xc5r](https://github.com/Kludex/starlette/security/advisories/GHSA-wqp7-x3pw-xc5r).
- [Starlette: DoS por Range, GHSA-7f5h-v6xp-fcq8](https://github.com/Kludex/starlette/security/advisories/GHSA-7f5h-v6xp-fcq8).
- [python-multipart: DoS al analizar formularios, GHSA-5rvq-cxj2-64vf](https://github.com/Kludex/python-multipart/security/advisories/GHSA-5rvq-cxj2-64vf).

OSV también señaló anyio, certifi, cryptography, filelock, idna, Pillow y protobuf. Esos resultados requieren triaje de cada aviso, versión y uso. No se recomienda actualizar todos los paquetes a ciegas: la pila MSAL/criptografía/pyHanko y las funciones de firma necesitan validación conjunta.

**Robustez, rendimiento y operación**

| ID | Severidad / prioridad | Evidencia exacta | Impacto y corrección propuesta |
|---|---|---|---|
| R1 | **Alta / P0** | `app/main.py:118` aplica migraciones al inicio; en `:128` captura errores y continúa. `app/migraciones.py:134` detiene las siguientes migraciones si una falla. `app/main.py:637` devuelve siempre `status: ok`, sin comprobar dependencias. | Puede haber un proceso que responde 200 al health check aunque el esquema o la BD no permitan trabajar. Mantener liveness sencillo y añadir readiness con comprobación acotada de BD/esquema/almacenamiento. No habilitar la versión nueva cuando su migración obligatoria falle. Monitorizar el ERP y la IA como dependencias con degradación explícita, sin hacer caer toda la aplicación por una función opcional. |
| R2 | **Alta / P1** | `app/services/docx_pdf.py:19` limita a dos conversiones; `:71` espera el semáforo sin límite propio. El timeout del subproceso empieza en `:78`. `app/routes/documentos_tecnicos.py:738` y `:739` ejecutan conversión en el pool de hilos de la aplicación. | El límite protege CPU, pero muchas solicitudes esperando una plaza pueden ocupar hilos y retrasar otras rutas. No se reprodujo saturación. Añadir admisión acotada/timeout de espera y mover conversiones/OCR a trabajos con concurrencia limitada; devolver estado y descarga al terminar. No elevar workers como solución automática. |
| R3 | **Alta / P1** | `app/routes/tdr_firmado.py:1411` lanza revisión IA con BackgroundTasks. `app/services/revision_documento_ia.py:41` ejecuta el trabajo en el proceso web. `app/services/sugerencias_seace.py:65` conserva tareas en RAM y `:661` las crea en el loop del proceso. | Un reinicio puede interrumpir trabajo. La revisión guarda avance, pero no hay una cola general que lo reclame y reanude automáticamente; el manejo de vencimiento comunica el error, no completa el trabajo. Persistir estado, intentos y reserva temporal; usar un trabajador separado y una política de recuperación. Las tareas canceladas de SEACE sí intentan marcar ERROR: no se debe afirmar que todos los casos quedan eternamente en curso. |
| R4 | **Alta / P1** | `app/routes/web/cotizaciones.py:594` espera el envío por Graph; `app/routes/web/orden.py:726` también lo espera y después actualiza la orden en `:733`. `app/integrations/graph_mail.py:236` permite una llamada de hasta 30 s más su política de reintentos. | La respuesta depende del correo; existe una ventana en que el correo se envía y una escritura posterior puede fallar. Normalizar una bandeja de salida transaccional y un job. Ya hay un patrón aprovechable en `app/services/documentos_tecnicos.py:382`: reserva, caducidad y reintentos de TdrAviso. No es correcto decir que no existe ninguna cola. |
| R5 | **Alta para recuperación / P0; expansión a varios nodos P2** | `app/services/storage_paths.py:31` construye rutas bajo upload_dir; `app/services/pdf.py:65` escribe al filesystem y devuelve la ruta. `run_iis.py:42` y `web.config:22` fijan un proceso. | La organización año/mes es útil, pero no prueba respaldo, restauración o disponibilidad en otra instancia. No se inspeccionó la infraestructura ni respaldos existentes. Antes de ampliar uso, demostrar restauración consistente de SQL y documentos, permisos de filesystem, capacidad y alertas de disco. Si se añaden nodos, usar almacenamiento accesible por todos y referencias que no dependan de una ruta absoluta de una máquina. Un servidor único puede ser aceptable si el tiempo de recuperación acordado lo permite. |
| R6 | **Media / P2** | `app/routes/web/expediente.py:230` carga todos los resultados candidatos y filtra texto en Python antes de paginar. `app/routes/web/requerimientos.py:256` trae un máximo de 1000 del ERP y luego aplica búsqueda. `app/routes/exportar.py:213` materializa todos los expedientes exportables. | La paginación visual no evita trabajo proporcional al historial. Con más de 1000 requerimientos por filtro pueden faltar coincidencias antiguas; la interfaz avisa del tope, pero no resuelve la búsqueda completa. Empujar filtros/paginación a las consultas, revisar planes e índices con datos representativos y ejecutar exportaciones grandes como trabajos. No se midieron planes de ejecución ni se afirma ausencia general de índices. |
| R7 | **Media / P2** | `app/routes/web/comun.py:159` consulta todos los pendientes para contadores comunes; `app/services/alertas.py:107` construye candidatos globales y `:333` los usa al calcular alertas. `app/services/documentos_tecnicos.py:400` carga usuarios activos por aviso y `:404` accede a roles. | Hay trabajo repetido por página y posible N+1 de roles en el procesador de avisos. Medir consultas y p95; agregar conteos en SQL, cargar relaciones necesarias en lote y filtrar destinatarios en BD. Las cachés de catálogos pueden tener TTL; las decisiones de autorización no deben basarse en una caché obsoleta. |
| R8 | **Media / P1** | `app/services/revision_documento_ia.py:62` y `:70` envían bloques del PDF a una integración de IA; `app/integrations/groq_ai.py:98` hace la llamada externa. | Antes de permitir uso empresarial con documentación real, TI debe confirmar proveedor autorizado, clases de datos permitidos, retención y tratamiento de documentos personales/confidenciales. Es una condición de operación no verificada, no una afirmación de incumplimiento. El interruptor del completado no desactiva la revisión del PDF ni la evaluación de proveedores, por diseño. |

**Mantenibilidad, pruebas y publicación**

| ID | Severidad / prioridad | Evidencia exacta | Impacto y corrección propuesta |
|---|---|---|---|
| M1 | **Media / P2** | `app/routes/web/expediente.py` tiene 2147 líneas; `detail`, en `:711`, tiene 478. `app/routes/tdr_firmado.py` tiene 1997 líneas; `listado`, en `:569`, tiene 249. `app/routes/web/requerimientos.py:510` contiene una creación de 263 líneas. | Cambios pequeños afectan autorización, consultas, ERP y presentación simultáneamente. Extraer casos de uso y repositorios por operación, con pruebas de comportamiento antes y después. Dividir por responsabilidad; no fragmentar archivos únicamente para cumplir un número de líneas. |
| M2 | **Media / P2** | `app/services/documentos_tecnicos.py:386` importa una función de una ruta. `app/services/alertas.py:111` importa helpers de rutas web. Las rutas todavía contienen consultas y reglas de negocio. | Hay dependencias inversas respecto a AGENTS.md. Mover correo y reglas compartidas a servicios/adaptadores; las rutas deben quedar como validación, autorización, llamada al caso de uso y respuesta. Introducir dataclasses/modelos tipados en las fronteras que hoy transportan dicts heterogéneos. |
| Q1 | **Alta / P0** | Tres fallos identificados arriba; `tests/test_humo.py:23` depende de un ID real. `tests/_base.py:108` usa el engine configurado y `:126` elimina temporalmente filas de AprobadorFlujo dentro de la transacción de prueba. | Hay aislamiento transaccional y archivos temporales, pero no una barrera que obligue a usar una BD de pruebas separada. Crear una BD exclusiva con datos sembrados y guardas que impidan ejecutar contra producción. Resolver alertas según reglas vigentes, sin cambiar aserciones para esconder defectos. El startup y sus jobs están fuera del ciclo de integración según `tests/_base.py:11`, por lo que pasar la suite no valida un arranque productivo completo. |
| Q2 | **Alta / P0** | No se encontró `.github/workflows/` ni una definición de pipeline equivalente en la raíz revisada. `frontend/package.json:6` solo define build. `requirements.txt` fija paquetes directos, no un cierre completo del entorno transitivo. | Falta evidencia en el repositorio de una publicación que exija pruebas, seguridad, build, migraciones y artefactos consistentes. Puede existir automatización externa, pero no se verificó. Incorporar CI con SQL de prueba, pruebas Node, controles de dependencias y generación del artefacto; publicar versiones identificables y tener rollback ensayado. No se considera la ausencia de Docker un defecto: IIS es una opción válida. |
| Q3 | **Alta para demostrar capacidad / P0** | `pruebas_carga/prueba_carga.py:79` usa por defecto la URL configurada y `:95` selecciona cuentas reales. `:135` fabrica cookies con `roles` pero sin `app_roles`; el contrato actual está en `app/routes/auth.py:341` y `app/permissions.py:79`. README `:175` indica uso de BD/ERP de producción. | La prueba existente no demuestra capacidad actual de todos los perfiles. Puede obtener denegaciones por cookies desactualizadas y, en perfiles que conserven acceso operativo, interactuar con la sincronización local de ADMINISTRADOR de `app/permissions.py:149`. No se ejecutó. Preparar un entorno de carga y cuentas sintéticas; validar primero las sesiones y resultados de negocio, después medir navegación y operaciones pesadas. |

**Fortalezas verificadas que conviene conservar**

- Acceso corporativo y validación de tenant/state en `app/routes/auth.py:236` y `:285`; permisos consultados en servidor en `app/permissions.py:141`.
- CSRF por origen en `app/middleware_csrf.py:75`; cookies HttpOnly del middleware de sesión y Secure cuando el entorno es production.
- Comprobación por recurso para el área usuaria en `app/services/expedientes_area.py:39`; el portal también valida expediente y proveedor al descargar en `app/routes/portal.py:449`. Estas muestras y las pruebas no constituyen una demostración formal de ausencia de IDOR en todas las rutas.
- Validación de PDF, tamaño y estructura antes de escribir en `app/services/pdf.py:36`; validación de campos XML, tablas y números en `app/services/documentos_tecnicos.py:76`.
- Pool y timeouts de la BD en `app/db.py:100`; varias integraciones ya usan timeouts y reintentos. No hay que afirmar que todas las llamadas externas carezcan de límites.
- Reserva atómica de revisiones paralelas en `app/services/documentos_tecnicos.py:187`, y comprobaciones de token de firma cubiertas por `tests/test_firma_robustez.py`.
- TdrAviso cuenta con reserva y reintento persistentes; la cola es una base para generalizar, no para sustituir sin necesidad.
- Pruebas actuales de DOCX/PDF, formato enriquecido, listas, firmas y permisos. El build correcto y los casos de generación que pasan reducen riesgo, pero no reemplazan homologación de documentos representativos.

**Plan de estabilización sin reescritura**

**Fase 1 — Condiciones para autorizar el piloto.** Resolver S1–S4 con TI; obtener pruebas aisladas y verdes; definir permisos de cuentas de servicio, caducidad de sesión y matriz de acceso. Incorporar readiness y detener publicación si falla una migración obligatoria. Ensayar restauración conjunta de SQL/documentos y rollback de una versión. Aprobar el uso de IA con las clases de documentos permitidas. Corregir S5 antes de distribuir exportaciones a usuarios.

**Criterio de salida:** dependencias afectadas corregidas o mitigaciones justificadas; sesiones/revocación demostradas; tres fallos pendientes resueltos y clasificados; arranque completo comprobado; restauración y rollback documentados. No basta con que un login y un build funcionen.

**Fase 2 — Validación de capacidad para 30–70 personas.** Mantener inicialmente IIS con un proceso web y SQL Server, más un trabajador separado para tareas. Generalizar la bandeja de salida y los trabajos persistentes; limitar trabajos por usuario, cola y concurrencia. Medir uso de CPU/RAM/disco, pool SQL, esperas, latencias p50/p95/p99 y errores. Ejecutar navegación por perfiles y mezclas de generación TDR/EETT, PDF/OCR, revisión y descarga. Probar reinicio con trabajos en curso y doble envío concurrente.

**Criterio de salida propuesto:** acordar el pico simultáneo con la empresa y probar hasta 70 sesiones como escenario conservador, sin asumir que las 70 personas estarán activas a la vez. Para consultas ordinarias, proponer p95 inferior a 2 s, sujeto a acuerdo; definir plazos aparte para tareas documentales. Exigir cero escrituras duplicadas, cero decisiones perdidas, permisos correctos y recuperación demostrada. Estos son objetivos propuestos, no mediciones obtenidas.

**Fase 3 — Mantenimiento y crecimiento.** Extraer primero creación de expediente, aprobación/revisión, documentos y notificaciones a servicios pequeños. Mantener las reglas en un lugar y usar repositorios/contratos tipados. Optimizar consultas con evidencia. Consolidar CI y un artefacto versionado con dependencias y versión de LibreOffice/fuentes conocidas. Añadir monitorización, retención de auditoría y alarmas de jobs/disco/BD. Solo añadir más procesos o servidores si las mediciones o el objetivo de disponibilidad lo exigen; antes, compartir trabajos/archivos y revisar el estado en RAM.

**Flujos mínimos de homologación empresarial**

1. Login, expiración, retiro de privilegios y desactivación de cuenta; usuario de otra área intenta acceder por URL, API y exportación.
2. Elaborar y subir TDR y EETT, conservar formato, observar/corregir y revisar en paralelo con decisiones concurrentes.
3. Firmar con identidad correcta, rechazar token repetido/vencido y PDF alterado, y recuperar tras reiniciar.
4. Confirmar anexos, vincular un requerimiento de la propia área y generar un único expediente incluso con doble clic o solicitudes simultáneas.
5. Invitar al proveedor, validar OTP, cargar cotización, evaluar, aprobar, emitir orden, devolverla firmada y cerrar; simular caída de correo/ERP/IA sin perder el trámite.

**Decisión final:** la aplicación ha avanzado y no requiere rehacerse desde cero, pero abrirla hoy a toda la empresa dejaría riesgos conocidos sin resolver. Cerrar primero los bloqueos anteriores y hacer un piloto controlado por áreas; ampliar a las 30–70 personas después de medir y homologar. Esta auditoría no modifica ni despliega las correcciones propuestas.


## Avance del 11/12/2026

Se aplicaron las correcciones y barreras detalladas en [la estabilización empresarial](estabilizacion_empresarial_2026-12-11.md). El informe anterior queda como evidencia de la auditoría original, no como descripción de todos los defectos actuales.

Verificados: actualización compatible de dependencias, sesiones con caducidad y revocación SQL, bloqueo de reasignación por cookie antigua, textos seguros en XLSX, arranque cancelado ante migración fallida, readiness real, espera de conversión acotada y SQL exclusivo con datos sintéticos para pytest. La primera pasada completa corregida tuvo 373 aprobadas, cero fallidas y 150 subpruebas aprobadas. Se agregaron después tres comprobaciones adicionales; las pasadas completas en orden inverso y normal tuvieron ambas **376 aprobadas, cero fallidas y 150 subpruebas aprobadas**. El resultado final se registra en el diagnóstico.

No se publicó la versión. Sigue bloqueada la liberación por los nombres de material privado/respaldos rastreados en Git. Siguen pendientes los trabajos y comprobaciones enumerados en el nuevo informe; no se declara terminada toda la auditoría.
