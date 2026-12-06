-- Documentos del postor (tipo DOC_POSTOR en cm.Documento): cada proveedor
-- puede adjuntar varios archivos (CV, experiencia, certificados, brochure,
-- Word, Excel, imágenes...) con una descripción libre para evaluarlos después.
-- Repetible: solo agrega la columna si no existe.

IF COL_LENGTH('cm.Documento', 'Descripcion') IS NULL
    ALTER TABLE cm.Documento ADD Descripcion NVARCHAR(300) NULL;
