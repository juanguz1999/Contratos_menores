# 22. Pruebas automatizadas y calidad

[VERIFICADO] `pytest.ini` limita la búsqueda a `tests` y excluye `tests/_pendientes/` (`pytest.ini:1-3`). Los archivos de ese subdirectorio se conservan, pero no se ejecutan; su README documenta el motivo (`tests/_pendientes/README.md:1`). El build frontend se ejecuta con `npm run build` (`frontend/package.json:5-7`).

| Archivo | Pruebas o utilidades detectadas | Cobertura inferida por nombre | Estado | Evidencia |
|---|---:|---|---|---|
| `tests/_base.py` | 0 | [INFERIDO] soporte de pruebas | elegible para recolección | `tests/_base.py:1` |
| `tests/_pendientes/qa_ayuda_tdr.py` | 0 | [INFERIDO] soporte de pruebas | apartada de recolección | `tests/_pendientes/qa_ayuda_tdr.py:1` |
| `tests/_pendientes/qa_editor_ia.py` | 0 | [INFERIDO] soporte de pruebas | apartada de recolección | `tests/_pendientes/qa_editor_ia.py:1` |
| `tests/_pendientes/qa_mobile_global.py` | 0 | [INFERIDO] soporte de pruebas | apartada de recolección | `tests/_pendientes/qa_mobile_global.py:1` |
| `tests/_pendientes/qa_ui_documentos.py` | 0 | [INFERIDO] soporte de pruebas | apartada de recolección | `tests/_pendientes/qa_ui_documentos.py:1` |
| `tests/_pendientes/qa_usabilidad_documentos.py` | 0 | [INFERIDO] soporte de pruebas | apartada de recolección | `tests/_pendientes/qa_usabilidad_documentos.py:1` |
| `tests/_pendientes/qa_vistas_adicionales.py` | 0 | [INFERIDO] soporte de pruebas | apartada de recolección | `tests/_pendientes/qa_vistas_adicionales.py:1` |
| `tests/_pendientes/test_editor_ia.py` | 10 | [INFERIDO] módulo editor ia | apartada de recolección | `tests/_pendientes/test_editor_ia.py:1` |
| `tests/_qa_datos.py` | 0 | [INFERIDO] soporte de pruebas | elegible para recolección | `tests/_qa_datos.py:1` |
| `tests/qa_documento_detalle.py` | 0 | [INFERIDO] soporte de pruebas | elegible para recolección | `tests/qa_documento_detalle.py:1` |
| `tests/qa_firma_asistente.py` | 0 | [INFERIDO] soporte de pruebas | elegible para recolección | `tests/qa_firma_asistente.py:1` |
| `tests/qa_simetria.py` | 0 | [INFERIDO] soporte de pruebas | elegible para recolección | `tests/qa_simetria.py:1` |
| `tests/qa_tdr_visual.py` | 0 | [INFERIDO] soporte de pruebas | elegible para recolección | `tests/qa_tdr_visual.py:1` |
| `tests/test_asignacion_revision_tdr.py` | 3 | [INFERIDO] módulo asignacion revision tdr | elegible para recolección | `tests/test_asignacion_revision_tdr.py:1` |
| `tests/test_barra_proceso.py` | 19 | [INFERIDO] módulo barra proceso | elegible para recolección | `tests/test_barra_proceso.py:1` |
| `tests/test_cadena_ficha_spring.py` | 1 | [INFERIDO] módulo cadena ficha spring | elegible para recolección | `tests/test_cadena_ficha_spring.py:1` |
| `tests/test_cambios_flujo_en_curso.py` | 2 | [INFERIDO] módulo cambios flujo en curso | elegible para recolección | `tests/test_cambios_flujo_en_curso.py:1` |
| `tests/test_cmn.py` | 11 | [INFERIDO] módulo cmn | elegible para recolección | `tests/test_cmn.py:1` |
| `tests/test_csrf.py` | 6 | [INFERIDO] módulo csrf | elegible para recolección | `tests/test_csrf.py:1` |
| `tests/test_docx_word_compat.py` | 1 | [INFERIDO] módulo docx word compat | elegible para recolección | `tests/test_docx_word_compat.py:1` |
| `tests/test_editor_ia_guia.py` | 1 | [INFERIDO] módulo editor ia guia | elegible para recolección | `tests/test_editor_ia_guia.py:1` |
| `tests/test_emparejar_tdr.py` | 8 | [INFERIDO] módulo emparejar tdr | elegible para recolección | `tests/test_emparejar_tdr.py:1` |
| `tests/test_estampa_firma.py` | 6 | [INFERIDO] módulo estampa firma | elegible para recolección | `tests/test_estampa_firma.py:1` |
| `tests/test_ficha_spring_aprobacion.py` | 3 | [INFERIDO] módulo ficha spring aprobacion | elegible para recolección | `tests/test_ficha_spring_aprobacion.py:1` |
| `tests/test_firma_digital_veredicto.py` | 2 | [INFERIDO] módulo firma digital veredicto | elegible para recolección | `tests/test_firma_digital_veredicto.py:1` |
| `tests/test_firma_peru_auth.py` | 7 | [INFERIDO] módulo firma peru auth | elegible para recolección | `tests/test_firma_peru_auth.py:1` |
| `tests/test_firma_robustez.py` | 19 | [INFERIDO] módulo firma robustez | elegible para recolección | `tests/test_firma_robustez.py:1` |
| `tests/test_firmas_cargos.py` | 8 | [INFERIDO] módulo firmas cargos | elegible para recolección | `tests/test_firmas_cargos.py:1` |
| `tests/test_gerente_tdr.py` | 8 | [INFERIDO] módulo gerente tdr | elegible para recolección | `tests/test_gerente_tdr.py:1` |
| `tests/test_humo.py` | 7 | [INFERIDO] módulo humo | elegible para recolección | `tests/test_humo.py:1` |
| `tests/test_importes_formato_requerimiento.py` | 3 | [INFERIDO] módulo importes formato requerimiento | elegible para recolección | `tests/test_importes_formato_requerimiento.py:1` |
| `tests/test_mi_trabajo.py` | 9 | [INFERIDO] módulo mi trabajo | elegible para recolección | `tests/test_mi_trabajo.py:1` |
| `tests/test_orden_devolucion.py` | 5 | [INFERIDO] módulo orden devolucion | elegible para recolección | `tests/test_orden_devolucion.py:1` |
| `tests/test_plantilla_correos.py` | 3 | [INFERIDO] módulo plantilla correos | elegible para recolección | `tests/test_plantilla_correos.py:1` |
| `tests/test_plantilla_referidos.py` | 4 | [INFERIDO] módulo plantilla referidos | elegible para recolección | `tests/test_plantilla_referidos.py:1` |
| `tests/test_plantillas_docx.py` | 2 | [INFERIDO] módulo plantillas docx | elegible para recolección | `tests/test_plantillas_docx.py:1` |
| `tests/test_plantillas_tablas_automaticas.py` | 2 | [INFERIDO] módulo plantillas tablas automaticas | elegible para recolección | `tests/test_plantillas_tablas_automaticas.py:1` |
| `tests/test_proveedor_autocompletado.py` | 4 | [INFERIDO] módulo proveedor autocompletado | elegible para recolección | `tests/test_proveedor_autocompletado.py:1` |
| `tests/test_pwa.py` | 3 | [INFERIDO] módulo pwa | elegible para recolección | `tests/test_pwa.py:1` |
| `tests/test_reportes.py` | 16 | [INFERIDO] módulo reportes | elegible para recolección | `tests/test_reportes.py:1` |
| `tests/test_requisito_firmas_aprobacion.py` | 4 | [INFERIDO] módulo requisito firmas aprobacion | elegible para recolección | `tests/test_requisito_firmas_aprobacion.py:1` |
| `tests/test_ruta_revision_unificada.py` | 4 | [INFERIDO] módulo ruta revision unificada | elegible para recolección | `tests/test_ruta_revision_unificada.py:1` |
| `tests/test_smoke_limites_criticos.py` | 5 | [INFERIDO] módulo smoke limites criticos | elegible para recolección | `tests/test_smoke_limites_criticos.py:1` |
| `tests/test_subsanacion_expediente.py` | 5 | [INFERIDO] módulo subsanacion expediente | elegible para recolección | `tests/test_subsanacion_expediente.py:1` |
| `tests/test_sugerencias_seace_relevancia.py` | 7 | [INFERIDO] módulo sugerencias seace relevancia | elegible para recolección | `tests/test_sugerencias_seace_relevancia.py:1` |
| `tests/test_tdr.py` | 63 | [INFERIDO] módulo tdr | elegible para recolección | `tests/test_tdr.py:1` |
| `tests/test_textos_codificacion.py` | 1 | [INFERIDO] módulo textos codificacion | elegible para recolección | `tests/test_textos_codificacion.py:1` |
| `tests/test_tipo_proveedor.py` | 2 | [INFERIDO] módulo tipo proveedor | elegible para recolección | `tests/test_tipo_proveedor.py:1` |

## Estado de la ejecución

**[VERIFICADO]** En la ejecución documentada previamente: `pytest -q --tb=no` terminó con 232 aprobadas, 23 fallidas, 1 xfailed, 0 errores de recolección y 139 subtests aprobados; `npm run build` pasó. La ejecución final de esta tanda repitió 232 aprobadas, 23 fallidas y 1 xfailed en 180,79 s; el detalle operativo figura en `_progreso.md` (`docs/arquitectura/_progreso.md:1`).

**[NO DETERMINADO]** La presencia de un archivo de prueba no garantiza cobertura de todas las ramas ni calidad de sus aserciones. No se ejecutó un medidor de cobertura ni se verificó cada módulo contra un test específico. La comparación exhaustiva módulo-test queda pendiente de trazabilidad dinámica (`tests/_base.py:1`, `app/main.py:1`).
