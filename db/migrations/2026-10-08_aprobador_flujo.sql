-- Flujos de aprobación configurables por Administración. Aprobación
-- SECUENCIAL: cada fila es un paso con una sola persona; se aprueba en el
-- orden de "Orden" (1, 2, 3...).
--   TDR        -> verificación de los documentos del requerimiento
--                 (TDR/EETT, proveedores propuestos, informe técnico).
--   EXPEDIENTE -> aprobación del expediente antes de cotizar.
-- Si un flujo no tiene filas, el sistema sigue como antes: el TDR lo
-- verifica cualquier analista y el expediente lo aprueban los supervisores
-- según su nivel.

IF OBJECT_ID('cm.AprobadorFlujo', 'U') IS NULL
CREATE TABLE cm.AprobadorFlujo (
    AprobadorFlujoId BIGINT IDENTITY(1,1) NOT NULL,
    Flujo VARCHAR(20) NOT NULL,
    Orden INT NOT NULL,
    UsuarioId BIGINT NOT NULL,
    CreadoPorId BIGINT NULL,
    FechaCreacion DATETIME2 NOT NULL CONSTRAINT DF_AprobadorFlujo_FechaCreacion DEFAULT (SYSDATETIME()),
    CONSTRAINT PK_AprobadorFlujo PRIMARY KEY (AprobadorFlujoId),
    CONSTRAINT FK_AprobadorFlujo_Usuario FOREIGN KEY (UsuarioId) REFERENCES cm.Usuario (UsuarioId),
    CONSTRAINT FK_AprobadorFlujo_CreadoPor FOREIGN KEY (CreadoPorId) REFERENCES cm.Usuario (UsuarioId),
    CONSTRAINT CK_AprobadorFlujo_Flujo CHECK (Flujo IN ('TDR', 'EXPEDIENTE')),
    CONSTRAINT CK_AprobadorFlujo_Orden CHECK (Orden >= 1),
    -- Una persona aparece una sola vez en cada flujo.
    CONSTRAINT UQ_AprobadorFlujo_Usuario UNIQUE (Flujo, UsuarioId)
);
