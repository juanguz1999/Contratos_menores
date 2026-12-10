# 25. Comparación con la arquitectura objetivo

**[VERIFICADO]** `AGENTS.md` define la dirección web → services → domain/repositories/integrations, rutas delgadas, dominio sin framework, modelos tipados y bandeja de salida para correo (`AGENTS.md:7-19`). La estructura actual ya tiene `routes`, `services` e `integrations`, pero no aplica aún esa separación de manera uniforme (`app/main.py:66-75`, `app/routes/admin.py:832-938`).

| Módulo | Cumplimiento actual | Brecha y adecuación estimada | Evidencia |
|---|---|---|---|
| Autenticación | **[INFERIDO]** Parcial: lógica MSAL en la ruta y caché en servicio. | Extraer caso de uso y adaptador Entra; esfuerzo medio. | `app/routes/auth.py:50-78`, `app/routes/auth.py:196-376` |
| Administración | **[VERIFICADO]** Ruta mezcla consultas, reglas, cambios y correo. | Separar comandos de roles/flujos y repositorios; esfuerzo alto. | `app/routes/admin.py:631-938`, `app/routes/admin.py:1059-1363` |
| Portal | **[VERIFICADO]** Código de acceso, estado y correo en la ruta. | Servicio de acceso y bandeja de salida; esfuerzo alto. | `app/routes/portal.py:298-398` |
| Expedientes y orden | **[VERIFICADO]** Ya existen servicios PDF/flujo, pero la ruta consulta ERP y persiste. | Extraer caso de uso de orden completo; esfuerzo alto. | `app/routes/web/orden.py:445-502`, `app/services/orden_pdf.py:1` |
| TDR/EETT | **[VERIFICADO]** Servicios de plantillas y revisión, pero las rutas conservan reglas y trabajos de fondo. | Separar validación, transición y entrega de documentos; esfuerzo alto. | `app/routes/tdr_firmado.py:1288-1410`, `app/services/plantillas_tecnicas.py:588` |
| Integraciones | **[VERIFICADO]** Hay adaptadores dedicados para ERP, Graph, OECE, RUC e IA. | Normalizar contratos, errores y timeouts; esfuerzo medio. | `app/integrations/erp.py:125`, `app/integrations/graph_mail.py:183`, `app/integrations/oece.py:63` |
| Correo | **[VERIFICADO]** Coexisten envíos en HTTP y una cola durable para avisos técnicos. | Unificar todo envío en `CorreoPendiente` o equivalente; esfuerzo medio-alto. | `app/routes/portal.py:353`, `app/services/documentos_tecnicos.py:335-362` |
| Datos | **[VERIFICADO]** Modelos SQLAlchemy y consultas directas en rutas. | Repositorios por agregado, sin reescritura total; esfuerzo alto. | `app/models.py:19-1456`, `app/routes/admin.py:634-658` |

**[INFERIDO]** La migración más segura es incremental: primero pruebas de comportamiento y contratos de servicios, después extracción de rutas de mayor riesgo, por último sustitución de dependencias directas. Los esfuerzos son relativos y no son estimaciones calendarias (`tests/test_humo.py:1`, `AGENTS.md:7-19`).
