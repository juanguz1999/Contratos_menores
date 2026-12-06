ALTER TABLE cm.TdrFirmado ADD AnexosConfirmados bit NOT NULL
    CONSTRAINT DF_TdrFirmado_AnexosConfirmados DEFAULT (0);
GO
-- Los documentos ya vinculados completaron históricamente esta etapa.
UPDATE cm.TdrFirmado SET AnexosConfirmados = 1 WHERE ExpedienteId IS NOT NULL;
