# 07. Roles y permisos

## Catálogo y reglas generales

**[VERIFICADO]** Los códigos locales están en `app/permissions.py:12-38`: `ADMINISTRADOR`, `ANALISTA_COMPRAS`, `GERENTE_GENERAL`, `USUARIO`, `PRESUPUESTO`, `CONTABILIDAD`, `SSOMA`, `JEFE_LOGISTICA`, `GERENTE`, `GERENTE_OPERACIONES`, `GERENTE_LEGAL` y `GERENTE_INVERSION_PRIVADA`. `UsuarioRol` es la fuente local; el privilegio de administrador se concede y retira según el rol de aplicación `admin.cm` de Entra (`app/permissions.py:1-4`, `app/permissions.py:90-98`).

| Rol | Descripción de catálogo | Acceso general | Evidencia |
|---|---|---|---|
| `ADMINISTRADOR` | Administrador | Con `admin.cm` de Entra | `app/permissions.py:12-14`, `app/permissions.py:159-163` |
| `ANALISTA_COMPRAS` | Analista de compras | Sí | `app/permissions.py:15`, `app/permissions.py:26-30` |
| `GERENTE_GENERAL` | Gerente General | Sí | `app/permissions.py:16`, `app/permissions.py:27-31` |
| `USUARIO` | Área usuaria | Solo con rol de acceso Entra u otro rol operativo | `app/permissions.py:17`, `app/permissions.py:108-119` |
| `PRESUPUESTO` | Presupuesto | Sí | `app/permissions.py:18`, `app/permissions.py:27-32` |
| `CONTABILIDAD` | Contabilidad | Sí | `app/permissions.py:19`, `app/permissions.py:27-32` |
| `SSOMA` | SSOMA | Sí | `app/permissions.py:20`, `app/permissions.py:27-32` |
| `JEFE_LOGISTICA` | Jefe de Administración y Logística | Sí | `app/permissions.py:21`, `app/permissions.py:27-34` |
| `GERENTE` | Gerente de Administración y Finanzas | Sí | `app/permissions.py:22`, `app/permissions.py:27-35` |
| `GERENTE_OPERACIONES` | Gerente de Operaciones | Sí | `app/permissions.py:23`, `app/permissions.py:27-36` |
| `GERENTE_LEGAL` | Gerente Legal | Sí | `app/permissions.py:24`, `app/permissions.py:27-37` |
| `GERENTE_INVERSION_PRIVADA` | Gerente de Inversión Privada | Sí | `app/permissions.py:25`, `app/permissions.py:27-38` |

## Matriz de acciones principales

**[VERIFICADO]** Esta matriz resume los predicados centrales; los permisos exactos por endpoint figuran en la sección 08. `✓` significa que el predicado central permite la acción, `—` que no la permite, y `P` que el acceso depende del flujo y del recurso (`app/permissions.py:45-47`, `app/permissions.py:127-163`).

| Rol | Administración | Gestionar CMN | Vista amplia de expedientes | Cargar TDR | Paso de aprobación/firma |
|---|---:|---:|---:|---:|---:|
| ADMINISTRADOR | ✓* | ✓ | ✓ | — | P |
| ANALISTA_COMPRAS | — | ✓ | Propios | ✓ | P |
| GERENTE_GENERAL | — | — | ✓ | — | P |
| GERENTE / GERENTE_OPERACIONES / GERENTE_LEGAL / GERENTE_INVERSION_PRIVADA | — | — | ✓ | ✓ | P |
| PRESUPUESTO / CONTABILIDAD / SSOMA / JEFE_LOGISTICA | — | — | Según ruta | ✓ | P |
| USUARIO | — | — | Según propiedad | ✓ | P |

\* **[VERIFICADO]** Requiere `admin.cm` de Entra, además del rol local (`app/permissions.py:159-163`). **[INFERIDO]** Las celdas `P` no implican acceso universal: dependen de configuración de pasos y comprobaciones locales de la ruta (`app/routes/admin.py:1060-1092`, `app/permissions.py:152-157`).

## Validación en servidor y vistas administrativas

**[VERIFICADO]** `require_login` comprueba correo de sesión, usuario local activo y acceso; `require_roles` exige intersección con los roles solicitados; `require_admin` exige también Entra. Son validaciones del servidor, no solo ocultación de botones (`app/permissions.py:141-163`). Las reglas de alcance de expedientes distinguen vista amplia de analistas restringidos a los propios (`app/permissions.py:127-131`). **[NO DETERMINADO]** No se ha probado una matriz exhaustiva de propiedad para todas las rutas; la sección 08 registra los chequeos encontrados por inspección estática (`app/permissions.py:127-163`).

**[VERIFICADO]** La vista `GET /admin/usuarios` y los cambios de roles están en `app/routes/admin.py:631-661` y `app/routes/admin.py:832-938`; renderiza la vista de usuarios desde la ruta de administración. El catálogo usa las tablas `Rol`, `Usuario` y `UsuarioRol` (`app/routes/admin.py:634-658`, `app/models.py:19-36`, `app/models.py:118-213`). El administrador puede asignar varios roles a una persona, pero no asignar localmente `ADMINISTRADOR`; ese rol viene de Entra. Al quitar un rol, el servidor advierte si queda sin titulares activos un paso configurado (`app/routes/admin.py:846-885`, `app/routes/admin.py:904-932`).

**[VERIFICADO]** `GET /admin/flujos` renderiza `admin/flujos.html`, consulta los roles activos y cuenta titulares activos por rol. Los POST permiten configurar revisión de ficha, ruta de aprobación, rutas de revisión y firma, cargos de firma, sincronización y agregar, quitar o mover pasos (`app/routes/admin.py:1059-1092`, `app/routes/admin.py:1097-1363`). Usa `Rol`, `UsuarioRol`, `ConfiguracionAprobacionPaso`, `ConfiguracionRevisionPaso`, `ConfiguracionFirmaPaso` y las funciones de `app/services/flujos.py` (`app/routes/admin.py:23-25`, `app/routes/admin.py:1062-1089`).

**[NO DETERMINADO]** Ocultar un control en una plantilla no prueba autorización; la garantía depende de las comprobaciones del endpoint correspondiente. La tabla completa de rutas sirve como índice de auditoría, pero la cobertura dinámica de permisos no se ha ejecutado para todos los roles y recursos (`app/permissions.py:141-163`).
