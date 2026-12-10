# 01. Resumen ejecutivo

**Estado de esta sección: completada como panorama ejecutivo; los inventarios detallados quedan para las secciones siguientes.**

## Qué hace y quién la usa

[VERIFICADO] Contratos Menores AMSAC gestiona expedientes, proveedores y evaluación de contratos menores. La aplicación declara ese propósito en su instancia FastAPI (`app/main.py:103-109`). El modelo incluye usuarios internos, expedientes, participantes proveedores, TDR/EETT y órdenes (`app/models.py:118,214,672,990,1189`). El portal de postores tiene rutas propias (`app/routes/portal.py:67-142`), mientras administración ofrece asignación de usuarios y configuración de flujos (`app/routes/admin.py:631-659,1059-1093`).

[VERIFICADO] Un administrador configura los pasos de aprobación del expediente por rol y las rutas de firma (`app/routes/admin.py:1122-1155,1225-1260`). Puede haber varias personas activas con un mismo rol (`app/services/flujos.py:132-145`). En la aprobación por rol basta una decisión por paso (`app/routes/web/comun.py:1001-1005`).

## Tecnología y operación

[VERIFICADO] El servidor usa FastAPI, Uvicorn y SQLAlchemy, declarados con versión en `requirements.txt:1-3`; las pantallas del servidor usan Jinja2 (`requirements.txt:7`). El frontend usa Vue y Vite (`frontend/package.json:18,23`). La aplicación registra routers para autenticación, administración, documentos, portal, firmas y exportaciones (`app/main.py:280-303`). Los detalles de versiones, bibliotecas y uso se desarrollarán en la sección 02.

[VERIFICADO] Al iniciar, crea el directorio configurado de uploads y, si está habilitado, intenta aplicar migraciones y reponer catálogos (`app/main.py:86-96,117-153`). Expone `/api/health` (`app/main.py:637-638`). Programa tareas de resumen semanal y sincronización con Entra en el propio proceso (`app/main.py:156-190`). [INFERIDO] Ese diseño requiere revisar coordinación y persistencia antes de ejecutar varias instancias, porque cada proceso puede iniciar sus propias tareas; el análisis completo corresponde a la sección 16.

## Integraciones y documentos

[VERIFICADO] Hay adaptadores para SPRING, Microsoft Graph, Firma Perú y OECE (`app/integrations/erp.py:1-7`, `app/integrations/graph_mail.py:1`, `app/integrations/graph_directory.py:1`, `app/integrations/firmaperu_web.py:1`, `app/integrations/oece.py:1`). La orden tiene un flujo de registro y confirmación de culminación (`app/routes/web/orden.py:324-325,603-604`). El detalle de cada llamada, fallo y documento se reservará para las secciones 12 a 15.

## Estado general y riesgos principales

[VERIFICADO] La última ejecución documentada de pytest, antes de esta tarea, tuvo 232 pruebas aprobadas, 23 fallidas y una marcada `xfail`; el build terminó (`docs/diagnostico_pruebas.md:111`). Ese resultado no equivale a una suite verde. La sección 22 realizará una ejecución nueva.

[VERIFICADO] Los expedientes en aprobación consultan la ruta vigente y pueden cambiar de turno al editarla (`app/routes/web/comun.py:918-944`; `tests/test_cambios_flujo_en_curso.py:27-40`). Existe una prueba `xfail` que documenta el cierre indebido de un TDR al quitar un paso (`tests/test_tdr.py:955-958`). Las migraciones de inicio registran errores sin impedir el arranque (`app/main.py:117-132`). [INFERIDO] Estos comportamientos merecen revisión operativa antes de ampliar el uso; su impacto y prioridad se detallarán en la sección 24.

```mermaid
flowchart LR
  U[Usuarios internos] --> W[FastAPI / Jinja]
  P[Postores] --> W
  W --> D[(Base propia)]
  W --> F[Archivos]
  W --> E[SPRING]
  W --> G[Microsoft Graph]
  W --> S[Firma Perú / OECE]
  V[Vue] --> W
```

[INFERIDO] El diagrama resume relaciones visibles en los routers e integraciones citados; no representa aún cada flujo ni cada despliegue. Los diagramas detallados se documentarán por proceso.
