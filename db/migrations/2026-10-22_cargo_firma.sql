-- Firmantes por cargo de Microsoft 365 (rotación de personal).
--
-- cm.CargoFirma: para cada rol que firma la orden o la ficha (Jefe de
-- Logística, Gerente, Presupuesto), el cargo («jobTitle») de Microsoft 365
-- que lo define. La sincronización (app/services/sincronizacion_entra.py)
-- asigna el rol a quien tiene ese cargo y se lo quita a los demás. Cargo
-- NULL = el rol se asigna a mano en Usuarios y roles, como antes.
-- Se edita en Administración > Flujos de aprobación.
--
-- Repetible: solo agrega lo que falta.

IF OBJECT_ID('cm.CargoFirma', 'U') IS NULL
CREATE TABLE cm.CargoFirma (
    Rol VARCHAR(40) NOT NULL,
    Cargo NVARCHAR(200) NULL,
    FechaModificacion DATETIME2 NOT NULL CONSTRAINT DF_CargoFirma_FechaModificacion DEFAULT (SYSDATETIME()),
    ModificadoPor NVARCHAR(200) NULL,
    CONSTRAINT PK_CargoFirma PRIMARY KEY (Rol),
    CONSTRAINT FK_CargoFirma_Rol FOREIGN KEY (Rol) REFERENCES cm.Rol (Codigo)
);
GO

INSERT INTO cm.CargoFirma (Rol, Cargo, ModificadoPor)
SELECT v.Rol, v.Cargo, N'migración 2026-10-22'
FROM (VALUES
    ('JEFE_LOGISTICA', N'Jefe del Departamento de Administración y Logística'),
    ('GERENTE', N'Gerente de Administración y Finanzas'),
    ('PRESUPUESTO', NULL)
) AS v (Rol, Cargo)
WHERE NOT EXISTS (SELECT 1 FROM cm.CargoFirma c WHERE c.Rol = v.Rol);
GO
