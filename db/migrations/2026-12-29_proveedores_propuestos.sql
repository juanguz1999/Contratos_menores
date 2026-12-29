-- Propuestas versionadas. El JSON y los PDF originales no se modifican.
IF COL_LENGTH('cm.Proveedor', 'OrigenRegistro') IS NULL
    ALTER TABLE cm.Proveedor ADD OrigenRegistro VARCHAR(20) NOT NULL
        CONSTRAINT DF_Proveedor_OrigenRegistro DEFAULT ('DIRECTORIO')
GO
IF OBJECT_ID('cm.TdrPropuestaProveedores', 'U') IS NULL
CREATE TABLE cm.TdrPropuestaProveedores (
    PropuestaId BIGINT IDENTITY PRIMARY KEY,
    TdrFirmadoId BIGINT NOT NULL REFERENCES cm.TdrFirmado(TdrFirmadoId),
    Version INT NOT NULL,
    Edicion INT NOT NULL,
    Modo VARCHAR(10) NOT NULL CHECK (Modo IN ('generar', 'adjuntar', 'ninguno')),
    Origen VARCHAR(20) NOT NULL,
    UsuarioId BIGINT NOT NULL REFERENCES cm.Usuario(UsuarioId),
    Fecha DATETIME NOT NULL DEFAULT SYSDATETIME(),
    CONSTRAINT UQ_TdrPropuesta_VersionEdicion UNIQUE (TdrFirmadoId, Version, Edicion)
)
GO
IF OBJECT_ID('cm.TdrProveedorPropuesto', 'U') IS NULL
CREATE TABLE cm.TdrProveedorPropuesto (
    TdrProveedorPropuestoId BIGINT IDENTITY PRIMARY KEY,
    PropuestaId BIGINT NOT NULL REFERENCES cm.TdrPropuestaProveedores(PropuestaId),
    ProveedorId BIGINT NULL REFERENCES cm.Proveedor(ProveedorId),
    Orden INT NOT NULL CHECK (Orden > 0),
    RazonSocial NVARCHAR(250) NOT NULL,
    NumeroDocumento NVARCHAR(50) NOT NULL,
    TipoDocumento VARCHAR(10) NOT NULL,
    PersonaContacto NVARCHAR(250) NOT NULL,
    Correo NVARCHAR(256) NOT NULL,
    Telefono NVARCHAR(50) NOT NULL,
    Sustento NVARCHAR(MAX) NOT NULL,
    RepresentanteLegal NVARCHAR(250) NOT NULL,
    RepresentanteDocumento NVARCHAR(20) NOT NULL,
    DomicilioLegal NVARCHAR(500) NOT NULL,
    CONSTRAINT UQ_TdrProveedor_Orden UNIQUE (PropuestaId, Orden)
)
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('cm.TdrProveedorPropuesto') AND name='IX_TdrProveedor_Proveedor')
CREATE INDEX IX_TdrProveedor_Proveedor ON cm.TdrProveedorPropuesto(ProveedorId)
GO
-- Una edición vacía también se conserva: impide recuperar propuestas sustituidas.
SELECT * INTO #CandidatasPropuesta FROM (
    SELECT TdrFirmadoId, Version, Edicion, DatosJson, CargadoPorId AS UsuarioId,
        FechaCarga AS Fecha, 2 AS Prioridad FROM cm.TdrFirmado WHERE ISJSON(DatosJson)=1
    UNION ALL
    SELECT TdrFirmadoId, Version, Edicion, DatosJson, UsuarioId, Fecha, 1
        FROM cm.TdrDatosVersion WHERE ISJSON(DatosJson)=1
    UNION ALL
    SELECT t.TdrFirmadoId, t.Version, t.Edicion, e.DatosTecnicosJson, t.CargadoPorId, t.FechaCarga, 0
        FROM cm.TdrFirmado t JOIN cm.Expediente e ON e.ExpedienteId=t.ExpedienteId
        WHERE ISJSON(e.DatosTecnicosJson)=1
) AS fuentes
GO
-- Recupera una lista hist?rica solo cuando la propuesta vigente sigue siendo generada.
-- Los cambios expl?citos a adjuntar/ninguno nunca recuperan proveedores anteriores.
SELECT f.TdrFirmadoId, f.Version, f.Edicion,
    CASE WHEN COALESCE(JSON_VALUE(f.DatosJson,'$.proveedores_modo'),'generar')='generar'
        AND NOT EXISTS (SELECT 1 FROM OPENJSON(f.DatosJson,'$.referidos'))
        AND respaldo.DatosJson IS NOT NULL
        THEN JSON_MODIFY(f.DatosJson,'$.referidos',JSON_QUERY(respaldo.DatosJson,'$.referidos'))
        ELSE f.DatosJson END AS DatosJson,
    f.UsuarioId, f.Fecha,
    ROW_NUMBER() OVER (PARTITION BY f.TdrFirmadoId, f.Version, f.Edicion ORDER BY f.Prioridad DESC) AS Posicion
