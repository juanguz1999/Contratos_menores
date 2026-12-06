# Fidelidad del PDF a las plantillas TDR/EETT

Fecha: 5 de noviembre de 2026.

## Causa y corrección

El Word se generaba desde la plantilla, pero el PDF se dibujaba nuevamente con PyMuPDF: se forzaba A4, fuentes, posiciones, tablas y un pie de página propios. Las plantillas institucionales son Carta (612 × 792 puntos). La comprobación anterior de contenido no demostraba fidelidad visual.

Se eliminó ese renderizador del PDF técnico. Ahora se exporta el mismo DOCX con LibreOffice Writer. La vista previa de borradores actuales y anteriores utiliza ese camino; el PDF del documento de proveedores sigue siendo independiente. No existe un PDF técnico alternativo simplificado si falta o falla el conversor.

Se preparó LibreOffice 26.2.7 (motor 26.2.7.3 x64) dentro de `data/libreoffice`, mediante extracción administrativa del MSI oficial. La descarga se verificó contra su SHA-256 publicado por The Document Foundation; procedencia y huella están en `data/office-installer/verificacion.json`. No se cambiaron asociaciones de archivos. El motor usa un perfil temporal exclusivo por conversión, tiempo máximo configurable y un máximo de dos conversiones simultáneas por proceso.

Configuración y alternativas de instalación: README.md, sección de plantillas institucionales. Referencia del proveedor: [parámetros de conversión de LibreOffice](https://help.libreoffice.org/latest/en-US/text/shared/guide/start_parameters.html).

## Plantillas usadas

La carpeta `Plantilla/` no está presente actualmente. Se usan las copias de `app/assets/tdr_templates/`; si existe `Plantilla/`, la aplicación da prioridad a esa carpeta.

- `plantilla_servicios.docx`: SHA-256 `0edac5448bc029b63d3346a1601491e46cf427ce84aced5971d808bacdd884cc`.
- `plantilla_bienes.docx`: SHA-256 `3cd5919833ce7ede745e5540dea7afb4ac892c46fb8ec63fd8d44c02ee6a44e1`.

## Verificaciones

- Conversión de las dos plantillas sin rellenar y de ejemplos con datos: formato Carta en todos los casos. Comparación visual de sus primeras páginas: encabezado, logo, títulos, márgenes, bordes y estructura de tablas conservados.
- Igualdad del XML de estilos y encabezado tras canonicalización; secciones, márgenes y grids de tablas conservados. La escritura distinta de comillas en la declaración XML no representa un cambio de estilo.
- Todas las cláusulas presentes en ambos tipos. Para comprobar un párrafo que cruza páginas se excluye únicamente el encabezado repetido del PDF, verificando antes que dicho encabezado está presente.
- Textos y filas extensas sin perder sus marcadores finales.
- Fallo del motor: error explícito, sin producir otro PDF con diseño distinto.
- Borradores del esquema anterior: normalización de campos y uso de la misma plantilla; prueba real para TDR y EETT correcta.
- La suite completa ejecutó 44 pruebas. Se detectaron dos comprobaciones dependientes del formato anterior (comparación binaria del XML y encabezados intercalados al extraer texto). Se ajustaron esas comprobaciones y se repitieron cinco pruebas de formato, cláusulas, contenido extenso y fallo de conversión: todas correctas. Las otras 42 pruebas de la ejecución completa habían pasado. Se añadió después la prueba de borradores anteriores, también correcta; no se afirma una segunda ejecución completa de la suite.
- El recorrido integrado de Edge pasó con el nuevo motor: guardar, consultar ambos PDF, errores de validación, conservación de selección de proveedor y envío de TDR/EETT.

## Archivos para revisión

Ejemplos y comparación con las plantillas: `C:/Users/gobierno.tic/AppData/Local/Temp/cm_plantilla_fiel_elzmobpc` (Word, PDF, capturas y resumen.json). TDR generado: 7 páginas; EETT generada: 8 páginas. El número de páginas depende del contenido introducido.

Comprobación integrada final, después de unificar los borradores anteriores: `C:/Users/gobierno.tic/AppData/Local/Temp/cm_validacion_ux_l6hgziz7` (todos los escenarios correctos).

Primera comprobación integrada: `C:/Users/gobierno.tic/AppData/Local/Temp/cm_validacion_ux_ncug4rx7`.

## Alcance

El formato se toma del Word y se exporta con Writer; puede haber diferencias de paginación respecto a Microsoft Word. La comparación realizada es con las plantillas convertidas por el mismo motor. Los ejemplos usan datos de prueba. No se sobrescribieron PDF revisados, firmados ni registros de producción; los archivos históricos conservan sus huellas y contenido. Las vistas previas y las nuevas generaciones usan la conversión corregida.
