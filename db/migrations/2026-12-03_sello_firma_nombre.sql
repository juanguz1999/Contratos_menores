IF COL_LENGTH('cm.SelloFirma', 'Nombre') IS NULL
    ALTER TABLE cm.SelloFirma ADD Nombre NVARCHAR(150) NULL;
