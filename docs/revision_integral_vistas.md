# Revisión integral de vistas — 19 de diciembre de 2026

## Cobertura comprobada

- 45 plantillas compiladas por Jinja, incluidos fragmentos, correos y pantallas públicas.
- 80 componentes Vue comprobados con el compilador SFC.
- 503 comprobaciones HTTP y de plantillas aprobadas con datos sintéticos y todos los roles del catálogo.
- 11 comprobaciones adicionales del portal y documentos PDF aprobadas.
- 1304 comprobaciones en Edge, a 390 y 1280 píxeles, con tema claro y oscuro. Sin excepciones JavaScript ni desbordamientos horizontales después de corregir y repetir las muestras afectadas.
- Compilación Vite final aprobada.
- Suite completa: 588 pruebas aprobadas y 690 subpruebas aprobadas. Además, dos regresiones específicas del visor PDF y de la ausencia de la biblioteca de firma aprobadas por separado.

## Correcciones

- La cabecera del expediente entrega el estado calculado antes del montaje Vue. La prueba de En preparación y Listo para enviar a aprobación pasa.
- El portal de devolución de órdenes utiliza los colores del tema para tarjetas, textos y campos.
- La cancelación de cargas PDF atiende las promesas rechazadas al cambiar de anchura.
- La inicialización de Firma Perú comprueba la disponibilidad de su biblioteca externa.

## Alcance y límites

Las pruebas usan bases sintéticas y servicios externos simulados. No certifican una firma real, entregas de correo, acceso real al ERP ni edición concurrente en ONLYOFFICE. El barrido visual verifica carga, JavaScript y anchura. No equivale a una evaluación humana individual de todas las combinaciones de contenido ni a una certificación de accesibilidad.

La aplicación conserva interfaces heredadas en usuarios y roles, presupuesto, documentos posteriores y portales. La revisión y estas correcciones no convierten esas interfaces a Vue. La exigencia de una aplicación completamente Vue sigue requiriendo esas migraciones.

## Inventario completo de plantillas

| Plantilla | Compilación | Tipo |
|---|---|---|
| _alertas_plazos.html | Aprobada | Fragmento |
| _barra_proceso.html | Aprobada | Fragmento |
| _detalle_etapa_bloqueada.html | Aprobada | Fragmento |
| _detalle_pestanas_nav.html | Aprobada | Fragmento |
| _documento_datos_lectura.html | Aprobada | Fragmento |
| _documento_firma_tdr.html | Aprobada | Fragmento |
| _firma_panel.html | Aprobada | Fragmento |
| _firmaperu.html | Aprobada | Fragmento |
| _paginacion.html | Aprobada | Fragmento |
| _revision_integral_ia.html | Aprobada | Fragmento |
| _tareas.html | Aprobada | Fragmento |
| _tdr_documentos_posteriores.html | Aprobada | Fragmento |
| admin/asignaciones.html | Aprobada | Pantalla |
| admin/flujos.html | Aprobada | Pantalla |
| admin/usuarios.html | Aprobada | Pantalla |
| aprobaciones.html | Aprobada | Pantalla |
| auditoria.html | Aprobada | Pantalla |
| ayuda.html | Aprobada | Pantalla |
| base.html | Aprobada | Base |
| cmn.html | Aprobada | Pantalla |
| configuracion.html | Aprobada | Pantalla |
| dashboard.html | Aprobada | Pantalla |
| detalle.html | Aprobada | Pantalla |
| directorio_proveedores.html | Aprobada | Pantalla |
| documento_tecnico_detalle.html | Aprobada | Pantalla |
| documento_tecnico_editor_vue.html | Aprobada | Pantalla |
| error.html | Aprobada | Pantalla |
| expedientes.html | Aprobada | Pantalla |
| firmas.html | Aprobada | Pantalla |
| login.html | Aprobada | Pantalla |
| mail/aviso.html | Aprobada | Correo |
| mi_sello.html | Aprobada | Pantalla |
| mis_expedientes.html | Aprobada | Pantalla |
| notificaciones.html | Aprobada | Pantalla |
| portal_error.html | Aprobada | Pantalla |
| portal_orden.html | Aprobada | Pantalla |
| portal_postor.html | Aprobada | Pantalla |
| presupuesto.html | Aprobada | Pantalla |
| proveedor_editor.html | Aprobada | Pantalla |
| requerimientos.html | Aprobada | Pantalla |
| revision_aprobador.html | Aprobada | Pantalla |
| tdr_documentos_posteriores.html | Aprobada | Pantalla |
| tdr_eett.html | Aprobada | Pantalla |
| tdr_firmado_detalle.html | Aprobada | Pantalla |
| tdr_form.html | Aprobada | Pantalla |

