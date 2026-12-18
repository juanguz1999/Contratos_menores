IF OBJECT_ID('cm.SesionUsuario', 'U') IS NULL
BEGIN
    CREATE TABLE cm.SesionUsuario (
        TokenHash VARCHAR(64) NOT NULL CONSTRAINT PK_SesionUsuario PRIMARY KEY,
        UsuarioId BIGINT NOT NULL,
        Expira DATETIME2 NOT NULL,
        Revocada BIT NOT NULL CONSTRAINT DF_SesionUsuario_Revocada DEFAULT (0),
        CONSTRAINT FK_SesionUsuario_Usuario FOREIGN KEY (UsuarioId) REFERENCES cm.Usuario(UsuarioId)
    )
    CREATE INDEX IX_SesionUsuario_Expira ON cm.SesionUsuario(Expira)
END
