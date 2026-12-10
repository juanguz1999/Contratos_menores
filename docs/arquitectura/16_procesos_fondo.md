# 16. Procesos en segundo plano

| Proceso | Inicio y estado | Frecuencia o disparador | Si se recicla IIS | Evidencia |
|---|---|---|---|---|
| Resumen semanal | **[VERIFICADO]** Tarea `asyncio` creada por proceso, guardada en `_tareas_fondo` | Según `RESUMEN_SEMANAL_ACTIVO` y hora configurada | **[INFERIDO]** Se cancela y se recrea; la reserva en BD reduce duplicados | `app/main.py:159-175`, `app/main.py:207-213`, `app/services/alertas.py:373-398`, `app/services/alertas.py:571-582` |
| Sincronización Entra | **[VERIFICADO]** Tarea `asyncio` creada por proceso | Diaria, según configuración | **[INFERIDO]** Se reinicia con el proceso; puede perder la ejecución en curso | `app/main.py:178-193`, `app/services/sincronizacion_entra.py:315-328` |
| Sugerencias SEACE | **[VERIFICADO]** Registra event loop y conserva tareas por expediente en memoria | Solicitud desde rutas | **[INFERIDO]** Tareas no terminadas se cancelan al cerrar el proceso | `app/main.py:196-213`, `app/services/sugerencias_seace.py:661-669` |
| Avisos de documentos técnicos | **[VERIFICADO]** Ciclo `asyncio` con trabajo en thread pool y tarea en `app.state` | Cada 60 s y disparos por `BackgroundTasks` | **[INFERIDO]** Se reanuda desde registros persistidos en cola, sujeto a reserva/caducidad | `app/main.py:661-685`, `app/routes/documentos_tecnicos.py:443`, `app/services/documentos_tecnicos.py:335-362` |
| Revisión IA de TDR | **[VERIFICADO]** `BackgroundTasks` al terminar la respuesta HTTP | Solicitud de revisión previa o borrador | **[INFERIDO]** Un reciclado puede interrumpirla; el servicio contiene reintentos | `app/routes/tdr_firmado.py:1288-1327`, `app/routes/tdr_firmado.py:1364-1410`, `app/services/revision_documento_ia.py:37-95` |
| Notificaciones de interfaz | **[VERIFICADO]** Esperas asíncronas en ruta de notificaciones | Petición de cliente | **[INFERIDO]** Conexión activa termina al reciclarse | `app/routes/notificaciones.py:189-195` |

**[VERIFICADO]** `run_iis.py` configura un worker (`run_iis.py:38-43`); esto evita duplicados por workers en esa entrada concreta, pero no protege frente a varias instancias IIS o despliegues paralelos. **[NO DETERMINADO]** No se inspeccionó el reciclado configurado en el servidor ni un scheduler externo (`run_iis.py:1-11`).

**[VERIFICADO]** También existen cachés y sincronización en memoria: `erp.py` conserva cabeceras y estado de falla reciente bajo un lock; Graph guarda estado MSAL; sugerencias mantiene tareas por expediente; el proceso de conversión DOCX limita concurrencia mediante semáforo (`app/integrations/erp.py:54-97`, `app/integrations/graph_mail.py:36`, `app/services/sugerencias_seace.py:661-669`, `app/services/docx_pdf.py:19`). **[INFERIDO]** Estos estados no se comparten entre instancias.
