-- Sugerencias de proveedores del SEACE (app/services/sugerencias_seace.py):
-- solo el resultado final de la búsqueda en línea en la API OCDS del OECE
-- (no se guarda ninguna base del SEACE). Una fila por expediente; volver a
-- buscar actualiza la misma fila. Repetible: solo crea lo que falta.

IF OBJECT_ID('cm.SugerenciaSeace', 'U') IS NULL
CREATE TABLE cm.SugerenciaSeace (
    SugerenciaSeaceId BIGINT IDENTITY(1,1) NOT NULL,
    ExpedienteId BIGINT NOT NULL,
    Estado VARCHAR(20) NOT NULL CONSTRAINT DF_SugerenciaSeace_Estado DEFAULT ('PROCESANDO'),
    Terminos NVARCHAR(500) NULL,
    -- {"proveedores": [...], "terminos": [...], "meses": 6, "paginas": ...}
    ResultadoJson NVARCHAR(MAX) NULL,
    Mensaje NVARCHAR(500) NULL,
    FechaInicio DATETIME2 NOT NULL CONSTRAINT DF_SugerenciaSeace_FechaInicio DEFAULT (SYSDATETIME()),
    FechaFin DATETIME2 NULL,
    CONSTRAINT PK_SugerenciaSeace PRIMARY KEY (SugerenciaSeaceId),
    CONSTRAINT UQ_SugerenciaSeace_Expediente UNIQUE (ExpedienteId),
    CONSTRAINT FK_SugerenciaSeace_Expediente FOREIGN KEY (ExpedienteId) REFERENCES cm.Expediente (ExpedienteId),
    CONSTRAINT CK_SugerenciaSeace_Estado CHECK (Estado IN ('PROCESANDO', 'LISTO', 'ERROR'))
);
