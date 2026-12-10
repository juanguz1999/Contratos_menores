# 18. Frontend Vue, JavaScript, CSS y PWA

[VERIFICADO] El frontend fuente está en `frontend/` y Vite construye recursos en `app/static/vue/`; la aplicación sirve `app/static/` por `/static` (`frontend/package.json:1-26`, `app/main.py:234-247`). La tabla enumera cada archivo `.vue`, `.js`, `.mjs`, `.ts` y `.css` local; propósito y montaje se infieren por nombre y búsqueda textual, por lo que pueden existir importaciones dinámicas (`docs/arquitectura/00_inventario.md:1`).

| Archivo | Papel | APIs/rutas literales detectadas | Montaje/importación observada | Evidencia |
|---|---|---|---|
| `app/static/app.css` | [INFERIDO] estilo | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/app.css:1` |
| `app/static/design-system.css` | [INFERIDO] estilo | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/design-system.css:1` |
| `app/static/directorio_proveedores.css` | [INFERIDO] estilo | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/directorio_proveedores.css:1` |
| `app/static/documento_detalle.css` | [INFERIDO] estilo | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/documento_detalle.css:1` |
| `app/static/documento_detalle.js` | [INFERIDO] módulo JS/TS | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/documento_detalle.js:1` |
| `app/static/editor_documentos_vue.css` | [INFERIDO] estilo | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/editor_documentos_vue.css:1` |
| `app/static/expediente_detalle.css` | [INFERIDO] estilo | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/expediente_detalle.css:1` |
| `app/static/expediente_visor.js` | [INFERIDO] módulo JS/TS | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/expediente_visor.js:1` |
| `app/static/expedientes_listado.css` | [INFERIDO] estilo | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/expedientes_listado.css:1` |
| `app/static/firmas.css` | [INFERIDO] estilo | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/firmas.css:1` |
| `app/static/mi_sello_vue.css` | [INFERIDO] estilo | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/mi_sello_vue.css:1` |
| `app/static/mobile.css` | [INFERIDO] estilo | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/mobile.css:1` |
| `app/static/mobile.js` | [INFERIDO] módulo JS/TS | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/mobile.js:1` |
| `app/static/modern-guidance.css` | [INFERIDO] estilo | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/modern-guidance.css:1` |
| `app/static/pdf_mobile.mjs` | [INFERIDO] módulo JS/TS | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/pdf_mobile.mjs:1` |
| `app/static/process_intro.css` | [INFERIDO] estilo | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/process_intro.css:1` |
| `app/static/proveedor_editor.js` | [INFERIDO] módulo JS/TS | `/api/proveedores/ruc/` | importado o incluido dinámicamente; no determinado | `app/static/proveedor_editor.js:1` |
| `app/static/pwa.js` | [INFERIDO] módulo JS/TS | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/pwa.js:1` |
| `app/static/requerimientos.css` | [INFERIDO] estilo | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/requerimientos.css:1` |
| `app/static/revision_aprobador_vue.css` | [INFERIDO] estilo | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/revision_aprobador_vue.css:1` |
| `app/static/service-worker.js` | [INFERIDO] módulo JS/TS | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/service-worker.js:1` |
| `app/static/tdr_detalle_unificado.css` | [INFERIDO] estilo | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/tdr_detalle_unificado.css:1` |
| `app/static/tdr_eett.css` | [INFERIDO] estilo | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/tdr_eett.css:1` |
| `app/static/tdr_eett_ai.js` | [INFERIDO] módulo JS/TS | `/tdr-eett/revision-ia-previa`, `/tdr-eett/revision-ia-previa/`, `/tdr-eett/revision-ia-previa/ultima` | importado o incluido dinámicamente; no determinado | `app/static/tdr_eett_ai.js:1` |
| `app/static/tdr_eett_interacciones.js` | [INFERIDO] módulo JS/TS | `/tdr-eett/validar-firma` | importado o incluido dinámicamente; no determinado | `app/static/tdr_eett_interacciones.js:1` |
| `app/static/tdr_redesign.css` | [INFERIDO] estilo | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/tdr_redesign.css:1` |
| `app/static/tutorial.css` | [INFERIDO] estilo | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/tutorial.css:1` |
| `app/static/tutorial.js` | [INFERIDO] módulo JS/TS | `/tdr-eett/nuevo` | importado o incluido dinámicamente; no determinado | `app/static/tutorial.js:1` |
| `app/static/ui-refinada.css` | [INFERIDO] estilo | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/ui-refinada.css:1` |
| `app/static/ui-refinada.js` | [INFERIDO] módulo JS/TS | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/ui-refinada.js:1` |
| `app/static/ui.js` | [INFERIDO] módulo JS/TS | `/notificaciones`, `/notificaciones/contador`, `/notificaciones/eventos`, `/notificaciones/marcar-todas`, `/notificaciones/recientes` | importado o incluido dinámicamente; no determinado | `app/static/ui.js:1` |
| `app/static/vendor/pdfjs/pdf.min.mjs` | [INFERIDO] módulo JS/TS | no literal detectada | importado o incluido dinámicamente; no determinado | `app/static/vendor/pdfjs/pdf.min.mjs:1` |
| `app/static/vendor/pdfjs/pdf.worker.min.mjs` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `app/static/vendor/pdfjs/pdf.worker.min.mjs:1` |
| `app/static/vue/aprobaciones.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/aprobaciones.js:1` |
| `app/static/vue/asignaciones.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/asignaciones.js:1` |
| `app/static/vue/auditoria.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/auditoria.js:1` |
| `app/static/vue/configuracion.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/configuracion.js:1` |
| `app/static/vue/dashboard.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/dashboard.js:1` |
| `app/static/vue/directorio_proveedores.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/directorio_proveedores.js:1` |
| `app/static/vue/documento_detalle.css` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/documento_detalle.css:1` |
| `app/static/vue/documento_detalle.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/documento_detalle.js:1` |
| `app/static/vue/documento_editor.css` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/documento_editor.css:1` |
| `app/static/vue/documento_editor.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/documento_editor.js:1` |
| `app/static/vue/expediente_resumen.css` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/expediente_resumen.css:1` |
| `app/static/vue/expediente_resumen.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/expediente_resumen.js:1` |
| `app/static/vue/expedientes.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/expedientes.js:1` |
| `app/static/vue/firmas_intro.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/firmas_intro.js:1` |
| `app/static/vue/login.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/login.js:1` |
| `app/static/vue/mi_sello.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/mi_sello.js:1` |
| `app/static/vue/mis_expedientes.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/mis_expedientes.js:1` |
| `app/static/vue/notificaciones.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/notificaciones.js:1` |
| `app/static/vue/proveedor_editor.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/proveedor_editor.js:1` |
| `app/static/vue/requerimientos.css` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/requerimientos.css:1` |
| `app/static/vue/requerimientos.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/requerimientos.js:1` |
| `app/static/vue/revision_aprobador.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/revision_aprobador.js:1` |
| `app/static/vue/shared-B05o3lfR.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-B05o3lfR.js:1` |
| `app/static/vue/shared-B5TtzKld.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-B5TtzKld.js:1` |
| `app/static/vue/shared-BCyFbRNN.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-BCyFbRNN.js:1` |
| `app/static/vue/shared-BDCwXii2.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-BDCwXii2.js:1` |
| `app/static/vue/shared-BEbzRfiW.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-BEbzRfiW.js:1` |
| `app/static/vue/shared-BFkY7G0F.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-BFkY7G0F.js:1` |
| `app/static/vue/shared-BMzuqdsI.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-BMzuqdsI.js:1` |
| `app/static/vue/shared-BX4CMdY_.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-BX4CMdY_.js:1` |
| `app/static/vue/shared-CDKyLu19.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-CDKyLu19.js:1` |
| `app/static/vue/shared-ClPrDcaV.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-ClPrDcaV.js:1` |
| `app/static/vue/shared-CoAOWmFq.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-CoAOWmFq.js:1` |
| `app/static/vue/shared-CSg0rTEH.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-CSg0rTEH.js:1` |
| `app/static/vue/shared-CUQDBz7X.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-CUQDBz7X.js:1` |
| `app/static/vue/shared-CWlwIZDc.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-CWlwIZDc.js:1` |
| `app/static/vue/shared-CXsNxhxB.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-CXsNxhxB.js:1` |
| `app/static/vue/shared-CyCUOpcO.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-CyCUOpcO.js:1` |
| `app/static/vue/shared-DcuwKqyM.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-DcuwKqyM.js:1` |
| `app/static/vue/shared-DieuIX3e.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-DieuIX3e.js:1` |
| `app/static/vue/shared-DIlZkMC_.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-DIlZkMC_.js:1` |
| `app/static/vue/shared-DsegxuRz.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-DsegxuRz.js:1` |
| `app/static/vue/shared-DxQduOKi.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-DxQduOKi.js:1` |
| `app/static/vue/shared-Dyz3NaRm.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-Dyz3NaRm.js:1` |
| `app/static/vue/shared-DzUaI1U0.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-DzUaI1U0.js:1` |
| `app/static/vue/shared-eqNCcsL5.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-eqNCcsL5.js:1` |
| `app/static/vue/shared-hxBmEUFG.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-hxBmEUFG.js:1` |
| `app/static/vue/shared-i3x4UPDk.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-i3x4UPDk.js:1` |
| `app/static/vue/shared-LgAGbOtW.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-LgAGbOtW.js:1` |
| `app/static/vue/shared-QJeC4BBY.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-QJeC4BBY.js:1` |
| `app/static/vue/shared-rZ3gAc9x.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shared-rZ3gAc9x.js:1` |
| `app/static/vue/shell.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/shell.js:1` |
| `app/static/vue/tdr_page.js` | [VERIFICADO] salida Vite; archivo generado | no se analiza minificado | producido por build, uso desde plantillas | `app/static/vue/tdr_page.js:1` |
| `frontend/src/aprobaciones.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/aprobaciones.js:1` |
| `frontend/src/Aprobaciones.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/Aprobaciones.vue:1` |
| `frontend/src/asignaciones.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/asignaciones.js:1` |
| `frontend/src/Asignaciones.vue` | [INFERIDO] componente Vue | `/admin/asignaciones`, `/admin/asignaciones#asignacion-expedientes`, `/admin/asignaciones?analista_id=none#asignacion-expedientes`, `/admin/usuarios` | importado o incluido dinámicamente; no determinado | `frontend/src/Asignaciones.vue:1` |
| `frontend/src/auditoria.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/auditoria.js:1` |
| `frontend/src/Auditoria.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/Auditoria.vue:1` |
| `frontend/src/Avisos.vue` | [INFERIDO] componente Vue | `/notificaciones`, `/notificaciones/marcar-todas`, `/notificaciones?filtro=no_leidas` | importado o incluido dinámicamente; no determinado | `frontend/src/Avisos.vue:1` |
| `frontend/src/BackLink.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/BackLink.vue:1` |
| `frontend/src/configuracion.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/configuracion.js:1` |
| `frontend/src/dashboard.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/dashboard.js:1` |
| `frontend/src/Dashboard.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/Dashboard.vue:1` |
| `frontend/src/directorio_proveedores.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/directorio_proveedores.js:1` |
| `frontend/src/DirectorioProveedores.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/DirectorioProveedores.vue:1` |
| `frontend/src/documento_detalle.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/documento_detalle.js:1` |
| `frontend/src/documento_editor.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/documento_editor.js:1` |
| `frontend/src/DocumentoAcciones.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/DocumentoAcciones.vue:1` |
| `frontend/src/DocumentoConsulta.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/DocumentoConsulta.vue:1` |
| `frontend/src/DocumentoData.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/DocumentoData.vue:1` |
| `frontend/src/DocumentoDetalleOverview.vue` | [INFERIDO] componente Vue | `/tdr-eett` | importado o incluido dinámicamente; no determinado | `frontend/src/DocumentoDetalleOverview.vue:1` |
| `frontend/src/DocumentoEditor.vue` | [INFERIDO] componente Vue | `/tdr-eett`, `/tdr-eett/revision-ia-previa` | importado o incluido dinámicamente; no determinado | `frontend/src/DocumentoEditor.vue:1` |
| `frontend/src/DocumentoEditorIntro.vue` | [INFERIDO] componente Vue | `/tdr-eett/nuevo`, `/tdr-eett/subir` | importado o incluido dinámicamente; no determinado | `frontend/src/DocumentoEditorIntro.vue:1` |
| `frontend/src/DocumentoFinalFiles.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/DocumentoFinalFiles.vue:1` |
| `frontend/src/DocumentoFirmas.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/DocumentoFirmas.vue:1` |
| `frontend/src/DocumentoFormattedText.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/DocumentoFormattedText.vue:1` |
| `frontend/src/DocumentoHistorial.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/DocumentoHistorial.vue:1` |
| `frontend/src/DocumentoOpcionales.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/DocumentoOpcionales.vue:1` |
| `frontend/src/DocumentoPdf.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/DocumentoPdf.vue:1` |
| `frontend/src/DocumentoPreviewTable.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/DocumentoPreviewTable.vue:1` |
| `frontend/src/DocumentoReviewSections.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/DocumentoReviewSections.vue:1` |
| `frontend/src/DocumentoRevision.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/DocumentoRevision.vue:1` |
| `frontend/src/DocumentoRevisionIA.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/DocumentoRevisionIA.vue:1` |
| `frontend/src/DocumentoRichField.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/DocumentoRichField.vue:1` |
| `frontend/src/DocumentoSeguimientoHeading.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/DocumentoSeguimientoHeading.vue:1` |
| `frontend/src/DocumentoVincular.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/DocumentoVincular.vue:1` |
| `frontend/src/documentRichCodec.js` | [INFERIDO] módulo JS/TS | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/documentRichCodec.js:1` |
| `frontend/src/documentRichExtensions.js` | [INFERIDO] módulo JS/TS | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/documentRichExtensions.js:1` |
| `frontend/src/documentRichFields.js` | [INFERIDO] módulo JS/TS | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/documentRichFields.js:1` |
| `frontend/src/expediente_resumen.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/expediente_resumen.js:1` |
| `frontend/src/ExpedienteAprobacion.vue` | [INFERIDO] componente Vue | `/admin/flujos#flujo-expediente` | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteAprobacion.vue:1` |
| `frontend/src/ExpedienteComparacion.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteComparacion.vue:1` |
| `frontend/src/ExpedienteEvaluacionProveedores.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteEvaluacionProveedores.vue:1` |
| `frontend/src/ExpedienteFicha.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteFicha.vue:1` |
| `frontend/src/ExpedienteHistorial.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteHistorial.vue:1` |
| `frontend/src/ExpedienteInvitaciones.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteInvitaciones.vue:1` |
| `frontend/src/ExpedienteOrden.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteOrden.vue:1` |
| `frontend/src/ExpedienteProveedorCabecera.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteProveedorCabecera.vue:1` |
| `frontend/src/ExpedienteProveedorCotizacion.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteProveedorCotizacion.vue:1` |
| `frontend/src/ExpedienteProveedorDocumentos.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteProveedorDocumentos.vue:1` |
| `frontend/src/ExpedienteProveedoresParticipantes.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteProveedoresParticipantes.vue:1` |
| `frontend/src/ExpedienteProveedorRegistro.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteProveedorRegistro.vue:1` |
| `frontend/src/ExpedienteRecepcion.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteRecepcion.vue:1` |
| `frontend/src/ExpedienteRecomendacion.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteRecomendacion.vue:1` |
| `frontend/src/ExpedienteResumenDocs.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteResumenDocs.vue:1` |
| `frontend/src/ExpedienteResumenGestion.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteResumenGestion.vue:1` |
| `frontend/src/ExpedienteResumenInfo.vue` | [INFERIDO] componente Vue | `/admin/asignaciones` | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteResumenInfo.vue:1` |
| `frontend/src/expedientes.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/expedientes.js:1` |
| `frontend/src/Expedientes.vue` | [INFERIDO] componente Vue | `/expedientes` | importado o incluido dinámicamente; no determinado | `frontend/src/Expedientes.vue:1` |
| `frontend/src/ExpedienteSeleccionDecision.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteSeleccionDecision.vue:1` |
| `frontend/src/ExpedienteSeleccionIA.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteSeleccionIA.vue:1` |
| `frontend/src/ExpedienteTabs.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ExpedienteTabs.vue:1` |
| `frontend/src/firmas_intro.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/firmas_intro.js:1` |
| `frontend/src/FirmasIntro.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/FirmasIntro.vue:1` |
| `frontend/src/GlobalSearch.vue` | [INFERIDO] componente Vue | `/expedientes` | importado o incluido dinámicamente; no determinado | `frontend/src/GlobalSearch.vue:1` |
| `frontend/src/Integraciones.vue` | [INFERIDO] componente Vue | `/admin/asignaciones`, `/admin/flujos`, `/admin/usuarios` | importado o incluido dinámicamente; no determinado | `frontend/src/Integraciones.vue:1` |
| `frontend/src/login.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/login.js:1` |
| `frontend/src/Login.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/Login.vue:1` |
| `frontend/src/mi_sello.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/mi_sello.js:1` |
| `frontend/src/mis_expedientes.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/mis_expedientes.js:1` |
| `frontend/src/MiSello.vue` | [INFERIDO] componente Vue | `/firmas` | importado o incluido dinámicamente; no determinado | `frontend/src/MiSello.vue:1` |
| `frontend/src/MisExpedientes.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/MisExpedientes.vue:1` |
| `frontend/src/notificaciones.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/notificaciones.js:1` |
| `frontend/src/PdfReader.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/PdfReader.vue:1` |
| `frontend/src/ProcessIntro.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ProcessIntro.vue:1` |
| `frontend/src/proveedor_editor.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/proveedor_editor.js:1` |
| `frontend/src/ProveedorEditor.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/ProveedorEditor.vue:1` |
| `frontend/src/requerimientos.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/requerimientos.js:1` |
| `frontend/src/RequerimientosSearch.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/RequerimientosSearch.vue:1` |
| `frontend/src/revision_aprobador.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/revision_aprobador.js:1` |
| `frontend/src/RevisionAprobador.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/RevisionAprobador.vue:1` |
| `frontend/src/shell.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/shell.js:1` |
| `frontend/src/tdr_page.js` | [INFERIDO] módulo JS/TS | no literal detectada | `createApp` / `.mount` | `frontend/src/tdr_page.js:1` |
| `frontend/src/TdrListas.vue` | [INFERIDO] componente Vue | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/TdrListas.vue:1` |
| `frontend/src/TdrPage.vue` | [INFERIDO] componente Vue | `/tdr-eett`, `/tdr-eett#bandeja`, `/tdr-eett/nuevo`, `/tdr-eett/subir` | importado o incluido dinámicamente; no determinado | `frontend/src/TdrPage.vue:1` |
| `frontend/src/theme.js` | [INFERIDO] módulo JS/TS | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/src/theme.js:1` |
| `frontend/tests/documentRichCodec.test.mjs` | [INFERIDO] módulo JS/TS | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/tests/documentRichCodec.test.mjs:1` |
| `frontend/vite.config.js` | [INFERIDO] módulo JS/TS | no literal detectada | importado o incluido dinámicamente; no determinado | `frontend/vite.config.js:1` |

## Compilación y PWA

[VERIFICADO] `npm run build` ejecuta `vite build` (`frontend/package.json:5-7`). El service worker se sirve desde la raíz con cabecera `Service-Worker-Allowed: /` (`app/main.py:250-255`); su implementación está en `app/static/service-worker.js:1`. **[NO DETERMINADO]** La tabla no asegura que todos los bundles compilados estén referenciados por una pantalla actual; la identificación de código muerto requiere seguimiento del manifiesto y carga real (`frontend/vite.config.js:1`).
