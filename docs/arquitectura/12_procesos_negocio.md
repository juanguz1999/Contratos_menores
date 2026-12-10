# 12. Procesos de negocio de inicio a fin

[VERIFICADO] Este mapa agrupa endpoints del inventario 08 por nombre y URL. Cada ruta citada existe en el código, pero la asociación a un proceso es [INFERIDO] y puede tener solapamientos. Los detalles de estados, tablas y correo solo se afirman cuando se localiza una llamada o modelo concreto; esta sección no sustituye pruebas de recorrido extremo a extremo (`docs/arquitectura/08_rutas.md:1`, `app/models.py:19-1456`).

## a) Requerimiento y TDR/EETT

[INFERIDO] El actor accede a una pantalla o enlace, ejecuta la acción del endpoint, el servidor aplica sus comprobaciones y persiste o consulta datos según la ruta; la respuesta dirige el paso siguiente. Fuentes de partida: `app/routes/tdr.py:1`, `app/services/tdr/docx_builder.py:1`. Los estados antes/después y tablas específicas deben contrastarse con cada función y con la sección 09.

| Paso/ruta observada | Función | Punto de código | Validación directa detectada | Respuesta detectada |
|---|---|---|---|---|
| POST `/admin/tdr-eett/{tid}/asignar-analista` | `asignar_analista_tdr` | `app/routes/admin.py:421` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |
| POST `/admin/tdr-eett/{tid}/desvincular-expediente` | `desvincular_tdr_expediente` | `app/routes/admin.py:167` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |
| POST `/documentos-tecnicos/guardar` | `guardar` | `app/routes/documentos_tecnicos.py:278` | [INFERIDO] require_login | [INFERIDO] respuesta no determinada |
| POST `/documentos-tecnicos/ia/completar` | `completar_ia` | `app/routes/documentos_tecnicos.py:253` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| GET `/documentos-tecnicos/nuevo` | `nuevo` | `app/routes/documentos_tecnicos.py:231` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| GET `/documentos-tecnicos/{tid}` | `detalle` | `app/routes/documentos_tecnicos.py:452` | [INFERIDO] require_login | [INFERIDO] documento_tecnico_detalle.html |
| POST `/documentos-tecnicos/{tid}/ampliar` | `ampliar` | `app/routes/documentos_tecnicos.py:789` | [INFERIDO] require_roles(request, db, permissions.ADMIN) | [INFERIDO] JSON/archivo/redirección según código |
| GET `/documentos-tecnicos/{tid}/editar` | `editar` | `app/routes/documentos_tecnicos.py:244` | [INFERIDO] require_login | [INFERIDO] respuesta no determinada |
| GET `/documentos-tecnicos/{tid}/proveedores` | `archivo_proveedores` | `app/routes/documentos_tecnicos.py:855` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| POST `/documentos-tecnicos/{tid}/reintentar-avisos` | `reintentar_avisos` | `app/routes/documentos_tecnicos.py:814` | [INFERIDO] require_roles(request, db, permissions.ADMIN) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/documentos-tecnicos/{tid}/revisar` | `revisar` | `app/routes/documentos_tecnicos.py:741` | [INFERIDO] require_roles(request, db, *dt.ROLES) | [INFERIDO] JSON/archivo/redirección según código |
| GET `/documentos-tecnicos/{tid}/vista-previa` | `vista_previa` | `app/routes/documentos_tecnicos.py:684` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| GET `/documentos-tecnicos/{tid}/word` | `descargar_word` | `app/routes/documentos_tecnicos.py:826` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/corregir-tdr` | `iniciar_correccion_tdr` | `app/routes/web/revision.py:529` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| GET `/expedientes/{eid}/documentos/{doc_id}/archivo` | `ver_documento` | `app/routes/web/expediente.py:1486` | [INFERIDO] require_roles(         request, db,         *permissions.EXPEDIENTE_VIEW_ROLES,     ) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/documentos/{doc_id}/eliminar` | `remove_document` | `app/routes/web/postulantes.py:549` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/documentos/{tipo}` | `upload_document` | `app/routes/web/postulantes.py:686` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| GET `/expedientes/{eid}/formato-requerimiento` | `formato_requerimiento_pdf` | `app/routes/web/expediente.py:1211` | [INFERIDO] require_roles(         request, db,         *permissions.EXPEDIENTE_VIEW_ROLES,     ) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/postulantes/{pid}/documentos` | `subir_documentos_postor` | `app/routes/web/postulantes.py:911` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| GET `/exportar/requerimientos.xlsx` | `exportar_requerimientos` | `app/routes/exportar.py:282` | [INFERIDO] require_roles(         request, db,         permissions.ADMIN, permissions.ANALISTA,         permissions.GEREN | [INFERIDO] JSON/archivo/redirección según código |
| GET `/firmaperu/orden/documento/{token}` | `documento` | `app/routes/firma_orden.py:372` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| GET `/firmaperu/proveedores/documento/{token}` | `documento` | `app/routes/firma_proveedores_tdr.py:119` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| POST `/firmaperu/proveedores/param` | `parametros` | `app/routes/firma_proveedores_tdr.py:91` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| GET `/firmaperu/proveedores/sello/{token}.png` | `sello` | `app/routes/firma_proveedores_tdr.py:128` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/firmaperu/proveedores/subir/{token}` | `subir` | `app/routes/firma_proveedores_tdr.py:138` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| GET `/firmas/expedientes/{eid}/documentos/{tipo}` | `ver_documento_expediente` | `app/routes/firma_orden.py:190` | [INFERIDO] require_roles(request, db, *ROLES_VER) | [INFERIDO] respuesta no determinada |
| GET `/firmas/ordenes/{oid}/documentos/{tipo}` | `ver_documento_orden` | `app/routes/firma_orden.py:183` | [INFERIDO] require_roles(request, db, *ROLES_VER) | [INFERIDO] respuesta no determinada |
| GET `/firmas/proveedores/{tid}/estado` | `estado` | `app/routes/firma_proveedores_tdr.py:82` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| POST `/firmas/proveedores/{tid}/iniciar` | `iniciar` | `app/routes/firma_proveedores_tdr.py:62` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| POST `/firmas/tdr/{tid}/iniciar` | `iniciar_tdr` | `app/routes/firma_orden.py:262` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| POST `/postor/{token}/documentos` | `subir_documentos` | `app/routes/portal.py:613` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/postor/{token}/documentos/{doc_id}` | `descargar_propio` | `app/routes/portal.py:440` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/postor/{token}/documentos/{doc_id}/eliminar` | `eliminar_documento` | `app/routes/portal.py:649` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/postor/{token}/tdr` | `descargar_tdr` | `app/routes/portal.py:414` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/refirma/orden/documento/{token}` | `documento` | `app/routes/firma_orden.py:373` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| GET `/requerimientos` | `requirements` | `app/routes/web/requerimientos.py:334` | [INFERIDO] require_roles(         request, db,         permissions.ADMIN, permissions.ANALISTA,         permissions.GEREN | [INFERIDO] requerimientos.html |
| POST `/requerimientos/{numero}/crear-expediente` | `create_expediente` | `app/routes/web/requerimientos.py:459` | [INFERIDO] require_roles(request, db, permissions.ADMIN, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| GET `/tdr` | `formulario` | `app/routes/tdr.py:34` | [INFERIDO] require_login | [INFERIDO] tdr_form.html |
| GET `/tdr-eett` | `listado` | `app/routes/tdr_firmado.py:569` | [INFERIDO] require_login | [INFERIDO] tdr_eett.html |
| POST `/tdr-eett/editor/descargar/{formato}` | `descargar_editor_actual` | `app/routes/documentos_tecnicos.py:703` | [INFERIDO] require_login | [INFERIDO] respuesta no determinada |

[VERIFICADO] 22 rutas adicionales se encuentran en el inventario completo de la sección 08 (`docs/arquitectura/08_rutas.md:1`).

```mermaid
sequenceDiagram
    actor A as Actor
    participant UI as Pantalla
    participant API as Ruta HTTP
    participant DB as Persistencia/ERP
    A->>UI: Abre el paso
    UI->>API: Solicitud
    API->>DB: Consulta o cambio (si aplica)
    DB-->>API: Resultado
    API-->>UI: Respuesta o redirección
```

[NO DETERMINADO] La secuencia es un esquema de navegación, no una traza ejecutada. Consulte las secciones 09 (tablas), 11 (estados), 13 (correos), 14 (integraciones) y 15 (documentos) para los efectos conocidos (`docs/arquitectura/08_rutas.md:1`).

## b) Revisión y observaciones

[INFERIDO] El actor accede a una pantalla o enlace, ejecuta la acción del endpoint, el servidor aplica sus comprobaciones y persiste o consulta datos según la ruta; la respuesta dirige el paso siguiente. Fuentes de partida: `app/routes/tdr.py:1`, `app/services/flujos.py:1`. Los estados antes/después y tablas específicas deben contrastarse con cada función y con la sección 09.

| Paso/ruta observada | Función | Punto de código | Validación directa detectada | Respuesta detectada |
|---|---|---|---|---|
| POST `/admin/flujos/revision-ficha` | `configurar_revision_ficha` | `app/routes/admin.py:1097` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |
| POST `/admin/flujos/rutas-revision` | `configurar_rutas_revision` | `app/routes/admin.py:1163` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |
| POST `/documentos-tecnicos/{tid}/revisar` | `revisar` | `app/routes/documentos_tecnicos.py:741` | [INFERIDO] require_roles(request, db, *dt.ROLES) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/corregir-tdr` | `iniciar_correccion_tdr` | `app/routes/web/revision.py:529` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/criterios/resultados` | `update_criterios` | `app/routes/web/revision.py:295` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/criterios/{cid}/resultado` | `update_criterio` | `app/routes/web/revision.py:123` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/decision-aprobacion` | `registrar_decision_aprobacion` | `app/routes/web/revision.py:842` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/enviar-aprobacion` | `send_to_approval` | `app/routes/web/revision.py:576` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| GET `/expedientes/{eid}/revision` | `vista_decision_aprobacion` | `app/routes/web/expediente.py:1322` | [INFERIDO] require_login | [INFERIDO] revision_aprobador.html |
| POST `/expedientes/{eid}/seleccion-proveedor` | `select_provider` | `app/routes/web/revision.py:1084` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/subsanaciones/{sid}/resolver` | `resolve_subsanacion` | `app/routes/web/revision.py:390` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/presupuesto/fichas/{fid}/observar` | `observe_ficha` | `app/routes/presupuesto.py:674` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| POST `/tdr-eett/revision-ia-previa` | `iniciar_revision_previa` | `app/routes/tdr_firmado.py:1286` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| GET `/tdr-eett/revision-ia-previa/ultima` | `ultima_revision_previa` | `app/routes/tdr_firmado.py:1331` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| GET `/tdr-eett/revision-ia-previa/{token}` | `estado_revision_previa` | `app/routes/tdr_firmado.py:1346` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| GET `/tdr-eett/{tid}/revision-ia` | `estado_revision_integral` | `app/routes/tdr_firmado.py:1414` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| POST `/tdr-eett/{tid}/revision-ia` | `iniciar_revision_integral` | `app/routes/tdr_firmado.py:1362` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |

```mermaid
sequenceDiagram
    actor A as Actor
    participant UI as Pantalla
    participant API as Ruta HTTP
    participant DB as Persistencia/ERP
    A->>UI: Abre el paso
    UI->>API: Solicitud
    API->>DB: Consulta o cambio (si aplica)
    DB-->>API: Resultado
    API-->>UI: Respuesta o redirección
```

[NO DETERMINADO] La secuencia es un esquema de navegación, no una traza ejecutada. Consulte las secciones 09 (tablas), 11 (estados), 13 (correos), 14 (integraciones) y 15 (documentos) para los efectos conocidos (`docs/arquitectura/08_rutas.md:1`).

## c) Firma TDR/EETT

[INFERIDO] El actor accede a una pantalla o enlace, ejecuta la acción del endpoint, el servidor aplica sus comprobaciones y persiste o consulta datos según la ruta; la respuesta dirige el paso siguiente. Fuentes de partida: `app/routes/tdr_firmado.py:1`, `app/routes/firma_proveedores_tdr.py:62`. Los estados antes/después y tablas específicas deben contrastarse con cada función y con la sección 09.

| Paso/ruta observada | Función | Punto de código | Validación directa detectada | Respuesta detectada |
|---|---|---|---|---|
| POST `/admin/flujos/rutas-firma` | `configurar_rutas_firma` | `app/routes/admin.py:1227` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |
| POST `/admin/tdr-eett/{tid}/asignar-analista` | `asignar_analista_tdr` | `app/routes/admin.py:421` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |
| POST `/admin/tdr-eett/{tid}/desvincular-expediente` | `desvincular_tdr_expediente` | `app/routes/admin.py:167` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |
| POST `/cmn/confirmar` | `confirmar` | `app/routes/cmn.py:242` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/confirmar-culminacion` | `confirmar_culminacion` | `app/routes/web/orden.py:603` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/corregir-tdr` | `iniciar_correccion_tdr` | `app/routes/web/revision.py:529` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| GET `/firmaperu/orden/documento/{token}` | `documento` | `app/routes/firma_orden.py:372` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| POST `/firmaperu/orden/param` | `param` | `app/routes/firma_orden.py:356` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| GET `/firmaperu/orden/sello.png` | `sello` | `app/routes/firma_orden.py:394` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/firmaperu/orden/sello/{token}.png` | `sello_firmante` | `app/routes/firma_orden.py:401` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/firmaperu/orden/subir/{token}` | `subir` | `app/routes/firma_orden.py:414` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| GET `/firmaperu/proveedores/documento/{token}` | `documento` | `app/routes/firma_proveedores_tdr.py:119` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| POST `/firmaperu/proveedores/param` | `parametros` | `app/routes/firma_proveedores_tdr.py:91` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| GET `/firmaperu/proveedores/sello/{token}.png` | `sello` | `app/routes/firma_proveedores_tdr.py:128` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/firmaperu/proveedores/subir/{token}` | `subir` | `app/routes/firma_proveedores_tdr.py:138` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| GET `/firmas` | `bandeja` | `app/routes/firma_orden.py:108` | [INFERIDO] require_roles(request, db, *ROLES_FIRMA) | [INFERIDO] firmas.html |
| GET `/firmas/estado/{paso_id}` | `estado_firma` | `app/routes/firma_orden.py:277` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| GET `/firmas/expedientes/{eid}/documentos/{tipo}` | `ver_documento_expediente` | `app/routes/firma_orden.py:190` | [INFERIDO] require_roles(request, db, *ROLES_VER) | [INFERIDO] respuesta no determinada |
| POST `/firmas/fichas/{fid}/iniciar` | `iniciar_ficha` | `app/routes/firma_orden.py:246` | [INFERIDO] require_roles(request, db, *ROLES_FIRMA) | [INFERIDO] JSON/archivo/redirección según código |
| GET `/firmas/fichas/{fid}/pdf` | `ver_pdf_ficha` | `app/routes/firma_orden.py:223` | [INFERIDO] require_roles(request, db, *ROLES_VER) | [INFERIDO] respuesta no determinada |
| GET `/firmas/ordenes/{oid}/documentos/{tipo}` | `ver_documento_orden` | `app/routes/firma_orden.py:183` | [INFERIDO] require_roles(request, db, *ROLES_VER) | [INFERIDO] respuesta no determinada |
| POST `/firmas/ordenes/{oid}/iniciar` | `iniciar_orden` | `app/routes/firma_orden.py:239` | [INFERIDO] require_roles(request, db, *ROLES_FIRMA) | [INFERIDO] respuesta no determinada |
| GET `/firmas/ordenes/{oid}/pdf` | `ver_pdf` | `app/routes/firma_orden.py:211` | [INFERIDO] require_roles(request, db, *ROLES_VER) | [INFERIDO] respuesta no determinada |
| GET `/firmas/proveedores/{tid}/estado` | `estado` | `app/routes/firma_proveedores_tdr.py:82` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| POST `/firmas/proveedores/{tid}/iniciar` | `iniciar` | `app/routes/firma_proveedores_tdr.py:62` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| POST `/firmas/tdr/{tid}/iniciar` | `iniciar_tdr` | `app/routes/firma_orden.py:262` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| GET `/mi-sello` | `mi_sello` | `app/routes/firma_orden.py:675` | [INFERIDO] require_login | [INFERIDO] mi_sello.html |
| POST `/mi-sello` | `guardar_mi_sello` | `app/routes/firma_orden.py:725` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| GET `/mi-sello/estampa.png` | `mi_sello_estampa` | `app/routes/firma_orden.py:708` | [INFERIDO] require_login | [INFERIDO] respuesta no determinada |
| GET `/mi-sello/imagen` | `mi_sello_imagen` | `app/routes/firma_orden.py:699` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| POST `/orden-proveedor/{token}/devolver` | `devolver_orden_firmada` | `app/routes/portal.py:490` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/orden-proveedor/{token}/pdf` | `descargar_orden_para_firma` | `app/routes/portal.py:468` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/postor/{token}/orden/devolver` | `devolver_orden_firmada` | `app/routes/portal.py:491` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/postor/{token}/orden/pdf` | `descargar_orden_para_firma` | `app/routes/portal.py:469` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/postor/{token}/tdr` | `descargar_tdr` | `app/routes/portal.py:414` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/refirma/orden/documento/{token}` | `documento` | `app/routes/firma_orden.py:373` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| POST `/refirma/orden/subir/{token}` | `subir` | `app/routes/firma_orden.py:415` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| GET `/tdr` | `formulario` | `app/routes/tdr.py:34` | [INFERIDO] require_login | [INFERIDO] tdr_form.html |
| GET `/tdr-eett` | `listado` | `app/routes/tdr_firmado.py:569` | [INFERIDO] require_login | [INFERIDO] tdr_eett.html |
| POST `/tdr-eett/editor/descargar/{formato}` | `descargar_editor_actual` | `app/routes/documentos_tecnicos.py:703` | [INFERIDO] require_login | [INFERIDO] respuesta no determinada |

[VERIFICADO] 22 rutas adicionales se encuentran en el inventario completo de la sección 08 (`docs/arquitectura/08_rutas.md:1`).

```mermaid
sequenceDiagram
    actor A as Actor
    participant UI as Pantalla
    participant API as Ruta HTTP
    participant DB as Persistencia/ERP
    A->>UI: Abre el paso
    UI->>API: Solicitud
    API->>DB: Consulta o cambio (si aplica)
    DB-->>API: Resultado
    API-->>UI: Respuesta o redirección
```

[NO DETERMINADO] La secuencia es un esquema de navegación, no una traza ejecutada. Consulte las secciones 09 (tablas), 11 (estados), 13 (correos), 14 (integraciones) y 15 (documentos) para los efectos conocidos (`docs/arquitectura/08_rutas.md:1`).

## d) Expediente y proveedores

[INFERIDO] El actor accede a una pantalla o enlace, ejecuta la acción del endpoint, el servidor aplica sus comprobaciones y persiste o consulta datos según la ruta; la respuesta dirige el paso siguiente. Fuentes de partida: `app/routes/web.py:1`, `app/services/sugerencias_seace.py:1`. Los estados antes/después y tablas específicas deben contrastarse con cada función y con la sección 09.

| Paso/ruta observada | Función | Punto de código | Validación directa detectada | Respuesta detectada |
|---|---|---|---|---|
| POST `/admin/expedientes/{eid}/asignar` | `assign_analyst` | `app/routes/admin.py:472` | [INFERIDO] require_admin | [INFERIDO] respuesta no determinada |
| POST `/admin/expedientes/{eid}/retirar-analista` | `remove_analyst` | `app/routes/admin.py:567` | [INFERIDO] require_admin | [INFERIDO] respuesta no determinada |
| POST `/admin/tdr-eett/{tid}/desvincular-expediente` | `desvincular_tdr_expediente` | `app/routes/admin.py:167` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |
| GET `/api/expedientes/{eid}/sugerencias-seace` | `sugerencias_seace_estado` | `app/routes/web/expediente.py:1628` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| POST `/api/expedientes/{eid}/sugerencias-seace/buscar` | `sugerencias_seace_buscar` | `app/routes/web/expediente.py:1687` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| GET `/api/proveedores/ruc/{ruc}` | `lookup_ruc` | `app/routes/web/expediente.py:1567` | [INFERIDO] require_login | [INFERIDO] respuesta no determinada |
| GET `/directorio-proveedores` | `listado` | `app/routes/directorio_proveedores.py:52` | [INFERIDO] require_login | [INFERIDO] directorio_proveedores.html |
| GET `/directorio-proveedores/buscar` | `buscar` | `app/routes/directorio_proveedores.py:89` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| POST `/directorio-proveedores/guardar` | `guardar` | `app/routes/directorio_proveedores.py:126` | [INFERIDO] require_roles(request,db,permissions.ADMIN,permissions.ANALISTA) | [INFERIDO] proveedor_editor.html |
| GET `/directorio-proveedores/nuevo` | `nuevo` | `app/routes/directorio_proveedores.py:100` | [INFERIDO] require_roles(request,db,permissions.ADMIN,permissions.ANALISTA) | [INFERIDO] proveedor_editor.html |
| GET `/directorio-proveedores/{pid}/editar` | `editar` | `app/routes/directorio_proveedores.py:114` | [INFERIDO] require_roles(request,db,permissions.ADMIN,permissions.ANALISTA) | [INFERIDO] proveedor_editor.html |
| GET `/documentos-tecnicos/{tid}/proveedores` | `archivo_proveedores` | `app/routes/documentos_tecnicos.py:855` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| GET `/expedientes` | `expedientes` | `app/routes/web/expediente.py:276` | [INFERIDO] require_roles(         request, db,         *permissions.EXPEDIENTE_VIEW_ROLES,     ) | [INFERIDO] expedientes.html |
| GET `/expedientes/{eid}` | `detail` | `app/routes/web/expediente.py:706` | [INFERIDO] require_roles(         request, db,         *permissions.EXPEDIENTE_VIEW_ROLES,     ) | [INFERIDO] detalle.html |
| POST `/expedientes/{eid}/analizar` | `analyze_pending` | `app/routes/web/evaluacion.py:440` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/cerrar` | `close_expediente` | `app/routes/web/orden.py:746` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/confirmar-culminacion` | `confirmar_culminacion` | `app/routes/web/orden.py:603` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/corregir-tdr` | `iniciar_correccion_tdr` | `app/routes/web/revision.py:529` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/cotizaciones/cerrar` | `cerrar_recepcion_cotizaciones` | `app/routes/web/cotizaciones.py:386` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/cotizaciones/plazo` | `fijar_plazo_cotizacion` | `app/routes/web/cotizaciones.py:249` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/criterios/resultados` | `update_criterios` | `app/routes/web/revision.py:295` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/criterios/{cid}/resultado` | `update_criterio` | `app/routes/web/revision.py:123` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/decision-aprobacion` | `registrar_decision_aprobacion` | `app/routes/web/revision.py:842` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| GET `/expedientes/{eid}/documentos/{doc_id}/archivo` | `ver_documento` | `app/routes/web/expediente.py:1486` | [INFERIDO] require_roles(         request, db,         *permissions.EXPEDIENTE_VIEW_ROLES,     ) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/documentos/{doc_id}/eliminar` | `remove_document` | `app/routes/web/postulantes.py:549` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/documentos/{tipo}` | `upload_document` | `app/routes/web/postulantes.py:686` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/enviar-aprobacion` | `send_to_approval` | `app/routes/web/revision.py:576` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/ficha` | `send_ficha` | `app/routes/presupuesto.py:267` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/expedientes/{eid}/ficha/vista-previa` | `preview_ficha` | `app/routes/presupuesto.py:209` | [INFERIDO] require_roles(request, db, *permissions.EXPEDIENTE_VIEW_ROLES) | [INFERIDO] respuesta no determinada |
| GET `/expedientes/{eid}/formato-requerimiento` | `formato_requerimiento_pdf` | `app/routes/web/expediente.py:1211` | [INFERIDO] require_roles(         request, db,         *permissions.EXPEDIENTE_VIEW_ROLES,     ) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/orden` | `register_order` | `app/routes/web/orden.py:324` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/orden/reenviar` | `reenviar_orden_proveedor` | `app/routes/web/orden.py:691` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| GET `/expedientes/{eid}/orden/vista-previa` | `preview_order_pdf` | `app/routes/web/orden.py:266` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] respuesta no determinada |
| POST `/expedientes/{eid}/postulantes` | `register_candidate` | `app/routes/web/postulantes.py:57` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/postulantes/invitar-todos` | `invitar_todos_los_postulantes` | `app/routes/web/cotizaciones.py:527` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/postulantes/reenviar-todos` | `reenviar_invitacion_a_todos` | `app/routes/web/cotizaciones.py:457` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/postulantes/{pid}/analizar` | `analyze_participant` | `app/routes/web/evaluacion.py:584` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/postulantes/{pid}/cotizacion` | `save_quotation` | `app/routes/web/postulantes.py:1053` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/postulantes/{pid}/cv/eliminar` | `remove_candidate_cv` | `app/routes/web/postulantes.py:468` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/postulantes/{pid}/documentos` | `subir_documentos_postor` | `app/routes/web/postulantes.py:911` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |

[VERIFICADO] 22 rutas adicionales se encuentran en el inventario completo de la sección 08 (`docs/arquitectura/08_rutas.md:1`).

```mermaid
sequenceDiagram
    actor A as Actor
    participant UI as Pantalla
    participant API as Ruta HTTP
    participant DB as Persistencia/ERP
    A->>UI: Abre el paso
    UI->>API: Solicitud
    API->>DB: Consulta o cambio (si aplica)
    DB-->>API: Resultado
    API-->>UI: Respuesta o redirección
```

[NO DETERMINADO] La secuencia es un esquema de navegación, no una traza ejecutada. Consulte las secciones 09 (tablas), 11 (estados), 13 (correos), 14 (integraciones) y 15 (documentos) para los efectos conocidos (`docs/arquitectura/08_rutas.md:1`).

## e) Aprobación del expediente

[INFERIDO] El actor accede a una pantalla o enlace, ejecuta la acción del endpoint, el servidor aplica sus comprobaciones y persiste o consulta datos según la ruta; la respuesta dirige el paso siguiente. Fuentes de partida: `app/routes/web.py:1`, `app/services/flujos.py:1`. Los estados antes/después y tablas específicas deben contrastarse con cada función y con la sección 09.

| Paso/ruta observada | Función | Punto de código | Validación directa detectada | Respuesta detectada |
|---|---|---|---|---|
| POST `/admin/flujos/aprobacion-roles` | `configurar_aprobacion_roles` | `app/routes/admin.py:1124` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |
| GET `/aprobaciones` | `pending_approvals` | `app/routes/web/bandejas.py:282` | [INFERIDO] require_login | [INFERIDO] aprobaciones.html |
| POST `/expedientes/{eid}/decision-aprobacion` | `registrar_decision_aprobacion` | `app/routes/web/revision.py:842` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/enviar-aprobacion` | `send_to_approval` | `app/routes/web/revision.py:576` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| GET `/expedientes/{eid}/revision` | `vista_decision_aprobacion` | `app/routes/web/expediente.py:1322` | [INFERIDO] require_login | [INFERIDO] revision_aprobador.html |
| POST `/presupuesto/fichas/{fid}/aprobar` | `approve_ficha` | `app/routes/presupuesto.py:669` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |

```mermaid
sequenceDiagram
    actor A as Actor
    participant UI as Pantalla
    participant API as Ruta HTTP
    participant DB as Persistencia/ERP
    A->>UI: Abre el paso
    UI->>API: Solicitud
    API->>DB: Consulta o cambio (si aplica)
    DB-->>API: Resultado
    API-->>UI: Respuesta o redirección
```

[NO DETERMINADO] La secuencia es un esquema de navegación, no una traza ejecutada. Consulte las secciones 09 (tablas), 11 (estados), 13 (correos), 14 (integraciones) y 15 (documentos) para los efectos conocidos (`docs/arquitectura/08_rutas.md:1`).

## f) Cotizaciones e invitación

[INFERIDO] El actor accede a una pantalla o enlace, ejecuta la acción del endpoint, el servidor aplica sus comprobaciones y persiste o consulta datos según la ruta; la respuesta dirige el paso siguiente. Fuentes de partida: `app/routes/web.py:1`, `app/routes/portal.py:1`. Los estados antes/después y tablas específicas deben contrastarse con cada función y con la sección 09.

| Paso/ruta observada | Función | Punto de código | Validación directa detectada | Respuesta detectada |
|---|---|---|---|---|
| POST `/expedientes/{eid}/cotizaciones/cerrar` | `cerrar_recepcion_cotizaciones` | `app/routes/web/cotizaciones.py:386` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/cotizaciones/plazo` | `fijar_plazo_cotizacion` | `app/routes/web/cotizaciones.py:249` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/postulantes/invitar-todos` | `invitar_todos_los_postulantes` | `app/routes/web/cotizaciones.py:527` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/postulantes/reenviar-todos` | `reenviar_invitacion_a_todos` | `app/routes/web/cotizaciones.py:457` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/postulantes/{pid}/cotizacion` | `save_quotation` | `app/routes/web/postulantes.py:1053` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/postulantes/{pid}/invitar` | `invitar_postulante` | `app/routes/web/cotizaciones.py:420` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/postor/{token}/cotizacion` | `guardar_cotizacion` | `app/routes/portal.py:543` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/postor/{token}/enviar` | `enviar_cotizacion` | `app/routes/portal.py:680` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |

```mermaid
sequenceDiagram
    actor A as Actor
    participant UI as Pantalla
    participant API as Ruta HTTP
    participant DB as Persistencia/ERP
    A->>UI: Abre el paso
    UI->>API: Solicitud
    API->>DB: Consulta o cambio (si aplica)
    DB-->>API: Resultado
    API-->>UI: Respuesta o redirección
```

[NO DETERMINADO] La secuencia es un esquema de navegación, no una traza ejecutada. Consulte las secciones 09 (tablas), 11 (estados), 13 (correos), 14 (integraciones) y 15 (documentos) para los efectos conocidos (`docs/arquitectura/08_rutas.md:1`).

## g) Portal del proveedor/postor

[INFERIDO] El actor accede a una pantalla o enlace, ejecuta la acción del endpoint, el servidor aplica sus comprobaciones y persiste o consulta datos según la ruta; la respuesta dirige el paso siguiente. Fuentes de partida: `app/routes/portal.py:285`, `app/routes/portal.py:298`. Los estados antes/después y tablas específicas deben contrastarse con cada función y con la sección 09.

| Paso/ruta observada | Función | Punto de código | Validación directa detectada | Respuesta detectada |
|---|---|---|---|---|
| POST `/expedientes/{eid}/postulantes/{pid}/documentos` | `subir_documentos_postor` | `app/routes/web/postulantes.py:911` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| GET `/orden-proveedor/{token}` | `portal` | `app/routes/portal.py:284` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| POST `/orden-proveedor/{token}/codigo` | `enviar_codigo` | `app/routes/portal.py:298` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| POST `/orden-proveedor/{token}/devolver` | `devolver_orden_firmada` | `app/routes/portal.py:490` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/orden-proveedor/{token}/entrar` | `entrar` | `app/routes/portal.py:358` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/orden-proveedor/{token}/pdf` | `descargar_orden_para_firma` | `app/routes/portal.py:468` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/orden-proveedor/{token}/salir` | `salir` | `app/routes/portal.py:401` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/postor/{token}` | `portal` | `app/routes/portal.py:285` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| POST `/postor/{token}/codigo` | `enviar_codigo` | `app/routes/portal.py:299` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| POST `/postor/{token}/cotizacion` | `guardar_cotizacion` | `app/routes/portal.py:543` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/postor/{token}/documentos` | `subir_documentos` | `app/routes/portal.py:613` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/postor/{token}/documentos/{doc_id}` | `descargar_propio` | `app/routes/portal.py:440` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/postor/{token}/documentos/{doc_id}/eliminar` | `eliminar_documento` | `app/routes/portal.py:649` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/postor/{token}/entrar` | `entrar` | `app/routes/portal.py:359` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/postor/{token}/enviar` | `enviar_cotizacion` | `app/routes/portal.py:680` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/postor/{token}/orden/devolver` | `devolver_orden_firmada` | `app/routes/portal.py:491` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/postor/{token}/orden/pdf` | `descargar_orden_para_firma` | `app/routes/portal.py:469` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/postor/{token}/salir` | `salir` | `app/routes/portal.py:402` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/postor/{token}/tdr` | `descargar_tdr` | `app/routes/portal.py:414` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |

```mermaid
sequenceDiagram
    actor A as Actor
    participant UI as Pantalla
    participant API as Ruta HTTP
    participant DB as Persistencia/ERP
    A->>UI: Abre el paso
    UI->>API: Solicitud
    API->>DB: Consulta o cambio (si aplica)
    DB-->>API: Resultado
    API-->>UI: Respuesta o redirección
```

[NO DETERMINADO] La secuencia es un esquema de navegación, no una traza ejecutada. Consulte las secciones 09 (tablas), 11 (estados), 13 (correos), 14 (integraciones) y 15 (documentos) para los efectos conocidos (`docs/arquitectura/08_rutas.md:1`).

## h) Evaluación de proveedores

[INFERIDO] El actor accede a una pantalla o enlace, ejecuta la acción del endpoint, el servidor aplica sus comprobaciones y persiste o consulta datos según la ruta; la respuesta dirige el paso siguiente. Fuentes de partida: `app/routes/web.py:1`, `app/models.py:758`. Los estados antes/después y tablas específicas deben contrastarse con cada función y con la sección 09.

| Paso/ruta observada | Función | Punto de código | Validación directa detectada | Respuesta detectada |
|---|---|---|---|---|
| GET `/api/proveedores/ruc/{ruc}` | `lookup_ruc` | `app/routes/web/expediente.py:1567` | [INFERIDO] require_login | [INFERIDO] respuesta no determinada |
| GET `/directorio-proveedores` | `listado` | `app/routes/directorio_proveedores.py:52` | [INFERIDO] require_login | [INFERIDO] directorio_proveedores.html |
| GET `/directorio-proveedores/buscar` | `buscar` | `app/routes/directorio_proveedores.py:89` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| POST `/directorio-proveedores/guardar` | `guardar` | `app/routes/directorio_proveedores.py:126` | [INFERIDO] require_roles(request,db,permissions.ADMIN,permissions.ANALISTA) | [INFERIDO] proveedor_editor.html |
| GET `/directorio-proveedores/nuevo` | `nuevo` | `app/routes/directorio_proveedores.py:100` | [INFERIDO] require_roles(request,db,permissions.ADMIN,permissions.ANALISTA) | [INFERIDO] proveedor_editor.html |
| GET `/directorio-proveedores/{pid}/editar` | `editar` | `app/routes/directorio_proveedores.py:114` | [INFERIDO] require_roles(request,db,permissions.ADMIN,permissions.ANALISTA) | [INFERIDO] proveedor_editor.html |
| GET `/documentos-tecnicos/{tid}/proveedores` | `archivo_proveedores` | `app/routes/documentos_tecnicos.py:855` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/analizar` | `analyze_pending` | `app/routes/web/evaluacion.py:440` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/orden/reenviar` | `reenviar_orden_proveedor` | `app/routes/web/orden.py:691` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/postulantes/{pid}/analizar` | `analyze_participant` | `app/routes/web/evaluacion.py:584` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/seleccion-proveedor` | `select_provider` | `app/routes/web/revision.py:1084` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| GET `/firmaperu/proveedores/documento/{token}` | `documento` | `app/routes/firma_proveedores_tdr.py:119` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| POST `/firmaperu/proveedores/param` | `parametros` | `app/routes/firma_proveedores_tdr.py:91` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| GET `/firmaperu/proveedores/sello/{token}.png` | `sello` | `app/routes/firma_proveedores_tdr.py:128` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/firmaperu/proveedores/subir/{token}` | `subir` | `app/routes/firma_proveedores_tdr.py:138` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| GET `/firmas/proveedores/{tid}/estado` | `estado` | `app/routes/firma_proveedores_tdr.py:82` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| POST `/firmas/proveedores/{tid}/iniciar` | `iniciar` | `app/routes/firma_proveedores_tdr.py:62` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| GET `/orden-proveedor/{token}` | `portal` | `app/routes/portal.py:284` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| POST `/orden-proveedor/{token}/codigo` | `enviar_codigo` | `app/routes/portal.py:298` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| POST `/orden-proveedor/{token}/devolver` | `devolver_orden_firmada` | `app/routes/portal.py:490` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/orden-proveedor/{token}/entrar` | `entrar` | `app/routes/portal.py:358` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/orden-proveedor/{token}/pdf` | `descargar_orden_para_firma` | `app/routes/portal.py:468` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/orden-proveedor/{token}/salir` | `salir` | `app/routes/portal.py:401` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |

```mermaid
sequenceDiagram
    actor A as Actor
    participant UI as Pantalla
    participant API as Ruta HTTP
    participant DB as Persistencia/ERP
    A->>UI: Abre el paso
    UI->>API: Solicitud
    API->>DB: Consulta o cambio (si aplica)
    DB-->>API: Resultado
    API-->>UI: Respuesta o redirección
```

[NO DETERMINADO] La secuencia es un esquema de navegación, no una traza ejecutada. Consulte las secciones 09 (tablas), 11 (estados), 13 (correos), 14 (integraciones) y 15 (documentos) para los efectos conocidos (`docs/arquitectura/08_rutas.md:1`).

## i) Orden: registro, firma y devolución

[INFERIDO] El actor accede a una pantalla o enlace, ejecuta la acción del endpoint, el servidor aplica sus comprobaciones y persiste o consulta datos según la ruta; la respuesta dirige el paso siguiente. Fuentes de partida: `app/routes/firma_orden.py:1`, `app/models.py:990`. Los estados antes/después y tablas específicas deben contrastarse con cada función y con la sección 09.

| Paso/ruta observada | Función | Punto de código | Validación directa detectada | Respuesta detectada |
|---|---|---|---|---|
| POST `/expedientes/{eid}/cerrar` | `close_expediente` | `app/routes/web/orden.py:746` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/confirmar-culminacion` | `confirmar_culminacion` | `app/routes/web/orden.py:603` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/orden` | `register_order` | `app/routes/web/orden.py:324` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| POST `/expedientes/{eid}/orden/reenviar` | `reenviar_orden_proveedor` | `app/routes/web/orden.py:691` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] JSON/archivo/redirección según código |
| GET `/expedientes/{eid}/orden/vista-previa` | `preview_order_pdf` | `app/routes/web/orden.py:266` | [INFERIDO] require_roles(request, db, permissions.ANALISTA) | [INFERIDO] respuesta no determinada |
| GET `/firmaperu/orden/documento/{token}` | `documento` | `app/routes/firma_orden.py:372` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| POST `/firmaperu/orden/param` | `param` | `app/routes/firma_orden.py:356` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| GET `/firmaperu/orden/sello.png` | `sello` | `app/routes/firma_orden.py:394` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/firmaperu/orden/sello/{token}.png` | `sello_firmante` | `app/routes/firma_orden.py:401` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/firmaperu/orden/subir/{token}` | `subir` | `app/routes/firma_orden.py:414` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| GET `/firmas` | `bandeja` | `app/routes/firma_orden.py:108` | [INFERIDO] require_roles(request, db, *ROLES_FIRMA) | [INFERIDO] firmas.html |
| GET `/firmas/estado/{paso_id}` | `estado_firma` | `app/routes/firma_orden.py:277` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| GET `/firmas/expedientes/{eid}/documentos/{tipo}` | `ver_documento_expediente` | `app/routes/firma_orden.py:190` | [INFERIDO] require_roles(request, db, *ROLES_VER) | [INFERIDO] respuesta no determinada |
| POST `/firmas/fichas/{fid}/iniciar` | `iniciar_ficha` | `app/routes/firma_orden.py:246` | [INFERIDO] require_roles(request, db, *ROLES_FIRMA) | [INFERIDO] JSON/archivo/redirección según código |
| GET `/firmas/fichas/{fid}/pdf` | `ver_pdf_ficha` | `app/routes/firma_orden.py:223` | [INFERIDO] require_roles(request, db, *ROLES_VER) | [INFERIDO] respuesta no determinada |
| GET `/firmas/ordenes/{oid}/documentos/{tipo}` | `ver_documento_orden` | `app/routes/firma_orden.py:183` | [INFERIDO] require_roles(request, db, *ROLES_VER) | [INFERIDO] respuesta no determinada |
| POST `/firmas/ordenes/{oid}/iniciar` | `iniciar_orden` | `app/routes/firma_orden.py:239` | [INFERIDO] require_roles(request, db, *ROLES_FIRMA) | [INFERIDO] respuesta no determinada |
| GET `/firmas/ordenes/{oid}/pdf` | `ver_pdf` | `app/routes/firma_orden.py:211` | [INFERIDO] require_roles(request, db, *ROLES_VER) | [INFERIDO] respuesta no determinada |
| POST `/firmas/tdr/{tid}/iniciar` | `iniciar_tdr` | `app/routes/firma_orden.py:262` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| GET `/mi-sello` | `mi_sello` | `app/routes/firma_orden.py:675` | [INFERIDO] require_login | [INFERIDO] mi_sello.html |
| POST `/mi-sello` | `guardar_mi_sello` | `app/routes/firma_orden.py:725` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| GET `/mi-sello/estampa.png` | `mi_sello_estampa` | `app/routes/firma_orden.py:708` | [INFERIDO] require_login | [INFERIDO] respuesta no determinada |
| GET `/mi-sello/imagen` | `mi_sello_imagen` | `app/routes/firma_orden.py:699` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| GET `/orden-proveedor/{token}` | `portal` | `app/routes/portal.py:284` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| POST `/orden-proveedor/{token}/codigo` | `enviar_codigo` | `app/routes/portal.py:298` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| POST `/orden-proveedor/{token}/devolver` | `devolver_orden_firmada` | `app/routes/portal.py:490` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/orden-proveedor/{token}/entrar` | `entrar` | `app/routes/portal.py:358` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/orden-proveedor/{token}/pdf` | `descargar_orden_para_firma` | `app/routes/portal.py:468` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/orden-proveedor/{token}/salir` | `salir` | `app/routes/portal.py:401` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/postor/{token}/orden/devolver` | `devolver_orden_firmada` | `app/routes/portal.py:491` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/postor/{token}/orden/pdf` | `descargar_orden_para_firma` | `app/routes/portal.py:469` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/refirma/orden/documento/{token}` | `documento` | `app/routes/firma_orden.py:373` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| POST `/refirma/orden/subir/{token}` | `subir` | `app/routes/firma_orden.py:415` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |

```mermaid
sequenceDiagram
    actor A as Actor
    participant UI as Pantalla
    participant API as Ruta HTTP
    participant DB as Persistencia/ERP
    A->>UI: Abre el paso
    UI->>API: Solicitud
    API->>DB: Consulta o cambio (si aplica)
    DB-->>API: Resultado
    API-->>UI: Respuesta o redirección
```

[NO DETERMINADO] La secuencia es un esquema de navegación, no una traza ejecutada. Consulte las secciones 09 (tablas), 11 (estados), 13 (correos), 14 (integraciones) y 15 (documentos) para los efectos conocidos (`docs/arquitectura/08_rutas.md:1`).

## j) CMN

[INFERIDO] El actor accede a una pantalla o enlace, ejecuta la acción del endpoint, el servidor aplica sus comprobaciones y persiste o consulta datos según la ruta; la respuesta dirige el paso siguiente. Fuentes de partida: `app/routes/cmn.py:1`, `app/main.py:283`. Los estados antes/después y tablas específicas deben contrastarse con cada función y con la sección 09.

| Paso/ruta observada | Función | Punto de código | Validación directa detectada | Respuesta detectada |
|---|---|---|---|---|
| GET `/cmn` | `ver` | `app/routes/cmn.py:146` | [INFERIDO] require_login | [INFERIDO] cmn.html |
| POST `/cmn/analizar` | `analizar` | `app/routes/cmn.py:184` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/cmn/cancelar` | `cancelar` | `app/routes/cmn.py:367` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| POST `/cmn/confirmar` | `confirmar` | `app/routes/cmn.py:242` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/cmn/descargar` | `descargar` | `app/routes/cmn.py:420` | [INFERIDO] require_login | [INFERIDO] JSON/archivo/redirección según código |
| POST `/cmn/eliminar` | `eliminar` | `app/routes/cmn.py:439` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/cmn/plantilla` | `plantilla` | `app/routes/cmn.py:376` | [INFERIDO] require_login | [INFERIDO] respuesta no determinada |

```mermaid
sequenceDiagram
    actor A as Actor
    participant UI as Pantalla
    participant API as Ruta HTTP
    participant DB as Persistencia/ERP
    A->>UI: Abre el paso
    UI->>API: Solicitud
    API->>DB: Consulta o cambio (si aplica)
    DB-->>API: Resultado
    API-->>UI: Respuesta o redirección
```

[NO DETERMINADO] La secuencia es un esquema de navegación, no una traza ejecutada. Consulte las secciones 09 (tablas), 11 (estados), 13 (correos), 14 (integraciones) y 15 (documentos) para los efectos conocidos (`docs/arquitectura/08_rutas.md:1`).

## k) Mi trabajo

[INFERIDO] El actor accede a una pantalla o enlace, ejecuta la acción del endpoint, el servidor aplica sus comprobaciones y persiste o consulta datos según la ruta; la respuesta dirige el paso siguiente. Fuentes de partida: `app/routes/web.py:1`, `app/permissions.py:127`. Los estados antes/después y tablas específicas deben contrastarse con cada función y con la sección 09.

| Paso/ruta observada | Función | Punto de código | Validación directa detectada | Respuesta detectada |
|---|---|---|---|---|
| GET `/aprobaciones` | `pending_approvals` | `app/routes/web/bandejas.py:282` | [INFERIDO] require_login | [INFERIDO] aprobaciones.html |
| GET `/auditoria` | `audit` | `app/routes/web/bandejas.py:476` | [INFERIDO] require_roles(request, db, permissions.ADMIN) | [INFERIDO] auditoria.html |
| GET `/configuracion` | `config` | `app/routes/web/bandejas.py:585` | [INFERIDO] require_roles(request, db, permissions.ADMIN) | [INFERIDO] configuracion.html |
| GET `/firmas` | `bandeja` | `app/routes/firma_orden.py:108` | [INFERIDO] require_roles(request, db, *ROLES_FIRMA) | [INFERIDO] firmas.html |
| GET `/mis-expedientes` | `my_expedientes` | `app/routes/web/bandejas.py:112` | [INFERIDO] require_login | [INFERIDO] mis_expedientes.html |
| GET `/presupuesto` | `bandeja` | `app/routes/presupuesto.py:401` | [INFERIDO] require_roles(request, db, flujos.rol_revision_ficha(db) | [INFERIDO] presupuesto.html |

```mermaid
sequenceDiagram
    actor A as Actor
    participant UI as Pantalla
    participant API as Ruta HTTP
    participant DB as Persistencia/ERP
    A->>UI: Abre el paso
    UI->>API: Solicitud
    API->>DB: Consulta o cambio (si aplica)
    DB-->>API: Resultado
    API-->>UI: Respuesta o redirección
```

[NO DETERMINADO] La secuencia es un esquema de navegación, no una traza ejecutada. Consulte las secciones 09 (tablas), 11 (estados), 13 (correos), 14 (integraciones) y 15 (documentos) para los efectos conocidos (`docs/arquitectura/08_rutas.md:1`).

## l) Alertas y notificaciones

[INFERIDO] El actor accede a una pantalla o enlace, ejecuta la acción del endpoint, el servidor aplica sus comprobaciones y persiste o consulta datos según la ruta; la respuesta dirige el paso siguiente. Fuentes de partida: `app/routes/notificaciones.py:1`, `app/services/alertas.py:107`. Los estados antes/después y tablas específicas deben contrastarse con cada función y con la sección 09.

| Paso/ruta observada | Función | Punto de código | Validación directa detectada | Respuesta detectada |
|---|---|---|---|---|
| GET `/notificaciones` | `listado` | `app/routes/notificaciones.py:231` | [INFERIDO] no identificado | [INFERIDO] notificaciones.html |
| GET `/notificaciones/contador` | `contador` | `app/routes/notificaciones.py:108` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/notificaciones/eventos` | `eventos` | `app/routes/notificaciones.py:147` | [INFERIDO] no identificado | [INFERIDO] respuesta no determinada |
| POST `/notificaciones/marcar-todas` | `marcar_todas` | `app/routes/notificaciones.py:309` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/notificaciones/recientes` | `recientes` | `app/routes/notificaciones.py:208` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/notificaciones/{nid}/abrir` | `abrir` | `app/routes/notificaciones.py:288` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/sesion/renovar` | `renovar_sesion` | `app/routes/notificaciones.py:340` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |

```mermaid
sequenceDiagram
    actor A as Actor
    participant UI as Pantalla
    participant API as Ruta HTTP
    participant DB as Persistencia/ERP
    A->>UI: Abre el paso
    UI->>API: Solicitud
    API->>DB: Consulta o cambio (si aplica)
    DB-->>API: Resultado
    API-->>UI: Respuesta o redirección
```

[NO DETERMINADO] La secuencia es un esquema de navegación, no una traza ejecutada. Consulte las secciones 09 (tablas), 11 (estados), 13 (correos), 14 (integraciones) y 15 (documentos) para los efectos conocidos (`docs/arquitectura/08_rutas.md:1`).

## m) Reportes, auditoría y exportaciones

[INFERIDO] El actor accede a una pantalla o enlace, ejecuta la acción del endpoint, el servidor aplica sus comprobaciones y persiste o consulta datos según la ruta; la respuesta dirige el paso siguiente. Fuentes de partida: `app/routes/exportar.py:1`, `app/models.py:487`. Los estados antes/después y tablas específicas deben contrastarse con cada función y con la sección 09.

| Paso/ruta observada | Función | Punto de código | Validación directa detectada | Respuesta detectada |
|---|---|---|---|---|
| GET `/auditoria` | `audit` | `app/routes/web/bandejas.py:476` | [INFERIDO] require_roles(request, db, permissions.ADMIN) | [INFERIDO] auditoria.html |
| GET `/exportar/auditoria.xlsx` | `exportar_auditoria` | `app/routes/exportar.py:388` | [INFERIDO] require_roles(request, db, permissions.ADMIN) | [INFERIDO] JSON/archivo/redirección según código |
| GET `/exportar/expedientes.xlsx` | `exportar_expedientes` | `app/routes/exportar.py:194` | [INFERIDO] require_roles(         request, db,         *permissions.EXPEDIENTE_VIEW_ROLES,     ) | [INFERIDO] JSON/archivo/redirección según código |
| GET `/exportar/requerimientos.xlsx` | `exportar_requerimientos` | `app/routes/exportar.py:282` | [INFERIDO] require_roles(         request, db,         permissions.ADMIN, permissions.ANALISTA,         permissions.GEREN | [INFERIDO] JSON/archivo/redirección según código |

```mermaid
sequenceDiagram
    actor A as Actor
    participant UI as Pantalla
    participant API as Ruta HTTP
    participant DB as Persistencia/ERP
    A->>UI: Abre el paso
    UI->>API: Solicitud
    API->>DB: Consulta o cambio (si aplica)
    DB-->>API: Resultado
    API-->>UI: Respuesta o redirección
```

[NO DETERMINADO] La secuencia es un esquema de navegación, no una traza ejecutada. Consulte las secciones 09 (tablas), 11 (estados), 13 (correos), 14 (integraciones) y 15 (documentos) para los efectos conocidos (`docs/arquitectura/08_rutas.md:1`).

## n) Administración

[INFERIDO] El actor accede a una pantalla o enlace, ejecuta la acción del endpoint, el servidor aplica sus comprobaciones y persiste o consulta datos según la ruta; la respuesta dirige el paso siguiente. Fuentes de partida: `app/routes/admin.py:631`, `app/routes/admin.py:1059`. Los estados antes/después y tablas específicas deben contrastarse con cada función y con la sección 09.

| Paso/ruta observada | Función | Punto de código | Validación directa detectada | Respuesta detectada |
|---|---|---|---|---|
| GET `/admin` | `admin_home` | `app/routes/admin.py:245` | [INFERIDO] no identificado | [INFERIDO] JSON/archivo/redirección según código |
| GET `/admin/asignaciones` | `assignments` | `app/routes/admin.py:250` | [INFERIDO] require_admin | [INFERIDO] admin/asignaciones.html |
| GET `/admin/directorio` | `search_directory_users` | `app/routes/admin.py:663` | [INFERIDO] require_admin | [INFERIDO] respuesta no determinada |
| POST `/admin/expedientes/{eid}/asignar` | `assign_analyst` | `app/routes/admin.py:472` | [INFERIDO] require_admin | [INFERIDO] respuesta no determinada |
| POST `/admin/expedientes/{eid}/retirar-analista` | `remove_analyst` | `app/routes/admin.py:567` | [INFERIDO] require_admin | [INFERIDO] respuesta no determinada |
| GET `/admin/flujos` | `approval_flows` | `app/routes/admin.py:1059` | [INFERIDO] require_admin | [INFERIDO] admin/flujos.html |
| POST `/admin/flujos/aprobacion-roles` | `configurar_aprobacion_roles` | `app/routes/admin.py:1124` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |
| POST `/admin/flujos/cargo/{rol}` | `signing_role_title` | `app/routes/admin.py:1270` | [INFERIDO] require_admin | [INFERIDO] respuesta no determinada |
| POST `/admin/flujos/paso/{pid}/mover` | `approval_flow_move` | `app/routes/admin.py:1362` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |
| POST `/admin/flujos/paso/{pid}/quitar` | `approval_flow_remove` | `app/routes/admin.py:1335` | [INFERIDO] require_admin | [INFERIDO] respuesta no determinada |
| POST `/admin/flujos/revision-ficha` | `configurar_revision_ficha` | `app/routes/admin.py:1097` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |
| POST `/admin/flujos/rutas-firma` | `configurar_rutas_firma` | `app/routes/admin.py:1227` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |
| POST `/admin/flujos/rutas-revision` | `configurar_rutas_revision` | `app/routes/admin.py:1163` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |
| POST `/admin/flujos/sincronizar` | `sync_microsoft_365` | `app/routes/admin.py:1280` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |
| POST `/admin/flujos/{flujo}/agregar` | `approval_flow_add` | `app/routes/admin.py:1294` | [INFERIDO] require_admin | [INFERIDO] respuesta no determinada |
| POST `/admin/tdr-eett/{tid}/asignar-analista` | `asignar_analista_tdr` | `app/routes/admin.py:421` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |
| POST `/admin/tdr-eett/{tid}/desvincular-expediente` | `desvincular_tdr_expediente` | `app/routes/admin.py:167` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |
| GET `/admin/usuarios` | `users` | `app/routes/admin.py:631` | [INFERIDO] require_admin | [INFERIDO] admin/usuarios.html |
| POST `/admin/usuarios` | `create_user` | `app/routes/admin.py:736` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |
| POST `/admin/usuarios/{uid}/estado` | `update_user_status` | `app/routes/admin.py:940` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |
| POST `/admin/usuarios/{uid}/rol` | `update_role` | `app/routes/admin.py:832` | [INFERIDO] require_admin | [INFERIDO] JSON/archivo/redirección según código |

```mermaid
sequenceDiagram
    actor A as Actor
    participant UI as Pantalla
    participant API as Ruta HTTP
    participant DB as Persistencia/ERP
    A->>UI: Abre el paso
    UI->>API: Solicitud
    API->>DB: Consulta o cambio (si aplica)
    DB-->>API: Resultado
    API-->>UI: Respuesta o redirección
```

[NO DETERMINADO] La secuencia es un esquema de navegación, no una traza ejecutada. Consulte las secciones 09 (tablas), 11 (estados), 13 (correos), 14 (integraciones) y 15 (documentos) para los efectos conocidos (`docs/arquitectura/08_rutas.md:1`).

## o) PWA y otros procesos

[INFERIDO] El actor accede a una pantalla o enlace, ejecuta la acción del endpoint, el servidor aplica sus comprobaciones y persiste o consulta datos según la ruta; la respuesta dirige el paso siguiente. Fuentes de partida: `app/main.py:250`, `app/static/service-worker.js:1`. Los estados antes/después y tablas específicas deben contrastarse con cada función y con la sección 09.

| Paso/ruta observada | Función | Punto de código | Validación directa detectada | Respuesta detectada |
|---|---|---|---|---|
| GET `/ayuda` | `ayuda` | `app/routes/ayuda.py:44` | [INFERIDO] no identificado | [INFERIDO] ayuda.html |
| GET `/configuracion` | `config` | `app/routes/web/bandejas.py:585` | [INFERIDO] require_roles(request, db, permissions.ADMIN) | [INFERIDO] configuracion.html |

```mermaid
sequenceDiagram
    actor A as Actor
    participant UI as Pantalla
    participant API as Ruta HTTP
    participant DB as Persistencia/ERP
    A->>UI: Abre el paso
    UI->>API: Solicitud
    API->>DB: Consulta o cambio (si aplica)
    DB-->>API: Resultado
    API-->>UI: Respuesta o redirección
```

[NO DETERMINADO] La secuencia es un esquema de navegación, no una traza ejecutada. Consulte las secciones 09 (tablas), 11 (estados), 13 (correos), 14 (integraciones) y 15 (documentos) para los efectos conocidos (`docs/arquitectura/08_rutas.md:1`).


## Cruce de efectos directos por endpoint

**[VERIFICADO]** Este cruce inspecciona el cuerpo directo de cada función HTTP: modelos nombrados, llamadas de autorización, operaciones de sesión SQLAlchemy, integraciones y generación de documentos. **[INFERIDO]** Una llamada a helper puede producir más efectos que no aparecen aquí; una referencia a un modelo no garantiza escritura. Las expresiones se muestran por nombre, sin datos personales ni valores (`app/main.py:280-303`, `app/models.py:19-1456`).

| Ruta y actor deducido | Modelos referidos | Validación directa | Operación de BD | Integración directa | Documento directo | Evidencia |
|---|---|---|---|---|---|---|
| `GET /service-worker.js` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `FileResponse` | `app/main.py:250` |
| `GET /api/health` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/main.py:637` |
| `POST /tdr-eett/{tid}/desvincular-expediente` / [INFERIDO] usuario interno o API | `Documento`, `Expediente`, `HistorialEstado`, `TdrFirmado` | `require_admin`, `HTTPException` | `add`, `commit`, `execute` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:167` |
| `GET ` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:245` |
| `GET /asignaciones` / [INFERIDO] usuario interno o API | `Expediente`, `TdrFirmado`, `Usuario`, `UsuarioRol` | `require_admin` | `execute` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:250` |
| `POST /tdr-eett/{tid}/asignar-analista` / [INFERIDO] usuario interno o API | `Notificacion`, `TdrFirmado`, `TdrFirmadoRevision`, `Usuario` | `require_admin`, `HTTPException` | `add`, `commit`, `execute` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:421` |
| `POST /expedientes/{eid}/asignar` / [INFERIDO] usuario interno o API | `Expediente`, `HistorialEstado`, `Usuario` | `require_admin`, `HTTPException` | `add`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:472` |
| `POST /expedientes/{eid}/retirar-analista` / [INFERIDO] usuario interno o API | `Expediente`, `HistorialEstado` | `require_admin`, `HTTPException` | `add`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:567` |
| `GET /usuarios` / [INFERIDO] usuario interno o API | `Rol`, `Usuario`, `UsuarioRol` | `require_admin` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:631` |
| `GET /directorio` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_admin`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:663` |
| `POST /usuarios` / [INFERIDO] usuario interno o API | `Rol`, `Usuario`, `UsuarioRol` | `require_admin`, `HTTPException` | `add`, `commit`, `flush` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:736` |
| `POST /usuarios/{uid}/rol` / [INFERIDO] usuario interno o API | `ConfiguracionAprobacionPaso`, `ConfiguracionFirmaPaso`, `Rol`, `Usuario` | `require_admin`, `HTTPException` | `add`, `commit`, `flush` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:832` |
| `POST /usuarios/{uid}/estado` / [INFERIDO] usuario interno o API | `Usuario` | `require_admin`, `HTTPException` | `add`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:940` |
| `GET /flujos` / [INFERIDO] usuario interno o API | `Expediente`, `FichaPresupuestal`, `Rol`, `TdrFirmado` | `require_admin` | `execute` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:1059` |
| `POST /flujos/revision-ficha` / [INFERIDO] usuario interno o API | `ConfiguracionRevisionPaso`, `Rol`, `Usuario`, `UsuarioRol` | `require_admin` | `add`, `delete`, `commit`, `flush` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:1097` |
| `POST /flujos/aprobacion-roles` / [INFERIDO] usuario interno o API | `ConfiguracionAprobacionPaso`, `Rol`, `Usuario`, `UsuarioRol` | `require_admin` | `add`, `delete`, `commit`, `flush` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:1124` |
| `POST /flujos/rutas-revision` / [INFERIDO] usuario interno o API | `ConfiguracionRevisionPaso`, `Rol` | `require_admin` | `add`, `delete`, `commit`, `flush` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:1163` |
| `POST /flujos/rutas-firma` / [INFERIDO] usuario interno o API | `ConfiguracionFirmaPaso`, `FichaPresupuestal`, `Rol` | `require_admin` | `add`, `delete`, `commit`, `flush` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:1227` |
| `POST /flujos/cargo/{rol}` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_admin`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:1270` |
| `POST /flujos/sincronizar` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_admin` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:1280` |
| `POST /flujos/{flujo}/agregar` / [INFERIDO] usuario interno o API | `AprobadorFlujo`, `Usuario` | `require_admin`, `HTTPException` | `add`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:1294` |
| `POST /flujos/paso/{pid}/quitar` / [INFERIDO] usuario interno o API | `AprobadorFlujo` | `require_admin`, `HTTPException` | `add`, `delete`, `commit`, `flush` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:1335` |
| `POST /flujos/paso/{pid}/mover` / [INFERIDO] usuario interno o API | `AprobadorFlujo` | `require_admin`, `HTTPException` | `add`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/admin.py:1362` |
| `GET /login` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/auth.py:150` |
| `GET /callback` / [INFERIDO] usuario interno o API | `Usuario`, `UsuarioRol` | [NO DETERMINADO] | `add`, `commit`, `flush` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/auth.py:196` |
| `GET /logout` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/auth.py:385` |
| `GET /me` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/auth.py:408` |
| `GET /foto` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/auth.py:429` |
| `GET /ayuda` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/ayuda.py:44` |
| `GET /cmn` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/cmn.py:146` |
| `POST /cmn/analizar` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/cmn.py:184` |
| `POST /cmn/confirmar` / [INFERIDO] usuario interno o API | `Auditoria`, `CuadroNecesidades`, `CuadroNecesidadesItem` | [NO DETERMINADO] | `add`, `delete`, `commit`, `flush` | [NO DETERMINADO] | `save_excel` | `app/routes/cmn.py:242` |
| `POST /cmn/cancelar` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/cmn.py:367` |
| `GET /cmn/plantilla` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/cmn.py:376` |
| `GET /cmn/descargar` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | `FileResponse` | `app/routes/cmn.py:420` |
| `POST /cmn/eliminar` / [INFERIDO] usuario interno o API | `Auditoria` | [NO DETERMINADO] | `add`, `delete`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/cmn.py:439` |
| `GET /directorio-proveedores` / [INFERIDO] usuario interno o API | `Expediente`, `OrdenExpediente`, `Proveedor` | `require_login` | `execute` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/directorio_proveedores.py:52` |
| `GET /directorio-proveedores/buscar` / [INFERIDO] usuario interno o API | `Proveedor` | `require_login` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/directorio_proveedores.py:89` |
| `GET /directorio-proveedores/nuevo` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_roles` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/directorio_proveedores.py:100` |
| `GET /directorio-proveedores/{pid}/editar` / [INFERIDO] usuario interno o API | `Proveedor` | `require_roles`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/directorio_proveedores.py:114` |
| `POST /directorio-proveedores/guardar` / [INFERIDO] usuario interno o API | `Auditoria`, `Proveedor` | `require_roles`, `HTTPException` | `add`, `commit`, `execute`, `flush` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/directorio_proveedores.py:126` |
| `GET /tdr-eett/plantilla/{tipo}/vista-previa` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/documentos_tecnicos.py:37` |
| `GET /documentos-tecnicos/nuevo` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/documentos_tecnicos.py:231` |
| `GET /documentos-tecnicos/{tid}/editar` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/documentos_tecnicos.py:244` |
| `POST /documentos-tecnicos/ia/completar` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/documentos_tecnicos.py:253` |
| `POST /documentos-tecnicos/guardar` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/documentos_tecnicos.py:278` |
| `GET /documentos-tecnicos/{tid}` / [INFERIDO] usuario interno o API | `Auditoria`, `TdrAviso` | `require_login` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/documentos_tecnicos.py:452` |
| `GET /tdr-eett/{tid}/documentos-posteriores` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/documentos_tecnicos.py:520` |
| `POST /tdr-eett/{tid}/documentos-posteriores` / [INFERIDO] usuario interno o API | `Documento`, `Expediente`, `TdrFirmado`, `TdrFirmadoRevision` | `require_login`, `HTTPException` | `add`, `commit`, `execute` | [NO DETERMINADO] | `save_pdf_bytes` | `app/routes/documentos_tecnicos.py:535` |
| `GET /documentos-tecnicos/{tid}/vista-previa` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/documentos_tecnicos.py:684` |
| `POST /tdr-eett/editor/descargar/{formato}` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | `pt.generar_docx` | `app/routes/documentos_tecnicos.py:703` |
| `POST /documentos-tecnicos/{tid}/revisar` / [INFERIDO] usuario interno o API | `TdrFirmadoRevision` | `require_roles`, `HTTPException` | `add`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/documentos_tecnicos.py:741` |
| `POST /documentos-tecnicos/{tid}/ampliar` / [INFERIDO] usuario interno o API | `TdrFirmadoRevision` | `require_roles`, `HTTPException` | `add`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/documentos_tecnicos.py:789` |
| `POST /documentos-tecnicos/{tid}/reintentar-avisos` / [INFERIDO] usuario interno o API | `TdrAviso` | `require_roles` | `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/documentos_tecnicos.py:814` |
| `GET /documentos-tecnicos/{tid}/word` / [INFERIDO] usuario interno o API | `TdrDatosVersion` | `require_login`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | `FileResponse`, `pt.generar_docx` | `app/routes/documentos_tecnicos.py:826` |
| `GET /documentos-tecnicos/{tid}/proveedores` / [INFERIDO] usuario interno o API | `TdrDatosVersion` | `require_login`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | `FileResponse` | `app/routes/documentos_tecnicos.py:855` |
| `GET /expedientes.xlsx` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_roles`, `_sin_sesion` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/exportar.py:194` |
| `GET /requerimientos.xlsx` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_roles`, `HTTPException`, `_sin_sesion` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/exportar.py:282` |
| `GET /auditoria.xlsx` / [INFERIDO] usuario interno o API | `Auditoria`, `Expediente` | `require_roles`, `_sin_sesion` | `execute` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/exportar.py:388` |
| `GET /firmas` / [INFERIDO] usuario interno o API | `FichaPresupuestal`, `FirmaOrden`, `OrdenExpediente`, `SeleccionProveedor` | `require_roles` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_orden.py:108` |
| `GET /firmas/ordenes/{oid}/documentos/{tipo}` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_roles` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_orden.py:183` |
| `GET /firmas/expedientes/{eid}/documentos/{tipo}` / [INFERIDO] usuario interno o API | `Expediente` | `require_roles`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_orden.py:190` |
| `GET /firmas/ordenes/{oid}/pdf` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_roles`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_orden.py:211` |
| `GET /firmas/fichas/{fid}/pdf` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_roles`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_orden.py:223` |
| `POST /firmas/ordenes/{oid}/iniciar` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_roles` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_orden.py:239` |
| `POST /firmas/fichas/{fid}/iniciar` / [INFERIDO] usuario interno o API | `SeleccionProveedor` | `require_roles` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_orden.py:246` |
| `POST /firmas/tdr/{tid}/iniciar` / [INFERIDO] usuario interno o API | `TdrFirmado` | `require_login`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_orden.py:262` |
| `GET /firmas/estado/{paso_id}` / [INFERIDO] usuario interno o API | `FirmaOrden` | `require_login`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_orden.py:277` |
| `POST /firmaperu/orden/param` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_orden.py:356` |
| `GET /firmaperu/orden/documento/{token}` / [INFERIDO] usuario interno o API | `SeleccionProveedor` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_orden.py:372` |
| `GET /refirma/orden/documento/{token}` / [INFERIDO] usuario interno o API | `SeleccionProveedor` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_orden.py:373` |
| `GET /firmaperu/orden/sello.png` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | `FileResponse` | `app/routes/firma_orden.py:394` |
| `GET /firmaperu/orden/sello/{token}.png` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | `FileResponse` | `app/routes/firma_orden.py:401` |
| `POST /firmaperu/orden/subir/{token}` / [INFERIDO] usuario interno o API | `SeleccionProveedor`, `Usuario` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_orden.py:414` |
| `POST /refirma/orden/subir/{token}` / [INFERIDO] usuario interno o API | `SeleccionProveedor`, `Usuario` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_orden.py:415` |
| `GET /mi-sello` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_orden.py:675` |
| `GET /mi-sello/imagen` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | `FileResponse` | `app/routes/firma_orden.py:699` |
| `GET /mi-sello/estampa.png` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_orden.py:708` |
| `POST /mi-sello` / [INFERIDO] usuario interno o API | `Auditoria`, `SelloFirma` | `require_login` | `add`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_orden.py:725` |
| `POST /firmas/proveedores/{tid}/iniciar` / [INFERIDO] usuario interno o API | `TdrFirmado` | `require_login` | `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_proveedores_tdr.py:62` |
| `GET /firmas/proveedores/{tid}/estado` / [INFERIDO] usuario interno o API | `TdrFirmado` | `require_login`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_proveedores_tdr.py:82` |
| `POST /firmaperu/proveedores/param` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `(cfg().firmaperu_firma_nivel or 'B').upper`, `fo.token_firmaperu` | [NO DETERMINADO] | `app/routes/firma_proveedores_tdr.py:91` |
| `GET /firmaperu/proveedores/documento/{token}` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/firma_proveedores_tdr.py:119` |
| `GET /firmaperu/proveedores/sello/{token}.png` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `FileResponse` | `app/routes/firma_proveedores_tdr.py:128` |
| `POST /firmaperu/proveedores/subir/{token}` / [INFERIDO] usuario interno o API | `Auditoria`, `Expediente`, `TdrFirmado`, `TdrFirmadoRevision` | [NO DETERMINADO] | `add`, `commit`, `execute` | [NO DETERMINADO] | `save_pdf_bytes` | `app/routes/firma_proveedores_tdr.py:138` |
| `GET /notificaciones/contador` / [INFERIDO] usuario interno o API | `Notificacion` | `_sin_sesion` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/notificaciones.py:108` |
| `GET /notificaciones/eventos` / [INFERIDO] usuario interno o API | `Notificacion` | `_sin_sesion` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/notificaciones.py:147` |
| `GET /notificaciones/recientes` / [INFERIDO] usuario interno o API | `Notificacion` | `_sin_sesion` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/notificaciones.py:208` |
| `GET /notificaciones` / [INFERIDO] usuario interno o API | `Notificacion` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/notificaciones.py:231` |
| `GET /notificaciones/{nid}/abrir` / [INFERIDO] usuario interno o API | `Notificacion` | [NO DETERMINADO] | `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/notificaciones.py:288` |
| `POST /notificaciones/marcar-todas` / [INFERIDO] usuario interno o API | `Notificacion` | `_sin_sesion` | `commit`, `execute` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/notificaciones.py:309` |
| `GET /sesion/renovar` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `_sin_sesion` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/notificaciones.py:340` |
| `GET /orden-proveedor/{token}` / [INFERIDO] postor | [NO DETERMINADO] | `_participacion` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/portal.py:284` |
| `GET /postor/{token}` / [INFERIDO] postor | [NO DETERMINADO] | `_participacion` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/portal.py:285` |
| `POST /orden-proveedor/{token}/codigo` / [INFERIDO] postor | `OrdenExpediente` | `_participacion` | `commit` | `graph_mail.send_mail` | [NO DETERMINADO] | `app/routes/portal.py:298` |
| `POST /postor/{token}/codigo` / [INFERIDO] postor | `OrdenExpediente` | `_participacion` | `commit` | `graph_mail.send_mail` | [NO DETERMINADO] | `app/routes/portal.py:299` |
| `POST /orden-proveedor/{token}/entrar` / [INFERIDO] postor | [NO DETERMINADO] | `_participacion` | `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/portal.py:358` |
| `POST /postor/{token}/entrar` / [INFERIDO] postor | [NO DETERMINADO] | `_participacion` | `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/portal.py:359` |
| `POST /orden-proveedor/{token}/salir` / [INFERIDO] postor | [NO DETERMINADO] | `_participacion` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/portal.py:401` |
| `POST /postor/{token}/salir` / [INFERIDO] postor | [NO DETERMINADO] | `_participacion` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/portal.py:402` |
| `GET /postor/{token}/tdr` / [INFERIDO] postor | `Documento` | `_sin_sesion`, `_participacion` | [NO DETERMINADO] | [NO DETERMINADO] | `FileResponse` | `app/routes/portal.py:414` |
| `GET /postor/{token}/documentos/{doc_id}` / [INFERIDO] postor | `Documento` | `_sin_sesion`, `_participacion` | [NO DETERMINADO] | [NO DETERMINADO] | `FileResponse` | `app/routes/portal.py:440` |
| `GET /orden-proveedor/{token}/pdf` / [INFERIDO] postor | `OrdenExpediente` | `_sin_sesion`, `_participacion` | [NO DETERMINADO] | [NO DETERMINADO] | `FileResponse` | `app/routes/portal.py:468` |
| `GET /postor/{token}/orden/pdf` / [INFERIDO] postor | `OrdenExpediente` | `_sin_sesion`, `_participacion` | [NO DETERMINADO] | [NO DETERMINADO] | `FileResponse` | `app/routes/portal.py:469` |
| `POST /orden-proveedor/{token}/devolver` / [INFERIDO] postor | `OrdenExpediente` | `_sin_sesion`, `_participacion` | `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/portal.py:490` |
| `POST /postor/{token}/orden/devolver` / [INFERIDO] postor | `OrdenExpediente` | `_sin_sesion`, `_participacion` | `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/portal.py:491` |
| `POST /postor/{token}/cotizacion` / [INFERIDO] postor | `Documento` | `_participacion` | `delete`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/portal.py:543` |
| `POST /postor/{token}/documentos` / [INFERIDO] postor | [NO DETERMINADO] | `_participacion` | `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/portal.py:613` |
| `POST /postor/{token}/documentos/{doc_id}/eliminar` / [INFERIDO] postor | `Documento` | `_participacion` | `delete`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/portal.py:649` |
| `POST /postor/{token}/enviar` / [INFERIDO] postor | [NO DETERMINADO] | `_participacion` | `commit` | `graph_mail.send_mail` | [NO DETERMINADO] | `app/routes/portal.py:680` |
| `GET /expedientes/{eid}/ficha/vista-previa` / [INFERIDO] usuario interno o API | `Expediente` | `require_roles`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/presupuesto.py:209` |
| `POST /expedientes/{eid}/ficha` / [INFERIDO] usuario interno o API | `Auditoria`, `FichaPresupuestal`, `HistorialEstado`, `Usuario` | [NO DETERMINADO] | `add`, `delete`, `commit`, `flush` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/presupuesto.py:267` |
| `GET /presupuesto` / [INFERIDO] usuario interno o API | `FichaPresupuestal`, `ParticipanteExpediente`, `SeleccionProveedor` | `require_roles` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/presupuesto.py:401` |
| `GET /presupuesto/fichas/{fid}/pdf` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_roles`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | `FileResponse` | `app/routes/presupuesto.py:446` |
| `POST /presupuesto/fichas/{fid}/aprobar` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/presupuesto.py:669` |
| `POST /presupuesto/fichas/{fid}/observar` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/presupuesto.py:674` |
| `GET /tdr` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/tdr.py:34` |
| `POST /tdr/generar` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/tdr.py:109` |
| `GET /tdr-eett/nuevo` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/tdr_firmado.py:563` |
| `GET /tdr-eett` / [INFERIDO] usuario interno o API | `TdrFirmado` | `require_login` | `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/tdr_firmado.py:569` |
| `GET /tdr-eett/subir` / [INFERIDO] usuario interno o API | `TdrFirmado` | `require_login` | `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/tdr_firmado.py:570` |
| `POST /tdr-eett/subir` / [INFERIDO] usuario interno o API | `TdrFirmado`, `TdrFirmadoRevision` | `require_login`, `HTTPException` | `add`, `commit`, `flush` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/tdr_firmado.py:829` |
| `POST /tdr-eett/validar-firma` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/tdr_firmado.py:971` |
| `GET /tdr-eett/{tid}` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/tdr_firmado.py:1103` |
| `POST /tdr-eett/{tid}/revalidar-firma` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_roles` | `commit` | `firma_digital.validar_pdf` | [NO DETERMINADO] | `app/routes/tdr_firmado.py:1193` |
| `GET /tdr-eett/{tid}/archivo` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | `FileResponse` | `app/routes/tdr_firmado.py:1223` |
| `POST /tdr-eett/revision-ia-previa` / [INFERIDO] usuario interno o API | `Auditoria` | `require_login`, `HTTPException` | `add`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/tdr_firmado.py:1286` |
| `GET /tdr-eett/revision-ia-previa/ultima` / [INFERIDO] usuario interno o API | `Auditoria` | `require_login` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/tdr_firmado.py:1331` |
| `GET /tdr-eett/revision-ia-previa/{token}` / [INFERIDO] usuario interno o API | `Auditoria` | `require_login`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/tdr_firmado.py:1346` |
| `POST /tdr-eett/{tid}/revision-ia` / [INFERIDO] usuario interno o API | `Auditoria` | `require_login`, `HTTPException` | `add`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/tdr_firmado.py:1362` |
| `GET /tdr-eett/{tid}/revision-ia` / [INFERIDO] usuario interno o API | `Auditoria` | `require_login` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/tdr_firmado.py:1414` |
| `POST /tdr-eett/{tid}/verificar` / [INFERIDO] usuario interno o API | `TdrFirmadoRevision` | `require_login`, `HTTPException` | `commit`, `flush` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/tdr_firmado.py:1442` |
| `POST /tdr-eett/{tid}/nueva-version` / [INFERIDO] usuario interno o API | `TdrFirmadoRevision` | `require_login`, `HTTPException` | `add`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/tdr_firmado.py:1628` |
| `POST /tdr-eett/{tid}/anexos` / [INFERIDO] usuario interno o API | `TdrFirmadoRevision` | `require_login`, `HTTPException` | `add`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/tdr_firmado.py:1721` |
| `POST /tdr-eett/{tid}/jefe` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login`, `HTTPException` | `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/tdr_firmado.py:1897` |
| `GET /tdr-eett/{tid}/anexo/{clave}/firma` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login`, `HTTPException` | [NO DETERMINADO] | `firma_digital.validar_pdf` | [NO DETERMINADO] | `app/routes/tdr_firmado.py:1948` |
| `GET /tdr-eett/{tid}/anexo/{clave}` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | `FileResponse` | `app/routes/tdr_firmado.py:1983` |
| `GET /mis-expedientes` / [INFERIDO] usuario interno o API | `Documento`, `Expediente`, `ParticipanteExpediente`, `Usuario` | `require_login` | `execute` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/bandejas.py:112` |
| `GET /aprobaciones` / [INFERIDO] usuario interno o API | `Expediente`, `Usuario` | `require_login` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/bandejas.py:282` |
| `GET /auditoria` / [INFERIDO] usuario interno o API | `Auditoria`, `Expediente` | `require_roles` | `execute` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/bandejas.py:476` |
| `GET /configuracion` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_roles` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/bandejas.py:585` |
| `POST /expedientes/{eid}/cotizaciones/plazo` / [INFERIDO] usuario interno o API | `Auditoria`, `Expediente` | `require_roles`, `HTTPException` | `add`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/cotizaciones.py:249` |
| `POST /expedientes/{eid}/cotizaciones/cerrar` / [INFERIDO] usuario interno o API | `Auditoria`, `Expediente` | `require_roles`, `HTTPException` | `add`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/cotizaciones.py:386` |
| `POST /expedientes/{eid}/postulantes/{pid}/invitar` / [INFERIDO] usuario interno o API | `Expediente`, `ParticipanteExpediente` | `require_roles`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/cotizaciones.py:420` |
| `POST /expedientes/{eid}/postulantes/reenviar-todos` / [INFERIDO] usuario interno o API | `Auditoria`, `Expediente`, `ParticipanteExpediente` | `require_roles`, `HTTPException` | `add`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/cotizaciones.py:457` |
| `POST /expedientes/{eid}/postulantes/invitar-todos` / [INFERIDO] usuario interno o API | `Expediente`, `ParticipanteExpediente` | `require_roles`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/cotizaciones.py:527` |
| `POST /expedientes/{eid}/analizar` / [INFERIDO] usuario interno o API | `Auditoria`, `Documento`, `Expediente`, `ParticipanteExpediente` | `require_roles`, `HTTPException` | `add`, `commit`, `flush` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/evaluacion.py:440` |
| `POST /expedientes/{eid}/postulantes/{pid}/analizar` / [INFERIDO] usuario interno o API | `Auditoria`, `CriterioEvaluacion`, `Documento`, `Expediente` | `require_roles`, `HTTPException` | `add`, `commit`, `flush` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/evaluacion.py:584` |
| `GET /expedientes` / [INFERIDO] usuario interno o API | `Expediente`, `RevisionAprobador`, `TdrFirmado`, `TdrFirmadoRevision` | `require_roles` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/expediente.py:276` |
| `GET /expedientes/{eid}` / [INFERIDO] usuario interno o API | `Auditoria`, `CriterioEvaluacion`, `Documento`, `Expediente` | `require_roles`, `HTTPException` | `execute` | `get_requirement_detail` | [NO DETERMINADO] | `app/routes/web/expediente.py:706` |
| `GET /expedientes/{eid}/formato-requerimiento` / [INFERIDO] usuario interno o API | `Documento`, `Expediente` | `require_roles`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | `FileResponse` | `app/routes/web/expediente.py:1211` |
| `GET /expedientes/{eid}/revision` / [INFERIDO] usuario interno o API | `Expediente`, `HistorialEstado` | `require_login`, `HTTPException` | [NO DETERMINADO] | `get_requirement_detail` | [NO DETERMINADO] | `app/routes/web/expediente.py:1322` |
| `GET /expedientes/{eid}/documentos/{doc_id}/archivo` / [INFERIDO] usuario interno o API | `Documento`, `Expediente` | `require_roles`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | `FileResponse` | `app/routes/web/expediente.py:1486` |
| `GET /api/proveedores/ruc/{ruc}` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/expediente.py:1567` |
| `GET /api/expedientes/{eid}/sugerencias-seace` / [INFERIDO] usuario interno o API | `ParticipanteExpediente`, `Proveedor`, `SugerenciaSeace` | [NO DETERMINADO] | [NO DETERMINADO] | `sugerencias_seace.en_curso`, `sugerencias_seace.lanzar`, `sugerencias_seace.avance` | [NO DETERMINADO] | `app/routes/web/expediente.py:1628` |
| `POST /api/expedientes/{eid}/sugerencias-seace/buscar` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `HTTPException` | [NO DETERMINADO] | `sugerencias_seace.lanzar` | [NO DETERMINADO] | `app/routes/web/expediente.py:1687` |
| `GET /` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/inicio.py:23` |
| `GET /login` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_login` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/inicio.py:79` |
| `GET /expedientes/{eid}/orden/vista-previa` / [INFERIDO] usuario interno o API | `Expediente` | `require_roles`, `HTTPException` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/orden.py:266` |
| `POST /expedientes/{eid}/orden` / [INFERIDO] usuario interno o API | `Auditoria`, `Documento`, `Expediente`, `HistorialEstado` | `require_roles`, `HTTPException` | `add`, `commit`, `flush` | [NO DETERMINADO] | `save_pdf_bytes`, `save_pdf` | `app/routes/web/orden.py:324` |
| `POST /expedientes/{eid}/confirmar-culminacion` / [INFERIDO] usuario interno o API | `Auditoria`, `Documento`, `Expediente`, `HistorialEstado` | `require_roles`, `HTTPException` | `add`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/orden.py:603` |
| `POST /expedientes/{eid}/orden/reenviar` / [INFERIDO] usuario interno o API | `Auditoria`, `Documento`, `Expediente`, `OrdenExpediente` | `require_roles`, `HTTPException` | `add`, `commit` | `graph_mail.send_mail` | [NO DETERMINADO] | `app/routes/web/orden.py:691` |
| `POST /expedientes/{eid}/cerrar` / [INFERIDO] usuario interno o API | `Auditoria`, `Expediente`, `HistorialEstado`, `OrdenExpediente` | `require_roles`, `HTTPException` | `add`, `commit` | `graph_mail.send_mail` | [NO DETERMINADO] | `app/routes/web/orden.py:746` |
| `POST /expedientes/{eid}/postulantes` / [INFERIDO] usuario interno o API | `Auditoria`, `Expediente`, `HistorialEstado`, `ParticipanteExpediente` | `require_roles`, `HTTPException` | `add`, `commit`, `flush` | `representante_oece.get` | [NO DETERMINADO] | `app/routes/web/postulantes.py:57` |
| `POST /expedientes/{eid}/postulantes/{pid}/eliminar` / [INFERIDO] usuario interno o API | `Auditoria`, `CriterioEvaluacion`, `Documento`, `Expediente` | `require_roles`, `HTTPException` | `add`, `delete`, `commit`, `flush` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/postulantes.py:315` |
| `POST /expedientes/{eid}/postulantes/{pid}/editar` / [INFERIDO] usuario interno o API | `Auditoria`, `Expediente`, `ParticipanteExpediente` | `require_roles`, `HTTPException` | `add`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/postulantes.py:409` |
| `POST /expedientes/{eid}/postulantes/{pid}/cv/eliminar` / [INFERIDO] usuario interno o API | `Auditoria`, `Documento`, `Expediente`, `ParticipanteExpediente` | `require_roles`, `HTTPException` | `add`, `delete`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/postulantes.py:468` |
| `POST /expedientes/{eid}/documentos/{doc_id}/eliminar` / [INFERIDO] usuario interno o API | `Auditoria`, `Documento`, `Expediente`, `ParticipanteExpediente` | `require_roles`, `HTTPException` | `add`, `delete`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/postulantes.py:549` |
| `POST /expedientes/{eid}/documentos/{tipo}` / [INFERIDO] usuario interno o API | `Documento`, `Expediente`, `ParticipanteExpediente` | `require_roles`, `HTTPException` | `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/postulantes.py:686` |
| `POST /expedientes/{eid}/postulantes/{pid}/documentos` / [INFERIDO] usuario interno o API | `Expediente`, `ParticipanteExpediente` | `require_roles`, `HTTPException` | `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/postulantes.py:911` |
| `POST /expedientes/{eid}/postulantes/{pid}/cotizacion` / [INFERIDO] usuario interno o API | `Auditoria`, `Documento`, `Expediente`, `ParticipanteExpediente` | `require_roles`, `HTTPException` | `add`, `delete`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/postulantes.py:1053` |
| `GET /requerimientos` / [INFERIDO] usuario interno o API | [NO DETERMINADO] | `require_roles` | [NO DETERMINADO] | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/requerimientos.py:334` |
| `POST /requerimientos/{numero}/crear-expediente` / [INFERIDO] usuario interno o API | `Auditoria`, `Expediente`, `HistorialEstado`, `TdrFirmado` | `require_roles`, `HTTPException` | `add`, `commit`, `execute`, `flush` | `sugerencias_seace.lanzar` | [NO DETERMINADO] | `app/routes/web/requerimientos.py:459` |
| `POST /expedientes/{eid}/criterios/{cid}/resultado` / [INFERIDO] usuario interno o API | `CriterioEvaluacion`, `Expediente` | `require_roles`, `HTTPException` | `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/revision.py:123` |
| `POST /expedientes/{eid}/criterios/resultados` / [INFERIDO] usuario interno o API | `CriterioEvaluacion`, `Expediente` | `require_roles`, `HTTPException` | `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/revision.py:295` |
| `POST /expedientes/{eid}/subsanaciones/{sid}/resolver` / [INFERIDO] usuario interno o API | `Auditoria`, `Documento`, `Expediente`, `ParticipanteExpediente` | `require_roles`, `HTTPException` | `add`, `commit`, `flush` | [NO DETERMINADO] | `save_pdf` | `app/routes/web/revision.py:390` |
| `POST /expedientes/{eid}/corregir-tdr` / [INFERIDO] usuario interno o API | `Auditoria`, `Expediente`, `HistorialEstado`, `Notificacion` | `require_roles`, `HTTPException` | `add`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/revision.py:529` |
| `POST /expedientes/{eid}/enviar-aprobacion` / [INFERIDO] usuario interno o API | `Auditoria`, `Documento`, `Expediente`, `HistorialEstado` | `require_roles`, `HTTPException` | `add`, `commit` | [NO DETERMINADO] | `save_pdf_bytes` | `app/routes/web/revision.py:576` |
| `POST /expedientes/{eid}/decision-aprobacion` / [INFERIDO] usuario interno o API | `Auditoria`, `Expediente`, `HistorialEstado`, `RevisionAprobador` | `require_login`, `HTTPException` | `add`, `commit`, `flush` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/revision.py:842` |
| `POST /expedientes/{eid}/seleccion-proveedor` / [INFERIDO] usuario interno o API | `Auditoria`, `CriterioEvaluacion`, `Expediente`, `HistorialEstado` | `require_roles`, `HTTPException` | `add`, `commit` | [NO DETERMINADO] | [NO DETERMINADO] | `app/routes/web/revision.py:1084` |

**[NO DETERMINADO]** Las tablas realmente modificadas, destinatarios y errores indirectos requieren seguir cada helper; para completar esa trazabilidad debe compararse este cruce con los servicios citados en las secciones 09, 13 y 14. No se ejecutaron transacciones reales (`app/models.py:19-1456`).
