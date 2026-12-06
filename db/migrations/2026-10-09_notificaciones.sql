-- Avisos dentro del sistema (campana de la cabecera). Se crea un aviso por
-- destinatario junto a cada correo de aviso (aunque el correo falle).
-- Repetible: la tabla y el índice se crean solo si aún no existen.

IF OBJECT_ID('cm.Notificacion', 'U') IS NULL
CREATE TABLE cm.Notificacion (
    NotificacionId BIGINT IDENTITY(1,1) NOT NULL,
    UsuarioId BIGINT NOT NULL,
    Titulo NVARCHAR(200) NOT NULL,
    Mensaje NVARCHAR(1000) NULL,
    Url NVARCHAR(500) NULL,
    Tipo VARCHAR(40) NOT NULL CONSTRAINT DF_Notificacion_Tipo DEFAULT ('info'),
    Leida BIT NOT NULL CONSTRAINT DF_Notificacion_Leida DEFAULT (0),
    FechaCreacion DATETIME2 NOT NULL CONSTRAINT DF_Notificacion_FechaCreacion DEFAULT (SYSDATETIME()),
    FechaLectura DATETIME2 NULL,
    CONSTRAINT PK_Notificacion PRIMARY KEY (NotificacionId),
    CONSTRAINT FK_Notificacion_Usuario FOREIGN KEY (UsuarioId) REFERENCES cm.Usuario (UsuarioId)
)
GO

-- Contador de no leídas y últimos avisos de cada usuario.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Notificacion_Usuario_Leida_Fecha' AND object_id = OBJECT_ID('cm.Notificacion'))
CREATE INDEX IX_Notificacion_Usuario_Leida_Fecha
    ON cm.Notificacion (UsuarioId, Leida, FechaCreacion DESC)
GO
