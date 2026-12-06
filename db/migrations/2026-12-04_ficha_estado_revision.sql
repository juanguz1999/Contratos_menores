IF OBJECT_ID('cm.FichaPresupuestal', 'U') IS NOT NULL
BEGIN
    IF EXISTS (SELECT 1 FROM sys.check_constraints
               WHERE parent_object_id = OBJECT_ID('cm.FichaPresupuestal')
                 AND name = 'CK_FichaPresupuestal_Estado')
        ALTER TABLE cm.FichaPresupuestal DROP CONSTRAINT CK_FichaPresupuestal_Estado

    ALTER TABLE cm.FichaPresupuestal ADD CONSTRAINT CK_FichaPresupuestal_Estado
        CHECK (Estado IN ('REVISION', 'PENDIENTE', 'APROBADA', 'OBSERVADA'))
END
