IF OBJECT_ID('cm.ConfiguracionSeccionesRevision', 'U') IS NULL
BEGIN
    CREATE TABLE cm.ConfiguracionSeccionesRevision (
        Tipo VARCHAR(8) NOT NULL,
        Rol VARCHAR(40) NOT NULL,
        SeccionesJson NVARCHAR(MAX) NOT NULL,
        ModificadoPorId BIGINT NOT NULL,
        CONSTRAINT PK_ConfiguracionSeccionesRevision PRIMARY KEY (Tipo, Rol),
        CONSTRAINT FK_SeccionesRevision_Rol FOREIGN KEY (Rol) REFERENCES cm.Rol(Codigo),
        CONSTRAINT FK_SeccionesRevision_Usuario FOREIGN KEY (ModificadoPorId) REFERENCES cm.Usuario(UsuarioId)
    )
END
