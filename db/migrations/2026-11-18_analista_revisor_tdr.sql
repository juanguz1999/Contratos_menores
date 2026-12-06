ALTER TABLE cm.TdrFirmado ADD AnalistaRevisorId bigint NULL;
ALTER TABLE cm.TdrFirmado ADD CONSTRAINT FK_TdrFirmado_AnalistaRevisor
    FOREIGN KEY (AnalistaRevisorId) REFERENCES cm.Usuario(UsuarioId);
