IF OBJECT_ID('cm.CalendarioExcepcion', 'U') IS NULL
BEGIN
 DECLARE @tipo_usuario sysname = (
  SELECT TYPE_NAME(system_type_id) FROM sys.columns
  WHERE object_id = OBJECT_ID('cm.Usuario') AND name = 'UsuarioId'
 )
 IF @tipo_usuario IS NULL OR @tipo_usuario NOT IN ('int', 'bigint')
  THROW 50001, 'Tipo de UsuarioId no compatible con CalendarioExcepcion', 1
 DECLARE @crear_calendario nvarchar(max) = N'CREATE TABLE cm.CalendarioExcepcion (
  Fecha date NOT NULL PRIMARY KEY,
  Motivo nvarchar(200) NOT NULL,
  Fuente varchar(500) NOT NULL,
  Activo bit NOT NULL,
  Version int NOT NULL,
  ModificadoPorId ' + @tipo_usuario + N' NOT NULL REFERENCES cm.Usuario(UsuarioId)
 )'
 EXEC sp_executesql @crear_calendario
END
GO
IF COL_LENGTH('cm.TdrRevisionPaso', 'TipoPlazo') IS NULL
 ALTER TABLE cm.TdrRevisionPaso ADD TipoPlazo varchar(20) NOT NULL CONSTRAINT DF_TdrRevisionPaso_TipoPlazo DEFAULT 'CALENDARIO' WITH VALUES
GO
IF COL_LENGTH('cm.TdrRevisionPaso', 'DiasHabilesExtra') IS NULL
 ALTER TABLE cm.TdrRevisionPaso ADD DiasHabilesExtra int NOT NULL CONSTRAINT DF_TdrRevisionPaso_DiasHabilesExtra DEFAULT 0 WITH VALUES
GO
