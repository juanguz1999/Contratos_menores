-- Catálogos de la base en lugar de listas fijas en CHECK o en el código.
--
--   cm.TipoDocumento  -> tipos de documento de cm.Documento y de cm.TdrFirmado.
--                        PermiteTdrFirmado = 1 marca los que el área usuaria
--                        elige al cargar un TDR/EETT (lista "Tipo de documento
--                        técnico"); se exige con una FK compuesta.
--   cm.Rol            -> roles de cm.Usuario.RolAplicacion y cm.UsuarioRol.Rol
--                        (UsuarioRol.Rol no tenía ninguna restricción).
--
-- Además: un proveedor participa una sola vez por expediente y las
-- restricciones con nombre generado por SQL Server (PK__Particip__C264...)
-- pasan a tener nombre estable.
-- Repetible: solo agrega lo que falta.

-- ---------------------------------------------------------------------------
-- cm.TipoDocumento
-- ---------------------------------------------------------------------------
IF OBJECT_ID('cm.TipoDocumento', 'U') IS NULL
CREATE TABLE cm.TipoDocumento (
    Codigo VARCHAR(50) NOT NULL,
    Nombre NVARCHAR(150) NOT NULL,
    -- Aclaración que acompaña al nombre en las listas: "servicios", "bienes".
    AplicaA NVARCHAR(100) NULL,
    PermiteTdrFirmado BIT NOT NULL CONSTRAINT DF_TipoDocumento_PermiteTdrFirmado DEFAULT (0),
    Orden INT NOT NULL CONSTRAINT DF_TipoDocumento_Orden DEFAULT (0),
    Activo BIT NOT NULL CONSTRAINT DF_TipoDocumento_Activo DEFAULT (1),
    FechaCreacion DATETIME2 NOT NULL CONSTRAINT DF_TipoDocumento_FechaCreacion DEFAULT (SYSDATETIME()),
    CONSTRAINT PK_TipoDocumento PRIMARY KEY (Codigo),
    -- Destino de la FK compuesta de cm.TdrFirmado.
    CONSTRAINT UQ_TipoDocumento_Codigo_PermiteTdr UNIQUE (Codigo, PermiteTdrFirmado)
);
GO

INSERT INTO cm.TipoDocumento (Codigo, Nombre, AplicaA, PermiteTdrFirmado, Orden)
SELECT v.Codigo, v.Nombre, v.AplicaA, v.PermiteTdrFirmado, v.Orden
FROM (VALUES
    ('TDR', N'Términos de referencia', N'servicios', 1, 10),
    ('EETT', N'Especificaciones técnicas', N'bienes', 1, 20),
    ('DOCUMENTO_TECNICO', N'Documento técnico general', NULL, 0, 30),
    ('PROVEEDORES_PROPUESTOS', N'Documento de proveedores propuestos o referidos', NULL, 0, 40),
    ('INFORME_TECNICO_PREVIO', N'Informe técnico previo', NULL, 0, 50),
    ('CV', N'CV', NULL, 0, 60),
    ('COTIZACION', N'Cotización', NULL, 0, 70),
    ('DOC_POSTOR', N'Documento del postor', NULL, 0, 80),
    ('FICHA_TECNICA', N'Ficha técnica', NULL, 0, 90),
    ('CATALOGO', N'Catálogo', NULL, 0, 100),
    ('CERTIFICADO', N'Certificado', NULL, 0, 110),
    ('FICHA_RUC', N'Ficha RUC', NULL, 0, 120),
    ('RNP', N'Constancia RNP', NULL, 0, 130),
    ('DECLARACION_JURADA', N'Declaración jurada', NULL, 0, 140),
    ('SUBSANACION', N'Subsanación', NULL, 0, 150),
    ('FICHA_PRESUPUESTAL', N'Ficha presupuestal', NULL, 0, 160),
    ('ORDEN_DE_COMPRA', N'Orden de compra', NULL, 0, 170),
    ('ORDEN_DE_SERVICIO', N'Orden de servicio', NULL, 0, 180),
    ('CONTRATO', N'Contrato', NULL, 0, 190),
    ('OTRO', N'Otro documento', NULL, 0, 200)
) AS v (Codigo, Nombre, AplicaA, PermiteTdrFirmado, Orden)
WHERE NOT EXISTS (SELECT 1 FROM cm.TipoDocumento t WHERE t.Codigo = v.Codigo);

-- Algún tipo antiguo que no esté en la lista: se registra (inactivo) para no
-- perder la FK; Administración decide luego si lo activa.
INSERT INTO cm.TipoDocumento (Codigo, Nombre, Activo, Orden)
SELECT DISTINCT d.TipoDocumento, d.TipoDocumento, 0, 900
FROM cm.Documento d
WHERE NOT EXISTS (SELECT 1 FROM cm.TipoDocumento t WHERE t.Codigo = d.TipoDocumento);

IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'FK_Documento_TipoDocumento')
    ALTER TABLE cm.Documento ADD CONSTRAINT FK_Documento_TipoDocumento
        FOREIGN KEY (TipoDocumento) REFERENCES cm.TipoDocumento (Codigo);

