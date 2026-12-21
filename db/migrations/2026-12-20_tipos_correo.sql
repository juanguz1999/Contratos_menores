IF OBJECT_ID(N'cm.ConfiguracionTipoCorreoSistema', N'U') IS NULL
BEGIN
    CREATE TABLE cm.ConfiguracionTipoCorreoSistema (
        Codigo varchar(80) NOT NULL PRIMARY KEY,
        Habilitado bit NOT NULL,
        Html nvarchar(max) NOT NULL,
        Asunto nvarchar(500) NOT NULL,
        Version int NOT NULL,
        ModificadoPorId bigint NULL REFERENCES cm.Usuario(UsuarioId)
    )
END
IF OBJECT_ID(N'cm.VersionTipoCorreoSistema', N'U') IS NULL
BEGIN
    CREATE TABLE cm.VersionTipoCorreoSistema (
        Codigo varchar(80) NOT NULL,
        Version int NOT NULL,
        Habilitado bit NOT NULL,
        Html nvarchar(max) NOT NULL,
        Asunto nvarchar(500) NOT NULL,
        UsuarioId bigint NOT NULL REFERENCES cm.Usuario(UsuarioId),
        Motivo nvarchar(500) NOT NULL,
        Fecha datetime2 NOT NULL DEFAULT SYSDATETIME(),
        CONSTRAINT PK_VersionTipoCorreoSistema PRIMARY KEY (Codigo, Version)
    )
END
