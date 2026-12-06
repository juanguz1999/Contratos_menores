-- Portal del postor: el analista invita a cotizar a cada proveedor con un
-- enlace único; el proveedor entra con su correo registrado (código de un
-- solo uso enviado a ese correo), registra su cotización y adjunta sus
-- documentos hasta la fecha límite. Repetible: solo agrega lo que falta.

-- Expediente: plazo para cotizar y cierre (manual) de la recepción.
IF COL_LENGTH('cm.Expediente', 'FechaLimiteCotizacion') IS NULL
    ALTER TABLE cm.Expediente ADD FechaLimiteCotizacion DATETIME2 NULL;
IF COL_LENGTH('cm.Expediente', 'RecepcionCotizacionesCerradaEn') IS NULL
    ALTER TABLE cm.Expediente ADD RecepcionCotizacionesCerradaEn DATETIME2 NULL;

-- Participante: enlace del portal, invitación, envío de la cotización y
-- código de acceso (solo el hash, con caducidad e intentos).
IF COL_LENGTH('cm.ParticipanteExpediente', 'TokenPortal') IS NULL
    ALTER TABLE cm.ParticipanteExpediente ADD TokenPortal VARCHAR(64) NULL;
IF COL_LENGTH('cm.ParticipanteExpediente', 'FechaInvitacion') IS NULL
    ALTER TABLE cm.ParticipanteExpediente ADD FechaInvitacion DATETIME2 NULL;
IF COL_LENGTH('cm.ParticipanteExpediente', 'FechaCotizacionEnviada') IS NULL
    ALTER TABLE cm.ParticipanteExpediente ADD FechaCotizacionEnviada DATETIME2 NULL;
IF COL_LENGTH('cm.ParticipanteExpediente', 'CodigoPortalHash') IS NULL
    ALTER TABLE cm.ParticipanteExpediente ADD CodigoPortalHash VARCHAR(64) NULL;
IF COL_LENGTH('cm.ParticipanteExpediente', 'CodigoPortalExpira') IS NULL
    ALTER TABLE cm.ParticipanteExpediente ADD CodigoPortalExpira DATETIME2 NULL;
IF COL_LENGTH('cm.ParticipanteExpediente', 'CodigoPortalIntentos') IS NULL
    ALTER TABLE cm.ParticipanteExpediente ADD CodigoPortalIntentos INT NOT NULL CONSTRAINT DF_ParticipanteExpediente_CodigoIntentos DEFAULT (0);
IF COL_LENGTH('cm.ParticipanteExpediente', 'CodigoPortalEnviadoEn') IS NULL
    ALTER TABLE cm.ParticipanteExpediente ADD CodigoPortalEnviadoEn DATETIME2 NULL;

-- El token identifica al participante desde el enlace: índice único (solo
-- para los que tienen token).
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_ParticipanteExpediente_TokenPortal' AND object_id = OBJECT_ID('cm.ParticipanteExpediente'))
    CREATE UNIQUE INDEX UX_ParticipanteExpediente_TokenPortal ON cm.ParticipanteExpediente (TokenPortal) WHERE TokenPortal IS NOT NULL;
