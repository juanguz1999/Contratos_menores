# Modern Web Guidance: aplicación al portal

Fuente: [GoogleChrome/modern-web-guidance-src](https://github.com/GoogleChrome/modern-web-guidance-src). Revisión del catálogo de 255 guías (25/11/2026). Cada guía describe un caso de uso, no un requisito universal: incorporar APIs sin una necesidad del producto añadiría complejidad y podría perjudicar la compatibilidad.

## Reglas aplicables y estado

| Área de la guía | Estado en el portal | Trabajo pendiente |
| --- | --- | --- |
| `accessibility/accessibility` | El diseño base tiene idioma, enlace para saltar al contenido, región principal y foco visible. | Verificar con lector de pantalla y teclado cada flujo de firma, carga y administración. |
| `user-experience/form-factor-adaptation` | Controles táctiles y foco compartidos en `modern-guidance.css`; diseños móviles específicos ya existentes. La auditoría visual incluye 320 px. | Revisar zoom de 200 % en cada flujo interactivo. |
| `ui-atoms/responsive-table` | Las tablas con desplazamiento reciben nombre y parada de teclado solo cuando desbordan. | Revisar el modo de tarjetas de cada tabla con datos reales y textos largos. |
| `forms/forms` y `user-experience/content-first-noise-reduction` | El directorio de proveedores separa búsqueda, filtro, resultados y paginación; mantiene un formulario GET y controles nativos. | Aplicar esta revisión por flujo a las demás vistas de listado. |
| `visual-design/typography` | Titulares y párrafos tienen ajuste de línea y textos largos pueden partirse. | Migrar gradualmente tamaños de fuente en `px` a `rem`, sin modificar de golpe los PDF ni el diseño impreso. |
| `forms/forms` y `forms/required-field-feedback` | Se conservan controles HTML nativos. | Auditar por flujo etiquetas, mensajes de error y validación tras interacción; no imponer reglas genéricas a formularios con validación de negocio. |
| `performance/performance` | Scripts externos del encabezado usan `defer`; visores PDF fuera del primer plano usan `loading="lazy"`. | Medir LCP, CLS e INP en producción antes de cambiar prioridades o cargar más recursos. |
| `security/sanitize-untrusted-html` | Los datos de plantillas se escapan con Jinja. | Revisar por origen las inserciones `innerHTML` de fragmentos y tutoriales antes de reemplazarlas o imponer una política Trusted Types. |

Las familias `built-in-ai`, `wasm`, `webmcp`, passkeys y capacidades PWA opcionales describen funcionalidades que el portal no solicita. Las guías de animación, carrusel, efectos y ventanas emergentes se aplican solo si existe ese componente; no justifican añadirlo.

## Verificación ejecutada

- La guía de Modern Web Guidance ofrece prácticas de plataforma, accesibilidad y adaptación; no prescribe una identidad visual única. Para lograr coherencia entre páginas, el portal usa ahora `design-system.css` como capa común cargada después de las hojas específicas, con títulos, subtítulos, tarjetas y controles consistentes.
- Las cabeceras destacadas de Mis expedientes, Por firmar, Integraciones, Asignaciones, Flujos, Usuarios, Registro de proveedores, Requerimientos y Expedientes comparten ahora la misma superficie clara de `ds-page-feature`. La bandeja de TDR/EETT usa las mismas medidas, tipografía y color principal. Cada vista conserva su información y acciones propias.
- Ingreso, portal del proveedor y páginas de error cargan esa misma hoja para compartir tipografía, superficies y controles sin adoptar la disposición de la aplicación autenticada.
- Se analizaron las 45 plantillas Jinja del repositorio. Incluyen vistas, la base y fragmentos reutilizables.
- Se renderizaron las 30 plantillas de página independientes en 32 pantallas o estados. El detalle técnico se prueba con datos estructurados mínimos dentro de una transacción reversible, después de capturar el detalle PDF del mismo registro.
- Se capturaron esas 32 pantallas o estados a 390 y 1440 px (64 capturas) y se compararon las entradas de las vistas principales. La identidad se organiza por función: bandejas personales con resumen destacado, administración con explicación clara y listados con búsqueda al inicio. Se alineó la entrada de búsqueda de Expedientes con Requerimientos; Auditoría y Fichas presupuestales usan ahora el subtítulo común de página. Las instrucciones extensas de la ficha permanecen en un bloque desplegable.
- `tests/qa_simetria.py --a11y` revisó las 32 pantallas o estados a 390 px en ambos temas. Comprueba título, encabezado principal, identificadores duplicados, nombres de botones y enlaces, etiquetas de controles e imágenes sin texto alternativo. La última pasada terminó sin incidencias.
- `tests/qa_simetria.py` revisó esas 32 pantallas o estados a 320, 360, 390, 768, 1024 y 1440 px en ambos temas (384 combinaciones). Comprobó desbordamiento de página, controles fuera de pantalla y alineación de paneles; la pasada ampliada terminó sin incidencias.
- `tests/qa_simetria.py --style` comparó la tipografía del título, los radios de tarjetas y botones y las medidas de las cabeceras destacadas en las vistas autenticadas; detectó y permitió corregir la excepción del generador Word de TDR/EETT. La pasada de 32 pantallas terminó sin diferencias en esas propiedades.
- Las cuatro pruebas de humo pasan. La batería completa ejecutó 205 pruebas y terminó con 13 fallos y 8 errores; entre las causas hay dos módulos de prueba ausentes (`test_frontend.py` y `test_documentos_tecnicos.py`) y varias expectativas de flujos antiguos. Por tanto, no se puede declarar aprobada la batería completa.

Estas verificaciones automáticas no sustituyen la inspección visual de cada estado con datos reales, la navegación completa con teclado, lectores de pantalla, zoom del navegador ni métricas de rendimiento de producción. Las pantallas que requieren invitaciones reales, documentos firmados o permisos específicos solo se representan con datos aislados cuando no hay un caso disponible.

## Criterio de aceptación para nuevas vistas

1. La tarea principal y su siguiente paso deben verse antes de información secundaria.
2. Cada control debe tener nombre claro, estado visible, foco de teclado y tamaño táctil suficiente.
3. Formularios y tablas deben mantener semántica HTML; los errores deben aparecer al interactuar y explicar cómo corregirlos.
4. Verificar reflujo, zoom, modo oscuro, movimiento reducido y contenido largo.
5. Medir rendimiento real; adoptar una API reciente solo con la compatibilidad o alternativa indicada por su guía.
