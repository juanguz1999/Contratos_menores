-- Cuadro Multianual de Necesidades (Anexo N.° 02): registro independiente
-- (no ligado a un expediente) de los cuadros subidos como Excel, con sus
-- partidas de gasto ya parseadas para poder consultarlas sin reabrir el
-- archivo original.

CREATE TABLE cm.CuadroNecesidades (
    CuadroNecesidadesId BIGINT IDENTITY(1,1) NOT NULL,
    Periodo INT NOT NULL,
    Entidad VARCHAR(200) NULL,
    NombreArchivo VARCHAR(500) NOT NULL,
    UrlArchivo VARCHAR(1000) NULL,
    HashSHA256 VARCHAR(64) NULL,
    CantidadItems INT NOT NULL CONSTRAINT DF_CuadroNecesidades_CantidadItems DEFAULT (0),
    MontoTotal DECIMAL(18, 2) NOT NULL CONSTRAINT DF_CuadroNecesidades_MontoTotal DEFAULT (0),
    EstadoCuadro VARCHAR(30) NOT NULL CONSTRAINT DF_CuadroNecesidades_EstadoCuadro DEFAULT ('VIGENTE'),
    RegistradoPorId BIGINT NOT NULL,
    FechaRegistro DATETIME2 NOT NULL CONSTRAINT DF_CuadroNecesidades_FechaRegistro DEFAULT (SYSDATETIME()),
    VersionFila ROWVERSION NOT NULL,
    CONSTRAINT PK_CuadroNecesidades PRIMARY KEY (CuadroNecesidadesId),
    CONSTRAINT FK_CuadroNecesidades_Usuario FOREIGN KEY (RegistradoPorId) REFERENCES cm.Usuario (UsuarioId),
    CONSTRAINT CK_CuadroNecesidades_Estado CHECK (EstadoCuadro IN ('VIGENTE', 'REEMPLAZADO'))
);

CREATE TABLE cm.CuadroNecesidadesItem (
    CuadroNecesidadesItemId BIGINT IDENTITY(1,1) NOT NULL,
    CuadroNecesidadesId BIGINT NOT NULL,
    NumeroOrden INT NOT NULL,
    CodigoFF VARCHAR(20) NULL,
    FuenteFinanciamiento VARCHAR(200) NULL,
    CodigoProyecto VARCHAR(50) NULL,
    Proyecto VARCHAR(300) NULL,
    CodigoCentroGestor VARCHAR(50) NULL,
    CentroGestor VARCHAR(300) NULL,
    CodigoAreaUsuaria VARCHAR(50) NULL,
    AreaUsuaria VARCHAR(300) NULL,
    ClasificadorGasto VARCHAR(500) NULL,
    PlanEstrategico VARCHAR(50) NULL,
    Descripcion VARCHAR(1000) NULL,
    Importe DECIMAL(18, 2) NOT NULL CONSTRAINT DF_CuadroNecesidadesItem_Importe DEFAULT (0),
    CONSTRAINT PK_CuadroNecesidadesItem PRIMARY KEY (CuadroNecesidadesItemId),
    CONSTRAINT FK_CuadroNecesidadesItem_Cuadro FOREIGN KEY (CuadroNecesidadesId) REFERENCES cm.CuadroNecesidades (CuadroNecesidadesId)
);

CREATE INDEX IX_CuadroNecesidadesItem_Cuadro ON cm.CuadroNecesidadesItem (CuadroNecesidadesId);
CREATE INDEX IX_CuadroNecesidadesItem_AreaUsuaria ON cm.CuadroNecesidadesItem (CuadroNecesidadesId, AreaUsuaria);
