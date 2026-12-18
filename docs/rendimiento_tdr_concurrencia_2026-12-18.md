**Verificación de rendimiento de elaboración TDR con 20 y 25 sesiones**

Revisión del 18 de diciembre de 2026. La apertura y el guardado completaron la carga local sin errores. La generación simultánea de PDF no cumple una expectativa de servicio sin rechazos para 20–25 solicitudes. Este informe no acredita capacidad de producción para todos los recorridos.

Se usó la aplicación ASGI real, con sus rutas, autenticación de sesión, permisos, consultas SQL y plantillas, sobre una base exclusiva `_Test`. Se crearon cuentas y documentos sintéticos. Cada usuario tuvo una sesión persistente distinta. La clave de sesión del proceso de carga se generó para la prueba. No se usaron cookies de producción. Los archivos se dirigieron a una carpeta temporal. El arranque y los trabajos de correo no se ejecutaron.

El equipo de prueba tiene 4 procesadores lógicos y 32 GB de RAM. La prueba ASGI comparte proceso con el generador de carga y omite IIS, TLS y latencia HTTP de la red. Los clientes reciben el documento HTML, sin ejecutar Vue. El navegador se midió por separado con Edge y Playwright. No se lanzaron 25 navegadores dentro del mismo equipo, porque eso representaría un consumo local distinto al de 25 computadoras usuarias.

Las consultas de Graph y el catálogo de áreas se sustituyeron por respuestas sintéticas durante la carga ASGI. El catálogo financiero también fue sintético en esa carga. Se midió adicionalmente el catálogo financiero real de SPRING con consultas de solo lectura. No se midieron Entra, Graph bajo carga, IA, OnlyOffice ni firma. Tampoco se probó el envío a revisión de 25 documentos. Ese recorrido comparte la generación PDF y requiere una validación posterior tras resolver su saturación.

**Apertura y guardado**

Se lanzaron ráfagas de solicitudes de 1, 20 y 25 sesiones, con tres rondas de apertura por escenario. Un HTTP 200 solo se contó como apertura correcta si contenía la configuración del editor. El guardado se contó como confirmado cuando respondió con la redirección 303 esperada. No se siguió esa redirección dentro del tiempo de guardado.

| Operación | 1 sesión | 20 sesiones | 25 sesiones |
|---|---:|---:|---:|
| Apertura, p95 de cada ronda | 2,071 / 0,141 / 0,146 s | 1,341 / 1,765 / 1,119 s | 1,843 / 4,309 / 1,534 s |
| Renovación de sesión, p95 | 0,089 s | 0,232 s | 0,292 s |
| Catálogo financiero HTTP sintético, p95 | 0,037 s | 0,178 s | 0,366 s |
| Guardar borrador, p95 | 0,247 s | 2,360 s | 2,609 s |
| Guardados confirmados | 1/1 | 20/20 | 25/25 |

El percentil 95 indica que el 95 % de las solicitudes del conjunto terminó en ese tiempo o menos. En el escenario de una sola sesión es una única muestra por operación. La primera apertura de esa ejecución calentó la caché. Los escenarios de 20 y 25 usaron después ese mismo proceso.

Se ejecutó además un proceso nuevo con 25 sesiones, 20 rondas de apertura y una pausa de cinco segundos después de cada ronda. Las pausas se suman al tiempo de la ronda. Por tanto, no representa una tasa fija de cinco solicitudes por segundo.

| Secuencia repetida | Resultado |
|---|---:|
| Aperturas completas | 500/500 |
| Mediana de apertura | 2,395 s |
| p95 de apertura agregado | 3,353 s |
| Máximo de apertura, incluida carga en frío | 6,892 s |
| Guardados al final | 25/25 |
| p95 de esos guardados | 3,789 s |

No se midió una jornada completa ni estabilidad durante varias horas. En esta secuencia, cada apertura realizó en promedio 15 consultas SQL y cada guardado 13. Hay margen para reducir consultas y datos de catálogos que el editor no necesita inmediatamente.

