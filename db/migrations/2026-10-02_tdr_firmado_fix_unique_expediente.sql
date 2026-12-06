-- Solo para bases donde 2026-10-02_tdr_firmado.sql se aplicó en su primera
-- versión (con CONSTRAINT UQ_TdrFirmado_Expediente). En SQL Server UNIQUE
-- trata los NULL como iguales, así que solo admitía UN TDR sin expediente a
-- la vez; se reemplaza por un índice único filtrado.

IF EXISTS (
    SELECT 1 FROM sys.key_constraints
    WHERE name = 'UQ_TdrFirmado_Expediente' AND parent_object_id = OBJECT_ID('cm.TdrFirmado')
)
    ALTER TABLE cm.TdrFirmado DROP CONSTRAINT UQ_TdrFirmado_Expediente;

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = 'UX_TdrFirmado_Expediente' AND object_id = OBJECT_ID('cm.TdrFirmado')
)
    CREATE UNIQUE INDEX UX_TdrFirmado_Expediente
        ON cm.TdrFirmado (ExpedienteId) WHERE ExpedienteId IS NOT NULL;
