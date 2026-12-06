-- Sello de firma digital de cada usuario: imagen (PNG con su rúbrica o
-- firma escaneada) y cargo que aparece en el sello al firmar la orden de
-- servicio (Firma Perú, ReFirma o modo prueba). Repetible.
IF OBJECT_ID('cm.SelloFirma', 'U') IS NULL
CREATE TABLE cm.SelloFirma (
    UsuarioId BIGINT NOT NULL,
    ImagenRuta NVARCHAR(500) NULL,
    Cargo NVARCHAR(150) NULL,
    FechaModificacion DATETIME2 NOT NULL CONSTRAINT DF_SelloFirma_Fecha DEFAULT (SYSDATETIME()),
    CONSTRAINT PK_SelloFirma PRIMARY KEY (UsuarioId),
    CONSTRAINT FK_SelloFirma_Usuario FOREIGN KEY (UsuarioId) REFERENCES cm.Usuario (UsuarioId)
);
