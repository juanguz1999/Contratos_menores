# Edición del DOCX real

## Flujo

El botón **Editar Word** guarda primero cualquier cambio del formulario y abre ONLYOFFICE Docs dentro de un diálogo Vue. No convierte el documento en un editor HTML. Se abre un DOCX generado con la plantilla institucional, o la última copia Word editada.

**Guardar y volver** espera a que Word sincronice, solicita un guardado y espera la confirmación del callback. La aplicación conserva una copia nueva con SHA-256 y un snapshot en `TdrDatosVersion`. El evento `WORD_EDITADO` identifica la operación. Los callbacks repetidos con el mismo contenido no duplican versiones.

El archivo editado es la fuente para el PDF; no se regenera desde los campos. Los campos quedan protegidos. Volver a editarlos requiere confirmar que se regenerará el documento desde el formulario; las copias anteriores siguen disponibles en Historial. El conjunto de campos usado para comprobar conflictos se conserva con cada copia, para que una actualización de la plantilla no invalide Word históricos.

## Capas y controles

- `app/domain/word_editable.py`: sesión, errores y comprobación de cambios de campos.
- `app/integrations/onlyoffice.py`: JWT, comando de guardado y descarga acotada al origen del motor, sin redirecciones.
- `app/services/editor_word.py`: autorización por rol, autor y estado; reserva de edición; sesión temporal y snapshots.
- `app/services/word_archivos.py`: integridad, rutas dentro de uploads, paquetes DOCX y referencias conservadas.
- `app/repositories/word_sesiones.py`: cierre concurrente de una sesión ya guardada sin incrementar la edición del formulario; comprueba también que los datos no hayan cambiado.
- `app/services/tdr/template_layout.py`: corrige el cuadro general flotante y los números vacíos heredados, conservando encabezados, campos y contenido manual.
- `app/services/tdr/template_numbering.py`: conserva las secuencias nativas al retirar sus párrafos vacíos; crea instancias con los inicios de nivel adecuados para que un apartado «3.1» conserve su numeral en Word, ONLYOFFICE y PDF.
- `app/routes/editor_word.py`: entrada HTTP y respuesta; el callback autentica tanto la firma del motor como su enlace temporal.
- `frontend/src/DocumentoWordEditor.vue`: carga del editor y confirmación del guardado.

Solo el autor habilitado para elaborar puede editar un borrador u observado sin expediente. Un documento en revisión, firmado o vinculado no admite esta edición. Una edición concurrente impide sobrescribir el documento. El proceso no envía correos ni cambia aprobaciones.

## Configuración

La función está **deshabilitada por defecto**. La aplicación requiere estas variables, gestionadas mediante la configuración del despliegue:

| Variable | Finalidad |
| --- | --- |
| `WORD_EDITOR_ENABLED` | Activar únicamente después de validar la conexión y el guardado real. |
| `ONLYOFFICE_PUBLIC_URL` | URL HTTPS del motor accesible al navegador. |
| `ONLYOFFICE_INTERNAL_URL` | URL privada del motor accesible al backend. |
| `ONLYOFFICE_JWT_SECRET` | Clave compartida con el motor; no imprimir ni guardar en el repositorio. |

Las claves del motor para entrada y salida deben coincidir con la clave del conector. Los cambios de configuración de la aplicación requieren reiniciar su proceso. El arranque aplica `2026-12-11_historial_word_editado.sql`, que añade la acción del historial conservando las restricciones existentes.

En este servidor las cuatro variables se conservan en `applicationHost.config`, en la sección `aspNetCore/environmentVariables` de **CM_AMSAC**, fuera del repositorio. `scripts/activar_editor_word.ps1` copia la clave en memoria desde la configuración del motor, suprime la salida de los objetos de configuración y puede reciclar únicamente el pool del sitio indicado. Requiere autorización para gestionar la clave. No imprime valores ni modifica `.env`; `-Deshabilitar` permite retirar el botón manteniendo los documentos conservados.

