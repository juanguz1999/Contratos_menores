-- Configuración central para próximos envíos. No modifica revisiones existentes.
IF OBJECT_ID('cm.ConfiguracionRevisionDocumento','U') IS NULL
CREATE TABLE cm.ConfiguracionRevisionDocumento (
    Tipo VARCHAR(8) NOT NULL PRIMARY KEY,
    Dias INT NOT NULL CHECK (Dias BETWEEN 1 AND 365),
    RevisarSsoma BIT NOT NULL,
    ModificadoPorId BIGINT NULL REFERENCES cm.Usuario(UsuarioId),
    FechaModificacion DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
    CONSTRAINT CK_RevisionDocumento_Tipo CHECK (Tipo IN ('TDR','EETT')),
    CONSTRAINT CK_RevisionDocumento_Ssoma CHECK (Tipo <> 'TDR' OR RevisarSsoma=1)
);
