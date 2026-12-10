# 20. Logging, errores y observabilidad

**[VERIFICADO]** La aplicación utiliza `logging.getLogger` para migraciones, seed, alertas y excepciones; el manejador global genera un código corto de referencia y registra la traza del error 500. Las respuestas de usuario ocultan la traza (`app/main.py:129-153`, `app/main.py:310`, `app/main.py:516-546`). Persisten `print` en arranque, migraciones y conexión SAFNET, por lo que no todo el registro es estructurado (`app/main.py:37-45`, `app/main.py:134-139`, `app/integrations/erp.py:195`).

**[VERIFICADO]** HTTP 401, errores de validación y excepciones no controladas tienen tratamientos distintos según API o navegador. Los formularios inválidos vuelven al origen con flash y registran nombres de campo, no valores; un 500 usa identificador de correlación (`app/main.py:416-468`, `app/main.py:477-546`). El correo Graph registra un error si falla el envío; el envío implementa timeout de conexión y respuesta (`app/integrations/graph_mail.py:236-278`).

**[VERIFICADO]** `GET /api/health` responde con estado `ok`, versión y banderas; no consulta base de datos ni ERP, por lo que es una señal de vida del proceso (`app/main.py:637-659`). **[NO DETERMINADO]** No se encontró evidencia en estos puntos de métricas centralizadas, trazas distribuidas, agregación de logs o alertas automáticas sobre el health check. Los 759 archivos bajo `logs/` del inventario no se leyeron por privacidad (`docs/arquitectura/00_inventario.md:1`).

**[INFERIDO]** El diagnóstico operativo se complica si una migración falla: el proceso sigue arriba y el health check conserva `ok` aunque el esquema pudiera quedar atrasado. Esto deriva del tratamiento de errores y del health check, no de una falla observada en producción (`app/main.py:117-139`, `app/main.py:637-659`).
