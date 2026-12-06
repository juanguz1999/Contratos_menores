IF OBJECT_ID('cm.ConfiguracionRevisionPaso', 'U') IS NULL
BEGIN
    CREATE TABLE cm.ConfiguracionRevisionPaso (
        ConfiguracionRevisionPasoId BIGINT IDENTITY(1,1) NOT NULL,
        Tipo VARCHAR(8) NOT NULL,
        Orden INT NOT NULL,
        Rol VARCHAR(40) NOT NULL,
        Dias INT NOT NULL,
        ModificadoPorId BIGINT NULL,
        FechaModificacion DATETIME2 NOT NULL CONSTRAINT DF_ConfiguracionRevisionPaso_Fecha DEFAULT (SYSDATETIME()),
        CONSTRAINT PK_ConfiguracionRevisionPaso PRIMARY KEY (ConfiguracionRevisionPasoId),
        CONSTRAINT FK_ConfiguracionRevisionPaso_Rol FOREIGN KEY (Rol) REFERENCES cm.Rol(Codigo),
        CONSTRAINT FK_ConfiguracionRevisionPaso_Usuario FOREIGN KEY (ModificadoPorId) REFERENCES cm.Usuario(UsuarioId),
        CONSTRAINT CK_ConfiguracionRevisionPaso_Tipo CHECK (Tipo IN ('TDR', 'EETT')),
        CONSTRAINT CK_ConfiguracionRevisionPaso_Orden CHECK (Orden >= 1),
        CONSTRAINT CK_ConfiguracionRevisionPaso_Dias CHECK (Dias BETWEEN 1 AND 365),
        CONSTRAINT UQ_ConfiguracionRevisionPaso_Orden UNIQUE (Tipo, Orden),
        CONSTRAINT UQ_ConfiguracionRevisionPaso_Rol UNIQUE (Tipo, Rol)
    )
END
GO

IF NOT EXISTS (SELECT 1 FROM cm.ConfiguracionRevisionPaso WHERE Tipo = 'TDR')
BEGIN
    DECLARE @DiasTdr INT = COALESCE((SELECT Dias FROM cm.ConfiguracionRevisionDocumento WHERE Tipo = 'TDR'), 2)
    INSERT INTO cm.ConfiguracionRevisionPaso (Tipo, Orden, Rol, Dias)
    VALUES ('TDR',1,'ANALISTA_COMPRAS',@DiasTdr),('TDR',2,'CONTABILIDAD',@DiasTdr),
           ('TDR',3,'PRESUPUESTO',@DiasTdr),('TDR',4,'SSOMA',@DiasTdr)
END
GO

IF NOT EXISTS (SELECT 1 FROM cm.ConfiguracionRevisionPaso WHERE Tipo = 'EETT')
BEGIN
    DECLARE @DiasEett INT = COALESCE((SELECT Dias FROM cm.ConfiguracionRevisionDocumento WHERE Tipo = 'EETT'), 2)
    INSERT INTO cm.ConfiguracionRevisionPaso (Tipo, Orden, Rol, Dias)
    VALUES ('EETT',1,'ANALISTA_COMPRAS',@DiasEett),('EETT',2,'CONTABILIDAD',@DiasEett),
           ('EETT',3,'PRESUPUESTO',@DiasEett)
    IF COALESCE((SELECT RevisarSsoma FROM cm.ConfiguracionRevisionDocumento WHERE Tipo = 'EETT'), 1) = 1
        INSERT INTO cm.ConfiguracionRevisionPaso (Tipo, Orden, Rol, Dias) VALUES ('EETT',4,'SSOMA',@DiasEett)
END
