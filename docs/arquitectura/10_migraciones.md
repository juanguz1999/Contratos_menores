# 10. Migraciones

[VERIFICADO] Al inicio se aplican los `.sql` en orden lexicográfico; `AUTO_MIGRAR` y la base propia deben estar habilitados (`app/main.py:117-127`, `app/migraciones.py:85-91`). Cada archivo se ejecuta en transacción; el primer error se registra, se revierte ese archivo, se detiene la secuencia y la aplicación sigue arrancando (`app/migraciones.py:105-139`). Un candado de SQL Server evita dos aplicadores simultáneos (`app/migraciones.py:93-98`, `app/migraciones.py:140-143`).

**[VERIFICADO]** `cm.MigracionAplicada` registra archivo, hash SHA-256, modo y fecha; seis scripts antiguos tienen detección de efecto ya presente (`app/migraciones.py:40-64`, `app/migraciones.py:108-125`).

| Orden | Migración | Operaciones y objetos observados | Evidencia |
|---:|---|---|---|
| 1 | `db/migrations/2026-09-16_orden_expediente.sql` | crea tabla: `cm.OrdenExpediente` | `db/migrations/2026-09-16_orden_expediente.sql:1` |
| 2 | `db/migrations/2026-09-16_revision_supervisor_seleccion_proveedor.sql` | crea tabla: `cm.RevisionSupervisor`, `cm.SeleccionProveedor` | `db/migrations/2026-09-16_revision_supervisor_seleccion_proveedor.sql:1` |
| 3 | `db/migrations/2026-09-17_cuadro_necesidades.sql` | crea tabla: `cm.CuadroNecesidades`, `cm.CuadroNecesidadesItem`; crea índice: `IX_CuadroNecesidadesItem_Cuadro`, `IX_CuadroNecesidadesItem_AreaUsuaria` | `db/migrations/2026-09-17_cuadro_necesidades.sql:1` |
| 4 | `db/migrations/2026-10-02_tdr_firmado.sql` | crea tabla: `cm.TdrFirmado`, `cm.TdrFirmadoRevision`; crea índice: `UX_TdrFirmado_Expediente`, `IX_TdrFirmado_Estado`, `IX_TdrFirmado_CargadoPor`, `IX_TdrFirmadoRevision_Tdr` | `db/migrations/2026-10-02_tdr_firmado.sql:1` |
| 5 | `db/migrations/2026-10-02_tdr_firmado_fix_unique_expediente.sql` | altera tabla: `cm.TdrFirmado`; crea índice: `UX_TdrFirmado_Expediente` | `db/migrations/2026-10-02_tdr_firmado_fix_unique_expediente.sql:1` |
| 6 | `db/migrations/2026-10-02_tdr_firmado_validacion_firma.sql` | altera tabla: `cm.TdrFirmado` | `db/migrations/2026-10-02_tdr_firmado_validacion_firma.sql:1` |
| 7 | `db/migrations/2026-10-05_aprobacion_escalonada_expediente.sql` | altera tabla: `cm.Usuario`, `cm.RevisionSupervisor`, `cm.Expediente`, `cm.SeleccionProveedor` | `db/migrations/2026-10-05_aprobacion_escalonada_expediente.sql:1` |
| 8 | `db/migrations/2026-10-08_aprobador_flujo.sql` | crea tabla: `cm.AprobadorFlujo` | `db/migrations/2026-10-08_aprobador_flujo.sql:1` |
| 9 | `db/migrations/2026-10-08_cotizacion_proveedor.sql` | altera tabla: `cm.ParticipanteExpediente` | `db/migrations/2026-10-08_cotizacion_proveedor.sql:1` |
| 10 | `db/migrations/2026-10-08_indices_rendimiento.sql` | crea índice: `IX_RevisionSupervisor_Expediente_Etapa_Decision`, `IX_ParticipanteExpediente_Expediente`, `IX_CriterioEvaluacion_Participante`, `IX_Subsanacion_Criterio` | `db/migrations/2026-10-08_indices_rendimiento.sql:1` |
| 11 | `db/migrations/2026-10-08_tdr_anexos_aprobacion.sql` | altera tabla: `cm.TdrFirmado` | `db/migrations/2026-10-08_tdr_anexos_aprobacion.sql:1` |
| 12 | `db/migrations/2026-10-08_tdr_revision_anexos_actualizados.sql` | altera tabla: `cm.TdrFirmadoRevision` | `db/migrations/2026-10-08_tdr_revision_anexos_actualizados.sql:1` |
| 13 | `db/migrations/2026-10-09_notificaciones.sql` | crea tabla: `cm.Notificacion`; crea índice: `IX_Notificacion_Usuario_Leida_Fecha` | `db/migrations/2026-10-09_notificaciones.sql:1` |
| 14 | `db/migrations/2026-10-09_resumen_semanal.sql` | crea tabla: `cm.ResumenSemanalEnviado` | `db/migrations/2026-10-09_resumen_semanal.sql:1` |
| 15 | `db/migrations/2026-10-11_documento_descripcion.sql` | altera tabla: `cm.Documento` | `db/migrations/2026-10-11_documento_descripcion.sql:1` |
| 16 | `db/migrations/2026-10-11_portal_postor.sql` | altera tabla: `cm.Expediente`, `cm.ParticipanteExpediente`; crea índice: `UX_ParticipanteExpediente_TokenPortal` | `db/migrations/2026-10-11_portal_postor.sql:1` |
| 17 | `db/migrations/2026-10-13_ficha_presupuestal.sql` | crea tabla: `cm.FichaPresupuestal`; altera tabla: `cm.Usuario` | `db/migrations/2026-10-13_ficha_presupuestal.sql:1` |
| 18 | `db/migrations/2026-10-14_firma_orden.sql` | crea tabla: `cm.FirmaOrden`; altera tabla: `cm.Usuario` | `db/migrations/2026-10-14_firma_orden.sql:1` |
| 19 | `db/migrations/2026-10-14_sello_firma.sql` | crea tabla: `cm.SelloFirma` | `db/migrations/2026-10-14_sello_firma.sql:1` |
| 20 | `db/migrations/2026-10-14_sugerencias_seace.sql` | crea tabla: `cm.SugerenciaSeace` | `db/migrations/2026-10-14_sugerencias_seace.sql:1` |
| 21 | `db/migrations/2026-10-19_firma_ficha.sql` | altera tabla: `cm.FirmaOrden`; crea índice: `UX_FirmaOrden_Orden_Paso`, `UX_FirmaOrden_Ficha_Paso` | `db/migrations/2026-10-19_firma_ficha.sql:1` |
| 22 | `db/migrations/2026-10-20_tdr_validacion_antes_de_firma.sql` | altera tabla: `cm.Usuario`, `cm.TdrFirmado`, `cm.TdrFirmadoRevision`, `cm.FirmaOrden`; crea índice: `UX_FirmaOrden_Tdr_Paso` | `db/migrations/2026-10-20_tdr_validacion_antes_de_firma.sql:1` |
| 23 | `db/migrations/2026-10-21_catalogos_tipo_documento_rol.sql` | crea tabla: `cm.TipoDocumento`, `cm.Rol`; altera tabla: `cm.Documento`, `cm.TdrFirmado`, `cm.Usuario`, `cm.UsuarioRol`, `cm.ParticipanteExpediente` | `db/migrations/2026-10-21_catalogos_tipo_documento_rol.sql:1` |
| 24 | `db/migrations/2026-10-22_cargo_firma.sql` | crea tabla: `cm.CargoFirma` | `db/migrations/2026-10-22_cargo_firma.sql:1` |
| 25 | `db/migrations/2026-10-22_nombre_rol_gerente.sql` | [INFERIDO] El rol GERENTE firma la orden como Gerente de Administración y Finanzas | `db/migrations/2026-10-22_nombre_rol_gerente.sql:1` |
| 26 | `db/migrations/2026-10-22_nombre_rol_jefe_logistica.sql` | [INFERIDO] El rol JEFE_LOGISTICA se muestra con el nombre exacto del cargo. | `db/migrations/2026-10-22_nombre_rol_jefe_logistica.sql:1` |
| 27 | `db/migrations/2026-10-23_firmantes_manuales_cargo.sql` | altera tabla: `cm.CargoFirma` | `db/migrations/2026-10-23_firmantes_manuales_cargo.sql:1` |
| 28 | `db/migrations/2026-10-30_documentos_tecnicos.sql` | crea tabla: `cm.TdrDatosVersion`, `cm.TdrRevisionPaso`, `cm.TdrAviso`; altera tabla: `cm.Usuario`, `cm.TdrFirmado`, `cm.Expediente`, `cm.Proveedor`; crea índice: `IX_TdrAviso_Pendiente`, `UX_TdrFirmado_ClaveCreacion` | `db/migrations/2026-10-30_documentos_tecnicos.sql:1` |
| 29 | `db/migrations/2026-11-06_configuracion_revision_documentos.sql` | crea tabla: `cm.ConfiguracionRevisionDocumento` | `db/migrations/2026-11-06_configuracion_revision_documentos.sql:1` |
| 30 | `db/migrations/2026-11-11_configuracion_rutas_revision.sql` | crea tabla: `cm.ConfiguracionRevisionPaso` | `db/migrations/2026-11-11_configuracion_rutas_revision.sql:1` |
| 31 | `db/migrations/2026-11-12_eliminar_configuracion_revision_heredada.sql` | [INFERIDO] ConfiguracionRevisionPaso reemplaza por completo el indicador fijo anterior. | `db/migrations/2026-11-12_eliminar_configuracion_revision_heredada.sql:1` |
| 32 | `db/migrations/2026-11-13_elimina_legado_supervisor.sql` | [INFERIDO] Normaliza el rol de aprobación y los nombres del historial. | `db/migrations/2026-11-13_elimina_legado_supervisor.sql:1` |
| 33 | `db/migrations/2026-11-13_gerente_general_reemplaza_supervisor.sql` | [INFERIDO] Se conserva la fila únicamente para no invalidar posibles referencias | `db/migrations/2026-11-13_gerente_general_reemplaza_supervisor.sql:1` |
| 34 | `db/migrations/2026-11-13_indices_relaciones_operativas.sql` | crea índice: `IX_Auditoria_UsuarioId`, `IX_CriterioEvaluacion_ExpedienteId`, `IX_Documento_CargadoPorId`, `IX_Documento_ProveedorId`, `IX_FichaPresupuestal_DocumentoId`, `IX_FirmaOrden_DocumentoId`? | `db/migrations/2026-11-13_indices_relaciones_operativas.sql:1` |
| 35 | `db/migrations/2026-11-13_roles_y_aprobadores_fuente_unica.sql` | altera tabla: `cm.Usuario` | `db/migrations/2026-11-13_roles_y_aprobadores_fuente_unica.sql:1` |
| 36 | `db/migrations/2026-11-13_ruta_version_revision_tdr.sql` | altera tabla: `cm.TdrRevisionPaso` | `db/migrations/2026-11-13_ruta_version_revision_tdr.sql:1` |
| 37 | `db/migrations/2026-11-16_correccion_tdr_expediente.sql` | altera tabla: `cm.TdrFirmado`, `cm.TdrFirmadoRevision`; crea índice: `UX_TdrFirmado_CorreccionDeTdr` | `db/migrations/2026-11-16_correccion_tdr_expediente.sql:1` |
| 38 | `db/migrations/2026-11-16_tdr_sustituido.sql` | altera tabla: `cm.TdrFirmado` | `db/migrations/2026-11-16_tdr_sustituido.sql:1` |
| 39 | `db/migrations/2026-11-18_analista_revisor_tdr.sql` | altera tabla: `cm.TdrFirmado` | `db/migrations/2026-11-18_analista_revisor_tdr.sql:1` |
| 40 | `db/migrations/2026-11-18_catalogo_roles_administracion.sql` | [INFERIDO] Catálogo base para la administración de usuarios después de un reinicio de datos. | `db/migrations/2026-11-18_catalogo_roles_administracion.sql:1` |
| 41 | `db/migrations/2026-11-18_codigo_expediente_requerimiento.sql` | [INFERIDO] El código visible del expediente usa el número exacto del requerimiento ERP. | `db/migrations/2026-11-18_codigo_expediente_requerimiento.sql:1` |
| 42 | `db/migrations/2026-11-18_prefijo_exp_expediente.sql` | [INFERIDO] El código visible es EXP- seguido del número exacto del requerimiento ERP. | `db/migrations/2026-11-18_prefijo_exp_expediente.sql:1` |
| 43 | `db/migrations/2026-11-18_reparar_acciones_historial_tdr.sql` | altera tabla: `cm.TdrFirmadoRevision` | `db/migrations/2026-11-18_reparar_acciones_historial_tdr.sql:1` |
| 44 | `db/migrations/2026-11-18_tdr_documentos_post_aprobacion.sql` | altera tabla: `cm.TdrFirmadoRevision` | `db/migrations/2026-11-18_tdr_documentos_post_aprobacion.sql:1` |
| 45 | `db/migrations/2026-11-18_z_accion_reasignacion_tdr.sql` | altera tabla: `cm.TdrFirmadoRevision` | `db/migrations/2026-11-18_z_accion_reasignacion_tdr.sql:1` |
| 46 | `db/migrations/2026-11-18_z_confirmacion_anexos_tdr.sql` | altera tabla: `cm.TdrFirmado` | `db/migrations/2026-11-18_z_confirmacion_anexos_tdr.sql:1` |
| 47 | `db/migrations/2026-11-18_zz_firma_proveedores_tdr.sql` | altera tabla: `cm.TdrFirmado` | `db/migrations/2026-11-18_zz_firma_proveedores_tdr.sql:1` |
| 48 | `db/migrations/2026-11-18_zzz_accion_firma_proveedores.sql` | altera tabla: `cm.TdrFirmadoRevision` | `db/migrations/2026-11-18_zzz_accion_firma_proveedores.sql:1` |
| 49 | `db/migrations/2026-11-20_accion_desvincular_tdr.sql` | altera tabla: `cm.TdrFirmadoRevision` | `db/migrations/2026-11-20_accion_desvincular_tdr.sql:1` |
| 50 | `db/migrations/2026-11-20_reutilizar_requerimiento_cancelado.sql` | altera tabla: `cm.Expediente`; crea índice: `UX_Expediente_RequerimientoERP_Activo` | `db/migrations/2026-11-20_reutilizar_requerimiento_cancelado.sql:1` |
| 51 | `db/migrations/2026-11-23_roles_gerentes_tdr.sql` | [INFERIDO] cambio de datos o esquema; ver SQL | `db/migrations/2026-11-23_roles_gerentes_tdr.sql:1` |
| 52 | `db/migrations/2026-11-25_aprobacion_expediente_por_roles.sql` | crea tabla: `cm.ConfiguracionAprobacionPaso` | `db/migrations/2026-11-25_aprobacion_expediente_por_roles.sql:1` |
| 53 | `db/migrations/2026-11-25_aprobacion_gerente_inicial.sql` | [INFERIDO] cambio de datos o esquema; ver SQL | `db/migrations/2026-11-25_aprobacion_gerente_inicial.sql:1` |
| 54 | `db/migrations/2026-12-03_sello_firma_nombre.sql` | altera tabla: `cm.SelloFirma` | `db/migrations/2026-12-03_sello_firma_nombre.sql:1` |
| 55 | `db/migrations/2026-12-04_ficha_estado_revision.sql` | altera tabla: `cm.FichaPresupuestal` | `db/migrations/2026-12-04_ficha_estado_revision.sql:1` |
| 56 | `db/migrations/2026-12-04_orden_devolucion_proveedor.sql` | altera tabla: `cm.OrdenExpediente` | `db/migrations/2026-12-04_orden_devolucion_proveedor.sql:1` |
| 57 | `db/migrations/2026-12-04_orden_plazo_devolucion.sql` | altera tabla: `cm.OrdenExpediente` | `db/migrations/2026-12-04_orden_plazo_devolucion.sql:1` |
| 58 | `db/migrations/2026-12-04_revision_ficha_configurable.sql` | altera tabla: `cm.ConfiguracionRevisionPaso` | `db/migrations/2026-12-04_revision_ficha_configurable.sql:1` |

**[NO DETERMINADO]** No se consultó la tabla de control en una base de producción: esta lista describe el orden del repositorio, no cuáles scripts están aplicados hoy (`app/migraciones.py:81-91`).
