-- Flujo estructurado TDR/EETT. Migración aditiva y repetible, sin tocar el ERP.
IF NOT EXISTS (SELECT 1 FROM cm.Rol WHERE Codigo='SSOMA')
    INSERT INTO cm.Rol (Codigo, Nombre, Activo) VALUES ('SSOMA', 'SSOMA', 1);
IF EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_Usuario_Rol')
    ALTER TABLE cm.Usuario DROP CONSTRAINT CK_Usuario_Rol;
IF COL_LENGTH('cm.TdrFirmado','DatosJson') IS NULL
    ALTER TABLE cm.TdrFirmado ADD DatosJson NVARCHAR(MAX) NULL;
IF COL_LENGTH('cm.TdrFirmado','Edicion') IS NULL
    ALTER TABLE cm.TdrFirmado ADD Edicion INT NOT NULL CONSTRAINT DF_TdrFirmado_Edicion DEFAULT(0);
IF EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_TdrFirmado_Estado')
    ALTER TABLE cm.TdrFirmado DROP CONSTRAINT CK_TdrFirmado_Estado;
ALTER TABLE cm.TdrFirmado ADD CONSTRAINT CK_TdrFirmado_Estado CHECK (Estado IN ('BORRADOR','PENDIENTE_VERIFICACION','OBSERVADO','PENDIENTE_FIRMA','CONFORME'));
IF COL_LENGTH('cm.Expediente','DatosTecnicosJson') IS NULL
    ALTER TABLE cm.Expediente ADD DatosTecnicosJson NVARCHAR(MAX) NULL;
IF COL_LENGTH('cm.Expediente','CopiaSsoma') IS NULL
    ALTER TABLE cm.Expediente ADD CopiaSsoma BIT NOT NULL CONSTRAINT DF_Expediente_CopiaSsoma DEFAULT(0);
IF COL_LENGTH('cm.Proveedor','RepresentanteLegal') IS NULL
    ALTER TABLE cm.Proveedor ADD RepresentanteLegal NVARCHAR(250) NULL;
IF COL_LENGTH('cm.Proveedor','RepresentanteDocumento') IS NULL
    ALTER TABLE cm.Proveedor ADD RepresentanteDocumento VARCHAR(20) NULL;
IF COL_LENGTH('cm.Proveedor','DomicilioLegal') IS NULL
    ALTER TABLE cm.Proveedor ADD DomicilioLegal NVARCHAR(500) NULL;
IF COL_LENGTH('cm.Proveedor','DatosEmpresaJson') IS NULL
    ALTER TABLE cm.Proveedor ADD DatosEmpresaJson NVARCHAR(MAX) NULL;
GO
IF OBJECT_ID('cm.TdrDatosVersion','U') IS NULL
CREATE TABLE cm.TdrDatosVersion (
    TdrDatosVersionId BIGINT IDENTITY PRIMARY KEY, TdrFirmadoId BIGINT NOT NULL REFERENCES cm.TdrFirmado(TdrFirmadoId),
    Edicion INT NOT NULL, Version INT NOT NULL, DatosJson NVARCHAR(MAX) NOT NULL, CambiosJson NVARCHAR(MAX) NOT NULL,
    UsuarioId BIGINT NOT NULL REFERENCES cm.Usuario(UsuarioId), Fecha DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
    CONSTRAINT UQ_TdrDatosVersion_Edicion UNIQUE(TdrFirmadoId,Edicion),
    CONSTRAINT CK_TdrDatosVersion_Json CHECK(ISJSON(DatosJson)=1 AND ISJSON(CambiosJson)=1)
);
IF OBJECT_ID('cm.TdrRevisionPaso','U') IS NULL
CREATE TABLE cm.TdrRevisionPaso (
    TdrRevisionPasoId BIGINT IDENTITY PRIMARY KEY, TdrFirmadoId BIGINT NOT NULL REFERENCES cm.TdrFirmado(TdrFirmadoId),
    Version INT NOT NULL, Orden INT NOT NULL, Rol VARCHAR(40) NOT NULL REFERENCES cm.Rol(Codigo), Dias INT NOT NULL,
    Inicio DATETIME2 NULL, Vence DATETIME2 NULL, Estado VARCHAR(20) NOT NULL DEFAULT 'PENDIENTE',
    UsuarioId BIGINT NULL REFERENCES cm.Usuario(UsuarioId), Campo VARCHAR(80) NULL, Observacion NVARCHAR(MAX) NULL, Fecha DATETIME2 NULL,
    CONSTRAINT UQ_TdrRevisionPaso_Orden UNIQUE(TdrFirmadoId,Version,Orden),
    CONSTRAINT CK_TdrRevisionPaso_Dias CHECK(Dias BETWEEN 1 AND 365),
    CONSTRAINT CK_TdrRevisionPaso_Estado CHECK(Estado IN ('PENDIENTE','CONFORME','OBSERVADO'))
);
IF OBJECT_ID('cm.TdrAviso','U') IS NULL
CREATE TABLE cm.TdrAviso (
    TdrAvisoId BIGINT IDENTITY PRIMARY KEY, Clave VARCHAR(150) NOT NULL UNIQUE,
    TdrFirmadoId BIGINT NOT NULL REFERENCES cm.TdrFirmado(TdrFirmadoId), Destinatarios NVARCHAR(MAX) NOT NULL,
    Asunto NVARCHAR(300) NOT NULL, Cuerpo NVARCHAR(MAX) NOT NULL, Estado VARCHAR(20) NOT NULL DEFAULT 'PENDIENTE',
    Intentos INT NOT NULL DEFAULT 0, Proximo DATETIME2 NOT NULL DEFAULT SYSDATETIME(), Error NVARCHAR(300) NULL
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='IX_TdrAviso_Pendiente' AND object_id=OBJECT_ID('cm.TdrAviso'))
    CREATE INDEX IX_TdrAviso_Pendiente ON cm.TdrAviso(Estado, Proximo);

IF COL_LENGTH('cm.TdrFirmado','ClaveCreacion') IS NULL
    ALTER TABLE cm.TdrFirmado ADD ClaveCreacion VARCHAR(64) NULL;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='UX_TdrFirmado_ClaveCreacion' AND object_id=OBJECT_ID('cm.TdrFirmado'))
    CREATE UNIQUE INDEX UX_TdrFirmado_ClaveCreacion ON cm.TdrFirmado(ClaveCreacion) WHERE ClaveCreacion IS NOT NULL;
