# Contratos Menores AMSAC

Aplicación web para gestionar las contrataciones menores de AMSAC: desde el
requerimiento aprobado en el ERP hasta el expediente con TDR/EETT firmados,
evaluación de postores y orden firmada.

- **Backend:** Python 3.12 + FastAPI (Jinja2 para las pantallas).
- **Base propia:** SQL Server, `BD_CONTRATOS_MENORES` (esquema `cm`).
- **ERP:** `BD_SPRING` y SAFNET, **solo lectura**. La aplicación nunca escribe en tablas del ERP.
- **Autenticación:** Microsoft Entra ID (Microsoft 365).
- **Publicación:** IIS en Windows Server (AspNetCoreModuleV2 → `run_iis.py`).

## Módulos

| Módulo | Rutas | Qué hace |
|---|---|---|
| Expedientes | `app/routes/web/` (un módulo por pantalla: `requerimientos`, `expediente`, `postulantes`, `evaluacion`, `cotizaciones`, `revision`, `orden`, `bandejas`; lo compartido en `comun`) | Dashboard, requerimientos del ERP, expedientes, detalle, evaluación, aprobaciones, orden, auditoría, configuración |
| TDR / EETT | `app/routes/tdr.py`, `tdr_firmado.py`, `app/services/tdr/` | Generación desde plantillas `.docx` (con ayuda de IA), validación, firma del área y del jefe, conformidad |
| CMN | `app/routes/cmn.py` | Carga del Cuadro Multianual de Necesidades (Excel) |
| Presupuesto | `app/routes/presupuesto.py` | Ficha presupuestal |
| Firma de órdenes | `app/routes/firma_orden.py` | Firma digital de la orden (PAdES) |
| Portal del postor | `app/routes/portal.py` | Registro de postulantes y carga de CV; análisis CV vs. TDR |
| Administración | `app/routes/admin.py` | Usuarios, roles, asignaciones y flujos de aprobación |
| Notificaciones / ayuda | `notificaciones.py`, `ayuda.py` | Avisos, correos (Graph) y tutorial |

Roles (catálogo `cm.Rol`): área usuaria, consulta, supervisor, analista de
compras, administrador, presupuesto, contabilidad, jefe de Logística y gerente.

## Estructura

```
app/
  main.py            # arranque de FastAPI, middleware, manejo de errores
  config.py          # configuración (lee .env)
  migraciones.py     # aplica db/migrations al arrancar
  models.py, db.py   # modelos SQLAlchemy y conexión
  routes/            # pantallas y endpoints
  services/          # lógica de negocio (firma, TDR, OCR, alertas, PDF...)
  integrations/      # ERP, Entra/Graph, Firma Perú, OECE, IA (Groq, Google, AMSAC AI), json.pe
  templates/, static/
db/migrations/       # scripts SQL con fecha, repetibles (IF NOT EXISTS)
tests/               # pruebas de integración (unittest)
certs/               # certificado HTTPS para run.py (no versionar)
uploads/             # archivos subidos (no versionar)
logs/                # logs de IIS y del servidor de desarrollo
respaldos/           # copias de seguridad manuales
```

## Instalación