-- cm.TdrFirmado: el CHECK fijo ('TDR', 'EETT') se reemplaza por una FK al
-- catálogo restringida a los tipos con PermiteTdrFirmado = 1.
IF EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_TdrFirmado_Tipo')
    ALTER TABLE cm.TdrFirmado DROP CONSTRAINT CK_TdrFirmado_Tipo;

IF EXISTS (
    SELECT 1 FROM sys.columns
    WHERE object_id = OBJECT_ID('cm.TdrFirmado') AND name = 'TipoDocumento' AND max_length <> 50
)
    ALTER TABLE cm.TdrFirmado ALTER COLUMN TipoDocumento VARCHAR(50) NOT NULL;

IF COL_LENGTH('cm.TdrFirmado', 'PermiteTdrFirmado') IS NULL
    ALTER TABLE cm.TdrFirmado ADD PermiteTdrFirmado AS CAST(1 AS BIT) PERSISTED;
GO

IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'FK_TdrFirmado_TipoDocumento')
    ALTER TABLE cm.TdrFirmado ADD CONSTRAINT FK_TdrFirmado_TipoDocumento
        FOREIGN KEY (TipoDocumento, PermiteTdrFirmado) REFERENCES cm.TipoDocumento (Codigo, PermiteTdrFirmado);

-- ---------------------------------------------------------------------------
-- cm.Rol
-- ---------------------------------------------------------------------------
IF OBJECT_ID('cm.Rol', 'U') IS NULL
CREATE TABLE cm.Rol (
    Codigo VARCHAR(40) NOT NULL,
    Nombre NVARCHAR(100) NOT NULL,
    Activo BIT NOT NULL CONSTRAINT DF_Rol_Activo DEFAULT (1),
    FechaCreacion DATETIME2 NOT NULL CONSTRAINT DF_Rol_FechaCreacion DEFAULT (SYSDATETIME()),
    CONSTRAINT PK_Rol PRIMARY KEY (Codigo)
);
GO

INSERT INTO cm.Rol (Codigo, Nombre)
SELECT v.Codigo, v.Nombre
FROM (VALUES
    ('USUARIO', N'Área usuaria'),
    ('CONSULTA', N'Consulta'),
    ('SUPERVISOR', N'Supervisor (aprobador)'),
    ('ANALISTA_COMPRAS', N'Analista de compras'),
    ('ADMINISTRADOR', N'Administrador'),
    ('PRESUPUESTO', N'Presupuesto'),
    ('CONTABILIDAD', N'Contabilidad'),
    ('JEFE_LOGISTICA', N'Jefe de Logística'),
    ('GERENTE', N'Gerente')
) AS v (Codigo, Nombre)
WHERE NOT EXISTS (SELECT 1 FROM cm.Rol r WHERE r.Codigo = v.Codigo);

