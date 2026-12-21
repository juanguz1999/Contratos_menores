IF OBJECT_ID(N'cm.ConfiguracionCorreoSistema', N'U') IS NULL
BEGIN
    CREATE TABLE cm.ConfiguracionCorreoSistema (
        Id int NOT NULL PRIMARY KEY CHECK (Id = 1),
        Habilitado bit NOT NULL,
        Html nvarchar(max) NOT NULL,
        Version int NOT NULL,
        ModificadoPorId bigint NULL REFERENCES cm.Usuario(UsuarioId)
    )
END
IF NOT EXISTS (SELECT 1 FROM cm.ConfiguracionCorreoSistema WHERE Id = 1)
    INSERT cm.ConfiguracionCorreoSistema (Id, Habilitado, Html, Version) VALUES (1, 1, N'', 0)
IF OBJECT_ID(N'cm.VersionCorreoSistema', N'U') IS NULL
BEGIN
    CREATE TABLE cm.VersionCorreoSistema (
        Version int NOT NULL PRIMARY KEY,
        Habilitado bit NOT NULL,
        Html nvarchar(max) NOT NULL,
        UsuarioId bigint NOT NULL REFERENCES cm.Usuario(UsuarioId),
        Motivo nvarchar(500) NOT NULL,
        Fecha datetime2 NOT NULL DEFAULT SYSDATETIME()
    )
END