Requisitos: Windows, Python 3.12 y el controlador ODBC de SQL Server.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
# PaddlePaddle CPU no está en PyPI: instalarlo antes que el resto
pip install paddlepaddle==3.2.2 -i https://www.paddlepaddle.org.cn/packages/stable/cpu/
pip install -r requirements.txt
```

Luego crear el archivo `.env` en la raíz (ver la sección siguiente).

## Configuración (`.env`)

Todas las opciones están en `app/config.py`. Las principales son:

| Grupo | Variables |
|---|---|
| Aplicación | `APP_ENV`, `APP_SECRET_KEY`, `APP_BASE_URL`, `UPLOAD_DIR`, `MAX_PDF_MB` |
| Base propia | `APP_DATABASE_*` |
| ERP / SAFNET | `ERP_*`, `SAFNET_*` (cuenta de solo lectura) |
| Entra ID | `ENTRA_*`. El autocompletado del directorio requiere el permiso de aplicación `User.Read.All` de Graph con consentimiento de administrador |
| Correo | `GRAPH_MAIL_*` |
| IA y OCR | `GROQ_*`, `GOOGLE_*`, `AMSAC_AI_*`, `TDR_IA_*`, `OCR_*`, `HUGGINGFACE_TOKEN` |
| Firma | `FIRMA_MODO_PRUEBA`, `FIRMA_CERTIFICADO_PUERTOS`, `FIRMAPERU_*` |
| Migraciones | `AUTO_MIGRAR` (por defecto `true`) |
| Rotación de personal | `ENTRA_SYNC_ACTIVO` (por defecto `true`), `ENTRA_SYNC_HORA` (por defecto `6`) |

`APP_SECRET_KEY` debe cambiarse siempre en producción. El `.env` contiene
secretos: no se versiona ni se comparte.

## Ejecución

**Desarrollo** (recarga automática, puerto 8000, HTTPS si existen
`certs/servidor.crt` y `certs/servidor.key`):

```powershell
.venv\Scripts\python.exe run.py
```

Para reiniciarlo en segundo plano (la salida va a `logs/servidor.log`):

```powershell
.venv\Scripts\python.exe reiniciar_servidor.py
```

**Producción (IIS):** `web.config` lanza `run_iis.py` con AspNetCoreModuleV2
en modo OutOfProcess. IIS atiende el HTTPS con su propio certificado. Se
necesita:

- el Hosting Bundle de ASP.NET Core;
- un App Pool "Sin código administrado";
- el `.venv` en la misma carpeta.

Corre en un solo proceso, porque algunos estados viven en memoria.

Los logs quedan en `logs/iis_*.log`. IIS solo carga el código nuevo cuando
reinicia el proceso: después de copiar archivos `.py`, guardar `web.config`
(o reciclar el App Pool).

## Base de datos y migraciones

Al arrancar, la app aplica en orden los scripts de `db/migrations/` que aún no
figuran en `cm.MigracionAplicada`. Cada script se aplica en una transacción y
un candado impide que dos procesos migren a la vez. Para publicar una versión
basta con copiar el código y reiniciar.

Reglas para los scripts nuevos:

- nombrarlos `AAAA-MM-DD_descripcion.sql`;
- hacerlos repetibles (`IF NOT EXISTS ...`);
- agregar los roles y tipos de documento nuevos con un `INSERT` en una migración.

## Ejecutar pruebas

Pytest prepara una base SQL exclusiva `ContratosMenores_Test`, con datos sintéticos
y una marca que impide reutilizar una base de negocio. La cuenta usada necesita
permiso para crearla en la primera ejecución; después puede usarse una cuenta de
pruebas con permisos limitados a esa BD. No se copian registros productivos.
Cada prueba revierte su transacción y usa uploads temporales; los correos se simulan.

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest -q
```

Para repetir en orden inverso, sin añadir un plugin:

```powershell
$env:CM_TEST_REVERSE = "1"
.venv\Scripts\python.exe -m pytest -q
Remove-Item Env:CM_TEST_REVERSE
```

Desde `frontend/`:

```powershell
npm ci
npm test
npm run build
```

El detalle de seguridad, migración de sesiones y bloqueos de publicación está en
[la estabilización empresarial](docs/estabilizacion_empresarial_2026-12-11.md).
Un pytest correcto no sustituye probar arranque, restauración y carga representativa.

## Firma digital

Mientras `FIRMA_MODO_PRUEBA=true`, las firmas son de prueba. La firma real con
Firma Perú está pendiente de la credencial del validador
(`FIRMAPERU_VALIDADOR_CREDENTIAL`). La validación local de PAdES usa pyHanko y
la TSL de INDECOPI.

## Uso desde el celular

La aplicación se puede instalar como acceso web (PWA) desde una dirección
HTTPS. En iPhone, abrirla en Safari, tocar **Compartir** y elegir **Añadir a
pantalla de inicio**. En Android, usar **Instalar aplicación** o **Añadir a
pantalla de inicio** desde el menú del navegador. El acceso instalado abre la
interfaz en modo independiente; necesita conectividad con la red de AMSAC o la
VPN institucional y una sesión válida para trabajar.

