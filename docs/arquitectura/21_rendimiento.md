# 21. Rendimiento y escalabilidad

| Punto | Evidencia y efecto esperado | Clasificación |
|---|---|---|
| Pool de BD propia | **[VERIFICADO]** SQLAlchemy configura `pool_pre_ping`, reciclado a 1800 s, tamaño 10, espera 30 s y timeout de conexión. | Preparado para concurrencia local (`app/db.py:91-112`). |
| ERP | **[VERIFICADO]** Conexión con timeout de login y de consulta; hay caché de cabeceras y circuito de falla reciente en memoria. | **[INFERIDO]** La caché no se comparte entre procesos (`app/integrations/erp.py:54-97`, `app/integrations/erp.py:125-162`). |
| Correo | **[VERIFICADO]** Algunas rutas esperan a `graph_mail.send_mail` antes de responder. | **[INFERIDO]** Un problema de red aumenta la latencia o falla la acción (`app/routes/portal.py:353`, `app/routes/web/orden.py:814`). |
| PDF/DOCX | **[VERIFICADO]** `save_pdf` lee el archivo completo; la generación y conversión de PDF se envían a thread pool en varias rutas. | **[INFERIDO]** El límite de tamaño protege parcialmente memoria; la operación sigue consumiendo CPU/I/O del proceso (`app/services/pdf.py:29-44`, `app/routes/web/orden.py:491`, `app/services/docx_pdf.py:19`). |
| Procesos por instancia | **[VERIFICADO]** Alertas, sincronización y SEACE crean tareas locales. | **[INFERIDO]** Más instancias requieren coordinación para evitar duplicados y pérdida de estado (`app/main.py:159-204`, `app/services/sugerencias_seace.py:661-669`). |
| Búsquedas y listados | **[NO DETERMINADO]** El inventario de rutas incluye listados; no se midió plan de ejecución ni paginación de cada consulta. | Revisar consultas por endpoint (`docs/arquitectura/08_rutas.md:1`, `app/integrations/erp.py:366-509`). |

**[NO DETERMINADO]** No se ejecutó perfilado con datos productivos, pruebas de carga ni `EXPLAIN` sobre SQL Server. Por tanto no se afirma un N+1 o un índice faltante como hecho; la auditoría identifica candidatos y fuentes para medirlos (`app/db.py:91-112`, `pruebas_carga/prueba_carga.py:77-174`).
