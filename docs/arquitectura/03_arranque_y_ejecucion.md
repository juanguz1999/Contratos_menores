# 03. Arranque y ejecución

## Entradas de la aplicación

**[VERIFICADO]** El objeto ASGI es `app` en `app/main.py:103`; el servidor local y el de IIS importan `app.main:app` (`run.py:92`, `run_iis.py:38`). No hay un `main.py` en la raíz: la descripción de esta sección se refiere a `app/main.py` (`app/main.py:103`, `run.py:92`). Es una aplicación **FastAPI 0.116.1**, no Flask (`app/main.py:52`, `requirements.txt:1`).

```mermaid
flowchart LR
    L[run.py: desarrollo local] --> U[Uvicorn]
    I[IIS] --> R[run_iis.py] --> U
    U --> A[app.main:app]
    A --> M[Middlewares]
    M --> T[Enrutadores]
    T --> S[Servicios y datos]
```

## Secuencia de importación y arranque

| Orden | Acción observada | Evidencia |
|---|---|---|
| 1 | **[VERIFICADO]** En Windows intenta activar el almacén de certificados del sistema antes de importar bibliotecas HTTP. Si falta `truststore` o falla, escribe un aviso y continúa. | `app/main.py:20-49` |
| 2 | **[VERIFICADO]** Importa configuración, rutas y middlewares; obtiene `settings = cfg()`. La configuración está implementada como `Settings(BaseSettings)` y `cfg()` tiene caché. | `app/main.py:52-86`, `app/config.py:18`, `app/config.py:397-398` |
| 3 | **[VERIFICADO]** Crea el directorio de carga si falta y construye `FastAPI` versión de aplicación `0.4.0`. | `app/main.py:93-109` |
| 4 | **[VERIFICADO]** Registra eventos de inicio para migraciones, catálogo documental, resumen semanal, sincronización Entra, sugerencias SEACE y avisos de documentos técnicos. | `app/main.py:117-204`, `app/main.py:661-674` |
| 5 | **[VERIFICADO]** Configura sesión mediante `SessionMiddleware` con nombre de cookie, duración configurable, `SameSite=lax` y atributo Secure en producción. | `app/main.py:220-227` |
| 6 | **[VERIFICADO]** Monta `/static`; registra `service-worker.js` y filtros/globales compartidos por plantillas. | `app/main.py:234-273` |
| 7 | **[VERIFICADO]** Incorpora 15 enrutadores: autenticación, administración, ayuda, CMN, TDR, TDR firmado, documentos técnicos, directorio de proveedores, notificaciones, portal, presupuesto, firma de orden, firma de proveedores TDR, web y exportación. | `app/main.py:280-303` |
| 8 | **[VERIFICADO]** Registra manejadores de errores HTTP, validación y excepción general; añade CSRF, retorno al login, interfaz y cabeceras privadas del portal. | `app/main.py:416-546`, `app/main.py:549-630` |
| 9 | **[VERIFICADO]** Expone `GET /api/health`. El resultado contiene estado fijo `ok` y banderas de configuración; la función no consulta la base ni servicios externos, por lo que confirma disponibilidad del proceso, no salud de las dependencias. | `app/main.py:637-659` |

**[VERIFICADO]** El orden textual de registro de middleware no equivale necesariamente al orden de ejecución: Starlette envuelve la aplicación al construir la pila; el comentario identifica `UiMiddleware` como externo al de sesión y `PortalPrivateHeadersMiddleware` se añade después (`app/main.py:220-227`, `app/main.py:590-630`). **[NO DETERMINADO]** Esta sección no reproduce una traza ASGI para confirmar el orden efectivo en todas las versiones de Starlette.

## Eventos de inicio y cierre

**[VERIFICADO]** Las migraciones automáticas dependen de `auto_migrar` y `app_database_enabled`. Un error se registra y el arranque continúa; el resultado resume las ejecutadas, ya presentes y fallidas mediante `print` (`app/main.py:117-139`). El catálogo documental se repone con `seed()` cuando la base está habilitada; también registra y tolera una excepción (`app/main.py:142-153`).

**[VERIFICADO]** El resumen semanal crea una tarea `asyncio` cuando `resumen_semanal_activo` y la base están habilitados (`app/main.py:159-175`). La sincronización diaria con Entra crea otra tarea si están habilitados su bandera, Entra y la base (`app/main.py:178-193`). Se registra el bucle actual para sugerencias SEACE (`app/main.py:196-204`). Las tareas registradas se cancelan en shutdown (`app/main.py:207-213`).

**[VERIFICADO]** Los avisos de documentos técnicos arrancan en un ciclo independiente: ejecutan `procesar_avisos` en un hilo, registran errores y esperan 60 segundos entre ciclos. El cierre cancela y espera su tarea (`app/main.py:661-685`). **[INFERIDO]** Al arrancar una tarea por proceso, varios workers podrían ejecutar ciclos simultáneos si el servicio no implementa exclusión propia; esto debe revisarse en la sección de procesos de fondo (`app/main.py:661-674`).

## Rutas, errores y observabilidad del proceso

**[VERIFICADO]** Las peticiones API, `/tdr/generar` o que aceptan JSON reciben errores JSON; una página con HTTP 401 redirige a login con `next` limitado a ruta interna; otros errores web muestran `error.html` (`app/main.py:333-342`, `app/main.py:357-413`, `app/main.py:416-468`). Los datos de formulario inválidos se registran por nombre de campo y redirigen al origen con mensaje flash; un GET inválido produce página de error 400 (`app/main.py:477-513`). La excepción no controlada recibe un identificador para correlacionar pantalla y log, sin mostrar la traza al usuario (`app/main.py:516-546`).

