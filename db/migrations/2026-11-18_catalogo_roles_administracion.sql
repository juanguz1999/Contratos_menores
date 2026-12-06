-- Catálogo base para la administración de usuarios después de un reinicio de datos.
-- Las asignaciones de usuarios permanecen en cm.UsuarioRol; ADMINISTRADOR
-- sigue siendo concedido únicamente por el App Role de Microsoft Entra.
IF NOT EXISTS (SELECT 1 FROM cm.Rol WHERE Codigo = 'USUARIO')
    INSERT INTO cm.Rol (Codigo, Nombre, Activo) VALUES ('USUARIO', N'Área usuaria', 1);
IF NOT EXISTS (SELECT 1 FROM cm.Rol WHERE Codigo = 'ADMINISTRADOR')
    INSERT INTO cm.Rol (Codigo, Nombre, Activo) VALUES ('ADMINISTRADOR', N'Administrador', 1);
IF NOT EXISTS (SELECT 1 FROM cm.Rol WHERE Codigo = 'GERENTE_GENERAL')
    INSERT INTO cm.Rol (Codigo, Nombre, Activo) VALUES ('GERENTE_GENERAL', N'Gerente General', 1);
IF NOT EXISTS (SELECT 1 FROM cm.Rol WHERE Codigo = 'ANALISTA_COMPRAS')
    INSERT INTO cm.Rol (Codigo, Nombre, Activo) VALUES ('ANALISTA_COMPRAS', N'Analista de compras', 1);
IF NOT EXISTS (SELECT 1 FROM cm.Rol WHERE Codigo = 'PRESUPUESTO')
    INSERT INTO cm.Rol (Codigo, Nombre, Activo) VALUES ('PRESUPUESTO', N'Presupuesto', 1);
IF NOT EXISTS (SELECT 1 FROM cm.Rol WHERE Codigo = 'CONTABILIDAD')
    INSERT INTO cm.Rol (Codigo, Nombre, Activo) VALUES ('CONTABILIDAD', N'Contabilidad', 1);
IF NOT EXISTS (SELECT 1 FROM cm.Rol WHERE Codigo = 'SSOMA')
    INSERT INTO cm.Rol (Codigo, Nombre, Activo) VALUES ('SSOMA', N'SSOMA', 1);
IF NOT EXISTS (SELECT 1 FROM cm.Rol WHERE Codigo = 'JEFE_LOGISTICA')
    INSERT INTO cm.Rol (Codigo, Nombre, Activo) VALUES ('JEFE_LOGISTICA', N'Jefe del Departamento de Administración y Logística', 1);
IF NOT EXISTS (SELECT 1 FROM cm.Rol WHERE Codigo = 'GERENTE')
    INSERT INTO cm.Rol (Codigo, Nombre, Activo) VALUES ('GERENTE', N'Gerente de Administración y Finanzas', 1);
