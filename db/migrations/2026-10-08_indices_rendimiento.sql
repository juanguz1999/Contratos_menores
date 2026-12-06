-- Índices preventivos para consultas frecuentes que hoy recorren la tabla
-- completa. No modifican datos. Idempotente: cada índice se crea solo si no
-- existe. Para revertir: DROP INDEX <nombre> ON <tabla>.

-- Contador de aprobaciones del menú (cada página de un supervisor) y estado
-- de la aprobación escalonada: busca por expediente, etapa y decisión.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_RevisionSupervisor_Expediente_Etapa_Decision' AND object_id = OBJECT_ID('cm.RevisionSupervisor'))
CREATE INDEX IX_RevisionSupervisor_Expediente_Etapa_Decision
    ON cm.RevisionSupervisor (ExpedienteId, Etapa, Decision);

-- Proveedores de un expediente (detalle, "Mis expedientes").
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_ParticipanteExpediente_Expediente' AND object_id = OBJECT_ID('cm.ParticipanteExpediente'))
CREATE INDEX IX_ParticipanteExpediente_Expediente
    ON cm.ParticipanteExpediente (ExpedienteId);

-- Criterios de evaluación de cada proveedor.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_CriterioEvaluacion_Participante' AND object_id = OBJECT_ID('cm.CriterioEvaluacion'))
CREATE INDEX IX_CriterioEvaluacion_Participante
    ON cm.CriterioEvaluacion (ParticipanteExpedienteId);

-- Subsanaciones de cada criterio.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Subsanacion_Criterio' AND object_id = OBJECT_ID('cm.Subsanacion'))
CREATE INDEX IX_Subsanacion_Criterio
    ON cm.Subsanacion (CriterioEvaluacionId);
