-- Restaura las acciones de firma y corrección que la migración de anexos
-- omitió al recrear la restricción del historial de TDR/EETT.
IF EXISTS (
    SELECT 1 FROM sys.check_constraints
    WHERE name = 'CK_TdrFirmadoRevision_Accion'
      AND parent_object_id = OBJECT_ID('cm.TdrFirmadoRevision')
)
    ALTER TABLE cm.TdrFirmadoRevision DROP CONSTRAINT CK_TdrFirmadoRevision_Accion;
GO
ALTER TABLE cm.TdrFirmadoRevision ADD CONSTRAINT CK_TdrFirmadoRevision_Accion
    CHECK (Accion IN ('CARGA', 'NUEVA_VERSION', 'CONFORME', 'OBSERVADO',
        'USADO_EN_EXPEDIENTE', 'ANEXOS_ACTUALIZADOS', 'FIRMADO',
        'CORRECCION_EXPEDIENTE', 'ANEXOS_POST_APROBACION'));
