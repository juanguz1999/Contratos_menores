-- Conserva todas las acciones vigentes y habilita la corrección auditada
-- del vínculo entre un TDR/EETT firmado y un expediente sin actuaciones.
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
        'CORRECCION_EXPEDIENTE', 'ANEXOS_POST_APROBACION',
        'ANEXO_PROVEEDORES_FIRMADO', 'ANALISTA_REASIGNADO',
        'DESVINCULADO_EXPEDIENTE'));