No abrir el acceso con JWT deshabilitado. No utilizar una clave de prueba en producción. La edición Community mantiene su licencia y su marca: [distribución oficial](https://www.onlyoffice.com/en/download-community).

## Instalación realizada el 11/12/2026

Se instaló ONLYOFFICE Docs Community **10.0.0.169**, desde el instalador oficial con firma Authenticode válida, en `E:\ONLYOFFICE\DocumentServer`. El instalador permanece en `E:\ONLYOFFICE-Setup`. C: no tenía el espacio libre recomendado para este motor; E: sí.

El proxy escucha solo en localhost:8082. DocService escucha solo en localhost:8083, mediante `config/local-production-windows.json`, que contiene únicamente puerto y dirección de escucha. Se evitó el puerto interno predeterminado 8000 porque otra aplicación lo utiliza. No se modificó esa aplicación.

IIS publica el motor en `https://cm.amsac.pe/word-engine`, como aplicación independiente con su propio pool y HTTPS obligatorio. Sus archivos de proxy están en `E:\ONLYOFFICE\Proxy`. WebSockets y ARR ya estaban instalados. El servicio de ejemplos de ONLYOFFICE permanece detenido.

La protección `hiddenSegments/data` del sitio bloqueaba `/word-engine/cache/files/data/...` con HTTP 404. El proxy elimina esa entrada **solo en su aplicación hija**; los archivos internos de Contratos Menores siguen protegidos. Las pruebas reales reproducen este fallo si se retira la excepción, porque ONLYOFFICE deja de cargar `Editor.bin`.

Los scripts reproducibles son `scripts/configurar_puertos_word.ps1` y `scripts/configurar_proxy_word.ps1`. Tras una actualización de ONLYOFFICE hay que verificar el override y el upstream de nginx y comprobar nuevamente healthcheck, JWT, apertura y guardado. La comprobación de healthcheck por sí sola no valida la edición completa.

Fuentes: [instalación nativa en Windows](https://helpcenter.onlyoffice.com/docs/installation/community/windows/install), [configuración del servidor](https://api.onlyoffice.com/docs/docs-api/get-started/configuration/server-config), [proxy de rutas virtuales](https://github.com/ONLYOFFICE/document-server-proxy).

## Verificación y activación

- Suite completa previa al ajuste final del cierre: **480 pruebas y 174 subpruebas aprobadas**, diez advertencias de deprecación, 487,11 s (`tmp/word_editor_final.xml`).
- Tras el ajuste del cierre: **22 pruebas dirigidas aprobadas**, cinco advertencias de deprecación, 47,02 s. La nueva regresión falló antes de la corrección: el cierre cambiaba la edición de 3 a 4 sin modificar el contenido.
- Frontend: **38 pruebas aprobadas**. Compilación correcta tras activar la integración: **11,20 s**.
- Edge: apertura, guardado confirmado y protección de campos en TDR a 1400 px y EETT a 390 px; esta prueba utiliza una **API documental simulada**, no valida la representación de Word de ONLYOFFICE.
- Motor instalado: cuatro respuestas healthcheck consecutivas correctas tanto por localhost como por HTTPS; la API rechaza un comando sin firma JWT con error 6.
- Los tests de persistencia/callback usan SQL Server de pruebas y DOCX sintéticos; el PDF conserva el contenido del Word editado sin regeneración de plantilla.
- **Motor real, TDR y EETT:** `frontend/tests/word_engine_real.py` abrió ambas plantillas en Edge, escribió una marca mediante teclado, recibió el callback JWT real, recuperó el DOCX conservado y comprobó la misma marca en su PDF. Una ejecución final con TDR verificó además el callback de cierre y la reapertura del Word guardado. No se sustituyó la API del motor ni su descarga. Los usuarios y documentos fueron sintéticos, dentro de una transacción SQL exclusiva de pruebas que se deshizo al terminar.
- Evidencias sintéticas: `tmp/word-editor/motor-real-TDR.docx`, `motor-real-TDR.pdf`, `motor-real-TDR.png`, `motor-real-EETT.docx` y `motor-real-EETT.pdf`.
- Aplicación activada en IIS con autorización del usuario. Se verificaron `/api/ready` HTTP 200 con base de datos, migraciones y almacenamiento disponibles; migración del historial Word aplicada y restricción SQL compatible. Motor `/healthcheck` HTTP 200.

La clave compartida se renovó durante la activación. Se reinició únicamente la aplicación CM y los servicios documentales necesarios. No se modificaron archivos `.env` ni documentos de negocio. El proxy temporal de pruebas se retira al terminar; el motor permanece publicado en `/word-engine`.

## Corrección de la disposición institucional

La prueba funcional inicial verificaba apertura y guardado, pero no detectó una tabla flotante heredada del Word institucional. En ONLYOFFICE el cuadro general podía superponerse a Finalidad pública y Objetivo. Además, algunos contadores vacíos de la plantilla aparecían como números sin texto. Se añadieron pruebas específicas que reprodujeron ambos fallos antes de corregirlos.

La normalización se aplica en memoria a ambas rutas de generación, manteniendo los archivos institucionales originales. El cuadro general queda en el flujo del documento. Al retirar contadores vacíos se conserva su efecto sobre la numeración mediante definiciones OOXML independientes: se comprobó también la numeración en el PDF, además de inspeccionar XML.

Al abrir una copia antigua se mantiene su archivo original. Una copia manual corregida conserva sus textos y negritas, se guarda con SHA-256 nuevo y queda registrada en Historial. Una sesión antigua que todavía esté abierta o tenga un guardado pendiente no se reemplaza. La notificación firmada de cierre sin cambios también cierra la sesión local, sin incrementar la edición del formulario.

La prueba manual `word_engine_real.py --visual-layout` emplea textos sintéticos extensos, verifica la separación de las líneas base entre CMN y Finalidad en el PDF del propio ONLYOFFICE y exige el numeral «3.1». Conserva la primera página como `tmp/word-editor/disposicion-TDR.png` y `disposicion-EETT.png`, además del DOCX editado y su PDF. Los párrafos y tablas con texto, imágenes u otros objetos no se tratan como contadores vacíos.

Verificación final de esta corrección (11/12/2026): suite completa **497 pruebas y 174 subpruebas aprobadas**, diez advertencias de deprecación, **526,55 s** (`tmp/disposicion_word_final.xml`). Tras extraer la restauración de grids al módulo de disposición, **13 pruebas dirigidas y cuatro subpruebas aprobadas**, 71,36 s. Las dos comprobaciones adicionales de conservación de una copia manual y cierre sin cambios también pasaron. `npm run build`: correcto, **10,36 s**. La prueba del motor real pasó con **TDR y EETT**, incluyendo PDF propio sin superposición y numeral 3.1, edición, callback JWT, PDF del Word guardado, cierre y reapertura. Se comprobó en memoria la copia de 6227: conserva todo el texto visible y el archivo original permanece intacto. Ajuste activado en el pool CM; proxy temporal retirado.
