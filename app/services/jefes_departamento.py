"""El firmante JEFE_AREA se elige entre integrantes del departamento Entra del elaborador."""
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session
from app.domain.departamentos_entra import DepartamentoEntra, IntegranteEntra
from app.integrations import departamentos_entra
from app.models import Usuario
from app.repositories import jefes_departamento as repo
from app.services import cargos_firma


@dataclass(frozen=True)
class OpcionJefe:
    id: int | str
    nombre_completo: str
    correo: str


@dataclass(frozen=True)
class OpcionesJefe:
    departamento: str
    personas: tuple[OpcionJefe, ...]
    aviso: str = ""


def _corresponde(usuario: Usuario, persona: IntegranteEntra) -> bool:
    return (bool(usuario.entra_object_id and str(usuario.entra_object_id).casefold() == persona.id.casefold())
            or usuario.correo.strip().casefold() in (persona.correo.casefold(), persona.upn.casefold()))


def _cohorte(db: Session, autor_id: int) -> tuple[Usuario | None, DepartamentoEntra]:
    autor = db.get(Usuario, autor_id)
    if not autor or not autor.activo:
        return autor, DepartamentoEntra("sin_departamento")
    return autor, departamentos_entra.departamento_de(autor.correo, str(autor.entra_object_id or ""))


def _miembros(autor: Usuario, grupo: DepartamentoEntra, incluir_autor: bool = False) -> tuple[IntegranteEntra, ...]:
    return tuple(p for p in grupo.integrantes if p.activo and (incluir_autor or not _corresponde(autor, p))
                 and p.departamento.strip().casefold() == grupo.departamento.strip().casefold())


def opciones(db: Session, autor_id: int, *, incluir_autor: bool = False) -> OpcionesJefe:
    autor, grupo = _cohorte(db, autor_id)
    if grupo.estado != "ok" or not grupo.departamento.strip() or not autor:
        aviso = ("No se pudo consultar su departamento en Entra ID. Vuelva a intentar."
                 if grupo.estado == "no_disponible" else
                 "Su departamento debe estar registrado en Entra ID para seleccionar al firmante.")
        return OpcionesJefe(grupo.departamento, (), aviso)
    miembros = _miembros(autor, grupo, incluir_autor)
    locales = repo.personas(db, miembros)
    opciones = []
    for persona in miembros:
        local = next((u for u in locales if _corresponde(u, persona)), None)
        if local is not None and not local.activo:
            continue
        opciones.append(OpcionJefe(local.id if local else f"entra:{persona.id}",
                                   persona.nombre, persona.correo))
    return OpcionesJefe(grupo.departamento,
                        tuple(sorted(opciones, key=lambda p: (p.nombre_completo.casefold(), p.correo))))


def coincide_seleccion(valor: str, usuario: Usuario | None) -> bool:
    if usuario is None:
        return False
    if valor.startswith("entra:"):
        try:
            return usuario.entra_object_id == UUID(valor[6:])
        except ValueError:
            return False
    return (valor.isascii() and valor.isdecimal() and len(valor) <= 19
            and int(valor) == usuario.id)


def resolver(db: Session, seleccion: str | int, autor_id: int, *, crear: bool = True, incluir_autor: bool = False) -> Usuario | None:
    autor, grupo = _cohorte(db, autor_id)
    if not autor or grupo.estado != "ok" or not grupo.departamento.strip():
        return None
    valor = str(seleccion or "")
    miembros = _miembros(autor, grupo, incluir_autor)
    if valor.startswith("entra:"):
        persona = next((p for p in miembros if f"entra:{p.id}" == valor), None)
        if not persona:
            return None
        usuario = cargos_firma.usuario_de_entra(db, {
            "id": persona.id, "nombre": persona.nombre, "correo": persona.correo, "upn": persona.upn,
        }, crear=crear)
    elif valor.isascii() and valor.isdecimal() and len(valor) <= 19 and 0 < int(valor) < 2**63:
        usuario = db.get(Usuario, int(valor))
    else:
        return None
    if not usuario or not usuario.activo or (usuario.id == autor.id and not incluir_autor):
        return None
    return usuario if any(_corresponde(usuario, p) for p in miembros) else None


def sugerido(db: Session, autor: Usuario, perfil: dict, *, crear: bool = False) -> Usuario | None:
    _, grupo = _cohorte(db, autor.id)
    if grupo.estado != "ok":
        return None
    correos = {str(perfil.get(k) or "").strip().casefold() for k in ("correo", "upn")} - {""}
    persona = next((p for p in _miembros(autor, grupo) if p.id == str(perfil.get("id") or "")
                    or correos.intersection((p.correo.casefold(), p.upn.casefold()))), None)
    return resolver(db, f"entra:{persona.id}", autor.id, crear=crear) if persona else None
