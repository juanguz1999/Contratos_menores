# 24. Deuda técnica y riesgos priorizados

| Prioridad | Hallazgo | Impacto / acción sugerida | Evidencia |
|---|---|---|---|
| Crítica | **[VERIFICADO]** Al modificar el flujo TDR heredado se invoca `cerrar_tdr_completos`, que puede mover documentos pendientes a firma con una revisión automática. | Revisar la regla con negocio y congelar el flujo por versión; añadir pruebas de eliminación y reordenamiento de pasos. | `app/routes/admin.py:1001-1041`, `app/routes/admin.py:1328-1350`, `app/services/flujos.py:257-303` |
| Alta | **[VERIFICADO]** Una migración fallida no detiene el arranque y el health check sigue devolviendo `ok`. | Exponer salud de esquema/dependencias por separado y alertar fallo de migración. | `app/main.py:117-139`, `app/main.py:637-659` |
| Alta | **[VERIFICADO]** Rutas HTTP esperan envíos de correo Graph. | Pasar cada envío a una bandeja persistente y un trabajador, conservando auditoría del resultado. | `app/routes/portal.py:353`, `app/routes/web/orden.py:814`, `app/integrations/graph_mail.py:236-278` |
| Alta | **[VERIFICADO]** Tareas y cachés dependen de memoria del proceso. **[INFERIDO]** Una segunda instancia no comparte ese estado. | Persistir/coordinar jobs y cachés; definir idempotencia. | `app/main.py:159-204`, `app/services/sugerencias_seace.py:661-669`, `app/integrations/erp.py:54-97` |
| Alta | **[VERIFICADO]** La suite completa sigue con 23 fallos. | Clasificar cada fallo y estabilizar flujos de TDR, orden, reporte y permisos antes de refactorizar. | `docs/diagnostico_pruebas.md:1`, `docs/arquitectura/_progreso.md:1` |
| Media | **[VERIFICADO]** Hay mezcla de SQL, correo y reglas de negocio en rutas administrativas y de portal. | Extraer casos de uso y repositorios progresivamente. | `app/routes/admin.py:832-938`, `app/routes/portal.py:298-355` |
| Media | **[VERIFICADO]** Algunas rutas de orden llaman ERP y construyen PDF dentro del flujo HTTP, aunque delegan lo bloqueante al thread pool. | Medir tiempos y mover trabajos largos a jobs con estado de progreso. | `app/routes/web/orden.py:445-502` |
| Media | **[VERIFICADO]** La aplicación mantiene `/postor/` junto a `/orden-proveedor/`. | Definir contrato público y compatibilidad antes de retirar rutas heredadas. | `app/routes/portal.py:285-300`, `app/routes/portal.py:358-360` |
| Media | **[INFERIDO]** Los logs y filas de auditoría pueden contener correos personales. | Revisar minimización y retención conforme a la política institucional. | `app/services/sincronizacion_entra.py:165-169`, `app/services/alertas.py:526-530` |
| Media | **[NO DETERMINADO]** Paginación e índices de todos los listados, N+1 y planes SQL. | Medir consultas representativas en un entorno controlado antes de afirmar el cuello de botella. | `app/integrations/erp.py:366-509`, `app/db.py:91-112` |

**[NO DETERMINADO]** La prioridad expresa riesgo técnico basado en código, no incidencia demostrada en producción. No se leyeron logs, base productiva ni configuración sensible (`docs/arquitectura/00_inventario.md:1`).
