# 23. Código posiblemente muerto o duplicado

[VERIFICADO] La tabla identifica funciones públicas con el mismo nombre en varios módulos. Coincidencia de nombre no prueba lógica duplicada: su clasificación es [INFERIDO] y requiere comparar implementaciones y llamadas antes de cambiar nada (`app/main.py:1`).

| Nombre | Definiciones | Evaluación |
|---|---|---|
| `acquire_app_token` | `app/integrations/graph_directory.py:68`, `app/integrations/graph_mail.py:147` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `avance` | `app/proceso.py:111`, `app/services/sugerencias_seace.py:645` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `bandeja` | `app/routes/firma_orden.py:109`, `app/routes/presupuesto.py:402` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `build_prompt_lote1` | `app/services/tdr/config_bienes.py:47`, `app/services/tdr/config_servicios.py:42` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `build_prompt_lote2` | `app/services/tdr/config_bienes.py:68`, `app/services/tdr/config_servicios.py:63` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `crear` | `app/services/correccion_tdr_expediente.py:53`, `app/services/notificaciones.py:79` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `detalle` | `app/routes/documentos_tecnicos.py:453`, `app/routes/tdr_firmado.py:1104` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `documento` | `app/routes/documentos_tecnicos.py:56`, `app/routes/firma_orden.py:374`, `app/routes/firma_proveedores_tdr.py:120` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `editar` | `app/routes/directorio_proveedores.py:115`, `app/routes/documentos_tecnicos.py:245` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `estado` | `app/routes/firma_proveedores_tdr.py:83`, `app/services/cargos_firma.py:230` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `generar_docx` | `app/services/plantillas_tecnicas.py:575`, `app/services/plantilla_referidos.py:28` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `generar_pdf` | `app/services/documentos_tecnicos.py:300`, `app/services/plantilla_referidos.py:77` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `guardar` | `app/routes/directorio_proveedores.py:127`, `app/routes/documentos_tecnicos.py:279` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `listado` | `app/routes/directorio_proveedores.py:53`, `app/routes/notificaciones.py:232`, `app/routes/tdr_firmado.py:571` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `login` | `app/routes/auth.py:151`, `app/routes/web/inicio.py:80` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `normalizar` | `app/areas.py:33`, `app/services/cargos_firma.py:56`, `app/services/plantillas_tecnicas.py:259`, `app/services/sugerencias_seace.py:81` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `nuevo` | `app/routes/directorio_proveedores.py:101`, `app/routes/documentos_tecnicos.py:232` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `pasos` | `app/services/firma_orden.py:172`, `app/services/flujos.py:115` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `recoger_params` | `app/services/tdr/config_bienes.py:29`, `app/services/tdr/config_servicios.py:27` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `sello` | `app/routes/firma_orden.py:395`, `app/routes/firma_proveedores_tdr.py:129` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `subir` | `app/routes/firma_orden.py:416`, `app/routes/firma_proveedores_tdr.py:139`, `app/routes/tdr_firmado.py:830` | [INFERIDO] posible reutilización o duplicación; revisar semántica |
| `validar` | `app/integrations/firmaperu_web.py:160`, `app/routes/directorio_proveedores.py:25` | [INFERIDO] posible reutilización o duplicación; revisar semántica |

## Candidatos a archivo sin uso directo

[INFERIDO] Los archivos siguientes no aparecen por su nombre de módulo en imports literales de otros archivos `app/**/*.py`. Pueden cargarse por rutas, plantillas, Vite, importación dinámica o scripts; **no se recomienda eliminarlos** con esta evidencia (`app/main.py:280-303`).

| Archivo | Motivo de revisión | Evidencia |
|---|---|
| `app/main.py` | [INFERIDO] sin import literal detectado | `app/main.py:1` |
| `app/integrations/amsac_ai.py` | [INFERIDO] sin import literal detectado | `app/integrations/amsac_ai.py:1` |
| `app/services/tdr/config_servicios.py` | [INFERIDO] sin import literal detectado | `app/services/tdr/config_servicios.py:1` |
| `app/services/tdr/ia.py` | [INFERIDO] sin import literal detectado | `app/services/tdr/ia.py:1` |

**[VERIFICADO]** Existen rutas heredadas `/postor/` junto con `/orden-proveedor/` para acceso a orden; ambas se registran en el portal (`app/routes/portal.py:285-300`, `app/routes/portal.py:358-360`). **[NO DETERMINADO]** No se demostró equivalencia completa entre ambas ni duplicación de resultados (`app/routes/portal.py:285-300`).
