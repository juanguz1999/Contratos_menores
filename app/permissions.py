"""Roles de aplicación y verificación de permisos por rol.

``cm.UsuarioRol`` es la única fuente local de roles. Microsoft Entra ID sigue
siendo la autoridad exclusiva para conceder o retirar ``ADMINISTRADOR``.
"""
from typing import Optional
from fastapi import HTTPException, Request
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session
from app.models import Usuario, UsuarioRol

ADMIN = "ADMINISTRADOR"
ENTRA_ADMIN_APP_ROLE = "admin.cm"
ENTRA_USER_APP_ROLE = "users.cm"
ANALISTA = "ANALISTA_COMPRAS"
DASHBOARD = "DASHBOARD_INSTITUCIONAL"
GERENTE_GENERAL = "GERENTE_GENERAL"
USUARIO = "USUARIO"
PRESUPUESTO = "PRESUPUESTO"
CONTABILIDAD = "CONTABILIDAD"
SSOMA = "SSOMA"
JEFE_LOGISTICA = "JEFE_LOGISTICA"
GERENTE = "GERENTE"
GERENTE_OPERACIONES = "GERENTE_OPERACIONES"
GERENTE_LEGAL = "GERENTE_LEGAL"
GERENTE_INVERSION_PRIVADA = "GERENTE_INVERSION_PRIVADA"
OPERATIONAL_ROLES = {ANALISTA}
ACCESS_ROLES = {DASHBOARD, ANALISTA, GERENTE_GENERAL, PRESUPUESTO, CONTABILIDAD, SSOMA, JEFE_LOGISTICA, GERENTE, GERENTE_OPERACIONES, GERENTE_LEGAL, GERENTE_INVERSION_PRIVADA}
ROLE_PRIORITY = [ADMIN, DASHBOARD, GERENTE_GENERAL, GERENTE, GERENTE_OPERACIONES, GERENTE_LEGAL, GERENTE_INVERSION_PRIVADA, ANALISTA, PRESUPUESTO, CONTABILIDAD, SSOMA, JEFE_LOGISTICA, USUARIO]
ROLE_LABELS = {
    ADMIN: "Administrador", DASHBOARD: "Dashboard institucional", ANALISTA: "Analista de compras",
    GERENTE_GENERAL: "Gerente General", USUARIO: "Área usuaria",
    PRESUPUESTO: "Presupuesto", CONTABILIDAD: "Contabilidad", SSOMA: "SSOMA",
    JEFE_LOGISTICA: "Jefe del Departamento de Administración y Logística",
    GERENTE: "Gerente de Administración y Finanzas",
    GERENTE_OPERACIONES: "Gerente de Operaciones",
    GERENTE_LEGAL: "Gerente Legal",
    GERENTE_INVERSION_PRIVADA: "Gerente de Inversión Privada",
}

def role_label(code) -> str:
    codigo = str(code or "").strip().upper()
    if not codigo: return ""
    return ROLE_LABELS.get(codigo, codigo.replace("_", " ").capitalize())

MANAGER_ROLES = {GERENTE_GENERAL, GERENTE, GERENTE_OPERACIONES, GERENTE_LEGAL, GERENTE_INVERSION_PRIVADA}
EXPEDIENTE_VIEW_ROLES = {ADMIN, DASHBOARD, ANALISTA, USUARIO} | MANAGER_ROLES
BROAD_VIEW_ROLES = {ADMIN, DASHBOARD} | MANAGER_ROLES


def puede_ver_dashboard(user: Usuario) -> bool:
    return user.activo and bool(get_role_codes(user) & {ADMIN, DASHBOARD})

def ensure_role_codes(db: Session, codes: set[str]) -> None:
    """Create valid local role catalog entries needed after a database reset."""
    invalid = codes - ROLE_LABELS.keys()
    if invalid:
        raise ValueError(f"Roles desconocidos: {sorted(invalid)}")
    for code in sorted(codes):
        db.execute(
            text("""
                IF NOT EXISTS (
                    SELECT 1 FROM cm.Rol WITH (UPDLOCK, HOLDLOCK)
                    WHERE Codigo = :code
                )
                    INSERT INTO cm.Rol (Codigo, Nombre, Activo)
                    VALUES (:code, :name, 1)
            """),
            {"code": code, "name": ROLE_LABELS[code]},
        )

def ensure_auth_roles(db: Session) -> None:
    """Create the local FK targets needed by the Entra sign-in flow."""
    ensure_role_codes(db, {USUARIO, ADMIN})

def _session_email(request: Request) -> Optional[str]:
    user = request.session.get("user")
    if not isinstance(user, dict): return None
    for key in ("email", "preferred_username", "username", "upn"):
        value = user.get(key)
        if value and str(value).strip(): return str(value).strip().lower()
    return None

