-- Anexos del TDR / EETT firmado que revisa el gerente al aprobar el expediente:
--   * Documento de proveedores propuestos o referidos (obligatorio para enviar
--     el expediente a aprobación; lo adjunta el área usuaria con su TDR).
--   * Informe técnico previo (opcional; se adjunta cuando existe).
-- Al crear el expediente se copian como documentos PROVEEDORES_PROPUESTOS e
-- INFORME_TECNICO_PREVIO. Columnas nulas: los TDR anteriores no se afectan.

IF COL_LENGTH('cm.TdrFirmado', 'ProveedoresNombreArchivo') IS NULL
ALTER TABLE cm.TdrFirmado ADD
    ProveedoresNombreArchivo NVARCHAR(500) NULL,
    ProveedoresUrlArchivo VARCHAR(1000) NULL,
    ProveedoresHashSHA256 VARCHAR(64) NULL,
    InformeNombreArchivo NVARCHAR(500) NULL,
    InformeUrlArchivo VARCHAR(1000) NULL,
    InformeHashSHA256 VARCHAR(64) NULL;
