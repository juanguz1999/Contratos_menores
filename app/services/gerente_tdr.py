"""Resuelve la firma gerencial del TDR por el rol de la aplicación."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import permissions
from app.models import Usuario, UsuarioRol

def resolver(db: Session, elaborador: Usuario) -> tuple[Usuario | None, str]:
    rol = permissions.GERENTE
    gerentes = db.scalars(select(Usuario).where(
        Usuario.activo == True,  # noqa: E712
        Usuario.id != elaborador.id,
        Usuario.roles.any(UsuarioRol.rol == rol),
    )).all()
    if len(gerentes) != 1:
        return None, f"Debe haber exactamente un usuario activo con el rol {permissions.role_label(rol)} para firmar este TDR/EETT. Hay {len(gerentes)}."
    return gerentes[0], ""


def rol_del_elaborador(elaborador: Usuario) -> str | None:
    return permissions.GERENTE
