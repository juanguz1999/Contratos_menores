IF NOT EXISTS (SELECT 1 FROM cm.Rol WHERE Codigo = 'GERENTE_OPERACIONES')
    INSERT INTO cm.Rol (Codigo, Nombre, Activo) VALUES ('GERENTE_OPERACIONES', N'Gerente de Operaciones', 1);
IF NOT EXISTS (SELECT 1 FROM cm.Rol WHERE Codigo = 'GERENTE_LEGAL')
    INSERT INTO cm.Rol (Codigo, Nombre, Activo) VALUES ('GERENTE_LEGAL', N'Gerente Legal', 1);
IF NOT EXISTS (SELECT 1 FROM cm.Rol WHERE Codigo = 'GERENTE_INVERSION_PRIVADA')
    INSERT INTO cm.Rol (Codigo, Nombre, Activo) VALUES ('GERENTE_INVERSION_PRIVADA', N'Gerente de Inversión Privada', 1);
