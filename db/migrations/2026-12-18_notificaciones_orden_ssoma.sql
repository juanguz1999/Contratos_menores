IF OBJECT_ID(N'cm.ConfiguracionAvisoSSOMA', N'U') IS NULL
BEGIN
    CREATE TABLE cm.ConfiguracionAvisoSSOMA (
        Id int NOT NULL CONSTRAINT PK_ConfiguracionAvisoSSOMA PRIMARY KEY,
        Habilitado bit NOT NULL,
        Version int NOT NULL CONSTRAINT DF_ConfiguracionAvisoSSOMA_Version DEFAULT 0,
        ModificadoPorId bigint NULL REFERENCES cm.Usuario(UsuarioId),
        FechaModificacion datetime2 NOT NULL DEFAULT SYSDATETIME(),
        CONSTRAINT CK_ConfiguracionAvisoSSOMA_Unica CHECK (Id = 1)
    )
END
IF NOT EXISTS (SELECT 1 FROM cm.ConfiguracionAvisoSSOMA WHERE Id = 1)
    INSERT INTO cm.ConfiguracionAvisoSSOMA (Id, Habilitado, Version) VALUES (1, 1, 0)

IF OBJECT_ID(N'cm.SolicitudAvisoSSOMA', N'U') IS NULL
BEGIN
    CREATE TABLE cm.SolicitudAvisoSSOMA (
        TdrFirmadoId bigint NOT NULL REFERENCES cm.TdrFirmado(TdrFirmadoId),
        Version int NOT NULL,
        RutaVersion int NOT NULL,
        UsuarioId bigint NOT NULL REFERENCES cm.Usuario(UsuarioId),
        Recibir bit NOT NULL,
        Fecha datetime2 NOT NULL DEFAULT SYSDATETIME(),
        CONSTRAINT PK_SolicitudAvisoSSOMA PRIMARY KEY (TdrFirmadoId, Version, RutaVersion)
    )
END
