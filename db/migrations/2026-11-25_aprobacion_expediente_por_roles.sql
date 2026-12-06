IF OBJECT_ID('cm.ConfiguracionAprobacionPaso', 'U') IS NULL
BEGIN
    CREATE TABLE cm.ConfiguracionAprobacionPaso (
        ConfiguracionAprobacionPasoId BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        Orden INT NOT NULL,
        Rol VARCHAR(40) NOT NULL,
        ModificadoPorId BIGINT NULL,
        FechaModificacion DATETIME2 NOT NULL CONSTRAINT DF_ConfiguracionAprobacionPaso_Fecha DEFAULT (SYSDATETIME()),
        CONSTRAINT FK_ConfiguracionAprobacionPaso_Rol FOREIGN KEY (Rol) REFERENCES cm.Rol(Codigo),
        CONSTRAINT FK_ConfiguracionAprobacionPaso_Usuario FOREIGN KEY (ModificadoPorId) REFERENCES cm.Usuario(UsuarioId),
        CONSTRAINT UQ_ConfiguracionAprobacionPaso_Orden UNIQUE (Orden),
        CONSTRAINT UQ_ConfiguracionAprobacionPaso_Rol UNIQUE (Rol),
        CONSTRAINT CK_ConfiguracionAprobacionPaso_Orden CHECK (Orden >= 1)
    )
END
GO

-- Conserva el flujo vigente cuando su único aprobador tiene el rol Gerente.
-- En otros casos la ruta anterior sigue operativa hasta configurar roles.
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
