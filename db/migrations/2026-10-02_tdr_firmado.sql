-- TDR / EETT firmados: apartado independiente del generador y previo al
-- requerimiento. El área usuaria sube el PDF firmado por su especialista;
-- el analista de compras lo verifica (CONFORME u OBSERVADO). Solo un TDR o
-- EETT CONFORME y todavía no usado permite crear un expediente.
--
--   PENDIENTE_VERIFICACION -> el analista decide:
--     CONFORME   -> queda disponible para crear el expediente (ExpedienteId
--                   se completa al usarlo; un TDR solo respalda un expediente)
--     OBSERVADO  -> quien lo cargó sube una nueva versión -> PENDIENTE_VERIFICACION

CREATE TABLE cm.TdrFirmado (
    TdrFirmadoId BIGINT IDENTITY(1,1) NOT NULL,
    Codigo VARCHAR(30) NOT NULL,
    TipoDocumento VARCHAR(10) NOT NULL,
    Denominacion NVARCHAR(500) NOT NULL,
    AreaUsuaria NVARCHAR(300) NULL,
    EspecialistaFirmante NVARCHAR(250) NULL,
    Estado VARCHAR(30) NOT NULL CONSTRAINT DF_TdrFirmado_Estado DEFAULT ('PENDIENTE_VERIFICACION'),
    Version INT NOT NULL CONSTRAINT DF_TdrFirmado_Version DEFAULT (1),
    NombreArchivo NVARCHAR(500) NOT NULL,
    UrlArchivo VARCHAR(1000) NOT NULL,
    HashSHA256 VARCHAR(64) NULL,
    TamanoBytes BIGINT NULL,
    CargadoPorId BIGINT NOT NULL,
    FechaCarga DATETIME2 NOT NULL CONSTRAINT DF_TdrFirmado_FechaCarga DEFAULT (SYSDATETIME()),
    VerificadoPorId BIGINT NULL,
    FechaVerificacion DATETIME2 NULL,
    ObservacionVerificacion NVARCHAR(MAX) NULL,
    ExpedienteId BIGINT NULL,
    FechaCreacion DATETIME2 NOT NULL CONSTRAINT DF_TdrFirmado_FechaCreacion DEFAULT (SYSDATETIME()),
    VersionFila ROWVERSION NOT NULL,
    CONSTRAINT PK_TdrFirmado PRIMARY KEY (TdrFirmadoId),
    CONSTRAINT UQ_TdrFirmado_Codigo UNIQUE (Codigo),
    CONSTRAINT FK_TdrFirmado_CargadoPor FOREIGN KEY (CargadoPorId) REFERENCES cm.Usuario (UsuarioId),
    CONSTRAINT FK_TdrFirmado_VerificadoPor FOREIGN KEY (VerificadoPorId) REFERENCES cm.Usuario (UsuarioId),
    CONSTRAINT FK_TdrFirmado_Expediente FOREIGN KEY (ExpedienteId) REFERENCES cm.Expediente (ExpedienteId),
    CONSTRAINT CK_TdrFirmado_Tipo CHECK (TipoDocumento IN ('TDR', 'EETT')),
    CONSTRAINT CK_TdrFirmado_Estado CHECK (Estado IN ('PENDIENTE_VERIFICACION', 'OBSERVADO', 'CONFORME'))
);

-- Un TDR solo respalda un expediente. Índice único FILTRADO y no una
-- restricción UNIQUE: en SQL Server UNIQUE trata los NULL como iguales y
-- solo permitiría un TDR sin expediente a la vez.
CREATE UNIQUE INDEX UX_TdrFirmado_Expediente
    ON cm.TdrFirmado (ExpedienteId) WHERE ExpedienteId IS NOT NULL;

CREATE INDEX IX_TdrFirmado_Estado ON cm.TdrFirmado (Estado, ExpedienteId);
CREATE INDEX IX_TdrFirmado_CargadoPor ON cm.TdrFirmado (CargadoPorId);

-- Historial: cada carga (con su archivo, para poder volver a ver versiones
-- anteriores) y cada decisión del analista.
CREATE TABLE cm.TdrFirmadoRevision (
    TdrFirmadoRevisionId BIGINT IDENTITY(1,1) NOT NULL,
    TdrFirmadoId BIGINT NOT NULL,
    Version INT NOT NULL,
    Accion VARCHAR(30) NOT NULL,
    Comentario NVARCHAR(MAX) NULL,
    NombreArchivo NVARCHAR(500) NULL,
    UrlArchivo VARCHAR(1000) NULL,
    HashSHA256 VARCHAR(64) NULL,
    UsuarioId BIGINT NOT NULL,
    Fecha DATETIME2 NOT NULL CONSTRAINT DF_TdrFirmadoRevision_Fecha DEFAULT (SYSDATETIME()),
    CONSTRAINT PK_TdrFirmadoRevision PRIMARY KEY (TdrFirmadoRevisionId),
    CONSTRAINT FK_TdrFirmadoRevision_Tdr FOREIGN KEY (TdrFirmadoId) REFERENCES cm.TdrFirmado (TdrFirmadoId),
    CONSTRAINT FK_TdrFirmadoRevision_Usuario FOREIGN KEY (UsuarioId) REFERENCES cm.Usuario (UsuarioId),
    CONSTRAINT CK_TdrFirmadoRevision_Accion CHECK (Accion IN ('CARGA', 'NUEVA_VERSION', 'CONFORME', 'OBSERVADO', 'USADO_EN_EXPEDIENTE'))
);

CREATE INDEX IX_TdrFirmadoRevision_Tdr ON cm.TdrFirmadoRevision (TdrFirmadoId);
