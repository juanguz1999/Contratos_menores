IF OBJECT_ID('cm.ConfiguracionAnalistaPredeterminado', 'U') IS NULL
BEGIN
 CREATE TABLE cm.ConfiguracionAnalistaPredeterminado (
  Id int NOT NULL PRIMARY KEY,
  AnalistaId int NULL REFERENCES cm.Usuario(UsuarioId),
  Version int NOT NULL DEFAULT 0
 )
END
GO
