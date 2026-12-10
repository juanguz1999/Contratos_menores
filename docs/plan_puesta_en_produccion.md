# Plan de puesta en producción

Estado: **no habilitar el uso general todavía**. Este plan ordena los cambios; no autoriza una publicación ni cambios en datos reales. La arquitectura existente y sus límites están documentados en [arquitectura_actual.md](arquitectura_actual.md) y [diagnostico_pruebas.md](diagnostico_pruebas.md).

Comprobación local del 10/12/2026: `pytest` terminó con **258 aprobadas, 0 fallidas y 139 subpruebas aprobadas** (código de salida 0); `npm run build` terminó correctamente (código de salida 0). Se corrigieron la reserva de tokens de firma y el cierre atómico de la ficha; las pruebas que aún esperaban HTML anterior o coincidencias parciales de requerimientos se ajustaron a los contratos vigentes de Vue y vinculación exacta. La suite en verde es un requisito necesario, pero todavía quedan las condiciones operativas de este plan antes del uso general.

## Prioridad 0: impedir fallos visibles y pérdida de trabajo

1. **Completado localmente:** suite completa sin fallos ni errores y build del frontend correcto. Mantener ambos como condición en CI para cada publicación.
2. **Protección inicial aplicada:** el administrador no puede quitar un paso del flujo histórico por personas mientras exista un TDR PDF en revisión; la prueba que documentaba el avance indebido ya pasa. Falta diseñar cambios de flujo sin interrumpir expedientes en curso y cerrar la carrera entre una nueva carga y la retirada del paso. La aprobación por roles de expedientes aún toma la ruta vigente en cada lectura.
3. Separar la comprobación de disponibilidad de la de preparación. `app/main.py:637-659` devuelve `status: ok` sin comprobar la base de datos, mientras `app/main.py:117-139` permite continuar si fallan las migraciones. La preparación debe fallar cuando la instancia no pueda atender trámites; la comprobación pública no debe revelar datos internos.

## Prioridad 1: operación segura

4. Sacar las tareas periódicas del arranque de cada proceso (`app/main.py:159-204`). Usar un único ejecutor con exclusión distribuida o un servicio de trabajos independiente; verificar que una alerta o sincronización se ejecute una sola vez con dos instancias.
5. Mover los correos enviados durante peticiones HTTP a una bandeja de salida persistente (`app/routes/portal.py:353,740,761`; `app/routes/web/orden.py:726,814`). Probar reintentos, idempotencia y el estado mostrado si falla el proveedor de correo.
6. Verificar almacenamiento de documentos compartido entre instancias, respaldo y restauración de base de datos y archivos, límites de tamaño, antivirus si aplica, y permisos de lectura por expediente y proveedor. No usar datos reales para pruebas de carga.
7. Establecer una ejecución automatizada de `pytest` y `npm run build` antes de publicar, junto con una comprobación posterior al despliegue y un procedimiento probado de reversión. Confirmar en el servidor la configuración de IIS, permisos, certificado y migraciones sin copiar secretos al repositorio.

## Prioridad 2: mantenimiento y crecimiento

8. Extraer casos de uso de las rutas grandes hacia `services`, con acceso a datos en `repositories` e integraciones externas en `integrations`, un flujo a la vez. Mantener las rutas como validación y respuesta, según `AGENTS.md`.
9. Medir tiempos y volumen de las consultas de listados antes de añadir paginación e índices. Probar con datos representativos y revisar el plan de ejecución de las consultas lentas.
10. Añadir observabilidad por solicitud y trabajo: identificador de correlación, errores estructurados sin datos personales, métricas de latencia, fallos de correo, retraso de trabajos y estado de migraciones.

## Criterio para abrir a todos los usuarios

- Suite completa y build en verde sobre el mismo commit que se publicará.
- Flujos de TDR, aprobación, firma, orden y devolución del proveedor probados de principio a fin, incluidos permisos por rol y por recurso.
- Migraciones aplicadas y verificadas; respaldo y restauración ensayados.
- Trabajos y correos sin duplicados ante reinicios o múltiples instancias.
- Monitoreo, responsables de atención y reversión preparados.

Cada punto debe convertirse en una tarea pequeña con su propia prueba y revisión. La publicación queda fuera del alcance de este documento.