## Inventario completo Vue

| Componente | Compilación SFC |
|---|---|
| Aprobaciones.vue | Aprobada |
| AprobacionItem.vue | Aprobada |
| Asignaciones.vue | Aprobada |
| Auditoria.vue | Aprobada |
| Avisos.vue | Aprobada |
| AvisoSSOMASetting.vue | Aprobada |
| BackLink.vue | Aprobada |
| CompletadoIASetting.vue | Aprobada |
| Dashboard.vue | Aprobada |
| DirectorioProveedores.vue | Aprobada |
| DocumentoAcciones.vue | Aprobada |
| DocumentoConsulta.vue | Aprobada |
| DocumentoData.vue | Aprobada |
| DocumentoDetalleOverview.vue | Aprobada |
| DocumentoEditableTable.vue | Aprobada |
| DocumentoEditor.vue | Aprobada |
| DocumentoEditorIntro.vue | Aprobada |
| DocumentoFinalFiles.vue | Aprobada |
| DocumentoFirmas.vue | Aprobada |
| DocumentoFormattedText.vue | Aprobada |
| DocumentoHallazgos.vue | Aprobada |
| DocumentoHistorial.vue | Aprobada |
| DocumentoLoadingDialog.vue | Aprobada |
| DocumentoOpcionales.vue | Aprobada |
| DocumentoPdf.vue | Aprobada |
| DocumentoPreviewTable.vue | Aprobada |
| DocumentoRecursosFinancieros.vue | Aprobada |
| DocumentoReviewSections.vue | Aprobada |
| DocumentoRevision.vue | Aprobada |
| DocumentoRevisionIA.vue | Aprobada |
| DocumentoRichField.vue | Aprobada |
| DocumentoSeguimientoHeading.vue | Aprobada |
| DocumentoVincular.vue | Aprobada |
| DocumentoWordActions.vue | Aprobada |
| DocumentoWordEditor.vue | Aprobada |
| DocumentoWordToolbar.vue | Aprobada |
| EliminarBorrador.vue | Aprobada |
| ExpedienteAprobacion.vue | Aprobada |
| ExpedienteCabecera.vue | Aprobada |
| ExpedienteComparacion.vue | Aprobada |
| ExpedienteEvaluacionProveedores.vue | Aprobada |
| ExpedienteFicha.vue | Aprobada |
| ExpedienteHistorial.vue | Aprobada |
| ExpedienteInvitaciones.vue | Aprobada |
| ExpedienteListItem.vue | Aprobada |
| ExpedienteOrden.vue | Aprobada |
| ExpedienteProveedorCabecera.vue | Aprobada |
| ExpedienteProveedorCotizacion.vue | Aprobada |
| ExpedienteProveedorDocumentos.vue | Aprobada |
| ExpedienteProveedoresParticipantes.vue | Aprobada |
| ExpedienteProveedorRegistro.vue | Aprobada |
| ExpedienteRecepcion.vue | Aprobada |
| ExpedienteRecomendacion.vue | Aprobada |
| ExpedienteResumenDocs.vue | Aprobada |
| ExpedienteResumenGestion.vue | Aprobada |
| ExpedienteResumenInfo.vue | Aprobada |
| Expedientes.vue | Aprobada |
| ExpedienteSeleccionDecision.vue | Aprobada |
| ExpedienteSeleccionIA.vue | Aprobada |
| ExpedienteTabs.vue | Aprobada |
| FirmasIntro.vue | Aprobada |
| GlobalSearch.vue | Aprobada |
| Integraciones.vue | Aprobada |
| Login.vue | Aprobada |
| MiSello.vue | Aprobada |
| MisExpedientes.vue | Aprobada |
| OrganizacionCreador.vue | Aprobada |
| PdfReader.vue | Aprobada |
| ProcessIntro.vue | Aprobada |
| ProveedorEditor.vue | Aprobada |
| RequerimientoItem.vue | Aprobada |
| RequerimientosPage.vue | Aprobada |
| RequerimientosSearch.vue | Aprobada |
| RevisionAprobador.vue | Aprobada |
| SSOMAOrdenChoice.vue | Aprobada |
| TdrListas.vue | Aprobada |
| TdrPage.vue | Aprobada |
| TdrRevisionPrevia.vue | Aprobada |
| TdrUpload.vue | Aprobada |
| TdrWorkspace.vue | Aprobada |

## Repetición

Ejecutar pytest para la suite, npm run build desde frontend y scripts/revisar_vistas_navegador.py sobre la carpeta exportada mediante CM_VIEWS_REPORT al ejecutar tests/test_revision_vistas_integral.py. El informe de navegador permite reanudar pantallas ya terminadas. Al modificar una pantalla debe repetirse su muestra afectada.
