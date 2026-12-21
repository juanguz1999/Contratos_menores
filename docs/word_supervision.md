# Supervisión de Word en Windows / IIS

La recuperación de infraestructura complementa los reintentos del editor Vue. No requiere leer ni modificar `.env`, claves JWT ni la configuración protegida de ONLYOFFICE.

## Alcance y límites

- Servicios permitidos: `DsDocServiceSvc`, `DsConverterSvc`, `DsProxySvc`. El servicio de ejemplos permanece fuera de la supervisión.
- El gestor de servicios de Windows permite dos recuperaciones tras un fallo: a los 15 y 30 segundos; la siguiente acción es no reiniciar. El contador se restablece después de una hora sin fallos. También se consideran terminaciones con un código de error, sin convertir una parada limpia en un fallo.
- La tarea `CM Word Supervisor` se ejecuta cada minuto y tras arrancar Windows. No admite ejecuciones superpuestas y tiene un límite de dos minutos.
- Cada pasada comprueba directamente el motor y su proxy mediante `healthcheck`, el acceso público a Word, la disponibilidad del SDK JavaScript (`DocsAPI`) y la respuesta de la aplicación. Cada sonda tiene cinco segundos de espera, no sigue redirecciones y mantiene la validación TLS.
- Un fallo aislado no reinicia un servicio. Tras tres fallos consecutivos del mismo componente, el supervisor puede recuperarlo: únicamente DocService si falla el motor, únicamente el proxy si falla nginx, o el pool IIS afectado si hay un 502/503/504 confirmado con las capas anteriores sanas.
- Los errores externos de DNS, TLS o conectividad pública no provocan reinicios de IIS. Se registra una alerta para investigar la conexión.
- Si solo la aplicación agota el tiempo de espera y Word público y su SDK responden por el mismo origen IIS, se puede recuperar el pool de la aplicación. El instalador exige ese origen común para no confundir un fallo externo de otro sitio con un bloqueo local.
- El supervisor reserva su intento en disco antes de actuar: máximo tres recuperaciones en una hora, con al menos cinco minutos entre ellas. El límite es independiente de las dos recuperaciones de SCM. No se reinicia el servidor completo ni bases de datos compartidas.
- Con menos de 2 GB libres en los discos configurados, alerta y suspende sus reinicios. Un estado ilegible o un reloj que retrocede también impiden nuevas recuperaciones automáticas.

Un reinicio de DocService puede interrumpir conexiones de editores. Por eso solo se intenta tras confirmar que dejó de responder. Estas medidas no garantizan conservar cambios que todavía no habían salido del navegador durante una avería. Tampoco crean redundancia entre servidores.

`healthcheck` y el estado del servicio Converter no equivalen a una prueba de edición/conversión completa. La capacidad para 25 editores reales requiere una prueba funcional controlada. Los sondeos no abren documentos de usuarios ni disparan conversiones de carga.

## Instalación reproducible

Ejecutar `scripts/install_word_supervisor.ps1` desde PowerShell elevado y proporcionar las cuatro URL mediante `-DocumentHealth`, `-ProxyHealth`, `-PublicHealth` y `-ApplicationHealth`. Solo se admite HTTPS o HTTP de loopback, sin credenciales, query ni fragmento. `-StorageDrives` determina los discos vigilados.

El instalador verifica la presencia de los tres servicios, configura su recuperación sin detenerlos y registra la tarea. Las copias de ejecución y su configuración se guardan en `%ProgramData%\ContratosMenores\WordSupervisor`, accesibles únicamente por Administradores y SYSTEM. La tarea ejecuta esas copias protegidas, no scripts editables desde el directorio web.

Repetir la instalación actualiza las copias y conserva el presupuesto de recuperaciones. No se debe borrar `state.json` para forzar más reinicios.

## Operación y alertas

- `status.json`: instante de la comprobación, resultados, componente seleccionado y recuperaciones dentro de la última hora. La tarea comprueba el resultado del reinicio en su siguiente pasada; no anuncia una recuperación antes de verificar la salud.
- Registro de Windows **Application**, origen **CMWordSupervisor**: cambios de estado, recuperación propuesta, presupuesto agotado y errores operativos. No registra tokens, documentos, personas ni respuestas completas del servidor.
- Revisar también `Get-ScheduledTaskInfo -TaskName 'CM Word Supervisor'`: resultado y próxima ejecución. Un `status.json` antiguo o un resultado distinto de cero requiere intervención.

Estas alertas son locales; no envían correos ni mensajes externos. Pueden integrarse con la plataforma de monitorización del administrador usando el origen de eventos y la antigüedad del estado.

Para mantenimiento: deshabilitar primero la tarea con `Disable-ScheduledTask -TaskName 'CM Word Supervisor'`. Así una parada prevista no es interpretada como una avería. Restaurarla con `Enable-ScheduledTask` y ejecutar `Start-ScheduledTask` al terminar. No deshabilitar la protección contra fallos rápidos de IIS.

## Validación

`scripts/test_word_supervision.ps1` reproduce fallos intermitentes, proceso vivo que no responde, selección de la capa mínima, límites, reloj regresivo y persistencia atómica. Usa datos sintéticos y no detiene servicios de producción. Verificar adicionalmente los sondeos reales, la ejecución de la tarea bajo SYSTEM y las ACL del directorio protegido.

El workflow de GitHub ejecuta estas pruebas en un trabajo Windows separado, sin claves de ONLYOFFICE ni acceso a servicios de producción.

Referencias: [servicios nativos de ONLYOFFICE](https://helpcenter.onlyoffice.com/docs/installation/community/windows/install), [recuperación de servicios Windows](https://learn.microsoft.com/en-us/windows/win32/services/configuring-a-service-using-sc), [supervisión de procesos IIS](https://learn.microsoft.com/iis/configuration/system.applicationhost/applicationpools/add/processmodel), [protección contra fallos rápidos de IIS](https://learn.microsoft.com/en-us/iis/configuration/system.applicationhost/applicationpools/add/failure).

## Aplicación verificada el 21 de diciembre de 2026

Se instaló la tarea bajo SYSTEM y se comprobaron ejecuciones reales con resultado cero, estado `Healthy`, SDK y rutas públicas HTTP 200 y sin recuperaciones necesarias. Se verificaron las políticas nativas de los tres servicios y las ACL de las copias de ejecución. No se detuvieron servicios para provocar una avería en producción. Las pruebas de fallo son simuladas; no se ensayó una conmutación entre servidores.

La compilación de validación usa un directorio aislado de `tmp`, para no vaciar el directorio de recursos web que atiende producción.
