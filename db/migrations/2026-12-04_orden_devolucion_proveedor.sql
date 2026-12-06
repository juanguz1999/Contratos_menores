IF COL_LENGTH('cm.OrdenExpediente', 'CorreoEnvioProveedor') IS NULL
    ALTER TABLE cm.OrdenExpediente ADD CorreoEnvioProveedor NVARCHAR(254) NULL;

IF NOT EXISTS (SELECT 1 FROM cm.TipoDocumento WHERE Codigo = 'ORDEN_FIRMADA_PROVEEDOR')
    INSERT INTO cm.TipoDocumento (Codigo, Nombre, Activo, Orden)
    VALUES ('ORDEN_FIRMADA_PROVEEDOR', N'Orden firmada por el proveedor', 1, 195);