**Descargas y generación de archivos**

Cada solicitud generó un contenido diferente para evitar que la caché de PDF devolviera el mismo archivo a todas las cuentas. Se usó texto sintético en finalidad y objetivo. Las solicitudes de cada ráfaga se iniciaron juntas, sin pausas humanas. El resultado muestra un pico de generación simultánea, no 25 personas escribiendo sin descargar.

| Operación | 1 sesión | 20 solicitudes simultáneas | 25 solicitudes simultáneas |
|---|---:|---:|---:|
| Word, p95 | 2,843 s | 47,325 s | 57,052 s |
| Word válido | 1/1 | 20/20 | 25/25 |
| PDF, p95 de todas las respuestas | 7,728 s | 53,374 s | 64,025 s |
| PDF válido | 1/1 | 2/20 | 2/25 |
| Rechazos HTTP 503 de PDF | 0 | 18 | 23 |

El p95 de PDF incluye las respuestas de error y no representa el tiempo de 25 PDF exitosos. Las firmas iniciales de los archivos se comprobaron como `PK` para Word y `%PDF` para PDF.

El conversor usa un semáforo de dos plazas y una espera máxima de dos segundos para obtener plaza. Bajo estas ráfagas, las demás solicitudes reciben ocupación. Además, cada solicitud genera primero su Word, que consume CPU antes de esperar al conversor. Por eso una respuesta de ocupación puede llegar mucho después de dos segundos desde el clic.

La generación Word vuelve a comprimir las fuentes incrustadas de la plantilla. La inspección de hilos observó trabajo repetido en la escritura ZIP de Word. No se quitaron fuentes ni se modificó la plantilla institucional. Con 25 Word simultáneos, los 57 segundos observados dejan poco margen respecto del límite de 60 segundos de las descargas en Vue. El transporte ASGI usado aquí no reproduce la cancelación del navegador a los 60 segundos.

El retraso máximo del temporizador del event loop durante Word fue de unos 2,42 segundos con 25 solicitudes. Durante PDF fue de unos 2,04 segundos. Es una medida local de pausas del proceso, sin equivaler a una prueba HTTP de disponibilidad completa.

**Catálogo real de SPRING**

Una ráfaga de 25 llamadas de solo lectura al servicio real del catálogo financiero completó con 412 combinaciones. La espera observada con caché inicialmente vacía estuvo entre 146 y 240 ms. En una segunda ráfaga, la duración redondeada a una décima de milisegundo fue 0,0 ms para todas las llamadas, por reutilización del catálogo en memoria. Eso no significa latencia HTTP cero. No se ejecutaron escrituras en SPRING.

**Navegador y cambios aplicados**

Se probaron el documento nuevo, texto sintético amplio y tablas con veinte filas, navegación por los cinco pasos y escritura. Las tablas son una carga sintética de edición, con celdas que pueden mostrar validación de datos. Los tiempos de Playwright incluyen automatización, espera de controles y animaciones. No son una medición certificada de INP. La limitación de CPU a factor 4 es una emulación de lentitud y no identifica un modelo concreto de computadora.

- Se agregó una caché acotada de metadatos institucionales, sin datos de documentos de usuarios. La clave depende del archivo, su fecha y tamaño y del esquema de campos. Los resultados se devuelven como copias para evitar modificaciones entre solicitudes. Se limita a 64 entradas y protege el primer cálculo concurrente con un bloqueo reentrante.
- Antes de ese cambio se interrumpió una ejecución de 20 sesiones a los 242,5 segundos de proceso, incluida su inicialización. Todavía estaba procesando las aperturas. La pila de hilos mostró lecturas y descompresión de plantillas en la obtención de columnas. Esa ejecución no produjo un p95 completo y no debe compararse como una duración exacta por solicitud.
- Se dejó de generar la vista previa de apartados ocultos. Se conservan las instancias de los editores visitados y su historial.
- Se añadió memoización de los grupos Vue para evitar actualizar los que no cambiaron. Las dependencias incluyen valores de campos y tablas, tipo de documento, paso, visualización completa, protección de Word y campo resaltado.

