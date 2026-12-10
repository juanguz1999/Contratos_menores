# 15. Documentos y archivos

[VERIFICADO] Las plantillas DOCX locales se encuentran en `app/assets/tdr_templates/`. No se localizaron plantillas XLSX en el inventario inicial (`docs/arquitectura/00_inventario.md:1`). Los marcadores se obtuvieron concatenando los nodos de texto XML de cada parte Word; Word puede dividir un marcador entre nodos. La lista de marcadores se presenta como nombre, sin contenido personal (`app/services/plantillas_tecnicas.py:132-143`).

## `app/assets/tdr_templates/FORMATO PROPUESTO O REFERIDO.docx`

[VERIFICADO] 9 marcadores o directivas recuperados de las partes XML del DOCX; origen de datos: [INFERIDO] servicios de plantillas y contexto de TDR (`app/services/plantillas_tecnicas.py:132-143`, `app/services/tdr/docx_builder.py:1`).

| Marcador / directiva | Procedencia del contexto |
|---|---|
| `celular` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `correo.electronico` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `descripcion` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `dni` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `fecha.fp` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `persona.contacto` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `razón.social` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `ruc` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `titulo.fp` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |

## `app/assets/tdr_templates/plantilla_bienes.docx`

[VERIFICADO] 46 marcadores o directivas recuperados de las partes XML del DOCX; origen de datos: [INFERIDO] servicios de plantillas y contexto de TDR (`app/services/plantillas_tecnicas.py:132-143`, `app/services/tdr/docx_builder.py:1`).

| Marcador / directiva | Procedencia del contexto |
|---|---|
| `FILA_BIENES` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `FILA_ENTREGABLE` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `FILA_PENALIDAD` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `actividad_poi` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `admin_suplente` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `admin_titular` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `area_conformidad` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `area_usuaria` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `centro_costo` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `clasificador` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `cod_proyecto` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `componente` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `cuenta_contable` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `denominacion` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `fuente_financiamiento` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `garantias` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `monto_facturado` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `numero_cmn` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `plazo` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r acondicionamiento` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r bienes_similares` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r caracteristicas_tecnicas` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r condiciones_operacion` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r disponibilidad_servicios_repuestos` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r documentacion_pago` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r embalaje` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r embalaje_rotulado_general` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r finalidad_publica` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r forma_pago` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r formula_reajuste` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r garantia_comercial` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r lugar_ejecucion` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r medidas_control` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r modalidad_pago` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r muestras` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r normas_reglamentos` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r objetivo` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r obligaciones_contratista` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r obligaciones_entidad` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r plazo_entrega_detalle` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r presentacion_documentos` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r prestaciones_accesorias` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r rotulado` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r seguros_bienes` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r sistema_entrega` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r transporte` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |

## `app/assets/tdr_templates/plantilla_servicios.docx`

[VERIFICADO] 52 marcadores o directivas recuperados de las partes XML del DOCX; origen de datos: [INFERIDO] servicios de plantillas y contexto de TDR (`app/services/plantillas_tecnicas.py:132-143`, `app/services/tdr/docx_builder.py:1`).

| Marcador / directiva | Procedencia del contexto |
|---|---|
| `FILA_BIENES` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `FILA_ENTREGABLE` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `FILA_PENALIDAD` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `actividad_poi` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `actividades` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `actividades_personalc` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `admin_suplente` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `admin_titular` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `area_usuaria` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `centro_costo` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `clasificador` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `cod_proyecto` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `componente` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `constancias_personalc` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `cuenta_contable` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `denominacion` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `días_plazo` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `fuente_financiamiento` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `garantias` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `grado_academico_personalc` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `informacion_disponible` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `inicio_plazo` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `monto_facturado` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `numero_cmn` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `perfil_otropersonal` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `perfil_personalc` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `perfil_proveedor` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `plan_trabajo` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `plazo_minimo` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `prestaciones_accesorias_capacitacion` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `prestaciones_accesorias_mantenimientop` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `prestaciones_accesorias_principal` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `prestaciones_accesorias_soportet` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r caracteristicas_condiciones` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r documentacion_pago` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r equipamiento` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r finalidad_publica` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r forma_pago` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r formula_reajuste` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r infraestructura` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r lugar_ejecucion` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r medidas_control` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r modalidad_pago` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r normas_reglamentos` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r objetivo` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r obligaciones_contratista` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r obligaciones_entidad` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r personal_clave_perfil` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r presentacion_documentos` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r seguros` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r servicios_similares` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |
| `r sistema_entrega` | [NO DETERMINADO] correspondencia exacta; revisar constructor del contexto |

## Generación y almacenamiento

[VERIFICADO] `docx_builder.py` y `plantillas_tecnicas.py` construyen DOCX; `docx_pdf.py` convierte DOCX a PDF; `orden_pdf.py` dibuja la orden; `pdf.py` valida y almacena PDF; `excel_storage.py` guarda Excel de CMN (`app/services/tdr/docx_builder.py:1`, `app/services/plantillas_tecnicas.py:588`, `app/services/docx_pdf.py:1`, `app/services/orden_pdf.py:1`, `app/services/pdf.py:29-59`, `app/services/excel_storage.py:25-42`).

[VERIFICADO] El almacenamiento base es `UPLOAD_DIR`; los PDF se guardan en carpeta por código saneado y se limita su tamaño con `MAX_PDF_MB`; Excel usa `MAX_EXCEL_MB` y subcarpeta `cmn/<periodo>` (`app/config.py:59-60`, `app/config.py:60-61`, `app/services/pdf.py:37-59`, `app/services/excel_storage.py:25-42`). Los anexos admitidos y sus extensiones están en `app/services/archivos.py:55-81`. **[NO DETERMINADO]** No se inspeccionó `uploads/` ni respaldos, por lo que no se puede afirmar su estructura real, volumen, retención o política de copia (`app/services/pdf.py:59`).