IF EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_Usuario_Rol')
    ALTER TABLE cm.Usuario DROP CONSTRAINT CK_Usuario_Rol;

IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'FK_Usuario_Rol')
    ALTER TABLE cm.Usuario ADD CONSTRAINT FK_Usuario_Rol
        FOREIGN KEY (RolAplicacion) REFERENCES cm.Rol (Codigo);

IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'FK_UsuarioRol_Rol')
    ALTER TABLE cm.UsuarioRol ADD CONSTRAINT FK_UsuarioRol_Rol
        FOREIGN KEY (Rol) REFERENCES cm.Rol (Codigo);

-- ---------------------------------------------------------------------------
-- Un proveedor participa una sola vez en cada expediente.
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UQ_ParticipanteExpediente_Expediente_Proveedor')
    ALTER TABLE cm.ParticipanteExpediente ADD CONSTRAINT UQ_ParticipanteExpediente_Expediente_Proveedor
        UNIQUE (ExpedienteId, ProveedorId);
GO

-- ---------------------------------------------------------------------------
-- Nombres estables para las restricciones que SQL Server nombró solo
-- (PK__Particip__C264DE7DE680624F...): cambian de una base a otra.
--   PK_<Tabla>, UQ_<Tabla>_<Columna>, FK_<Tabla>_<Columna sin Id>,
--   DF_<Tabla>_<Columna>.
-- ---------------------------------------------------------------------------
DECLARE @actual SYSNAME, @nuevo SYSNAME, @sql NVARCHAR(600)
DECLARE nombres CURSOR LOCAL STATIC FOR
    SELECT o.name,
        CASE o.type
            WHEN 'PK' THEN 'PK_' + t.name
            WHEN 'UQ' THEN 'UQ_' + t.name + '_' + (
                SELECT TOP 1 COL_NAME(ic.object_id, ic.column_id)
                FROM sys.key_constraints kc
                JOIN sys.index_columns ic ON ic.object_id = kc.parent_object_id AND ic.index_id = kc.unique_index_id
                WHERE kc.object_id = o.object_id ORDER BY ic.key_ordinal)
            WHEN 'F' THEN 'FK_' + t.name + '_' + (
                SELECT TOP 1 CASE WHEN c.name LIKE '%Id' THEN LEFT(c.name, LEN(c.name) - 2) ELSE c.name END
                FROM sys.foreign_key_columns fkc
                JOIN sys.columns c ON c.object_id = fkc.parent_object_id AND c.column_id = fkc.parent_column_id
                WHERE fkc.constraint_object_id = o.object_id)
            WHEN 'D' THEN 'DF_' + t.name + '_' + (
                SELECT COL_NAME(dc.parent_object_id, dc.parent_column_id)
                FROM sys.default_constraints dc WHERE dc.object_id = o.object_id)
        END
    FROM sys.objects o
    JOIN sys.tables t ON t.object_id = o.parent_object_id
    WHERE SCHEMA_NAME(o.schema_id) = 'cm' AND o.type IN ('PK', 'UQ', 'F', 'D') AND o.name LIKE '%[_][_]%'
OPEN nombres
FETCH NEXT FROM nombres INTO @actual, @nuevo
WHILE @@FETCH_STATUS = 0
BEGIN
    IF @nuevo IS NOT NULL AND OBJECT_ID('cm.' + QUOTENAME(@nuevo)) IS NULL
    BEGIN
        SET @sql = N'EXEC sp_rename N''cm.' + REPLACE(QUOTENAME(@actual), '''', '''''') + N''', N''' + REPLACE(@nuevo, '''', '''''') + N''', N''OBJECT'''
        EXEC sp_executesql @sql
    END
    FETCH NEXT FROM nombres INTO @actual, @nuevo
END
CLOSE nombres
DEALLOCATE nombres
