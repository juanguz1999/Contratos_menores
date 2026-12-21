"""Emisión y revocación persistentes, válidas con varios procesos web."""
import hashlib
import secrets
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import cfg
from app.models import SesionUsuario, Usuario
from app.domain import politica_sesion

# Valor reservado compatible con la columna DATETIME existente; no requiere migración.
SIN_CADUCIDAD = datetime(9999, 1, 1)


def permanencia_habilitada() -> bool:
    return bool(getattr(cfg(), 'session_keep_signed_in', False))


def _ahora() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def emitir(db: Session, usuario: Usuario, administrador: bool) -> str:
    token = secrets.token_urlsafe(32)
    # Se mantiene el argumento por compatibilidad; la política es igual para todos.
    duracion = politica_sesion.duracion(cfg().session_max_age_seconds)
    expira = SIN_CADUCIDAD if permanencia_habilitada() else _ahora() + timedelta(seconds=duracion)
    db.add(SesionUsuario(token_hash=_hash(token), usuario_id=usuario.id,
                        expira=expira, revocada=False))
    db.commit()
    return token


def vigente(db: Session, token: object, usuario_id: int) -> bool:
    if not isinstance(token, str) or not 32 <= len(token) <= 100:
        return False
    registro = db.get(SesionUsuario, _hash(token))
    if not registro or registro.usuario_id != usuario_id or registro.revocada or registro.expira <= _ahora():
        return False
    if registro.expira == SIN_CADUCIDAD and not permanencia_habilitada():
        return False
    return True


def revocar(db: Session, token: object) -> None:
    if not isinstance(token, str) or not 32 <= len(token) <= 100:
        return
    registro = db.get(SesionUsuario, _hash(token))
    if registro is not None:
        registro.revocada = True
        db.commit()


def plazos(db: Session, token: str, usuario: Usuario, inicio: int,
           actividad: int) -> politica_sesion.PlazosSesion:
    """Convierte sesiones válidas al renovar y entrega la política al navegador."""
    registro = db.get(SesionUsuario, _hash(token))
    ahora = int(time.time())
    if (permanencia_habilitada() and registro.usuario_id == usuario.id
            and not registro.revocada and _ahora() < registro.expira < SIN_CADUCIDAD):
        # Esta escritura solo ocurre al renovar, no dentro de otras operaciones.
        registro.expira = SIN_CADUCIDAD
        db.commit()
    if permanencia_habilitada() and registro.expira == SIN_CADUCIDAD:
        # Horizonte de cookie para clientes anteriores que requieren fechas numéricas.
        horizonte = ahora + politica_sesion.COOKIE_PERSISTENTE
        return politica_sesion.PlazosSesion(usuario.id, inicio, ahora, horizonte, horizonte, True)
    persistente = int(registro.expira.replace(tzinfo=timezone.utc).timestamp())
    absoluta = min(inicio + politica_sesion.duracion(cfg().session_max_age_seconds), persistente)
    return politica_sesion.PlazosSesion(
        usuario.id, inicio, ahora, absoluta, actividad + politica_sesion.INACTIVIDAD,
    )
