# 17. Plantillas HTML del servidor

[VERIFICADO] Se inventariaron todas las plantillas `.html` bajo `app/templates/`. Herencia, inclusiones y variables se extraen de Jinja por análisis textual. El uso se aproxima buscando el nombre de archivo en Python; una referencia dinámica puede no aparecer. La presencia de expresiones Jinja no implica por sí sola lógica de negocio (`app/main.py:268-273`).

| Plantilla | Hereda / incluye | Variables Jinja detectadas | Usada desde | Evidencia |
|---|---|---|---|---|
| `app/templates/_alertas_plazos.html` | no detectado | `_fila`, `a`, `alertas`, `n_urgentes` | [NO DETERMINADO] | `app/templates/_alertas_plazos.html:1` |
| `app/templates/_barra_proceso.html` | no detectado | `barra`, `c`, `e`, `iconos` | [NO DETERMINADO] | `app/templates/_barra_proceso.html:1` |
| `app/templates/_detalle_etapa_bloqueada.html` | no detectado | ninguna simple | [NO DETERMINADO] | `app/templates/_detalle_etapa_bloqueada.html:1` |
| `app/templates/_detalle_pestanas_nav.html` | no detectado | ninguna simple | [NO DETERMINADO] | `app/templates/_detalle_pestanas_nav.html:1` |
| `app/templates/_documento_datos_lectura.html` | no detectado | `campo`, `clave`, `dato`, `etiquetas`, `fila`, `nombre`, `tdr`, `titulo`, `valor` | [NO DETERMINADO] | `app/templates/_documento_datos_lectura.html:1` |
| `app/templates/_documento_firma_tdr.html` | no detectado | ninguna simple | [NO DETERMINADO] | `app/templates/_documento_firma_tdr.html:1` |
| `app/templates/_firma_panel.html` | no detectado | `a`, `doc_titulo`, `e`, `f`, `firma`, `hash_sha256`, `n`, `o`, `revalidar_url`, `t` | `app/routes/tdr_firmado.py:1970` | `app/templates/_firma_panel.html:1` |
| `app/templates/_firmaperu.html` | no detectado | `refirma_script` | [NO DETERMINADO] | `app/templates/_firmaperu.html:1` |
| `app/templates/_paginacion.html` | no detectado | `ancla`, `desde`, `dict`, `hasta`, `n`, `pag`, `paginacion`, `posicion`, `unidad` | [NO DETERMINADO] | `app/templates/_paginacion.html:1` |
| `app/templates/_revision_integral_ia.html` | no detectado | `i`, `tdr` | [NO DETERMINADO] | `app/templates/_revision_integral_ia.html:1` |
| `app/templates/_tareas.html` | no detectado | `_ico`, `a`, `partes`, `t` | [NO DETERMINADO] | `app/templates/_tareas.html:1` |
| `app/templates/_tdr_documentos_posteriores.html` | no detectado | `tdr` | [NO DETERMINADO] | `app/templates/_tdr_documentos_posteriores.html:1` |
| `app/templates/admin/asignaciones.html` | `base.html` | `static_version`, `vue_state` | `app/routes/admin.py:411` | `app/templates/admin/asignaciones.html:1` |
| `app/templates/admin/flujos.html` | `base.html` | `descripcion_aprobacion`, `en_curso`, `especialidad`, `loop`, `nombre`, `nombre_actor`, `paso`, `rol`, `roles_revision_ficha`, `tipo`, `titulares_por_rol` | `app/routes/admin.py:1080` | `app/templates/admin/flujos.html:1` |
| `app/templates/admin/usuarios.html` | `base.html` | `items`, `role`, `role_names`, `x`, `x_nombre` | `app/routes/admin.py:648` | `app/templates/admin/usuarios.html:1` |
| `app/templates/aprobaciones.html` | `base.html` | `e`, `gravedad`, `items`, `ma`, `n_atrasados`, `p`, `propios`, `req`, `static_version`, `umbral`, `vue_state` | `app/routes/web/bandejas.py:385` | `app/templates/aprobaciones.html:1` |
| `app/templates/auditoria.html` | `base.html` | `static_version`, `vue_state` | `app/routes/web/bandejas.py:576` | `app/templates/auditoria.html:1` |
| `app/templates/ayuda.html` | `base.html` | `clave`, `r`, `static_version`, `titulo`, `uit` | `app/routes/ayuda.py:60` | `app/templates/ayuda.html:1` |
| `app/templates/base.html` | no detectado | `aprobaciones_pendientes`, `buscador`, `clase`, `correo_usuario`, `expedientes_sin_asignar`, `fichas_pendientes`, `iniciales_usuario`, `item`, `logo_amsac`, `nivel`, `nombre_perfil`, `nombre_usuario` ? | `app/template_filters.py:358`, `app/routes/notificaciones.py:9` | `app/templates/base.html:1` |
| `app/templates/cmn.html` | `base.html` | `a`, `adv`, `anio_actual`, `cuadro`, `grupo`, `grupos`, `h`, `item`, `max_mb` | `app/routes/cmn.py:165` | `app/templates/cmn.html:1` |
| `app/templates/configuracion.html` | `base.html` | `erp_status`, `static_version` | `app/routes/web/bandejas.py:613` | `app/templates/configuracion.html:1` |
| `app/templates/dashboard.html` | `base.html` | `alertas`, `b`, `clave`, `conteos`, `fila_plazo`, `fila_tarea`, `hoy_texto`, `k`, `n`, `nombre_corto`, `pz`, `static_version` ? | `app/services/mi_trabajo.py:492`, `app/routes/web/inicio.py:68` | `app/templates/dashboard.html:1` |
| `app/templates/detalle.html` | `base.html`, `_detalle_pestanas_nav.html`, `_detalle_etapa_bloqueada.html`, `_detalle_etapa_bloqueada.html`, `_firmaperu.html` | `_flecha`, `ai_overlay`, `approval_state`, `aria_campo`, `avance`, `c`, `candidates`, `cid`, `comparison_state_v`, `criterio`, `criterios`, `criterios_editables` ? | `app/routes/documentos_tecnicos.py:488`, `app/routes/tdr_firmado.py:1143`, `app/routes/web/comun.py:647`, `app/routes/web/evaluacion.py:811`, `app/routes/web/expediente.py:1096` | `app/templates/detalle.html:1` |
| `app/templates/directorio_proveedores.html` | `base.html` | `static_version`, `vue_state` | `app/routes/directorio_proveedores.py:84` | `app/templates/directorio_proveedores.html:1` |
| `app/templates/documento_tecnico_detalle.html` | `base.html`, `_documento_firma_tdr.html`, `_documento_firma_tdr.html`, `_firmaperu.html` | `codigo_visible`, `fase`, `static_version` | `app/routes/documentos_tecnicos.py:488` | `app/templates/documento_tecnico_detalle.html:1` |
| `app/templates/documento_tecnico_editor_vue.html` | `base.html` | `editor_vue_config`, `static_version` | `app/routes/documentos_tecnicos.py:191` | `app/templates/documento_tecnico_editor_vue.html:1` |
| `app/templates/error.html` | no detectado | `message`, `referencia`, `static_version`, `status_code`, `title` | `app/main.py:399`, `app/routes/portal.py:18` | `app/templates/error.html:1` |
| `app/templates/expedientes.html` | `base.html` | `static_version`, `vue_state` | `app/routes/web/bandejas.py:270`, `app/routes/web/expediente.py:458` | `app/templates/expedientes.html:1` |
| `app/templates/firmas.html` | `base.html`, `_firmaperu.html` | `static_version`, `vue_state` | `app/routes/firma_orden.py:176` | `app/templates/firmas.html:1` |
| `app/templates/login.html` | no detectado | `static_version`, `vue_state` | `app/routes/auth.py:117`, `app/routes/web/inicio.py:118` | `app/templates/login.html:1` |
| `app/templates/mail/aviso.html` | no detectado | ninguna simple | `app/routes/web/evaluacion.py:86` | `app/templates/mail/aviso.html:1` |
| `app/templates/mi_sello.html` | `base.html` | `static_version`, `vue_state` | `app/routes/firma_orden.py:688` | `app/templates/mi_sello.html:1` |
| `app/templates/mis_expedientes.html` | `base.html` | `barra`, `e`, `etapa_nombre`, `items`, `req`, `static_version`, `summary`, `vue_state` | `app/routes/web/bandejas.py:270` | `app/templates/mis_expedientes.html:1` |
| `app/templates/notificaciones.html` | `base.html` | `a`, `no_leidas`, `paginacion`, `static_version` | `app/routes/notificaciones.py:285` | `app/templates/notificaciones.html:1` |
| `app/templates/portal_error.html` | no detectado | `contacto`, `e`, `mensaje`, `static_version`, `titulo`, `token` | `app/routes/portal.py:19` | `app/templates/portal_error.html:1` |
| `app/templates/portal_orden.html` | no detectado | `codigo_minutos`, `correo`, `correo_orden`, `e`, `item`, `max_pdf_mb`, `orden_devuelta`, `orden_para_firmar`, `proveedor`, `static_version`, `token` | `app/routes/portal.py:280` | `app/templates/portal_orden.html:1` |
| `app/templates/portal_postor.html` | no detectado | `codigo_minutos`, `contacto`, `correo`, `cotizacion`, `d`, `e`, `estado`, `extensiones_postor`, `fecha_limite`, `fmt`, `item`, `max_pdf_mb` ? | `app/routes/portal.py:280` | `app/templates/portal_postor.html:1` |
| `app/templates/presupuesto.html` | `base.html`, `_firmaperu.html` | `etiqueta_firma`, `f`, `m`, `p`, `pendientes`, `proveedores` | `app/routes/presupuesto.py:437` | `app/templates/presupuesto.html:1` |
| `app/templates/proveedor_editor.html` | `base.html` | `clave`, `datos`, `error`, `etiqueta`, `limite`, `proveedor`, `static_version`, `vue_state` | `app/routes/directorio_proveedores.py:103` | `app/templates/proveedor_editor.html:1` |
| `app/templates/requerimientos.html` | `base.html` | `aprobador`, `aprobador_email`, `area`, `clasificacion`, `error_message`, `estado_texto`, `fecha`, `filters`, `grupo`, `loop`, `meta`, `monto` ? | `app/routes/web/requerimientos.py:372` | `app/templates/requerimientos.html:1` |
| `app/templates/revision_aprobador.html` | `base.html` | `e`, `static_version` | `app/routes/web/expediente.py:1405` | `app/templates/revision_aprobador.html:1` |
| `app/templates/tdr_documentos_posteriores.html` | `base.html`, `_firmaperu.html` | `loop`, `max_pdf_mb`, `metodo`, `p`, `referidos`, `tdr` | `app/routes/documentos_tecnicos.py:528` | `app/templates/tdr_documentos_posteriores.html:1` |
| `app/templates/tdr_eett.html` | `base.html` | `static_version`, `vue_state` | `app/routes/tdr_firmado.py:818` | `app/templates/tdr_eett.html:1` |
| `app/templates/tdr_firmado_detalle.html` | `base.html`, `_firmaperu.html`, `_tdr_documentos_posteriores.html`, `_revision_integral_ia.html`, `_firma_panel.html` | `c`, `candidatos`, `candidatos_error`, `clave`, `codigo_visible`, `etapa`, `f`, `firma_actual`, `firma_badge`, `firma_etiquetas_tdr`, `gerente_aviso`, `gerente_txt` ? | `app/routes/tdr_firmado.py:1143` | `app/templates/tdr_firmado_detalle.html:1` |
| `app/templates/tdr_form.html` | `base.html` | `a` | `app/routes/tdr.py:41` | `app/templates/tdr_form.html:1` |

**[INFERIDO]** Las plantillas con `if`/`for` pueden presentar decisiones de visibilidad o formato. Para saber si calculan un estado de negocio hay que revisar expresiones concretas; el conteo de bloques no basta para clasificarlo (`app/templates/base.html:1`). **[NO DETERMINADO]** No se renderizaron todas las pantallas con todos los roles en esta auditoría.
