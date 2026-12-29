"""Lectura por área del creador y permisos previos; creación vinculada a Spring."""

from dataclasses import dataclass
from sqlalchemy.orm import Session

from app import areas, permissions
from app.domain.acceso_expedientes import AlcanceLectura, clave_departamento, mismo_departamento
from app.models import Expediente, TdrFirmado, Usuario
from app.repositories import expedientes_visibles
from app.services import organizacion_creadores
from app.services import emparejar_tdr


@dataclass(frozen=True)
class DecisionVinculacion:
    """Resultado de autorizar un TDR automático o una vinculación manual."""

    permitida: bool
    automatica: bool


def evaluar_vinculacion(usuario: Usuario, requerimiento: dict, tdr: TdrFirmado,
                        disponibles: list[TdrFirmado]) -> DecisionVinculacion:
    sugerencia = emparejar_tdr.sugerido(requerimiento, disponibles)
    exacta_disponible = any(candidato.id == tdr.id for candidato in disponibles) and (
        emparejar_tdr.puntaje(tdr, requerimiento) == emparejar_tdr.UMBRAL_CANDIDATO
    )
    automatica = exacta_disponible or (sugerencia is not None and sugerencia.id == tdr.id)
    area_valida = not es_usuario_area(usuario) or puede_crear(
        usuario, emparejar_tdr.area_req(requerimiento), tdr
    )
    puede_vincular_manual = permite_vinculacion_manual(usuario)
    return DecisionVinculacion(
        permitida=area_valida and (automatica or puede_vincular_manual),
        automatica=automatica,
    )


def es_usuario_area(usuario: Usuario) -> bool:
    """Los roles operativos conservan sus permisos actuales."""
    roles = permissions.get_role_codes(usuario)
    return permissions.USUARIO in roles and not roles.intersection(
        {permissions.ADMIN, permissions.ANALISTA} | permissions.MANAGER_ROLES
    )


def puede_iniciar(usuario: Usuario) -> bool:
    roles = permissions.get_role_codes(usuario)
    return bool(roles.intersection({permissions.ADMIN, permissions.ANALISTA})) or es_usuario_area(usuario)


def permite_vinculacion_manual(usuario: Usuario) -> bool:
    return permissions.ANALISTA in permissions.get_role_codes(usuario)


def puede_gestionar_proveedores(usuario: Usuario, expediente: Expediente) -> bool:
    """Acceso al apartado de proveedores: administrador o analista asignado activo."""
    if not usuario.activo:
        return False
    roles = permissions.get_role_codes(usuario)
    return permissions.ADMIN in roles or (
        permissions.ANALISTA in roles and expediente.analista_responsable_id == usuario.id
    )


def puede_enviar_aprobacion(usuario: Usuario, expediente: Expediente) -> bool:
    """Autoriza al analista asignado o al área usuaria del documento vinculado."""
    if not usuario.activo:
        return False
    roles = permissions.get_role_codes(usuario)
    if permissions.ANALISTA in roles and expediente.analista_responsable_id == usuario.id:
        return True
    tdr = expediente.tdr_firmado
    roles_area = {permissions.USUARIO, permissions.ADMIN} | permissions.MANAGER_ROLES
    return bool(roles.intersection(roles_area) and tdr and pertenece_al_area(usuario, tdr.area_usuaria))


def area_activa(usuario: Usuario) -> str | None:
    """La identidad se cruza con el correo activo de Spring; no se acepta área del formulario."""
    return areas.area_usuario(usuario.correo)


def pertenece_al_area(usuario: Usuario, area_expediente: str | None) -> bool:
    area = area_activa(usuario)
    return mismo_centro_spring(area, area_expediente)


def mismo_centro_spring(area_usuario: str | None, otra_area: str | None) -> bool:
    if not area_usuario or not otra_area:
        return False
    equivalentes = {areas.normalizar(valor) for valor in areas.equivalentes(area_usuario)}
    return areas.normalizar(otra_area) in equivalentes


def puede_ver(usuario: Usuario, expediente: Expediente) -> bool:
    if not usuario.activo or not permissions.get_role_codes(usuario).intersection(permissions.EXPEDIENTE_VIEW_ROLES):
        return False
    if permissions.sees_all_expedientes(usuario):
        return True
    if permissions.restricted_to_own_expedientes(usuario) and expediente.analista_responsable_id == usuario.id:
        return True
    if es_usuario_area(usuario):
        if expediente.tdr_firmado and pertenece_al_area(
            usuario, expediente.tdr_firmado.area_usuaria
        ):
            return True
    if not expediente.creador_area:
        return False
    return mismo_departamento(organizacion_creadores.consultar(usuario).area, expediente.creador_area)


def alcance_lectura(usuario: Usuario) -> AlcanceLectura:
    """Resuelve la organización actual una vez para cada consulta de listado."""
    if not usuario.activo or not permissions.get_role_codes(usuario).intersection(permissions.EXPEDIENTE_VIEW_ROLES):
        return AlcanceLectura()
    if permissions.sees_all_expedientes(usuario):
        return AlcanceLectura(todos=True)
    nombres = ()
    if es_usuario_area(usuario):
        area = area_activa(usuario)
        nombres = tuple(areas.equivalentes(area)) if area else ()
    return AlcanceLectura(
        analista_id=usuario.id if permissions.restricted_to_own_expedientes(usuario) else None,
        areas_spring=nombres,
        area_creador=clave_departamento(organizacion_creadores.consultar(usuario).area),
    )


def filtro_area(usuario: Usuario, alcance: AlcanceLectura | None = None):
    """El filtrado sucede en SQL, antes de paginar, contar o exportar."""
    return expedientes_visibles.condicion(alcance or alcance_lectura(usuario))


def vinculos_requerimientos(db: Session, usuario: Usuario) -> dict[tuple[str, str], expedientes_visibles.VinculoExpediente]:
    return expedientes_visibles.vinculos(db, alcance_lectura(usuario))


def puede_crear(usuario: Usuario, area_requerimiento: str | None,
                tdr: TdrFirmado) -> bool:
    """El área usuaria solo vincula un requerimiento y un TDR de su propia área."""
    if not es_usuario_area(usuario):
        return True
    area = area_activa(usuario)
    return mismo_centro_spring(area, area_requerimiento) and mismo_centro_spring(
        area, tdr.area_usuaria
    )
