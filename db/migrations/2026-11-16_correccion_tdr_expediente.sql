-- Una nueva versión derivada conserva el TDR/EETT firmado que respaldó el expediente.
IF COL_LENGTH('cm.TdrFirmado', 'CorreccionDeTdrId') IS NULL
    ALTER TABLE cm.TdrFirmado ADD CorreccionDeTdrId BIGINT NULL;

IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'FK_TdrFirmado_CorreccionDeTdr')
    ALTER TABLE cm.TdrFirmado ADD CONSTRAINT FK_TdrFirmado_CorreccionDeTdr
        FOREIGN KEY (CorreccionDeTdrId) REFERENCES cm.TdrFirmado(TdrFirmadoId);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_TdrFirmado_CorreccionDeTdr'
               AND object_id = OBJECT_ID('cm.TdrFirmado'))
    CREATE UNIQUE INDEX UX_TdrFirmado_CorreccionDeTdr
        ON cm.TdrFirmado(CorreccionDeTdrId) WHERE CorreccionDeTdrId IS NOT NULL;

IF EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_TdrFirmadoRevision_Accion'
           AND parent_object_id = OBJECT_ID('cm.TdrFirmadoRevision'))
    ALTER TABLE cm.TdrFirmadoRevision DROP CONSTRAINT CK_TdrFirmadoRevision_Accion;

ALTER TABLE cm.TdrFirmadoRevision ADD CONSTRAINT CK_TdrFirmadoRevision_Accion
    CHECK (Accion IN ('CARGA', 'NUEVA_VERSION', 'CONFORME', 'OBSERVADO',
                     'USADO_EN_EXPEDIENTE', 'ANEXOS_ACTUALIZADOS', 'FIRMADO',
                     'CORRECCION_EXPEDIENTE'));
