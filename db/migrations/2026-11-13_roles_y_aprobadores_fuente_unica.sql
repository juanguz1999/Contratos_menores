-- UsuarioRol es la única fuente de roles locales.
-- AprobadorFlujo es la única fuente del orden de aprobación del expediente.

-- Conserva cualquier asignación que existiera antes de retirar la columna.
IF COL_LENGTH('cm.Usuario', 'RolAplicacion') IS NOT NULL
    INSERT INTO cm.UsuarioRol (UsuarioId, Rol)
    SELECT u.UsuarioId, u.RolAplicacion
    FROM cm.Usuario u
    WHERE NOT EXISTS (
        SELECT 1 FROM cm.UsuarioRol ur
        WHERE ur.UsuarioId = u.UsuarioId AND ur.Rol = u.RolAplicacion
    );

-- Toda cuenta tiene de forma explícita el rol base Área usuaria.
INSERT INTO cm.UsuarioRol (UsuarioId, Rol)
SELECT u.UsuarioId, 'USUARIO'
FROM cm.Usuario u
WHERE NOT EXISTS (
    SELECT 1 FROM cm.UsuarioRol ur
    WHERE ur.UsuarioId = u.UsuarioId AND ur.Rol = 'USUARIO'
);

IF EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'FK_Usuario_Rol')
    ALTER TABLE cm.Usuario DROP CONSTRAINT FK_Usuario_Rol;

IF EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_Usuario_Rol')
    ALTER TABLE cm.Usuario DROP CONSTRAINT CK_Usuario_Rol;

IF EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_Usuario_NivelAprobacion')
    ALTER TABLE cm.Usuario DROP CONSTRAINT CK_Usuario_NivelAprobacion;

DECLARE @df_rol sysname, @sql_rol nvarchar(500)
SELECT @df_rol = dc.name
FROM sys.default_constraints dc
JOIN sys.columns c ON c.default_object_id = dc.object_id
JOIN sys.tables t ON t.object_id = c.object_id
JOIN sys.schemas s ON s.schema_id = t.schema_id
WHERE s.name = 'cm' AND t.name = 'Usuario' AND c.name = 'RolAplicacion'
IF @df_rol IS NOT NULL
BEGIN
    SET @sql_rol = N'ALTER TABLE cm.Usuario DROP CONSTRAINT ' + QUOTENAME(@df_rol)
    EXEC sp_executesql @sql_rol
END;

DECLARE @df_nivel sysname, @sql_nivel nvarchar(500)
SELECT @df_nivel = dc.name
FROM sys.default_constraints dc
JOIN sys.columns c ON c.default_object_id = dc.object_id
JOIN sys.tables t ON t.object_id = c.object_id
JOIN sys.schemas s ON s.schema_id = t.schema_id
WHERE s.name = 'cm' AND t.name = 'Usuario' AND c.name = 'NivelAprobacion'
IF @df_nivel IS NOT NULL
BEGIN
    SET @sql_nivel = N'ALTER TABLE cm.Usuario DROP CONSTRAINT ' + QUOTENAME(@df_nivel)
    EXEC sp_executesql @sql_nivel
END;

IF COL_LENGTH('cm.Usuario', 'RolAplicacion') IS NOT NULL
    ALTER TABLE cm.Usuario DROP COLUMN RolAplicacion;

IF COL_LENGTH('cm.Usuario', 'NivelAprobacion') IS NOT NULL
    ALTER TABLE cm.Usuario DROP COLUMN NivelAprobacion;

DELETE FROM cm.UsuarioRol WHERE Rol IN ('SUPERVISOR', 'CONSULTA');
DELETE FROM cm.Rol WHERE Codigo IN ('SUPERVISOR', 'CONSULTA');
