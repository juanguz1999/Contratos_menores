-- Los pasos de la ronda vigente que antes esperaban su turno empiezan juntos.
-- No modifica decisiones ya registradas ni rondas históricas.
IF OBJECT_ID('cm.TdrRevisionPaso', 'U') IS NOT NULL
BEGIN
    DECLARE @activados TABLE (PasoId BIGINT PRIMARY KEY)
    UPDATE paso
       SET Inicio = GETDATE(),
           Vence = DATEADD(day, paso.Dias, GETDATE())
    OUTPUT inserted.TdrRevisionPasoId INTO @activados(PasoId)
      FROM cm.TdrRevisionPaso AS paso
      JOIN cm.TdrFirmado AS tdr ON tdr.TdrFirmadoId = paso.TdrFirmadoId
     WHERE tdr.Estado = 'PENDIENTE_VERIFICACION'
       AND paso.Version = tdr.Version
       AND paso.RutaVersion = (
           SELECT MAX(vigente.RutaVersion)
             FROM cm.TdrRevisionPaso AS vigente
            WHERE vigente.TdrFirmadoId = paso.TdrFirmadoId
              AND vigente.Version = paso.Version
       )
       AND paso.Estado = 'PENDIENTE'
       AND paso.Inicio IS NULL

    -- La bandeja de salida avisa a cada rol que acaba de quedar habilitado.
    INSERT INTO cm.TdrAviso (Clave, TdrFirmadoId, Destinatarios, Asunto,
                            Cuerpo, Estado, Intentos, Proximo)
    SELECT CONCAT('tdr:', tdr.TdrFirmadoId, ':v', tdr.Version,
                  ':revision-paralela-p', paso.TdrRevisionPasoId),
           tdr.TdrFirmadoId,
           CONCAT('{"rol":"', paso.Rol, '","excluir":', tdr.CargadoPorId,
                  ',"url":"/documentos-tecnicos/', tdr.TdrFirmadoId, '"}'),
           LEFT(CONCAT(tdr.Codigo, ': revisión técnica pendiente'), 300),
           '<p>Puede revisar el documento en paralelo con las demás especialidades.</p>',
           'PENDIENTE', 0, GETDATE()
      FROM @activados AS activado
      JOIN cm.TdrRevisionPaso AS paso ON paso.TdrRevisionPasoId = activado.PasoId
      JOIN cm.TdrFirmado AS tdr ON tdr.TdrFirmadoId = paso.TdrFirmadoId
     WHERE NOT EXISTS (
           SELECT 1 FROM cm.TdrAviso AS aviso
            WHERE aviso.Clave = CONCAT('tdr:', tdr.TdrFirmadoId, ':v', tdr.Version,
                                        ':revision-paralela-p', paso.TdrRevisionPasoId)
     )
END
