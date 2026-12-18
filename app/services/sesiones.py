"""Emisión y revocación persistentes, válidas con varios procesos web."""
import hashlib
import secrets
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import cfg
from app.models import SesionUsuario, Usuario
from app.domain import politica_sesion


def _ahora() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def emitir(db: Session, usuario: Usuario, administrador: bool) -> str:
    token = secrets.token_urlsafe(32)
    # Se mantiene el argumento por compatibilidad; la jornada es igual para todos.
    duracion = politica_sesion.duracion(cfg().session_max_age_seconds)
    db.add(SesionUsuario(token_hash=_hash(token), usuario_id=usuario.id,
                        expira=_ahora() + timedelta(seconds=duracion), revocada=False))
    db.commit()
    return token


def vigente(db: Session, token: object, usuario_id: int) -> bool:
    if not isinstance(token, str) or not 32 <= len(token) <= 100:
        return False
    registro = db.get(SesionUsuario, _hash(token))
    return bool(registro and registro.usuario_id == usuario_id
                and not registro.revocada and registro.expira > _ahora())


def revocar(db: Session, token: object) -> None:
    if not isinstance(token, str) or not 32 <= len(token) <= 100:
        return
    registro = db.get(SesionUsuario, _hash(token))
    if registro is not None:
        registro.revocada = True
        db.commit()


def plazos(db: Session, token: str, usuario: Usuario, inicio: int,
           actividad: int) -> politica_sesion.PlazosSesion:
    """El vencimiento persistente prevalece, incluso para sesiones anteriores."""
    registro = db.get(SesionUsuario, _hash(token))
    ahora = int(time.time())
    persistente = int(registro.expira.replace(tzinfo=timezone.utc).timestamp())
    absoluta = min(inicio + politica_sesion.duracion(cfg().session_max_age_seconds), persistente)
    return politica_sesion.PlazosSesion(
        usuario.id, inicio, ahora, absoluta, actividad + politica_sesion.INACTIVIDAD,
    )
