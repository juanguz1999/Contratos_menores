# Rendimiento e interacción del editor TDR/EETT

Revisión del 18 de diciembre de 2026 sobre el editor Vue de nuevos documentos y correcciones.

## Alcance de las mediciones

Se usó Edge mediante Playwright, el frontend compilado y las definiciones reales de las plantillas. Los campos y las respuestas HTTP de guardado fueron sintéticos. No se crearon ni modificaron documentos de producción.

La URL pública `https://cm.amsac.pe/tdr-eett/nuevo` redirigió a `/login`. No se midieron el formulario autenticado ni los tiempos reales de base de datos, guardado, generación PDF o envío de producción. El tiempo observado para el login no representa el rendimiento del editor.

Se tomaron tres muestras por tipo antes del cambio y tres después. La carga incluye la espera `networkidle` de Playwright. Las pruebas del backend también estaban ejecutándose en el equipo, por lo que estos valores son orientativos y no constituyen un ensayo de carga controlado.

| Medida local | Antes | Después |
|---|---:|---:|
| Mediana de carga inicial TDR | 2020,1 ms | 1100,0 ms |
| Mediana de carga inicial EETT | 1057,1 ms | 1139,7 ms |
| Editores enriquecidos montados al abrir TDR | 34 | 2 |
| Editores enriquecidos montados al abrir EETT | 16 | 2 |
| Mediana del primer acceso al segundo paso de TDR | 280,2 ms | 425,8 ms |
| Mediana del primer acceso al segundo paso de EETT | 253,2 ms | 281,9 ms |

La muestra indica menor carga inicial de TDR. No permite afirmar una mejora en EETT. Parte del trabajo se traslada al primer acceso a cada paso. Se muestra un modal antes de montar sus editores y se conservan las instancias de los pasos visitados para mantener el historial de edición.

## Problemas reproducidos y correcciones

- Un documento observado con cambios manuales en Word tenía campos inertes. Ir al campo observado no explicaba el bloqueo. Ahora ofrece la confirmación existente para volver al formulario y, tras aceptarla, enfoca el campo. Conservar Word mantiene la protección. Al guardar desde el formulario se regenerará el Word y la copia anterior seguirá en el historial.
- El foco podía asignarse antes de terminar de montar el editor o cerrar un diálogo. Ahora espera al montaje y al cierre del diálogo. Los campos ocultos quedan excluidos del selector de foco.
- Las acciones asíncronas carecían de un modal común. Ahora muestran la operación en curso y bloquean acciones simultáneas. Escape y el clic fuera no cierran el indicador. Los errores de sesión y descarga liberan el bloqueo y conservan el contenido.
- Las descargas y la preparación de la revisión con IA tienen un límite de espera de 60 segundos por petición. El vencimiento se comunica al usuario. El guardado convencional conserva la navegación HTTP existente y su indicador permanece durante el envío.

## Verificación

La prueba de regresión del navegador reproduce el bloqueo de Word en la versión anterior y comprueba la corrección en la compilación actual. Incluye TDR, EETT móvil, foco al primer clic, conservación de texto e instancias entre pasos, rechazo de clics duplicados, sesión vencida y retorno al campo tras una descarga fallida, también con Word protegido.

```powershell
.venv/Scripts/python.exe frontend/tests/editor_rendimiento_browser.py --live
.venv/Scripts/python.exe frontend/tests/editor_rendimiento_browser.py --checks-only
.venv/Scripts/python.exe frontend/tests/continuidad_browser.py
```

Las muestras JSON y la captura del modal se generan en `tmp/editor-rendimiento/`, excluido de Git. El parámetro `--baseline` guarda las muestras en `antes.json` y debe ejecutarse con la compilación anterior al cambio. En esa versión, la comprobación del diálogo de Word falla y reproduce el defecto.

La compilación y las 58 pruebas de Node pasaron. La prueba de continuidad también pasó para TDR y EETT, incluyendo actividad, vencimiento de sesión, recuperación del texto enriquecido y reenvío. La regresión del navegador pasó en la compilación final, incluyendo la descarga fallida con Word protegido. La nueva ejecución completa de pytest terminó con 558 pruebas aprobadas, 176 subpruebas aprobadas, 5 advertencias y un fallo en `PruebaMiTrabajo.test_estado_en_preparacion_y_listo_para_enviar`, en 681,12 segundos. Ese mismo fallo ya estaba presente antes del cambio. No se modificó esa prueba ni su funcionalidad.

Estos cambios no acreditan cumplimiento de ISO 27001. Se mantienen los controles del servidor y la protección de la versión Word, sin introducir registros con contenido de documentos.
