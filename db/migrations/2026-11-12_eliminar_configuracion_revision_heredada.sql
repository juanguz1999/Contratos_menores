-- ConfiguracionRevisionPaso reemplaza por completo el indicador fijo anterior.
IF OBJECT_ID('cm.ConfiguracionRevisionDocumento', 'U') IS NOT NULL
    DROP TABLE cm.ConfiguracionRevisionDocumento;
GO