En tres muestras finales con contenido amplio y CPU limitada a factor 4, la mediana de las medianas por tecla fue 107,9 ms. El máximo por tecla observado fue 232,9 ms. La mayor tarea larga de JavaScript duró 3,210 segundos y el cambio de paso más lento, incluidas esperas de automatización y animaciones, fue de 5,878 segundos. No hubo errores JavaScript en esas muestras. El montaje tuvo una mediana de 2,147 segundos. Por tanto, aún existe riesgo de pausas perceptibles en equipos lentos, aunque no se pierda el contenido.

Las muestras previas y finales se hicieron en momentos distintos del mismo equipo y algunas mediciones exploratorias coincidieron con carga del servidor. No se atribuye un porcentaje garantizado de mejora exclusivamente a los cambios de Vue. La disminución de vistas previas ocultas sí se comprobó funcionalmente.

**Reproducción y evidencias**

```powershell
.venv/Scripts/python.exe pruebas_carga/editor_tdr.py --usuarios 1 20 25 --rondas 3 --pdf
.venv/Scripts/python.exe pruebas_carga/editor_tdr.py --usuarios 25 --rondas 20 --pausa 5 --sin-archivos --salida tmp/rendimiento-tdr/sostenida.json
.venv/Scripts/python.exe frontend/tests/editor_perfil_browser.py --salida tmp/rendimiento-tdr/navegador.json
.venv/Scripts/python.exe frontend/tests/editor_perfil_browser.py --cpu 4 --solo-contenido --salida tmp/rendimiento-tdr/navegador-final.json
```

El script de carga fija el entorno de pruebas, verifica la base marcada `_Test` mediante la barrera existente y crea sesiones sintéticas. Solo debe ejecutarse como un proceso de pruebas separado. No publica un endpoint de acceso alternativo. Sus JSON no contienen cookies ni claves. Las salidas crudas están excluidas de Git en `tmp/rendimiento-tdr/`.

La carga de servidor con caché quedó registrada en `servidor-cache.json`, la secuencia repetida en `sostenida.json`, la consulta financiera en `catalogo-real.json` y la medición final con CPU limitada en `navegador-final.json`. Las pilas de hilos se inspeccionaron sin variables locales.

**Estado de aceptación**

La verificación funcional final terminó con 46 pruebas de pytest aprobadas y cinco advertencias de dependencias. El conjunto incluyó caché, invalidación y aislamiento de resultados, plantillas Word, documentos completos, formato, entradas inválidas, recursos financieros y workflow. Las 58 pruebas de Node pasaron. También pasaron las regresiones del editor, los diez casos de tablas editables en escritorio y móvil y las pruebas de recursos financieros. `npm run build` pasó. No se repitió la suite completa de pytest; la ejecución completa anterior tenía un fallo conocido en `test_mi_trabajo.py`.

Se verificaron apertura y guardado de borradores con 25 sesiones sintéticas. No se puede afirmar que toda la elaboración TDR soporte 25 usuarios sin problemas. Los bloqueadores observados son la generación masiva de Word/PDF y las pausas del navegador con CPU limitada. Las prioridades de mejora son gestionar la generación mediante trabajos con estado consultable y control de concurrencia, reducir el trabajo repetido de serialización Word, y volver a medir descarga y envío con 25 sesiones. Cambiar únicamente el timeout o aumentar el número de conversiones simultáneas no demostraría capacidad y podría aumentar la presión de CPU y memoria.

La validación final de producción debe incluir el proceso IIS real, el servidor SQL y los servicios corporativos, con cuentas sintéticas y medición de CPU, memoria y latencia. Este informe no sustituye esa comprobación ni ofrece una garantía de ausencia de fallos.
