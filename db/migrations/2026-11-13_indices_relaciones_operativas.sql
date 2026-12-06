-- Índices para relaciones operativas consultadas por bandejas, seguimiento y firmas.
-- Se omiten FKs de catálogos de baja cardinalidad para evitar sobreindexación.

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('cm.Auditoria') AND name='IX_Auditoria_UsuarioId')
    CREATE INDEX IX_Auditoria_UsuarioId ON cm.Auditoria (UsuarioId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('cm.CriterioEvaluacion') AND name='IX_CriterioEvaluacion_ExpedienteId')
    CREATE INDEX IX_CriterioEvaluacion_ExpedienteId ON cm.CriterioEvaluacion (ExpedienteId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('cm.Documento') AND name='IX_Documento_CargadoPorId')
    CREATE INDEX IX_Documento_CargadoPorId ON cm.Documento (CargadoPorId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('cm.Documento') AND name='IX_Documento_ProveedorId')
    CREATE INDEX IX_Documento_ProveedorId ON cm.Documento (ProveedorId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('cm.FichaPresupuestal') AND name='IX_FichaPresupuestal_DocumentoId')
    CREATE INDEX IX_FichaPresupuestal_DocumentoId ON cm.FichaPresupuestal (DocumentoId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('cm.FirmaOrden') AND name='IX_FirmaOrden_DocumentoId')
    CREATE INDEX IX_FirmaOrden_DocumentoId ON cm.FirmaOrden (DocumentoId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('cm.FirmaOrden') AND name='IX_FirmaOrden_UsuarioId')
    CREATE INDEX IX_FirmaOrden_UsuarioId ON cm.FirmaOrden (UsuarioId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('cm.OrdenExpediente') AND name='IX_OrdenExpediente_ProveedorId')
    CREATE INDEX IX_OrdenExpediente_ProveedorId ON cm.OrdenExpediente (ProveedorId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('cm.ParticipanteExpediente') AND name='IX_ParticipanteExpediente_ProveedorId')
    CREATE INDEX IX_ParticipanteExpediente_ProveedorId ON cm.ParticipanteExpediente (ProveedorId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('cm.RevisionAprobador') AND name='IX_RevisionAprobador_AprobadorId')
    CREATE INDEX IX_RevisionAprobador_AprobadorId ON cm.RevisionAprobador (AprobadorId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('cm.SeleccionProveedor') AND name='IX_SeleccionProveedor_ParticipanteId')
    CREATE INDEX IX_SeleccionProveedor_ParticipanteId ON cm.SeleccionProveedor (ParticipanteExpedienteId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('cm.Subsanacion') AND name='IX_Subsanacion_DocumentoObservadoId')
    CREATE INDEX IX_Subsanacion_DocumentoObservadoId ON cm.Subsanacion (DocumentoObservadoId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('cm.Subsanacion') AND name='IX_Subsanacion_DocumentoSubsanadoId')
    CREATE INDEX IX_Subsanacion_DocumentoSubsanadoId ON cm.Subsanacion (DocumentoSubsanadoId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('cm.TdrAviso') AND name='IX_TdrAviso_TdrFirmadoId')
    CREATE INDEX IX_TdrAviso_TdrFirmadoId ON cm.TdrAviso (TdrFirmadoId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('cm.TdrFirmado') AND name='IX_TdrFirmado_JefeAreaId')
    CREATE INDEX IX_TdrFirmado_JefeAreaId ON cm.TdrFirmado (JefeAreaId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('cm.TdrFirmado') AND name='IX_TdrFirmado_VerificadoPorId')
    CREATE INDEX IX_TdrFirmado_VerificadoPorId ON cm.TdrFirmado (VerificadoPorId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('cm.TdrRevisionPaso') AND name='IX_TdrRevisionPaso_UsuarioId')
    CREATE INDEX IX_TdrRevisionPaso_UsuarioId ON cm.TdrRevisionPaso (UsuarioId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('cm.UsuarioRol') AND name='IX_UsuarioRol_Rol')
    CREATE INDEX IX_UsuarioRol_Rol ON cm.UsuarioRol (Rol);
