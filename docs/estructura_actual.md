# Estructura actual

Árbol de carpetas a dos niveles desde la raíz. Se omiten carpetas de entorno, dependencias, archivos cargados, datos, registros, cachés, temporales y respaldos; no se inspeccionó su contenido.

```text
.
├── app/
│   ├── assets/
│   ├── integrations/
│   ├── routes/
│   ├── services/
│   ├── static/
│   └── templates/
├── db/
│   └── migrations/
├── docs/
├── frontend/
│   ├── src/
│   └── tests/
├── pruebas_carga/
│   └── resultados/
├── scripts/
└── tests/
```

El número de líneas cuenta líneas físicas (`splitlines`). La longitud de cada función cuenta desde su definición hasta `end_lineno`, inclusive, mediante el AST de Python. Se incluyen funciones anidadas si superan 60 líneas.

| Archivo | Líneas | Funciones de más de 60 líneas (inicio–fin; longitud) |
|---|---:|---|
| `app/main.py` | 685 | Ninguna |
| `app/routes/web/expediente.py` | 2158 | `_consulta_expedientes` 91–170 (80); `expedientes` 277–476 (200); `_tiempos_proceso` 535–703 (169); `detail` 707–1187 (481); `formato_requerimiento_pdf` 1212–1319 (108); `vista_decision_aprobacion` 1323–1428 (106); `_cargar_candidatos` 1734–1871 (138) |
| `app/routes/web/orden.py` | 921 | `_datos_orden_pdf` 75–251 (177); `register_order` 325–600 (276); `close_expediente` 747–921 (175) |
| `app/routes/portal.py` | 768 | `guardar_cotizacion` 544–610 (67); `enviar_cotizacion` 681–767 (87) |
| `app/services/mi_trabajo.py` | 624 | `construir` 137–515 (379); `_resumen` 535–624 (90) |
