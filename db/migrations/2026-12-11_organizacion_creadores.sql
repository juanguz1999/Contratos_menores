-- Instantáneas del creador: no inferir el pasado desde su organización actual.
-- NVARCHAR conserva nombres y caracteres del directorio corporativo.
IF COL_LENGTH('cm.TdrFirmado', 'CreadorGerencia') IS NULL
    ALTER TABLE cm.TdrFirmado ADD CreadorGerencia NVARCHAR(300) NULL;
IF COL_LENGTH('cm.TdrFirmado', 'CreadorArea') IS NULL
    ALTER TABLE cm.TdrFirmado ADD CreadorArea NVARCHAR(300) NULL;
IF COL_LENGTH('cm.Expediente', 'CreadorGerencia') IS NULL
    ALTER TABLE cm.Expediente ADD CreadorGerencia NVARCHAR(300) NULL;
IF COL_LENGTH('cm.Expediente', 'CreadorArea') IS NULL
    ALTER TABLE cm.Expediente ADD CreadorArea NVARCHAR(300) NULL;
