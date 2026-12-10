# 19. Seguridad y protección de datos

| Control o riesgo | Estado observado | Evidencia |
|---|---|---|
| Autenticación interna | **[VERIFICADO]** Inicio con Entra y usuario local activo; administrador requiere `admin.cm`. | `app/routes/auth.py:150-197`, `app/permissions.py:141-163` |
| Autorización por rol | **[VERIFICADO]** `require_roles` exige intersección con roles, mientras `require_admin` añade comprobación de Entra. **[NO DETERMINADO]** No se demostró autorización por recurso para todas las 180 rutas. | `app/permissions.py:152-163`, `docs/arquitectura/08_rutas.md:1` |
| CSRF | **[VERIFICADO]** Se instala middleware para acciones mutadoras y se configura con URL base y cookie de sesión. | `app/main.py:590-595`, `app/middleware_csrf.py:61-64` |
| Cookies | **[VERIFICADO]** Sesión con `SameSite=lax`, duración configurable y `Secure` en producción. **[NO DETERMINADO]** El atributo `HttpOnly` requiere inspección detallada del middleware. | `app/main.py:220-227`, `app/middleware_session.py:1` |
| Portal externo | **[VERIFICADO]** Enlace por token más código por correo con hash, caducidad e intentos; cabeceras `no-store`, `Referrer-Policy: origin`, `nosniff`, `DENY`. | `app/routes/portal.py:298-398`, `app/main.py:601-630` |
| Cargas PDF/Excel | **[VERIFICADO]** Límites configurables, saneamiento de nombres de carpeta y validación en servicios. | `app/services/pdf.py:29-59`, `app/services/excel_storage.py:25-42`, `app/services/archivos.py:55-81` |
| Configuración sensible | **[VERIFICADO]** Las credenciales tienen campos en `Settings`; esta auditoría no leyó `.env*` ni publicó sus valores. **[NO DETERMINADO]** No se puede certificar ausencia de secretos en archivos no inspeccionados. | `app/config.py:18-35`, `app/config.py:82-177` |
| Datos personales | **[VERIFICADO]** Los modelos incluyen correo y auditoría; hay llamadas de log/auditoría que interpolan correos. **[INFERIDO]** Revisar retención, acceso y minimización frente a la Ley 29733. | `app/models.py:118-213`, `app/services/sincronizacion_entra.py:165-169`, `app/services/alertas.py:526-530` |

**[INFERIDO]** Los riesgos de mayor impacto son omitir control por recurso en algún endpoint, exponer un token de portal fuera de las cabeceras protegidas y conservar datos personales en logs/auditoría más tiempo del necesario. Son líneas de investigación, no vulnerabilidades explotadas en esta auditoría (`app/permissions.py:141-163`, `app/main.py:601-630`, `app/models.py:487-567`).

**[NO DETERMINADO]** No se practicaron pruebas de penetración, auditoría de permisos de la instancia productiva ni revisión de valores secretos. Ninguna mención de cumplimiento legal constituye una evaluación jurídica (`app/config.py:18-35`).