**[VERIFICADO]** `LoginNextMiddleware` completa redirecciones a `/login` para solicitudes GET/HEAD (`app/main.py:549-587`). `CsrfMiddleware` se configura con URL base y cookie de sesión; `PortalPrivateHeadersMiddleware` añade `private, no-store`, `Referrer-Policy: origin`, `nosniff` y protección contra marcos a rutas `/postor/` y `/orden-proveedor/` (`app/main.py:590-630`). **[NO DETERMINADO]** No hay un hook global `before_request`/`after_request` de Flask: el equivalente funcional debe evaluarse middleware por middleware (`app/main.py:590-630`).

## Ejecución local

**[VERIFICADO]** `run.py` busca en `certs/` un certificado y su clave; si ambos existen arranca HTTPS, de lo contrario HTTP (`run.py:20-30`). Antes de abrir el puerto comprueba si ya está ocupado y consulta `/api/health` con un timeout de 3 segundos: si responde 200 evita una segunda instancia; si no responde detiene el inicio (`run.py:33-86`). En local ejecuta Uvicorn en el puerto 8000, escucha en todas las interfaces, usa recarga limitada a `app`, timeout de cierre de 5 segundos y nivel de log `info` (`run.py:89-111`). **[INFERIDO]** Esta entrada está orientada a desarrollo por `reload=True`; para producción se describe la entrada IIS (`run.py:94-103`, `run_iis.py:19-49`).

## Ejecución en IIS

**[VERIFICADO]** `run_iis.py` selecciona el bucle compatible con Windows, fija el directorio de trabajo del proyecto, limpia logs antiguos y obtiene el puerto de `ASPNETCORE_PORT` o `HTTP_PLATFORM_PORT` (en ausencia de ambas usa 8000) (`run_iis.py:19-36`). Ejecuta Uvicorn solo en loopback, con **un worker**, sin recarga, acepta cabeceras de proxy únicamente desde loopback y espera hasta 5 segundos en el cierre (`run_iis.py:38-49`). **[INFERIDO]** El HTTPS público termina en IIS y se reenvía al proceso HTTP local, según el comentario del punto de entrada; no se verificó la configuración efectiva del servidor (`run_iis.py:1-11`, `run_iis.py:38-47`).

**[NO DETERMINADO]** No se reproduce `web.config` línea por línea: podría contener valores de entorno o datos internos y la instrucción de esta auditoría prohíbe leer secretos. La relación con IIS queda corroborada por `run_iis.py:1-11`; sus directivas concretas, reciclado, límites y despliegue efectivo requieren una revisión segura posterior. Tampoco se ejecutó un despliegue real (`run_iis.py:1-11`).

## Scripts de operación independientes

| Archivo | Uso observado | Evidencia |
|---|---|---|
| `reiniciar_servidor.py` | **[VERIFICADO]** Busca procesos de la aplicación, comprueba respuesta HTTP y contiene una función principal para el reinicio/diagnóstico local. Debe invocarse expresamente; no está importado por `app/main.py`. | `reiniciar_servidor.py:28`, `reiniciar_servidor.py:54`, `reiniciar_servidor.py:64`, `reiniciar_servidor.py:97` |
| `limpiar_logs.py` | **[VERIFICADO]** Define limpieza de logs y también puede ejecutarse solo; `run_iis.py` la llama durante el arranque. | `limpiar_logs.py:25`, `limpiar_logs.py:59`, `run_iis.py:30-33` |
| `generar_certificado.py` | **[VERIFICADO]** Utilidad manual de generación de certificado para la ejecución local; no forma parte del inicio normal. | `generar_certificado.py:28`, `generar_certificado.py:72`, `run.py:20-30` |
| `columnas_detalle.py` | **[NO DETERMINADO]** Script exploratorio independiente; su propósito exacto y seguridad de ejecución requieren lectura detallada antes de utilizarlo. | `columnas_detalle.py:1-46` |
| `scripts/regenerar_formato_requerimiento.py` | **[VERIFICADO]** Utilidad manual de regeneración de un formato de requerimiento. | `scripts/regenerar_formato_requerimiento.py:26`, `scripts/regenerar_formato_requerimiento.py:90` |
| `scripts/normalizar_plantillas_nuevas.py` | **[VERIFICADO]** Normaliza párrafos de plantillas; tiene funciones `canonical`, `normalize_paragraph` y `normalize`. | `scripts/normalizar_plantillas_nuevas.py:22-77` |
| `pruebas_carga/prueba_carga.py` | **[VERIFICADO]** Cliente de prueba de carga con lectura de argumentos, usuarios/expedientes de prueba, sesión simulada y solicitudes HTTP asíncronas. Su ejecución no forma parte del servicio. | `pruebas_carga/prueba_carga.py:77-174` |
| `ejemplo_amsac.ps1` | **[NO DETERMINADO]** Ejemplo PowerShell; no se ejecutó ni se analizaron sus posibles parámetros internos. | `ejemplo_amsac.ps1:1-13` |
| `amsac_api.ps1` | **[VERIFICADO]** Define funciones PowerShell de autenticación y llamadas a una API; no es invocado por `app/main.py`. Sus parámetros de conexión no se reproducen. | `amsac_api.ps1:20`, `amsac_api.ps1:68`, `amsac_api.ps1:223` |
| `certs_respaldo_pc/instalar_certificado.bat` | **[NO DETERMINADO]** Archivo en carpeta de respaldo, excluida por instrucción expresa; no se leyó. | `run.py:20-30` |

**[NO DETERMINADO]** No se identificó en los archivos anteriores un `.bat` de despliegue activo fuera de carpetas de respaldo; la búsqueda de extensiones puede variar si hay archivos ignorados por Git. El inventario local es la referencia para comprobar cobertura de rutas de archivo (`docs/arquitectura/00_inventario.md:1`).
