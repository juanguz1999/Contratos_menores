ALTER TABLE cm.TdrFirmado ADD ProveedoresFirmado bit NOT NULL
    CONSTRAINT DF_TdrFirmado_ProveedoresFirmado DEFAULT (0);
ALTER TABLE cm.TdrFirmado ADD ProveedoresFirmaTokenHash varchar(64) NULL;
ALTER TABLE cm.TdrFirmado ADD ProveedoresFirmaTokenExpira datetime NULL;
ALTER TABLE cm.TdrFirmado ADD ProveedoresFirmaUsuarioId bigint NULL;
ALTER TABLE cm.TdrFirmado ADD CONSTRAINT FK_TdrFirmado_ProveedoresFirmaUsuario
    FOREIGN KEY (ProveedoresFirmaUsuarioId) REFERENCES cm.Usuario(UsuarioId);
UPDATE cm.TdrFirmado SET AnexosConfirmados = 0
WHERE ProveedoresUrlArchivo IS NOT NULL AND ExpedienteId IS NULL;