def session_app_roles(request: Request) -> set[str]:
    session_user = request.session.get("user")
    if not isinstance(session_user, dict): return set()
    values = session_user.get("app_roles", [])
    if isinstance(values, str): values = [values]
    if not isinstance(values, (list, tuple, set)): return set()
    return {str(value).strip().lower() for value in values if str(value).strip()}

def has_entra_admin_role(request: Request) -> bool:
    return ENTRA_ADMIN_APP_ROLE.lower() in session_app_roles(request)

def sync_entra_admin_role(user: Usuario, is_entra_admin: bool) -> bool:
    admin_rows = [row for row in user.roles if row.rol == ADMIN]
    changed = False
    if is_entra_admin and not admin_rows:
        user.roles.append(UsuarioRol(rol=ADMIN)); changed = True
    elif not is_entra_admin and admin_rows:
        for row in admin_rows: user.roles.remove(row)
        changed = True
    return changed

def resolve_session_user(request: Request, db: Session) -> Optional[Usuario]:
    email = _session_email(request)
    if not email: return None
    return db.scalar(select(Usuario).where(func.lower(Usuario.correo) == email))

def get_role_codes(user: Usuario) -> set[str]:
    return {r.rol for r in user.roles}

def can_access_app(user: Optional[Usuario], app_roles: set[str]) -> bool:
    """Entra concede acceso general; los roles operativos locales también habilitan entrada.

    USUARIO se crea automáticamente y ADMINISTRADOR solo es válido con admin.cm.
    Ninguno de esos dos roles locales debe abrir el acceso por sí solo.
    """
    if user is not None and not user.activo:
        return False
    normalized = {str(role).strip().lower() for role in app_roles}
    if normalized & {ENTRA_ADMIN_APP_ROLE, ENTRA_USER_APP_ROLE}:
        return True
    return user is not None and bool(get_role_codes(user) & ACCESS_ROLES)

def sorted_roles(user: Usuario) -> list[str]:
    codes = get_role_codes(user)
    ordered = [role for role in ROLE_PRIORITY if role in codes]
    ordered += sorted(codes - set(ordered))
    return ordered

def sees_all_expedientes(user: Usuario) -> bool:
    return bool(get_role_codes(user) & BROAD_VIEW_ROLES)

def restricted_to_own_expedientes(user: Usuario) -> bool:
    return ANALISTA in get_role_codes(user) and not sees_all_expedientes(user)

def puede_cargar_tdr(user: Optional[Usuario]) -> bool:
    if user is None or not user.activo: return False
    return bool(get_role_codes(user) - {GERENTE_GENERAL, ADMIN})

def gestiona_cmn(user: Optional[Usuario]) -> bool:
    if user is None or not user.activo: return False
    return bool(get_role_codes(user) & {ADMIN, ANALISTA})

def require_login(request: Request, db: Session) -> Usuario:
    email = _session_email(request)
    if not email: raise HTTPException(status_code=401, detail="Debe iniciar sesión.")
    user = db.scalar(select(Usuario).where(func.lower(Usuario.correo) == email))
    if not user or not user.activo:
        raise HTTPException(status_code=403, detail="Usuario inactivo o no registrado.")
    object_id = request.session["user"].get("object_id")
    if object_id and str(user.entra_object_id).lower() != str(object_id).lower():
        request.session.clear()
        raise HTTPException(status_code=401, detail="La identidad de su cuenta cambió. Inicie sesión nuevamente.")
    if not can_access_app(user, session_app_roles(request)):
        raise HTTPException(status_code=403, detail="Su cuenta no tiene acceso a esta aplicación.")
    from app.services.sesiones import vigente
    if not vigente(db, request.session.get("_sid"), user.id):
        request.session.clear()
        raise HTTPException(status_code=401, detail="Su sesión venció. Inicie sesión nuevamente.")
    # Solo el callback con un token recién validado sincroniza ADMINISTRADOR.
    # Una cookie anterior nunca debe reponer un privilegio retirado en la BD.
    return user

def require_roles(request: Request, db: Session, *roles: str) -> Usuario:
    user = require_login(request, db)
    wanted = {role.upper() for role in roles}
    if not get_role_codes(user) & wanted:
        raise HTTPException(status_code=403, detail="No tiene permisos para esta acción.")
    return user

def require_admin(request: Request, db: Session) -> Usuario:
    user = require_login(request, db)
    if not has_entra_admin_role(request) or ADMIN not in get_role_codes(user):
        raise HTTPException(status_code=403, detail="Microsoft Entra ID no le asignó el rol Administrador de esta aplicación.")
    return user


def require_dashboard(request: Request, db: Session) -> Usuario:
    user = require_login(request, db)
    admin_valido = ADMIN in get_role_codes(user) and has_entra_admin_role(request)
    if not admin_valido and DASHBOARD not in get_role_codes(user):
        raise HTTPException(status_code=403, detail="No tiene acceso al dashboard institucional.")
    return user
