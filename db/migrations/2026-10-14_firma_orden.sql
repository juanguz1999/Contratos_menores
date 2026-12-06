-- Firma digital de la orden de servicio (Firma Perú - componente web): la
-- firman en secuencia el analista, el Jefe de Logística y el Gerente. Roles
-- nuevos JEFE_LOGISTICA y GERENTE. Repetible: solo agrega lo que falta.

-- El rol principal del usuario (RolAplicacion) puede ser JEFE_LOGISTICA o GERENTE.
IF EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_Usuario_Rol' AND definition NOT LIKE '%JEFE_LOGISTICA%')
    ALTER TABLE cm.Usuario DROP CONSTRAINT CK_Usuario_Rol;
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_Usuario_Rol')
    ALTER TABLE cm.Usuario ADD CONSTRAINT CK_Usuario_Rol CHECK (RolAplicacion IN ('USUARIO', 'CONSULTA', 'SUPERVISOR', 'ANALISTA_COMPRAS', 'ADMINISTRADOR', 'PRESUPUESTO', 'JEFE_LOGISTICA', 'GERENTE'));

-- Un paso de firma por fila (1 analista, 2 jefe, 3 gerente). DocumentoId es
-- el PDF tras esa firma; TokenHash/TokenExpira, el enlace de un solo uso con
-- el que el firmador de Firma Perú descarga y sube el documento.
IF OBJECT_ID('cm.FirmaOrden', 'U') IS NULL
CREATE TABLE cm.FirmaOrden (
    FirmaOrdenId BIGINT IDENTITY(1,1) NOT NULL,
    OrdenExpedienteId BIGINT NOT NULL,
    Paso INT NOT NULL,
    Rol VARCHAR(30) NOT NULL,
    Estado VARCHAR(20) NOT NULL CONSTRAINT DF_FirmaOrden_Estado DEFAULT ('PENDIENTE'),
    UsuarioId BIGINT NULL,
    FechaFirma DATETIME2 NULL,
    Firmante NVARCHAR(300) NULL,
    DocumentoId BIGINT NULL,
    TokenHash VARCHAR(64) NULL,
    TokenUsuarioId BIGINT NULL,
    TokenExpira DATETIME2 NULL,
    CONSTRAINT PK_FirmaOrden PRIMARY KEY (FirmaOrdenId),
    CONSTRAINT UQ_FirmaOrden_Paso UNIQUE (OrdenExpedienteId, Paso),
    CONSTRAINT FK_FirmaOrden_Orden FOREIGN KEY (OrdenExpedienteId) REFERENCES cm.OrdenExpediente (OrdenExpedienteId),
    CONSTRAINT FK_FirmaOrden_Usuario FOREIGN KEY (UsuarioId) REFERENCES cm.Usuario (UsuarioId),
    CONSTRAINT FK_FirmaOrden_TokenUsuario FOREIGN KEY (TokenUsuarioId) REFERENCES cm.Usuario (UsuarioId),
    CONSTRAINT FK_FirmaOrden_Documento FOREIGN KEY (DocumentoId) REFERENCES cm.Documento (DocumentoId),
    CONSTRAINT CK_FirmaOrden_Estado CHECK (Estado IN ('PENDIENTE', 'FIRMADA'))
);
