-- Normaliza el rol de aprobación y los nombres del historial.
-- Es repetible para instalaciones nuevas y bases ya actualizadas.

IF NOT EXISTS (SELECT 1 FROM cm.Rol WHERE Codigo = 'GERENTE_GENERAL')
    INSERT INTO cm.Rol (Codigo, Nombre, Activo) VALUES ('GERENTE_GENERAL', N'Gerente General', 1);

INSERT INTO cm.UsuarioRol (UsuarioId, Rol)
SELECT ur.UsuarioId, 'GERENTE_GENERAL'
FROM cm.UsuarioRol ur
WHERE ur.Rol IN ('SUPERVISOR', 'CONSULTA')
  AND NOT EXISTS (
      SELECT 1 FROM cm.UsuarioRol actual
      WHERE actual.UsuarioId = ur.UsuarioId AND actual.Rol = 'GERENTE_GENERAL'
  );

DELETE FROM cm.UsuarioRol WHERE Rol IN ('SUPERVISOR', 'CONSULTA');

-- Algunas bases antiguas aún conservan la columna de compatibilidad. Se
-- actualiza antes de retirar el catálogo viejo; la migración de fuente única
-- elimina esa columna más adelante.
IF COL_LENGTH('cm.Usuario', 'RolAplicacion') IS NOT NULL
    EXEC sp_executesql N'UPDATE cm.Usuario SET RolAplicacion = ''GERENTE_GENERAL'' WHERE RolAplicacion IN (''SUPERVISOR'', ''CONSULTA'')';

IF OBJECT_ID('cm.RevisionSupervisor', 'U') IS NOT NULL
   AND OBJECT_ID('cm.RevisionAprobador', 'U') IS NULL
    EXEC sp_rename 'cm.RevisionSupervisor', 'RevisionAprobador';

IF COL_LENGTH('cm.RevisionAprobador', 'RevisionSupervisorId') IS NOT NULL
    EXEC sp_rename 'cm.RevisionAprobador.RevisionSupervisorId', 'RevisionAprobadorId', 'COLUMN';

IF COL_LENGTH('cm.RevisionAprobador', 'SupervisorId') IS NOT NULL
    EXEC sp_rename 'cm.RevisionAprobador.SupervisorId', 'AprobadorId', 'COLUMN';

IF COL_LENGTH('cm.SeleccionProveedor', 'SupervisorAprobadorId') IS NOT NULL
    EXEC sp_rename 'cm.SeleccionProveedor.SupervisorAprobadorId', 'AprobadorExpedienteId', 'COLUMN';

IF COL_LENGTH('cm.SeleccionProveedor', 'RevisionSupervisorId') IS NOT NULL
    EXEC sp_rename 'cm.SeleccionProveedor.RevisionSupervisorId', 'RevisionAprobadorId', 'COLUMN';

IF OBJECT_ID('cm.PK_RevisionSupervisor', 'PK') IS NOT NULL
    EXEC sp_rename 'cm.PK_RevisionSupervisor', 'PK_RevisionAprobador', 'OBJECT';

IF OBJECT_ID('cm.FK_RevisionSupervisor_Expediente', 'F') IS NOT NULL
    EXEC sp_rename 'cm.FK_RevisionSupervisor_Expediente', 'FK_RevisionAprobador_Expediente', 'OBJECT';

IF OBJECT_ID('cm.FK_RevisionSupervisor_Supervisor', 'F') IS NOT NULL
    EXEC sp_rename 'cm.FK_RevisionSupervisor_Supervisor', 'FK_RevisionAprobador_Aprobador', 'OBJECT';

IF OBJECT_ID('cm.CK_RevisionSupervisor_Decision', 'C') IS NOT NULL
    EXEC sp_rename 'cm.CK_RevisionSupervisor_Decision', 'CK_RevisionAprobador_Decision', 'OBJECT';

IF OBJECT_ID('cm.FK_SeleccionProveedor_Supervisor', 'F') IS NOT NULL
    EXEC sp_rename 'cm.FK_SeleccionProveedor_Supervisor', 'FK_SeleccionProveedor_Aprobador', 'OBJECT';

IF OBJECT_ID('cm.FK_SeleccionProveedor_RevisionSupervisor', 'F') IS NOT NULL
    EXEC sp_rename 'cm.FK_SeleccionProveedor_RevisionSupervisor', 'FK_SeleccionProveedor_RevisionAprobador', 'OBJECT';
