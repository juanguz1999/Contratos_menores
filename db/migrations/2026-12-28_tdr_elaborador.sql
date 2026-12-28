IF COL_LENGTH('cm.TdrFirmado', 'ElaboradorId') IS NULL
BEGIN
    ALTER TABLE cm.TdrFirmado ADD ElaboradorId BIGINT NULL
    ALTER TABLE cm.TdrFirmado ADD CONSTRAINT FK_TdrFirmado_Elaborador
        FOREIGN KEY (ElaboradorId) REFERENCES cm.Usuario(UsuarioId)
END
GO
