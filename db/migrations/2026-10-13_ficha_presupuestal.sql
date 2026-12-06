-- Ficha de autorización (ficha presupuestal): tras seleccionar al proveedor
-- el analista la genera y la envía a Presupuesto; con su aprobación se
-- habilita la orden. Rol nuevo PRESUPUESTO. Repetible: solo agrega lo que falta.

-- El rol principal del usuario (RolAplicacion) puede ser PRESUPUESTO.
IF EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_Usuario_Rol' AND definition NOT LIKE '%PRESUPUESTO%')
    ALTER TABLE cm.Usuario DROP CONSTRAINT CK_Usuario_Rol;
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_Usuario_Rol')
    ALTER TABLE cm.Usuario ADD CONSTRAINT CK_Usuario_Rol CHECK (RolAplicacion IN ('USUARIO', 'CONSULTA', 'SUPERVISOR', 'ANALISTA_COMPRAS', 'ADMINISTRADOR', 'PRESUPUESTO'));

IF OBJECT_ID('cm.FichaPresupuestal', 'U') IS NULL
CREATE TABLE cm.FichaPresupuestal (
    FichaPresupuestalId BIGINT IDENTITY(1,1) NOT NULL,
    ExpedienteId BIGINT NOT NULL,
    Fecha DATE NOT NULL,
    PlazoDias INT NULL,
    Monto DECIMAL(18,2) NOT NULL,
    Moneda VARCHAR(10) NULL,
    Observaciones NVARCHAR(1000) NULL,
    -- {"2026": [ene..dic], "2027": [...]}: afectación del calendario de compromisos.
    CalendarioJson NVARCHAR(MAX) NULL,
    Estado VARCHAR(20) NOT NULL CONSTRAINT DF_FichaPresupuestal_Estado DEFAULT ('PENDIENTE'),
    DocumentoId BIGINT NULL,
    EnviadaPorId BIGINT NOT NULL,
    FechaEnvio DATETIME2 NOT NULL CONSTRAINT DF_FichaPresupuestal_FechaEnvio DEFAULT (SYSDATETIME()),
    RevisadaPorId BIGINT NULL,
    FechaRevision DATETIME2 NULL,
    ObservacionRevision NVARCHAR(1000) NULL,
    CONSTRAINT PK_FichaPresupuestal PRIMARY KEY (FichaPresupuestalId),
    CONSTRAINT UQ_FichaPresupuestal_Expediente UNIQUE (ExpedienteId),
    CONSTRAINT FK_FichaPresupuestal_Expediente FOREIGN KEY (ExpedienteId) REFERENCES cm.Expediente (ExpedienteId),
    CONSTRAINT FK_FichaPresupuestal_Documento FOREIGN KEY (DocumentoId) REFERENCES cm.Documento (DocumentoId),
    CONSTRAINT FK_FichaPresupuestal_EnviadaPor FOREIGN KEY (EnviadaPorId) REFERENCES cm.Usuario (UsuarioId),
    CONSTRAINT FK_FichaPresupuestal_RevisadaPor FOREIGN KEY (RevisadaPorId) REFERENCES cm.Usuario (UsuarioId),
    CONSTRAINT CK_FichaPresupuestal_Estado CHECK (Estado IN ('PENDIENTE', 'APROBADA', 'OBSERVADA'))
);
