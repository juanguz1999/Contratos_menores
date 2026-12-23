"""Configuraci?n administrativa y asignaci?n inicial de expedientes."""
from dataclasses import dataclass
from sqlalchemy.orm import Session
from app import permissions
from app.models import Usuario, Expediente, Auditoria, HistorialEstado
from app.repositories import analista_predeterminado as repo


@dataclass(frozen=True)
class PreferenciaAnalista:
    analista_id: int | None
    version: int
    disponible: bool


def _activo(db: Session, identificador: int | None) -> Usuario | None:
    persona = db.get(Usuario, identificador) if identificador else None
    return persona if persona and persona.activo and permissions.ANALISTA in permissions.get_role_codes(persona) else None


def consultar(db: Session) -> PreferenciaAnalista:
    identificador, version = repo.leer(db)
    return PreferenciaAnalista(identificador, version, _activo(db, identificador) is not None)


def guardar(db: Session, actor: Usuario, identificador: int | None, version: int) -> None:
    if not actor.activo or permissions.ADMIN not in permissions.get_role_codes(actor):
        raise PermissionError("Solo Administraci?n puede configurar el analista por defecto.")
    if identificador is not None and _activo(db, identificador) is None:
        raise ValueError("Seleccione un usuario activo con rol de analista de compras.")
    if not repo.guardar(db, identificador, version):
        db.rollback()
        raise ValueError("La configuraci?n cambi?. Recargue antes de guardar.")
    db.add(Auditoria(usuario_id=actor.id, evento="ANALISTA_PREDETERMINADO", entidad="CONFIGURACION",
        entidad_id="1", resultado="EXITOSO", detalle=f"Analista por defecto: {identificador or 'desactivado'}"))
    db.commit()


def asignar_nuevo(db: Session, expediente: Expediente, actor: Usuario) -> bool:
    if expediente.analista_responsable_id is not None:
        return False
    identificador, _ = repo.leer(db)
    persona = _activo(db, identificador)
    if persona is None:
        return False
    expediente.analista_responsable_id = persona.id
    db.flush()
    detalle = f"Asignaci?n autom?tica al analista por defecto (usuario {persona.id})."
    db.add(HistorialEstado(expediente_id=expediente.id, estado_anterior=expediente.estado,
        estado_nuevo=expediente.estado, comentario=detalle, usuario_id=actor.id))
    db.add(Auditoria(usuario_id=actor.id, expediente_id=expediente.id, evento="ANALISTA_ASIGNADO",
        entidad="EXPEDIENTE", entidad_id=str(expediente.id), detalle=detalle, resultado="EXITOSO"))
    return True
