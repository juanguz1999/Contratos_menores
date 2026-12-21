# Tres niveles de títulos en TDR y EETT

La jerarquía del documento se toma de `outlineLvl`: nivel 1, 2 o 3. Se admite el nivel directo del párrafo y el heredado de un estilo, con prioridad para la asignación directa. Una lista del cuerpo no se convierte en título por tener una sangría o un nivel numérico.

Las plantillas conservan los niveles definidos por el autor: servicios tiene 25/30/6 encabezados y bienes 24/19/6. La corrección mantiene el texto y el orden de los apartados, las tablas, imágenes, cabeceras, pies y definiciones de estilo.

## Numeración y marcadores

Los títulos que ya estaban numerados utilizan una lista institucional de tres niveles, independiente de las listas del cuerpo. El nivel principal conserva números romanos; los subniveles son decimales jerárquicos, como `3.1` y `3.1.1`, y reinician al cambiar su apartado superior. Los títulos sin lista o con `numId=0` permanecen sin numeración.

El marcador de grado académico de servicios es `{{grado_academico_personalc}}`. La aplicación conserva su alias heredado con espacio para no romper la compatibilidad, pero la plantilla actual utiliza el nombre canónico y puede renderizarse directamente.

`scripts/normalizar_niveles_plantillas.py` comprueba una copia de ambas plantillas sin escribir. `--apply` guarda mediante reemplazo del archivo temporal y rechaza cambios detectados en la fuente durante la preparación. Repetirlo sobre las plantillas corregidas no agrega listas ni modifica los archivos.

## Vista previa Vue

El extractor transmite los niveles institucionales con `#`, `##` y `###`. Este contrato se usa únicamente para las líneas de la plantilla; no cambia el formato ni el almacenamiento del contenido enriquecido de los usuarios.

La vista muestra los tres niveles con tamaños y pesos diferenciados, colores del tema y semántica de encabezados accesible. La eliminación de rótulos repetidos solo actúa sobre títulos iguales del mismo nivel; conserva títulos distintos como «Personal» y «Personal clave», así como encabezados padre e hijo.

Las copias Word editadas previamente por los usuarios no se regeneran automáticamente por cambiar una plantilla. Se conserva el flujo de confirmación para volver al formulario y evitar perder los cambios manuales.

## Verificación

- `tests/test_niveles_plantillas.py`: preservación de partes y texto, idempotencia, numeración, interpretación de estilos y conservación de niveles al generar Word.
- `tests/test_plantillas_docx.py`: renderizado directo de las plantillas.
- `frontend/tests/documentTemplateHeadings.test.mjs`: niveles, eliminación de marcadores y títulos que deben conservarse.
- `frontend/tests/template_headings_browser.py`: TDR y EETT, temas claro/oscuro, 1440/390/320 px, contraste, valores y escape de texto HTML. Admite `--build-dir` para validar una compilación aislada sin alterar los archivos servidos.

La caché de metadatos utiliza la fecha de modificación y el tamaño de la plantilla para no conservar resultados del DOCX anterior.

## Validación y publicación del 21 de diciembre de 2026

Pasaron 676 pruebas y 807 subpruebas de pytest, 68 pruebas JavaScript y seis escenarios de Edge. La verificación focal final de plantillas y caché pasó sus 19 casos. La suite incluyó la conversión PDF de TDR y EETT y la comprobación de numeración institucional.

La compilación se validó en un directorio aislado. Se publicaron los archivos modificados mediante reemplazos individuales, conservando los chunks anteriores, y se recargó únicamente el pool de la aplicación. Después respondieron HTTP 200 la readiness, el healthcheck de Word y su SDK público. El supervisor se reactivó tras esa recarga.

Los escenarios de navegador usan datos sintéticos; no editaron documentos reales de los usuarios ni certifican 25 sesiones simultáneas en ONLYOFFICE.
