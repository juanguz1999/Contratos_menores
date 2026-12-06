IF NOT EXISTS (SELECT 1 FROM cm.ConfiguracionAprobacionPaso)
   AND (SELECT COUNT(*) FROM cm.AprobadorFlujo WHERE Flujo = 'EXPEDIENTE') = 1
   AND EXISTS (
       SELECT 1 FROM cm.AprobadorFlujo f
       JOIN cm.UsuarioRol ur ON ur.UsuarioId = f.UsuarioId AND ur.Rol = 'GERENTE'
       JOIN cm.Usuario u ON u.UsuarioId = f.UsuarioId AND u.Activo = 1
       WHERE f.Flujo = 'EXPEDIENTE'
   )
BEGIN
    INSERT INTO cm.ConfiguracionAprobacionPaso (Orden, Rol) VALUES (1, 'GERENTE')
END
GO
