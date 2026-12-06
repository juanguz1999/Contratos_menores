-- Resumen semanal de alertas de plazos por correo (app/services/alertas.py).
-- Una fila por usuario y semana ISO a la que ya se le envió (o se le está
-- enviando) el resumen. La clave primaria compuesta impide que dos procesos
-- o un reinicio lo envíen dos veces: se inserta ANTES de enviar y, si la
-- fila ya existe, ese usuario se salta.
-- Semana: año y número de semana ISO, p. ej. '2026-W41'.
-- Repetible: solo crea la tabla si no existe.

IF OBJECT_ID('cm.ResumenSemanalEnviado', 'U') IS NULL
CREATE TABLE cm.ResumenSemanalEnviado (
    Semana VARCHAR(10) NOT NULL,
    UsuarioId BIGINT NOT NULL,
    CantidadAlertas INT NOT NULL CONSTRAINT DF_ResumenSemanalEnviado_Cantidad DEFAULT (0),
    Enviado BIT NULL,
    FechaRegistro DATETIME2 NOT NULL CONSTRAINT DF_ResumenSemanalEnviado_Fecha DEFAULT (SYSDATETIME()),
    CONSTRAINT PK_ResumenSemanalEnviado PRIMARY KEY (Semana, UsuarioId),
    CONSTRAINT FK_ResumenSemanalEnviado_Usuario FOREIGN KEY (UsuarioId) REFERENCES cm.Usuario (UsuarioId)
);
