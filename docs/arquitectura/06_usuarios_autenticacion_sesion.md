# 06. Usuarios, autenticación y sesión

## Perfiles y entradas

**[VERIFICADO]** El personal interno entra mediante Microsoft Entra ID: `/login` inicia autorización, `/callback` intercambia el código por tokens, `/logout` cierra la sesión y `/me` expone los datos de usuario sin tokens (`app/routes/auth.py:150-151`, `app/routes/auth.py:196-197`, `app/routes/auth.py:385-409`). El usuario local se resuelve por correo desde la sesión y debe estar activo; el acceso general exige un rol de aplicación Entra o un rol local habilitante (`app/permissions.py:71-119`, `app/permissions.py:141-150`). El administrador requiere además el rol `admin.cm` concedido por Entra (`app/permissions.py:159-163`).

**[VERIFICADO]** Los postores/proveedores externos usan un enlace individual `/postor/{token}` o `/orden-proveedor/{token}` y verifican el correo registrado mediante código; no comparten el login corporativo (`app/routes/portal.py:67-80`, `app/routes/portal.py:285-300`, `app/routes/portal.py:358-398`). El token de la URL identifica la participación, pero por sí solo no concede sesión; el acceso autenticado se comprueba con `_sesion` y `_sin_sesion` (`app/routes/portal.py:123-139`).

```mermaid
sequenceDiagram
    actor Interno
    participant CM as Contratos Menores
    participant Entra as Microsoft Entra
    Interno->>CM: GET /login
    CM->>Entra: Solicitud de autorización con estado
    Entra-->>CM: GET /callback con código
    CM->>Entra: Intercambio de código
    CM->>CM: Guardar identidad en sesión y verificar roles
    CM-->>Interno: Redirección a ruta interna
```

## Sesión interna

**[VERIFICADO]** `/login` genera un `state` aleatorio, lo guarda en la sesión junto con la ruta de retorno normalizada y la respuesta de `/callback` guarda identidad/autenticación (`app/routes/auth.py:165-170`, `app/routes/auth.py:333-347`). La ruta de retorno usa `safe_next_path` para restringir redirecciones (`app/routes/auth.py:91-110`, `app/main.py:357-385`). El middleware configura la cookie `contratos_menores_session`, duración `session_max_age_seconds`, `SameSite=lax` y `Secure` cuando `app_env` es `production` (`app/main.py:220-227`). **[NO DETERMINADO]** El atributo `HttpOnly` y el mecanismo interno de serialización se deben confirmar en `app/middleware_session.py`; esta línea de configuración no los muestra (`app/main.py:220-227`).

**[VERIFICADO]** Los tokens de Graph no se colocan en la sesión; se guardan mediante `graph_token_cache`, y la caché de fotos se invalida al renovar tokens (`app/routes/auth.py:371-377`). Una solicitud sin sesión válida recibe 401 y las páginas web redirigen al login con mensaje de sesión expirada; las API reciben JSON (`app/permissions.py:141-150`, `app/main.py:416-450`).

## Acceso del postor y devolución de la orden

**[VERIFICADO]** La solicitud de código valida el correo contra la participación, reutiliza temporalmente un código enviado recientemente, crea uno de seis cifras y almacena solo su hash y expiración en el registro. La respuesta envía el código por correo dentro de la petición HTTP (`app/routes/portal.py:298-355`). La comprobación limita intentos y borra el código al agotarlos; cuando es correcto, establece en sesión el identificador de participación y una expiración (`app/routes/portal.py:358-398`). Cerrar sesión elimina las claves `postor` y `postor_codigo` (`app/routes/portal.py:401-410`).

**[VERIFICADO]** `/postor/` y `/orden-proveedor/` llevan cabeceras de no almacenamiento, política de referente `origin`, `nosniff` y denegación de marcos (`app/main.py:601-630`). **[INFERIDO]** Enviar el correo dentro de la petición puede aumentar la latencia y hacer depender el acceso de Microsoft Graph en tiempo real (`app/routes/portal.py:353`).

**[NO DETERMINADO]** El estado exacto de revocación de enlaces y todas las comprobaciones de propiedad de cada recurso se detallan por ruta en las secciones 08 y 19; no se deducen de la mera existencia del código de acceso (`app/routes/portal.py:67-80`).