La campana y las notificaciones del navegador existentes consultan los avisos
mientras la página está abierta. Las notificaciones push cuando la aplicación
está cerrada todavía no están habilitadas: requieren configurar suscripciones
de los dispositivos y un servicio seguro de envío push.

## Firmantes y rotación de personal

En **Administración > Flujos de aprobación** están los flujos de aprobación y los de firma:

- **Orden de servicio:** analista responsable, Jefe de Logística, Gerente.
- **Ficha presupuestal:** analista responsable, Jefe de Logística, Presupuesto.
- **TDR/EETT:** quien lo cargó y su jefe inmediato según Microsoft 365.

Cada paso lo firma una persona distinta. Los roles Jefe de Logística, Gerente y Presupuesto pueden definirse por el **cargo de Microsoft 365** (tabla `cm.CargoFirma`, editable en esa pantalla). Cada día, desde `ENTRA_SYNC_HORA`, la sincronización (`app/services/sincronizacion_entra.py`):

- desactiva a quien ya no tiene cuenta activa;
- asigna esos roles a quien tiene el cargo y se los quita a quien lo dejó;
- pasa los TDR al jefe actual si el anterior se fue;
- avisa a los administradores de lo que quedó pendiente.

También se puede lanzar con el botón «Sincronizar ahora».

## Scripts auxiliares

- `limpiar_logs.py`: borra los `logs/iis_*.log` de más de 30 días y rota `servidor*.log` al pasar de 5 MB. Se ejecuta solo al arrancar (`run_iis.py`, `reiniciar_servidor.py`).
- `pruebas_carga/prueba_carga.py`: carga sobre un destino explícito localhost/staging/pruebas/test, base exclusiva terminada en `_Test` y cuentas sintéticas `@example.invalid`. Rechaza destinos de negocio; no ejecutarla contra producción. Los resultados quedan en `pruebas_carga/resultados/`.
- `generar_certificado.py`: genera el certificado autofirmado de `certs/`.
- `columnas_detalle.py`: consulta de diagnóstico de columnas del ERP.
- `amsac_api.ps1` / `ejemplo_amsac.ps1`: cliente PowerShell del gateway de AMSAC.


## Elaboración estructurada de TDR y EETT

En **Documentos TDR/EETT > Elaborar TDR o EETT en el sistema** se guardan los
campos del documento y sus proveedores referidos. TDR corresponde a servicios;
EETT a bienes. El PDF técnico se genera localmente al enviar. El documento de proveedores propuestos se prepara por separado: puede generarse desde las empresas del directorio y su sustento, o adjuntarse como PDF. Al enviar se conservan dos PDFs independientes. Cada edición conserva la referencia y huella del adjunto; los reemplazos no borran los archivos anteriores.
El generador Word anterior permanece como herramienta adicional.

Cada envío conserva datos, PDF e historial. Compras, Contabilidad, Presupuesto y
SSOMA (si se requiere) revisan en paralelo por especialidad. No se permite
revisar el propio documento ni cubrir dos revisiones de la misma versión con
la misma persona. Los plazos son seleccionables, de 1 a 365 **días calendario
por especialidad**, desde el inicio de la ronda; el valor inicial es 2. Solo un
administrador puede ampliarlos, indicando motivo. El vencimiento se muestra y
no causa aprobación automática. No se omiten especialidades por falta de personal.

Una observación apunta a un campo y no detiene las demás revisiones. Solo cuando
todas las especialidades terminan se devuelve el documento con todas las
observaciones, o se inicia la ruta de firmas configurada si todas dieron conformidad.
El elaborador corrige y responde; al reenviar se conserva la versión anterior
y se reinician las revisiones para la versión nueva.
La versión firmada se vincula una sola vez a un expediente. Los datos de los
proveedores referidos se conservan como snapshot del expediente; su inscripción
como participantes mantiene las verificaciones habituales de RUC/RNP.

