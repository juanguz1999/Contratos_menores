# Validación del diseño móvil

Fecha: 1 de noviembre de 2026.

## Cambios

- Hoja compartida `app/static/mobile.css`, cargada por la aplicación, acceso y portal del postor. Estilos limitados a pantalla móvil; no se aplican a impresión.
- Cabecera compacta de 60 px más área segura, botones táctiles de 44 px, menú, cuenta y avisos adaptados al ancho disponible.
- Tipografía, espaciado, tarjetas, formularios, filtros y pestañas unificados. Campos de 16 px para evitar el zoom automático de entrada en iOS.
- Tablas simples de consulta presentadas como fichas con etiquetas; se conservan filas, controles, enlaces y roles de tabla. Las tablas de edición y las complejas mantienen sus columnas y desplazamiento propio.
- Orientaciones extensas resumidas en móvil con control para desplegar todo el contenido. En escritorio se conserva el texto completo.
- Editor TDR/EETT con índice compacto, acciones breves y barra de guardado que deja de ser fija si el área visible se reduce al abrir el teclado.
- Ventanas de firma, formularios de proveedores y administración adaptados al espacio móvil.

## Comprobaciones

`qa_mobile_global.py`: correcto en Edge con emulación móvil de 360, 390, 430 y 768 px; temas claro y oscuro (128 combinaciones). Plantillas reales con datos aislados: editor TDR/EETT, detalle técnico, listado TDR/EETT, Mi trabajo, directorio, integraciones, CMN, usuarios y roles, avisos, registro de empresa, acceso, portal del postor, error del portal, Por firmar, expedientes con una fila y requerimientos sin resultados.

Se comprobó ausencia de desbordamiento de página, tamaño de cabecera, menú y cierre con Escape, fichas de empresas, conservación de tablas de edición, despliegue de orientación administrativa y restauración de tablas de escritorio a 1440 px. Se revisaron capturas de escritorio/móvil, claro/oscuro. Se corrigieron un desbordamiento de la introducción de Por firmar y el espacio reservado por la orientación resumida administrativa.

`qa_ui_documentos.py`: correcto tras integrar la base móvil. Verifica navegación, separación de documentos, cambio TDR/EETT, tablas, validación, confirmación/cancelación, impresión y cuatro tamaños.

`qa_usabilidad_documentos.py`: correcto. Guardado y envío real contra FastAPI/SQLite aislados, consulta de ambos PDFs, errores de cantidades y vinculación, rechazo de adjunto inválido y posterior envío de EETT con subida de archivo.

`qa_firma_asistente.py`: correcto con la nueva hoja móvil. Guías Windows/Mac, aviso móvil y confirmación simulada del servidor; no realiza firmas criptográficas reales.

`node --check app/static/mobile.js`: correcto.

## Evidencia

- Revisión móvil final: `C:/Users/gobierno.tic/AppData/Local/Temp/cm_mobile_global_zkf3f9vc` (capturas y resultados.json).
- Flujo integrado: `C:/Users/gobierno.tic/AppData/Local/Temp/cm_validacion_ux_ol3n2_sj`.
- Asistente de firma: `C:/Users/gobierno.tic/AppData/Local/Temp/cm_asistente_firma_4zyuw3g3`.

## Alcance

Pruebas locales con datos preparados; no se modificaron expedientes de producción ni se enviaron correos. La emulación de Edge no sustituye pruebas físicas en Safari/iPhone o Chrome/Android. El comportamiento del teclado se adapta mediante visualViewport; no se verificó un teclado físico de teléfono. No se afirma cobertura de todos los estados, roles o contenidos posibles de cada pantalla.
