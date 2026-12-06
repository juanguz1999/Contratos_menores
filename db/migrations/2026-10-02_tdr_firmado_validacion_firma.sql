-- Resultado de la validación de la firma digital del PDF de un TDR/EETT
-- firmado (validador Firma Perú de PCM o validación local con pyHanko).
--
-- FirmaEstado: SIN_FIRMA | VALIDA | INTEGRA | INDETERMINADA | NO_VALIDA | NO_VERIFICABLE
-- FirmaAnalisis: JSON con el detalle (fuente, firmantes, fechas, cadena,
--                errores/advertencias) tal como lo devuelve
--                app.services.firma_digital.validar_pdf.

ALTER TABLE cm.TdrFirmado ADD
    FirmaEstado VARCHAR(20) NULL,
    FirmaAnalisis NVARCHAR(MAX) NULL;