El directorio de proveedores conserva domicilio y representante legal, y
separa el catálogo general del historial de órdenes. Las empresas existentes
pueden completarse sin modificar los snapshots de documentos anteriores.

La opción **SSOMA debe recibir copia de la notificación de la OS** se conserva
al crear el expediente. El aviso se registra al cerrar y notificar la orden.
Los avisos técnicos y copias SSOMA tienen cola persistente, reserva temporal,
reintentos automáticos cada minuto y reintento administrativo desde el documento.
La entrega usa el correo configurado; un fallo no revierte documentos aprobados.

Publicación: aplicar la migración aditiva `2026-10-30_documentos_tecnicos.sql`
mediante el mecanismo habitual y reiniciar el proceso IIS/Python. Asignar el rol
SSOMA a sus usuarios desde Administración. La revisión SSOMA quedará pendiente
si no existe personal activo con ese rol; no se aprueba automáticamente.

Pruebas del documento (sin base de producción ni correos reales):
`python -m pytest tests/test_tdr_documento_completo.py tests/test_tdr_formato_integral.py -q`.


### Plantillas institucionales de TDR/EETT

La carpeta `Plantilla/` es la fuente de los formatos `plantilla_servicios.docx`
y `plantilla_bienes.docx`. El formulario estructurado reproduce sus secciones,
campos y tablas (ítems, entregables y penalidades). Se verifican todos los
marcadores antes de generar; un campo nuevo sin correspondencia impide el envío.
Las cláusulas fijas se conservan, al igual que el encabezado y los códigos del
formato. El PDF se exporta directamente desde ese mismo Word mediante LibreOffice Writer,
sin reconstruir párrafos, tablas, cabeceras o pies con un diseño propio. Debe estar
instalado LibreOffice, disponible en PATH o en una ubicación estándar. También se
puede indicar `LIBREOFFICE_PATH` (ejecutable `soffice.com` en Windows) y
`DOCX_PDF_TIMEOUT_SECONDS` (120 por defecto). Se admite una distribución local en
`data/libreoffice/LibreOffice/program/soffice.com`. Cada conversión utiliza un perfil
temporal exclusivo y un máximo de dos procesos simultáneos. Si falta el motor o
falla la conversión, se informa del error; nunca se sustituye el documento por un
PDF redibujado. La vista previa, el PDF enviado y el Word guardado usan la misma
plantilla. Writer y Microsoft Word pueden diferir al paginar documentos extensos;
la comparación visual se realiza contra la plantilla convertida con el mismo motor.

Cada envío guarda el Word resultante y su huella; los Word de versiones enviadas
se descargan desde el detalle/historial sin regenerarlos desde una plantilla que
pueda cambiar. Los PDF ya revisados o firmados no se regeneran por este ajuste.
Los borradores del formulario anterior recuperan los campos equivalentes y deben
completarse con los apartados de la plantilla antes de enviarse otra vez.


La interfaz compartida de firma incluye un asistente de preparación para Windows y macOS, selección explícita de Mac Intel/Apple Silicon y enlaces a las fuentes oficiales. La preferencia de omitir la guía se guarda solo si el usuario la selecciona. La ayuda durante la espera conserva la consulta del estado del servidor y no crea otra solicitud de firma. Las comprobaciones `node tests/test_firma_ui.cjs` y `.venv/Scripts/python.exe -B tests/qa_firma_asistente.py` simulan el cliente y no sustituyen una firma real con DNIe/lector en cada sistema.

El editor diferencia la plantilla técnica (cuatro pasos), el documento de referidos y la revisión del envío. «Ver todo» y la impresión de la plantilla técnica no incluyen los referidos. Los PDFs de referidos generados también se conservan por edición, sin sobrescribir los anteriores. La página de documentos mantiene una sola acción de carga, en la cabecera.

El resultado y el alcance de la validación del flujo están en `tests/VALIDACION_UX_TDR_EETT.md`. El recorrido `tests/qa_usabilidad_documentos.py` comprueba guardado, PDFs, recuperación de errores y envío desde Edge contra rutas reales, usando datos aislados.
