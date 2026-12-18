-- Conservar el historial de decisiones cuando Administración cambia la ruta.
DECLARE @definition nvarchar(max)
SELECT @definition = definition
FROM sys.check_constraints
WHERE parent_object_id = OBJECT_ID(N'cm.TdrFirmadoRevision')
  AND name = N'CK_TdrFirmadoRevision_Accion'

IF @definition IS NULL
BEGIN
    RAISERROR('Falta la restricción de acciones del historial TDR.', 16, 1)
    RETURN
END

IF @definition NOT LIKE N'%RUTA_ACTUALIZADA%'
BEGIN
    ALTER TABLE cm.TdrFirmadoRevision DROP CONSTRAINT CK_TdrFirmadoRevision_Accion
    EXEC(N'ALTER TABLE cm.TdrFirmadoRevision WITH CHECK ADD CONSTRAINT CK_TdrFirmadoRevision_Accion CHECK ('
        + @definition + N' OR [Accion] = ''RUTA_ACTUALIZADA'')')
END
