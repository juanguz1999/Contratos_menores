-- Historial del TDR / EETT firmado: nueva acción ANEXOS_ACTUALIZADOS.
-- Se registra cuando se adjuntan o reemplazan los anexos (proveedores
-- propuestos, informe técnico previo) sin subir otra versión del PDF. Si el
-- documento ya tenía conformidades, la verificación vuelve al paso 1: solo
-- cuentan las conformidades posteriores a la última ANEXOS_ACTUALIZADOS de
-- la versión vigente (ver app/services/flujos.py, progreso_tdr).
-- Repetible: se quita la restricción (si existe) y se vuelve a crear.

IF EXISTS (
    SELECT 1 FROM sys.check_constraints
    WHERE name = 'CK_TdrFirmadoRevision_Accion'
      AND parent_object_id = OBJECT_ID('cm.TdrFirmadoRevision')
)
ALTER TABLE cm.TdrFirmadoRevision DROP CONSTRAINT CK_TdrFirmadoRevision_Accion;
GO

ALTER TABLE cm.TdrFirmadoRevision ADD CONSTRAINT CK_TdrFirmadoRevision_Accion
    CHECK (Accion IN ('CARGA', 'NUEVA_VERSION', 'CONFORME', 'OBSERVADO', 'USADO_EN_EXPEDIENTE', 'ANEXOS_ACTUALIZADOS'));
