-- Personas elegidas explícitamente para un rol de firma (IDs de Entra ID).
-- NULL conserva el comportamiento automático por coincidencia de cargo.

IF COL_LENGTH('cm.CargoFirma', 'FirmantesEntra') IS NULL
    ALTER TABLE cm.CargoFirma ADD FirmantesEntra NVARCHAR(MAX) NULL;
GO