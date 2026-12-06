IF COL_LENGTH('cm.OrdenExpediente', 'FechaLimiteDevolucion') IS NULL
    ALTER TABLE cm.OrdenExpediente ADD FechaLimiteDevolucion DATE NULL;
