SET XACT_ABORT ON;
BEGIN TRANSACTION;

UPDATE cm.Rol
SET Nombre = N'Gerente General', Activo = 1
WHERE Codigo = 'CONSULTA';

-- Se conserva la fila únicamente para no invalidar posibles referencias
-- históricas protegidas por claves foráneas. Ya no puede asignarse ni
-- seleccionarse en los flujos nuevos.
UPDATE cm.Rol
SET Activo = 0
WHERE Codigo = 'SUPERVISOR';

COMMIT TRANSACTION;
