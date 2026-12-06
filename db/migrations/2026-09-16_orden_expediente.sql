-- Registro de la Orden de Compra / Orden de Servicio / Contrato y cierre
-- del expediente.
--
-- Reutiliza los estados ya permitidos por CK_Expediente_Estado (no se
-- agrega ningún valor nuevo a esa restricción; verificado contra la BD
-- real que ya la incluye):
--   PROVEEDOR_SELECCIONADO -> PENDIENTE_ORDEN (ahora, al registrar la
--   selección del proveedor) -> el analista registra la orden ->
--   ORDEN_EMITIDA -> se notifica y cierra el expediente en un solo paso ->
--   ORDEN_NOTIFICADA -> CULMINADO.

CREATE TABLE cm.OrdenExpediente (
    OrdenExpedienteId BIGINT IDENTITY(1,1) NOT NULL,
    ExpedienteId BIGINT NOT NULL,
    ProveedorId BIGINT NOT NULL,
    TipoOrden VARCHAR(20) NOT NULL, -- ORDEN_DE_COMPRA | ORDEN_DE_SERVICIO | CONTRATO
    NumeroOrden VARCHAR(50) NOT NULL,
    FechaEmision DATE NOT NULL,
    Monto DECIMAL(18, 2) NOT NULL,
    Moneda VARCHAR(10) NULL,
    Plazo VARCHAR(150) NULL,
    EstadoOrden VARCHAR(30) NOT NULL CONSTRAINT DF_OrdenExpediente_EstadoOrden DEFAULT ('VIGENTE'),
    RegistradoPorId BIGINT NOT NULL,
    FechaRegistro DATETIME2 NOT NULL CONSTRAINT DF_OrdenExpediente_FechaRegistro DEFAULT (SYSDATETIME()),
    VersionFila ROWVERSION NOT NULL,
    CONSTRAINT PK_OrdenExpediente PRIMARY KEY (OrdenExpedienteId),
    CONSTRAINT UQ_OrdenExpediente_Expediente UNIQUE (ExpedienteId),
    CONSTRAINT FK_OrdenExpediente_Expediente FOREIGN KEY (ExpedienteId) REFERENCES cm.Expediente (ExpedienteId),
    CONSTRAINT FK_OrdenExpediente_Proveedor FOREIGN KEY (ProveedorId) REFERENCES cm.Proveedor (ProveedorId),
    CONSTRAINT FK_OrdenExpediente_Usuario FOREIGN KEY (RegistradoPorId) REFERENCES cm.Usuario (UsuarioId),
    CONSTRAINT CK_OrdenExpediente_TipoOrden CHECK (TipoOrden IN ('ORDEN_DE_COMPRA', 'ORDEN_DE_SERVICIO', 'CONTRATO'))
);
