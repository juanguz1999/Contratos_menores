IF OBJECT_ID('cm.ConfiguracionRevisionPaso', 'U') IS NOT NULL
BEGIN
    IF EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_ConfiguracionRevisionPaso_Tipo'
               AND parent_object_id = OBJECT_ID('cm.ConfiguracionRevisionPaso'))
        ALTER TABLE cm.ConfiguracionRevisionPaso DROP CONSTRAINT CK_ConfiguracionRevisionPaso_Tipo

    IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_ConfiguracionRevisionPaso_Tipo'
                   AND parent_object_id = OBJECT_ID('cm.ConfiguracionRevisionPaso'))
        ALTER TABLE cm.ConfiguracionRevisionPaso ADD CONSTRAINT CK_ConfiguracionRevisionPaso_Tipo
            CHECK (Tipo IN ('TDR', 'EETT', 'FICHA'))
END
