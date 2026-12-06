-- La propuesta de proveedores se registra tras la conformidad del TDR/EETT.
-- Esta acción no invalida las conformidades ni las firmas del documento técnico.
IF EXISTS (
    SELECT 1 FROM sys.check_constraints
    WHERE name = 'CK_TdrFirmadoRevision_Accion'
      AND parent_object_id = OBJECT_ID('cm.TdrFirmadoRevision')
)
    ALTER TABLE cm.TdrFirmadoRevision DROP CONSTRAINT CK_TdrFirmadoRevision_Accion;
GO
ALTER TABLE cm.TdrFirmadoRevision ADD CONSTRAINT CK_TdrFirmadoRevision_Accion
    CHECK (Accion IN ('CARGA', 'NUEVA_VERSION', 'CONFORME', 'OBSERVADO',
        'USADO_EN_EXPEDIENTE', 'ANEXOS_ACTUALIZADOS', 'ANEXOS_POST_APROBACION'));
