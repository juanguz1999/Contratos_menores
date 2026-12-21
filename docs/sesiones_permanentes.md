# Mantener la sesión iniciada

`session_keep_signed_in` activa la permanencia en el navegador y está habilitado por defecto. No se modifican archivos `.env` ni credenciales para activarlo.

En este modo no se aplican los cortes de treinta minutos de inactividad ni de ocho horas de jornada. La cookie firmada, HttpOnly y SameSite conserva un horizonte renovable de 365 días, con Secure en producción. El navegador puede limitar su duración o eliminarla; no se promete una cookie eterna. Si se utiliza regularmente la aplicación, las respuestas activas renuevan ese horizonte.

El identificador sigue validándose en la base de datos en cada acceso autenticado: cerrar sesión revoca el identificador, la revocación administrativa sigue vigente y una cuenta inactiva o sin permisos no obtiene acceso. La permanencia no modifica la política de Microsoft Entra ni evita que un nuevo inicio de sesión requiera autenticación.

Las sesiones nuevas usan un vencimiento reservado compatible con la columna de fecha existente, sin migración. Las sesiones anteriores que todavía son válidas se convierten en persistentes al llamar a `/sesion/renovar`. Una sesión ya vencida, revocada o perteneciente a otra cuenta no se recupera. Los registros antiguos no se actualizan en bloque.

El estado temporal del inicio de sesión mantiene su caducidad anterior; la permanencia solo corresponde a una cuenta autenticada. Los plazos enviados al navegador incluyen `persistente=true`, y el controlador deja de presentar cuentas regresivas. Sigue comunicando revocaciones, cambios de cuenta o errores de conexión sin destruir el formulario.

Si se desactiva `session_keep_signed_in`, se conserva el modo anterior con inactividad y límite absoluto. Los identificadores persistentes dejan de autorizar y se requiere volver a iniciar sesión bajo la política acotada. Las pruebas del modo acotado se ejecutan expresamente con esa opción desactivada; no se han eliminado sus garantías.

Esto cambia la política de bloqueo por inactividad y debe reflejarse en la política interna de seguridad; por sí solo no acredita cumplimiento de ISO 27001.
