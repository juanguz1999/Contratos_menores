IF NOT EXISTS (SELECT 1 FROM cm.Rol WHERE Codigo = 'DASHBOARD_INSTITUCIONAL')
    INSERT INTO cm.Rol (Codigo, Nombre, Activo)
    VALUES ('DASHBOARD_INSTITUCIONAL', N'Dashboard institucional', 1)
GO
