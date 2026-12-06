-- El rol GERENTE firma la orden como Gerente de Administración y Finanzas
-- (hay varias gerencias): su nombre en el catálogo lo dice completo.
-- Repetible.
UPDATE cm.Rol SET Nombre = N'Gerente de Administración y Finanzas'
WHERE Codigo = 'GERENTE' AND Nombre <> N'Gerente de Administración y Finanzas';
GO
