-- El rol JEFE_LOGISTICA se muestra con el nombre exacto del cargo.
-- Repetible.
UPDATE cm.Rol SET Nombre = N'Jefe del Departamento de Administración y Logística'
WHERE Codigo = 'JEFE_LOGISTICA' AND Nombre <> N'Jefe del Departamento de Administración y Logística';
GO
