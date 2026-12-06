-- TDR / EETT: primero se valida y después se firma en el aplicativo.
--
--   PENDIENTE_VERIFICACION -> lo validan, en el orden del flujo TDR
--                             (Administración > Flujos), personas con rol
--                             Analista de compras, Contabilidad o Presupuesto.
--   OBSERVADO              -> el área sube una versión corregida.
--   PENDIENTE_FIRMA        -> validado sin observaciones: lo firman en el
--                             aplicativo 1. quien lo cargó (área usuaria) y
--                             2. el jefe del área (JefeAreaId).
--   CONFORME               -> con las dos firmas: termina el proceso y puede
--                             respaldar un expediente.
--
-- Los pasos de firma son filas de cm.FirmaOrden con TdrFirmadoId; cada PDF
-- firmado queda en el historial (acción FIRMADO). Rol nuevo CONTABILIDAD.
-- Repetible: solo agrega lo que falta.

IF EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_Usuario_Rol' AND definition NOT LIKE '%CONTABILIDAD%')
    ALTER TABLE cm.Usuario DROP CONSTRAINT CK_Usuario_Rol;
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_Usuario_Rol')
    ALTER TABLE cm.Usuario ADD CONSTRAINT CK_Usuario_Rol CHECK (RolAplicacion IN ('USUARIO', 'CONSULTA', 'SUPERVISOR', 'ANALISTA_COMPRAS', 'ADMINISTRADOR', 'PRESUPUESTO', 'JEFE_LOGISTICA', 'GERENTE', 'CONTABILIDAD'));

-- Jefe del área usuaria que firma el TDR después de quien lo cargó.
IF COL_LENGTH('cm.TdrFirmado', 'JefeAreaId') IS NULL
    ALTER TABLE cm.TdrFirmado ADD JefeAreaId BIGINT NULL;
GO

IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'FK_TdrFirmado_JefeArea')
    ALTER TABLE cm.TdrFirmado ADD CONSTRAINT FK_TdrFirmado_JefeArea FOREIGN KEY (JefeAreaId) REFERENCES cm.Usuario (UsuarioId);

IF EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_TdrFirmado_Estado' AND definition NOT LIKE '%PENDIENTE_FIRMA%')
    ALTER TABLE cm.TdrFirmado DROP CONSTRAINT CK_TdrFirmado_Estado;
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_TdrFirmado_Estado')
    ALTER TABLE cm.TdrFirmado ADD CONSTRAINT CK_TdrFirmado_Estado CHECK (Estado IN ('PENDIENTE_VERIFICACION', 'OBSERVADO', 'PENDIENTE_FIRMA', 'CONFORME'));

IF EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_TdrFirmadoRevision_Accion' AND definition NOT LIKE '%FIRMADO%')
    ALTER TABLE cm.TdrFirmadoRevision DROP CONSTRAINT CK_TdrFirmadoRevision_Accion;
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_TdrFirmadoRevision_Accion')
    ALTER TABLE cm.TdrFirmadoRevision ADD CONSTRAINT CK_TdrFirmadoRevision_Accion
        CHECK (Accion IN ('CARGA', 'NUEVA_VERSION', 'CONFORME', 'OBSERVADO', 'USADO_EN_EXPEDIENTE', 'ANEXOS_ACTUALIZADOS', 'FIRMADO'));

-- cm.FirmaOrden: pasos de firma de la orden, la ficha O el TDR.
IF COL_LENGTH('cm.FirmaOrden', 'TdrFirmadoId') IS NULL
    ALTER TABLE cm.FirmaOrden ADD TdrFirmadoId BIGINT NULL;
GO

IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'FK_FirmaOrden_Tdr')
    ALTER TABLE cm.FirmaOrden ADD CONSTRAINT FK_FirmaOrden_Tdr FOREIGN KEY (TdrFirmadoId) REFERENCES cm.TdrFirmado (TdrFirmadoId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_FirmaOrden_Tdr_Paso')
    CREATE UNIQUE INDEX UX_FirmaOrden_Tdr_Paso ON cm.FirmaOrden (TdrFirmadoId, Paso) WHERE TdrFirmadoId IS NOT NULL;

IF EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_FirmaOrden_Documento' AND definition NOT LIKE '%TdrFirmadoId%')
    ALTER TABLE cm.FirmaOrden DROP CONSTRAINT CK_FirmaOrden_Documento;
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_FirmaOrden_Documento')
    ALTER TABLE cm.FirmaOrden ADD CONSTRAINT CK_FirmaOrden_Documento CHECK (
        (CASE WHEN OrdenExpedienteId IS NULL THEN 0 ELSE 1 END)
        + (CASE WHEN FichaPresupuestalId IS NULL THEN 0 ELSE 1 END)
        + (CASE WHEN TdrFirmadoId IS NULL THEN 0 ELSE 1 END) = 1);