INTO #FuentesPropuesta
FROM #CandidatasPropuesta f
OUTER APPLY (
    SELECT TOP (1) c.DatosJson FROM #CandidatasPropuesta c
    WHERE c.TdrFirmadoId=f.TdrFirmadoId AND c.Version=f.Version AND c.Edicion<=f.Edicion
        AND COALESCE(JSON_VALUE(c.DatosJson,'$.proveedores_modo'),'generar')='generar'
        AND EXISTS (SELECT 1 FROM OPENJSON(c.DatosJson,'$.referidos'))
    ORDER BY c.Edicion DESC, c.Prioridad DESC
) respaldo
GO
INSERT INTO cm.TdrPropuestaProveedores (TdrFirmadoId, Version, Edicion, Modo, Origen, UsuarioId, Fecha)
SELECT f.TdrFirmadoId, f.Version, f.Edicion,
    CASE WHEN JSON_VALUE(f.DatosJson, '$.proveedores_modo') IN ('generar','adjuntar','ninguno')
        THEN JSON_VALUE(f.DatosJson, '$.proveedores_modo')
        WHEN EXISTS (SELECT 1 FROM OPENJSON(f.DatosJson, '$.referidos')) THEN 'generar'
        ELSE 'ninguno' END,
    'MIGRACION_JSON', f.UsuarioId, COALESCE(f.Fecha, SYSDATETIME())
FROM #FuentesPropuesta f
WHERE f.Posicion=1 AND NOT EXISTS (
    SELECT 1 FROM cm.TdrPropuestaProveedores p
    WHERE p.TdrFirmadoId=f.TdrFirmadoId AND p.Version=f.Version AND p.Edicion=f.Edicion)
GO
INSERT INTO cm.TdrProveedorPropuesto
    (PropuestaId, Orden, RazonSocial, NumeroDocumento, TipoDocumento, PersonaContacto,
     Correo, Telefono, Sustento, RepresentanteLegal, RepresentanteDocumento, DomicilioLegal)
SELECT p.PropuestaId, CONVERT(INT, j.[key])+1,
    COALESCE(d.razon_social,''), COALESCE(NULLIF(d.ruc,''),NULLIF(d.dni,''),d.documento,''),
    CASE WHEN COALESCE(NULLIF(d.ruc,''),'')<>'' OR d.tipo='RUC'
        OR (NULLIF(d.dni,'') IS NULL AND LEN(d.documento)=11) THEN 'RUC' ELSE 'DNI' END,
    COALESCE(d.persona_contacto,d.contacto,''), COALESCE(d.correo,''), COALESCE(d.telefono,''),
    COALESCE(d.sustento,JSON_VALUE(f.DatosJson,'$.referidos_motivo'),''),
    COALESCE(d.representante_legal,''), COALESCE(d.representante_documento,''), COALESCE(d.domicilio_legal,'')
FROM #FuentesPropuesta f
JOIN cm.TdrPropuestaProveedores p ON p.TdrFirmadoId=f.TdrFirmadoId AND p.Version=f.Version AND p.Edicion=f.Edicion
CROSS APPLY OPENJSON(f.DatosJson,'$.referidos') j
CROSS APPLY OPENJSON(j.value) WITH (
    razon_social NVARCHAR(250), documento NVARCHAR(50), ruc NVARCHAR(50), dni NVARCHAR(50), tipo VARCHAR(10),
    persona_contacto NVARCHAR(250), contacto NVARCHAR(250), correo NVARCHAR(256), telefono NVARCHAR(50),
    sustento NVARCHAR(MAX), representante_legal NVARCHAR(250), representante_documento NVARCHAR(20), domicilio_legal NVARCHAR(500)
) d
WHERE f.Posicion=1 AND p.Modo='generar' AND p.Origen='MIGRACION_JSON'
AND NOT EXISTS (SELECT 1 FROM cm.TdrProveedorPropuesto x WHERE x.PropuestaId=p.PropuestaId AND x.Orden=CONVERT(INT,j.[key])+1)
GO
-- Identidades válidas se vinculan sin sobrescribir el directorio existente.
INSERT INTO cm.Proveedor (RazonSocial, NumeroDocumento, TipoDocumento, Correo, Telefono, Activo, OrigenRegistro)
SELECT s.RazonSocial, s.NumeroDocumento, s.TipoDocumento, NULLIF(s.Correo,''),
    CASE WHEN LEN(s.Telefono)<=30 THEN NULLIF(s.Telefono,'') END, 1, 'PROPUESTO'
FROM (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY NumeroDocumento ORDER BY TdrProveedorPropuestoId DESC) AS Posicion
    FROM cm.TdrProveedorPropuesto
    WHERE NumeroDocumento NOT LIKE '%[^0-9]%' AND LEN(NumeroDocumento)=CASE WHEN TipoDocumento='RUC' THEN 11 ELSE 8 END
) s
WHERE s.Posicion=1 AND NOT EXISTS (SELECT 1 FROM cm.Proveedor p WHERE p.NumeroDocumento=s.NumeroDocumento)
GO
UPDATE d SET ProveedorId=p.ProveedorId
FROM cm.TdrProveedorPropuesto d JOIN cm.Proveedor p ON p.NumeroDocumento=d.NumeroDocumento
WHERE d.ProveedorId IS NULL
GO
DROP TABLE #FuentesPropuesta
GO
DROP TABLE #CandidatasPropuesta
