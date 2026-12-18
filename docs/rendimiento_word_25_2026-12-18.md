**Mejora de apertura Word y pruebas con 25 sesiones**

La revisión se centró en preparar el DOCX, iniciar y reutilizar la sesión Word, servir el archivo y confirmar callbacks. El documento de producción indicado por el usuario no se modificó. Solo se dispone de la URL de producción, por lo que no se abrió una carga de 25 editores reales contra ese documento.

Se verificó la instalación local de ONLYOFFICE Document Server 10.0.0.169 mediante los metadatos del instalador de Windows. La salud del motor respondió correctamente. La información protegida del servidor devolvió HTTP 403. No se consultaron sus claves ni se cambió su configuración.

El fabricante anunció que Community eliminó el antiguo límite de veinte conexiones a partir de 9.4. Eso no demuestra por sí solo la capacidad o licencia concreta de esta instalación. [Anuncio oficial de ONLYOFFICE 9.4](https://community.onlyoffice.com/t/onlyoffice-docs-9-4-released-license-update-dark-document-for-sheets-horizontal-lines-new-slide-themes-transitions-and-more/19810).

**Cambios aplicados**

- La plantilla institucional preparada se reutiliza por tipo, campos de formato y versión del archivo. Se limita a cuatro entradas. La fecha, tamaño, ruta y esquema invalidan la caché cuando cambia la plantilla.
- Se reutiliza el paquete institucional analizado, con un máximo de cuatro entradas, entregando una copia profunda independiente para cada documento. Los datos de usuarios no se insertan en el objeto compartido.
- Se restaura la geometría de tablas desde el XML original que el generador ya había leído. Se evita abrir otra vez el Word completo solo para obtener los grids.
- Se reduce la compresión ZIP a nivel 1 en un adaptador localizado. Se conservan todos los miembros y sus bytes descomprimidos, incluidas fuentes, imágenes, relaciones, estilos, encabezados y XML. Los archivos de muestra pasaron de aproximadamente 4,44 MB a 4,71 MB. El aumento de tamaño es el coste de reducir CPU.
- La generación DOCX se limita a dos trabajos simultáneos por proceso. Las demás solicitudes esperan. No se rechazan por falta de plaza. Esto limita la competencia entre renders y el consumo de memoria. No es una cola durable ni garantiza un tiempo máximo de servicio.
- Las comprobaciones de disposición ya realizadas se recuerdan por SHA-256, hasta 128 huellas. No se guarda el contenido de documentos en esa caché. La lectura segura vuelve a comprobar la integridad del archivo antes de utilizar la comprobación recordada.

No se desactivaron permisos por rol o propiedad, firmas de callbacks, caducidad de enlaces, control de edición, límites de archivos ni verificación de integridad. No se sustituyó el Word editado por una regeneración desde campos.

El adaptador de serialización utiliza tres métodos internos de `python-docx`, acotados a un archivo, con las versiones fijadas del proyecto. Las pruebas comparan los miembros ZIP y todo su contenido descomprimido. Una actualización de la biblioteca debe pasar esas pruebas. No se alteró el estado global de python-docx o docxtpl.

**Método de carga**

La prueba usó 25 cuentas, sesiones y borradores distintos en SQL exclusivo `_Test`, con autenticación y permisos de la aplicación reales. Los DOCX y sus archivos conservados fueron reales. Se verificaron su recuperación por enlace firmado y callbacks firmados de 25 documentos. Los datos y las claves fueron sintéticos.

El motor de esa prueba fue simulado para firmar y devolver los callbacks. Por tanto, las cifras de apertura siguientes corresponden al endpoint de preparación de Word de la aplicación. No incluyen carga de SDK, conversión interna, WebSocket, escritura ni renderizado del documento dentro de ONLYOFFICE. Los callbacks tampoco equivalen a 25 guardados realizados por el motor real.

El entorno usó el mismo equipo Windows de cuatro procesadores lógicos y 32 GB de RAM. Las peticiones se hicieron mediante ASGI, sin IIS, TLS ni latencia de la red. No se ejecutaron tareas de arranque ni trabajos de correo. Las consultas corporativas fueron sintéticas. Los archivos se dirigieron a una carpeta temporal. No es una prueba de producción ni de estabilidad durante varias horas.

La referencia anterior recuperó desde Git el generador, la lógica de apertura y la normalización del commit `808a9755`, sin cambiar los archivos del proyecto ni leer configuraciones privadas. Se mantuvieron la misma base y los mismos componentes de prueba. Los documentos fueron distintos en cada ejecución.

**Resultados con 25 solicitudes simultáneas**

| Medida de la aplicación | Referencia anterior | Verificación final |
|---|---:|---:|
| Primera apertura, mediana | 61,405 s | 27,120 s |
| Primera apertura, p95 | 62,493 s | 43,540 s |
| Primera apertura, máximo | 62,715 s | 44,320 s |
| Aperturas correctas | 25/25 | 25/25 |
| Reapertura, p95 | 3,312 s | 1,631 s |
| Reaperturas correctas | 25/25 | 25/25 |
| Recuperación del DOCX, p95 | 0,370 s | 0,862 s |
| DOCX recuperados válidos | 25/25 | 25/25 |
| Callback, p95 | 1,016 s | 1,131 s |
| Callbacks confirmados | 25/25 | 25/25 |

La reducción observada en la primera apertura fue de aproximadamente 56 % en la mediana y 30 % en el p95. La reapertura redujo su p95 aproximadamente 51 %. No se observó mejora en todas las operaciones. La recuperación del archivo y el callback fueron algo más lentos en la muestra final.

Las pruebas fueron secuenciales sobre un equipo compartido. La referencia inicial no incluyó el sondeo adicional de salud. No se interpreta esta comparación como un porcentaje garantizado para producción.

La verificación final realizó además 97 consultas de salud durante la primera ráfaga. Todas devolvieron HTTP 200, con p95 de 0,833 s y máximo de 1,481 s. Este endpoint básico no comprueba por sí solo la disponibilidad de todos los servicios. La preparación del último documento de la ráfaga todavía puede tardar decenas de segundos.

En ensayos exploratorios con las primeras optimizaciones, el p95 de primera apertura fue de 37,943 s con dos plazas y 40,022 s con una plaza. Se conservan dos plazas por ser la mejor de esas dos muestras. La diferencia no constituye una comparación estadística extensa ni un ajuste universal de capacidad.

**Lecturas del motor real**

Se hicieron 25 solicitudes concurrentes de solo lectura por endpoint al ONLYOFFICE instalado.

| Endpoint del motor real | Correctas | p95 |
|---|---:|---:|
| Salud | 25/25 | 193,5 ms |
| API pública JavaScript del editor | 25/25 | 102,5 ms |

Estas lecturas no abren documentos y no prueban 25 sesiones de edición. El proceso aislado de pruebas no dispone de la integración autenticada con el motor real. No se cambiaron claves ni se desactivó JWT para superar esa limitación.

**Reproducción**

```powershell
.venv/Scripts/python.exe pruebas_carga/word_editor.py --baseline --usuarios 25
.venv/Scripts/python.exe pruebas_carga/word_editor.py --usuarios 25
.venv/Scripts/python.exe pruebas_carga/word_editor.py --usuarios 25 --plazas 1 --salida una-plaza.json
.venv/Scripts/python.exe pruebas_carga/word_motor_http.py --usuarios 25
```

Los JSON se generan en `tmp/word-capacidad/`, excluido de Git. La referencia está en `antes.json`. La ejecución final con copia independiente de la plantilla está en `final-clonado.json`. `motor-http.json` contiene las lecturas del servidor real. Los JSON no incluyen tokens, cookies, claves ni contenido de documentos.

**Alcance de la conclusión**

El conjunto principal terminó con 58 pruebas de pytest aprobadas y cinco advertencias de dependencias. Incluyó serialización, aislamiento de clones, editor Word, seguridad de ONLYOFFICE, disposición, formato, documentos completos y caché de metadatos. La revisión final de ocho casos pasó, incluida una prueba posterior que altera la copia conservada y verifica que la reapertura rechaza el archivo por integridad. Algunas pruebas se repiten entre ambos conjuntos. `npm run build` pasó. No se repitió la suite completa de pytest.

La aplicación completó la preparación, reapertura, recuperación y callbacks de 25 documentos sintéticos. La primera preparación masiva sigue siendo lenta, aunque mejoró. No se certifican 25 pestañas editando y guardando simultáneamente dentro del ONLYOFFICE real. Esa comprobación requiere una integración de ensayo autenticada y una prueba controlada del recorrido completo. Solo está disponible producción y no se usó el documento real del usuario como carga.

La cola de generación PDF y su rechazo por ocupación, descritos en el informe previo, no se modificaron en esta tarea.
