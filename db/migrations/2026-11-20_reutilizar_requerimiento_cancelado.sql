-- Los expedientes cancelados permanecen en el historial y no reservan
-- indefinidamente su requerimiento para una nueva vinculación.
IF EXISTS (
    SELECT 1 FROM sys.key_constraints
    WHERE name = 'UQ_Expediente_RequerimientoERP'
      AND parent_object_id = OBJECT_ID('cm.Expediente')
)
    ALTER TABLE cm.Expediente DROP CONSTRAINT UQ_Expediente_RequerimientoERP;
GO
IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = 'UX_Expediente_RequerimientoERP_Activo'
      AND object_id = OBJECT_ID('cm.Expediente')
)
    CREATE UNIQUE INDEX UX_Expediente_RequerimientoERP_Activo
        ON cm.Expediente(CompaniaSocio, RequisicionNumero)
        WHERE Estado <> 'CANCELADO';
GO
