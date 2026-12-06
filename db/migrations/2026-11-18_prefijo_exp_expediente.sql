-- El código visible es EXP- seguido del número exacto del requerimiento ERP.
IF EXISTS (
    SELECT RequisicionNumero
    FROM cm.Expediente
    GROUP BY RequisicionNumero
    HAVING COUNT(*) > 1
)
    THROW 51003, 'Hay números de requerimiento repetidos; revise los expedientes antes de renombrarlos.', 1;

IF EXISTS (
    SELECT 1 FROM cm.Expediente
    WHERE LEN(RequisicionNumero) > 26 OR RequisicionNumero IS NULL OR LTRIM(RTRIM(RequisicionNumero)) = ''
)
    THROW 51004, 'Hay números de requerimiento que exceden el código permitido.', 1;

UPDATE cm.Expediente
SET CodigoExpediente = CONCAT('EXP-', RequisicionNumero)
WHERE CodigoExpediente <> CONCAT('EXP-', RequisicionNumero);
