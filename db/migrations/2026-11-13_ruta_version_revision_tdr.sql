-- Cada paso pertenece a una ruta concreta de la versión del documento.
IF COL_LENGTH('cm.TdrRevisionPaso', 'RutaVersion') IS NULL
    ALTER TABLE cm.TdrRevisionPaso ADD RutaVersion INT NOT NULL
        CONSTRAINT DF_TdrRevisionPaso_RutaVersion DEFAULT (1) WITH VALUES;

IF EXISTS (SELECT 1 FROM sys.key_constraints WHERE name = 'UQ_TdrRevisionPaso_Orden')
    ALTER TABLE cm.TdrRevisionPaso DROP CONSTRAINT UQ_TdrRevisionPaso_Orden;

IF NOT EXISTS (SELECT 1 FROM sys.key_constraints WHERE name = 'UQ_TdrRevisionPaso_Orden')
    ALTER TABLE cm.TdrRevisionPaso ADD CONSTRAINT UQ_TdrRevisionPaso_Orden
        UNIQUE (TdrFirmadoId, Version, RutaVersion, Orden);
