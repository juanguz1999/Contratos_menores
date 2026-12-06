-- El código visible del expediente usa el número exacto del requerimiento ERP.
-- Los identificadores internos y las rutas de archivos ya guardadas no cambian.
IF EXISTS (
    SELECT RequisicionNumero
    FROM cm.Expediente
    GROUP BY RequisicionNumero
    HAVING COUNT(*) > 1
)
    THROW 51001, 'Hay números de requerimiento repetidos; revise los expedientes antes de renombrarlos.', 1;

IF EXISTS (
    SELECT 1 FROM cm.Expediente
    WHERE LEN(RequisicionNumero) > 27 OR RequisicionNumero IS NULL OR LTRIM(RTRIM(RequisicionNumero)) = ''
)
    THROW 51002, 'Hay números de requerimiento que exceden el código permitido.', 1;

UPDATE cm.Expediente
SET CodigoExpediente = CONCAT('EX-', RequisicionNumero)
WHERE CodigoExpediente <> CONCAT('EX-', RequisicionNumero);
