-- Firma digital de la ficha presupuestal (analista -> Jefe de Logística ->
-- Presupuesto, cuya firma es su aprobación). cm.FirmaOrden pasa a guardar los
-- pasos de firma de la orden de servicio O de la ficha: OrdenExpedienteId o
-- FichaPresupuestalId (uno de los dos). Repetible.

-- El paso es único por documento: índices filtrados en vez de la restricción
-- única sobre (OrdenExpedienteId, Paso), que no admite OrdenExpedienteId nulo.
IF EXISTS (SELECT 1 FROM sys.key_constraints WHERE name = 'UQ_FirmaOrden_Paso')
    ALTER TABLE cm.FirmaOrden DROP CONSTRAINT UQ_FirmaOrden_Paso;

IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID('cm.FirmaOrden') AND name = 'OrdenExpedienteId' AND is_nullable = 0)
    ALTER TABLE cm.FirmaOrden ALTER COLUMN OrdenExpedienteId BIGINT NULL;

IF COL_LENGTH('cm.FirmaOrden', 'FichaPresupuestalId') IS NULL
    ALTER TABLE cm.FirmaOrden ADD FichaPresupuestalId BIGINT NULL;

IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'FK_FirmaOrden_Ficha')
    ALTER TABLE cm.FirmaOrden ADD CONSTRAINT FK_FirmaOrden_Ficha FOREIGN KEY (FichaPresupuestalId) REFERENCES cm.FichaPresupuestal (FichaPresupuestalId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_FirmaOrden_Orden_Paso')
    CREATE UNIQUE INDEX UX_FirmaOrden_Orden_Paso ON cm.FirmaOrden (OrdenExpedienteId, Paso) WHERE OrdenExpedienteId IS NOT NULL;

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_FirmaOrden_Ficha_Paso')
    CREATE UNIQUE INDEX UX_FirmaOrden_Ficha_Paso ON cm.FirmaOrden (FichaPresupuestalId, Paso) WHERE FichaPresupuestalId IS NOT NULL;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_FirmaOrden_Documento')
    ALTER TABLE cm.FirmaOrden ADD CONSTRAINT CK_FirmaOrden_Documento CHECK (
        (OrdenExpedienteId IS NOT NULL AND FichaPresupuestalId IS NULL)
        OR (OrdenExpedienteId IS NULL AND FichaPresupuestalId IS NOT NULL));
