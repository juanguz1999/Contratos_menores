# Calendario laboral de plazos internos

Administración: **Flujos de aprobación → Calendario laboral de Perú**
(`/admin/calendario-laboral`). Solo administradores pueden consultar y modificar
las excepciones institucionales. Cada modificación queda auditada y usa una
versión para evitar sobrescrituras concurrentes.

## Regla aplicada

Las nuevas revisiones TDR/EETT y sus ampliaciones cuentan días de lunes a
viernes, excluyendo los 16 feriados nacionales y las excepciones activas de
AMSAC. El día inicial no cuenta. Se conserva la hora de inicio en Lima; no se
ha establecido una hora de corte institucional. Semana Santa se calcula para
cada año. El catálogo nacional admite 2024–2100 y está identificado con la
versión `PE-2026-12-v1`.

Fuente de referencia: <https://www.gob.pe/feriados>. La consulta automatizada
respondió acceso restringido (418); **no hay sincronización automática ni una
API oficial confirmada**. El calendario nacional implementa las reglas legales
conocidas, no una descarga del calendario publicado. Una modificación legal
requiere actualizar el catálogo y sus pruebas. Los días no laborables
compensables o regionales requieren verificar su aplicación a AMSAC y
registrarlos con su fuente HTTPS en la pantalla administrativa.

## Fechas ya comunicadas

La migración agrega columnas y conserva las fechas anteriores como
`CALENDARIO`. Las nuevas revisiones se identifican como `HABILES_PE`.
Una ampliación de un plazo histórico añade días hábiles al vencimiento
guardado y muestra por separado la base calendario y los días hábiles extra.
Cambiar una excepción no modifica vencimientos ya notificados. Los cambios
de ruta iniciados por administración crean una nueva ronda con el calendario
vigente; las decisiones anteriores mantienen su historial.

Las pantallas de vencimiento consultan la fecha persistida. Las alertas de
antigüedad de las nuevas revisiones cuentan días hábiles; las revisiones
históricas conservan su cómputo anterior. Las sesiones de
firma siguen usando su caducidad técnica en minutos. No se alteran plazos
contractuales, entregables ni fechas procedentes de Spring.

## Arquitectura y despliegue

- `domain/calendario_laboral.py`: reglas puras, zona horaria y cómputo.
- `repositories/calendario_laboral.py`: persistencia de excepciones.
- `services/calendario_laboral.py`: validación, presentación, auditoría y ampliaciones.
- `routes/calendario_laboral.py`: permisos, entrada HTTP y respuesta.

La migración aditiva `2026-12-25_calendario_laboral.sql` debe aplicarse antes
de servir el código nuevo. Es repetible; no necesita acceso a internet y no
reescribe fechas ni decisiones históricas. Las pruebas usan exclusivamente
la base sintética `_Test`.
