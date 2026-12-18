-- Conserva el comportamiento anterior: el completado comienza habilitado.
IF OBJECT_ID('cm.ConfiguracionCompletadoIA', 'U') IS NULL
BEGIN
    CREATE TABLE cm.ConfiguracionCompletadoIA (
        Id INT NOT NULL CONSTRAINT PK_ConfiguracionCompletadoIA PRIMARY KEY,
        Habilitado BIT NOT NULL,
        Version INT NOT NULL CONSTRAINT DF_CompletadoIA_Version DEFAULT (0),
        ModificadoPorId BIGINT NULL,
        FechaModificacion DATETIME2 NOT NULL CONSTRAINT DF_CompletadoIA_Fecha DEFAULT (SYSDATETIME()),
        CONSTRAINT CK_CompletadoIA_Singleton CHECK (Id = 1),
        CONSTRAINT FK_CompletadoIA_Usuario FOREIGN KEY (ModificadoPorId) REFERENCES cm.Usuario(UsuarioId)
    )
END
GO
IF NOT EXISTS (SELECT 1 FROM cm.ConfiguracionCompletadoIA WHERE Id = 1)
    INSERT INTO cm.ConfiguracionCompletadoIA (Id, Habilitado, Version) VALUES (1, 1, 0)
