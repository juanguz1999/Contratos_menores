-- Aprobación escalonada del EXPEDIENTE (antes de cotizar).
--
-- Flujo nuevo:
--   expediente creado            -> PENDIENTE_ENVIO_APROBACION
--   el analista lo envía         -> PENDIENTE_APROBACION (nivel 1, luego 2, ...)
--     todos los niveles aprueban -> PENDIENTE_REGISTRO_PROVEEDORES (recién se cotiza)
--     un aprobador lo devuelve   -> PENDIENTE_ENVIO_APROBACION (se reinicia desde el nivel 1)
--     un aprobador lo rechaza    -> CANCELADO
--   proveedores -> evaluación -> el analista selecciona (sin aprobación de la
--   recomendación) -> PENDIENTE_ORDEN -> ORDEN_EMITIDA -> cierre.

-- 1. Nivel de aprobación de cada supervisor (NULL = no participa, salvo que
--    nadie tenga nivel: entonces todos los supervisores son nivel 1).
ALTER TABLE cm.Usuario ADD NivelAprobacion INT NULL;
GO
ALTER TABLE cm.Usuario ADD CONSTRAINT CK_Usuario_NivelAprobacion
    CHECK (NivelAprobacion IS NULL OR NivelAprobacion BETWEEN 1 AND 9);
GO

-- 2. Las revisiones distinguen la etapa: la nueva aprobación del expediente
--    (EXPEDIENTE) de la antigua aprobación de la recomendación (RECOMENDACION,
--    solo histórica) y guardan el nivel que decidió.
ALTER TABLE cm.RevisionSupervisor ADD
    Etapa VARCHAR(20) NOT NULL CONSTRAINT DF_RevisionSupervisor_Etapa DEFAULT ('RECOMENDACION'),
    Nivel INT NULL;
GO

-- 3. Estados nuevos del expediente.
ALTER TABLE cm.Expediente DROP CONSTRAINT CK_Expediente_Estado;
GO
ALTER TABLE cm.Expediente ADD CONSTRAINT CK_Expediente_Estado CHECK (Estado IN (
    'PENDIENTE_ENVIO_APROBACION', 'PENDIENTE_APROBACION',
    'PENDIENTE_REGISTRO_PROVEEDORES', 'DOCUMENTOS_INCOMPLETOS',
    'PENDIENTE_DEBIDA_DILIGENCIA', 'DEBIDA_DILIGENCIA_OBSERVADA',
    'PENDIENTE_EVALUACION', 'EN_EVALUACION', 'PENDIENTE_VALIDACION_TECNICA',
    'PENDIENTE_CUADRO_COMPARATIVO', 'PROVEEDOR_SELECCIONADO',
    'PENDIENTE_FICHA_PRESUPUESTAL', 'FICHA_PRESUPUESTAL_APROBADA',
    'PENDIENTE_ORDEN', 'ORDEN_EMITIDA', 'ORDEN_NOTIFICADA', 'CULMINADO', 'CANCELADO'
));
GO

-- 4. La selección del proveedor ya no exige una aprobación previa de la
--    recomendación: el aprobador registrado es el último nivel que aprobó el
--    expediente, que puede no existir en expedientes anteriores al cambio.
ALTER TABLE cm.SeleccionProveedor ALTER COLUMN SupervisorAprobadorId BIGINT NULL;
GO

-- 5. Expedientes que estaban esperando la aprobación de la recomendación
--    (etapa que ya no existe): vuelven a evaluación, donde el analista ahora
--    selecciona directamente al proveedor.
INSERT INTO cm.HistorialEstado (ExpedienteId, EstadoAnterior, EstadoNuevo, Comentario, UsuarioId)
SELECT ExpedienteId, Estado, 'PENDIENTE_EVALUACION',
       'Cambio de flujo: la aprobación de la recomendación se reemplazó por la aprobación del expediente al inicio. El analista selecciona directamente al proveedor.',
       COALESCE(ModificadoPorId, CreadoPorId)
FROM cm.Expediente
WHERE Estado = 'PENDIENTE_VALIDACION_TECNICA';

UPDATE cm.Expediente
SET Estado = 'PENDIENTE_EVALUACION', FechaModificacion = SYSDATETIME()
WHERE Estado = 'PENDIENTE_VALIDACION_TECNICA';
GO
