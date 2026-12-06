-- Revisión del supervisor y selección de proveedor.
--
-- Reutiliza los estados ya permitidos por CK_Expediente_Estado (no se
-- agrega ningún valor nuevo a esa restricción):
--   PENDIENTE_EVALUACION / EN_EVALUACION -> el analista envía a revisión ->
--   PENDIENTE_VALIDACION_TECNICA -> el supervisor decide:
--     APROBADO                    -> PENDIENTE_CUADRO_COMPARATIVO
--     DEVUELTO_CON_OBSERVACIONES  -> PENDIENTE_EVALUACION
--     RECHAZADO                   -> CANCELADO
--   Con el expediente en PENDIENTE_CUADRO_COMPARATIVO, el analista registra
--   la selección del proveedor -> PROVEEDOR_SELECCIONADO.

CREATE TABLE cm.RevisionSupervisor (
    RevisionSupervisorId BIGINT IDENTITY(1,1) NOT NULL,
    ExpedienteId BIGINT NOT NULL,
    Decision VARCHAR(40) NOT NULL,
    Observaciones NVARCHAR(MAX) NULL,
    EstadoExpedienteAnterior VARCHAR(50) NOT NULL,
    SupervisorId BIGINT NOT NULL,
    FechaRevision DATETIME2 NOT NULL CONSTRAINT DF_RevisionSupervisor_FechaRevision DEFAULT (SYSDATETIME()),
    VersionFila ROWVERSION NOT NULL,
    CONSTRAINT PK_RevisionSupervisor PRIMARY KEY (RevisionSupervisorId),
    CONSTRAINT FK_RevisionSupervisor_Expediente FOREIGN KEY (ExpedienteId) REFERENCES cm.Expediente (ExpedienteId),
    CONSTRAINT FK_RevisionSupervisor_Supervisor FOREIGN KEY (SupervisorId) REFERENCES cm.Usuario (UsuarioId),
    CONSTRAINT CK_RevisionSupervisor_Decision CHECK (Decision IN ('APROBADO', 'DEVUELTO_CON_OBSERVACIONES', 'RECHAZADO'))
);

CREATE TABLE cm.SeleccionProveedor (
    SeleccionProveedorId BIGINT IDENTITY(1,1) NOT NULL,
    ExpedienteId BIGINT NOT NULL,
    ParticipanteExpedienteId BIGINT NOT NULL,
    MontoSeleccionado DECIMAL(18, 2) NOT NULL,
    Moneda VARCHAR(10) NULL,
    FechaSeleccion DATETIME2 NOT NULL CONSTRAINT DF_SeleccionProveedor_FechaSeleccion DEFAULT (SYSDATETIME()),
    AnalistaResponsableId BIGINT NOT NULL,
    SupervisorAprobadorId BIGINT NOT NULL,
    RevisionSupervisorId BIGINT NULL,
    SustentoSeleccion NVARCHAR(MAX) NOT NULL,
    ResultadoOtrosParticipantes NVARCHAR(MAX) NULL,
    FechaCreacion DATETIME2 NOT NULL CONSTRAINT DF_SeleccionProveedor_FechaCreacion DEFAULT (SYSDATETIME()),
    VersionFila ROWVERSION NOT NULL,
    CONSTRAINT PK_SeleccionProveedor PRIMARY KEY (SeleccionProveedorId),
    CONSTRAINT UQ_SeleccionProveedor_Expediente UNIQUE (ExpedienteId),
    CONSTRAINT FK_SeleccionProveedor_Expediente FOREIGN KEY (ExpedienteId) REFERENCES cm.Expediente (ExpedienteId),
    CONSTRAINT FK_SeleccionProveedor_Participante FOREIGN KEY (ParticipanteExpedienteId) REFERENCES cm.ParticipanteExpediente (ParticipanteExpedienteId),
    CONSTRAINT FK_SeleccionProveedor_Analista FOREIGN KEY (AnalistaResponsableId) REFERENCES cm.Usuario (UsuarioId),
    CONSTRAINT FK_SeleccionProveedor_Supervisor FOREIGN KEY (SupervisorAprobadorId) REFERENCES cm.Usuario (UsuarioId),
    CONSTRAINT FK_SeleccionProveedor_RevisionSupervisor FOREIGN KEY (RevisionSupervisorId) REFERENCES cm.RevisionSupervisor (RevisionSupervisorId)
);
