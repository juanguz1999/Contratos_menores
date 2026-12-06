-- Cotización de cada proveedor del expediente: monto cotizado y moneda en
-- cm.ParticipanteExpediente. El PDF de la cotización se guarda en
-- cm.Documento (TipoDocumento = 'COTIZACION') con el ProveedorId, igual que
-- el CV. Repetible: solo agrega las columnas si aún no existen.

IF COL_LENGTH('cm.ParticipanteExpediente', 'MontoCotizado') IS NULL
    ALTER TABLE cm.ParticipanteExpediente ADD MontoCotizado DECIMAL(18, 2) NULL
GO

IF COL_LENGTH('cm.ParticipanteExpediente', 'MonedaCotizacion') IS NULL
    ALTER TABLE cm.ParticipanteExpediente ADD MonedaCotizacion VARCHAR(10) NULL
GO
