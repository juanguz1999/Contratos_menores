"""
Flujos de aprobación secuencial configurados por Administración.

La aprobación del expediente usa una ruta de roles ordenados. Cualquiera de
los titulares activos del rol puede resolver su nivel cuando le corresponde.

  TDR        -> validación de los documentos del requerimiento ANTES de
                firmarlos. Pueden estar en el flujo usuarios con rol Analista
                de compras, Contabilidad o Presupuesto. Con todas las
                conformidades el TDR pasa a firma en el aplicativo (área
                usuaria y su jefe, ver `pasar_a_firma`). Si se cambian los
                anexos de un TDR ya validado, vuelve a empezar (ver
                `progreso_tdr`).
  EXPEDIENTE -> aprobación por roles de la aplicación, en orden.

La ruta anterior por personas se conserva como respaldo hasta que se guarde
una ruta por roles.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app.models import AprobadorFlujo, ConfiguracionAprobacionPaso, ConfiguracionRevisionPaso, TdrFirmado, TdrFirmadoRevision, Usuario, UsuarioRol

FLUJOS: dict[str, dict[str, str]] = {
    "TDR": {
        "nombre": "Validación de los documentos del requerimiento",
        "descripcion": "Revisan el TDR o EETT sin firmar, los proveedores propuestos y el informe técnico. "
                       "Con todas las conformidades pasa a la firma del área usuaria y su jefe en el aplicativo.",
        "roles": (permissions.ANALISTA, permissions.CONTABILIDAD, permissions.PRESUPUESTO, permissions.SSOMA),
        "rol_nombre": "Analista de compras, Contabilidad, Presupuesto o SSOMA",
    },
    "EXPEDIENTE": {
        "nombre": "Aprobación del expediente",
        "descripcion": "Aprueban el expediente antes de registrar proveedores y cotizar.",
        "roles": tuple(rol for rol in permissions.ROLE_PRIORITY if rol != permissions.USUARIO),
        "rol_nombre": "cualquier rol asignado",
    },
}


ESPECIALIDADES_REVISION = (
    permissions.ANALISTA,
    permissions.CONTABILIDAD,
    permissions.PRESUPUESTO,
    permissions.SSOMA,
)


def hay_tdr_en_revision(db: Session) -> bool:
    """Detecta TDR PDF pendientes que aún usan el flujo histórico por personas."""
    return db.scalar(
        select(TdrFirmado.id)
        .where(
            TdrFirmado.estado == "PENDIENTE_VERIFICACION",
            or_(TdrFirmado.datos_json.is_(None), TdrFirmado.datos_json == ""),
        )
        .limit(1)
    ) is not None


def rol_revision_ficha(db: Session) -> str:
    """Rol que da conformidad a la ficha antes de las firmas."""
    fila = db.scalar(select(ConfiguracionRevisionPaso).where(
        ConfiguracionRevisionPaso.tipo == "FICHA"
    ).order_by(ConfiguracionRevisionPaso.orden, ConfiguracionRevisionPaso.id))
    return fila.rol if fila else permissions.PRESUPUESTO


def ruta_revision(db: Session, tipo: str, tdr=None) -> list[dict]:
    """Ruta vigente o ruta histórica de una corrección ya enviada."""
    if tipo not in ("TDR", "EETT"):
        raise ValueError("Tipo de documento no válido.")
    if tdr is not None and tdr.version > 1:
        versiones = [p.version for p in tdr.revision_pasos if p.version < tdr.version]
        anterior = max(versiones, default=None)
        if anterior is not None:
            historica = sorted((p for p in tdr.revision_pasos if p.version == anterior), key=lambda p: p.orden)
            if historica:
                return [{"rol": p.rol, "dias": p.dias, "orden": i} for i, p in enumerate(historica, 1)]
    filas = list(db.scalars(
        select(ConfiguracionRevisionPaso)
        .where(ConfiguracionRevisionPaso.tipo == tipo)
        .order_by(ConfiguracionRevisionPaso.orden, ConfiguracionRevisionPaso.id)
    ))
    if filas:
        return [{"rol": p.rol, "dias": p.dias, "orden": i} for i, p in enumerate(filas, 1)]
    return []


def revision_documento(db: Session, tipo: str, tdr=None) -> dict:
    ruta = ruta_revision(db, tipo, tdr)
    return {
        "dias": ruta[0]["dias"] if ruta else 2,
        "revisar_ssoma": any(p["rol"] == permissions.SSOMA for p in ruta),
        "pasos": ruta,
    }


def misma_revision_paralela(actual: list[tuple[str, int]], nueva: list[tuple[str, int]]) -> bool:
    """El orden visual de especialidades no cambia una revisión paralela."""
    return len(actual) == len(nueva) and dict(actual) == dict(nueva)


def filas(db: Session, flujo: str) -> list[AprobadorFlujo]:
    """Pasos configurados del flujo, en orden (incluye personas que ya no
    pueden participar, para que Administración las vea y las corrija)."""
    return db.scalars(
        select(AprobadorFlujo)
        .options(selectinload(AprobadorFlujo.usuario).selectinload(Usuario.roles))
        .where(AprobadorFlujo.flujo == flujo)
        .order_by(AprobadorFlujo.orden, AprobadorFlujo.id)
    ).all()


def puede_participar(usuario: Usuario, flujo: str) -> bool:
    """Activo y con alguno de los roles que admite el flujo."""
    if usuario is None or not usuario.activo:
        return False
    roles = permissions.get_role_codes(usuario)
    if flujo == "EXPEDIENTE":
        return bool(roles - {permissions.USUARIO})
    return bool(set(FLUJOS[flujo]["roles"]) & roles)


def pasos(db: Session, flujo: str) -> list[Usuario]:
    """Personas del flujo en orden, solo las que pueden participar. Una
    persona desactivada o sin el rol se salta para no bloquear el trámite
    (la pantalla de Administración lo advierte)."""
    if flujo == "EXPEDIENTE":
        niveles = niveles_aprobacion_por_roles(db)
        if niveles:
            return list({persona.id: persona for _, grupo in niveles for persona in grupo}.values())
    return [f.usuario for f in filas(db, flujo) if puede_participar(f.usuario, flujo)]


def ruta_aprobacion_roles(db: Session) -> list[ConfiguracionAprobacionPaso]:
    return list(db.scalars(select(ConfiguracionAprobacionPaso).order_by(
        ConfiguracionAprobacionPaso.orden, ConfiguracionAprobacionPaso.id
    )))


def niveles_aprobacion_por_roles(db: Session) -> list[tuple[int, list[Usuario]]]:
    """Cada rol es un nivel; cualquiera de sus titulares activos puede decidir."""
    ruta = ruta_aprobacion_roles(db)
    if not ruta:
        return []
    roles = [paso.rol for paso in ruta]
    personas = list(db.scalars(
        select(Usuario).join(UsuarioRol, UsuarioRol.usuario_id == Usuario.id)
        .where(Usuario.activo == True, UsuarioRol.rol.in_(roles))  # noqa: E712
        .options(selectinload(Usuario.roles)).distinct()
    ))
    return [
        (paso.orden, [persona for persona in personas if paso.rol in permissions.get_role_codes(persona)])
        for paso in ruta
    ]


def configurado(db: Session, flujo: str) -> bool:
    return bool(pasos(db, flujo))


# ------------------------------------------------------------------
# Verificación secuencial del TDR
# ------------------------------------------------------------------

# Acción del historial del TDR al adjuntar o reemplazar sus anexos sin subir
# otro PDF (migración 2026-10-08_tdr_revision_anexos_actualizados.sql).
ANEXOS_ACTUALIZADOS = "ANEXOS_ACTUALIZADOS"


def decisiones_tdr_vigentes(tdr: TdrFirmado) -> dict[int, TdrFirmadoRevision]:
    """Última decisión de cada persona en la ronda vigente del PDF histórico."""
    corte = max((r.id for r in tdr.revisiones if r.version == tdr.version
                 and r.accion == ANEXOS_ACTUALIZADOS and r.id), default=0)
    decisiones = {}
    for revision in sorted(tdr.revisiones, key=lambda r: r.id or 0):
        if (revision.version == tdr.version and (revision.id or 0) > corte
                and revision.accion in ("CONFORME", "OBSERVADO")):
            decisiones[revision.usuario_id] = revision
    return decisiones


def progreso_tdr(tdr: TdrFirmado, personas: list[Usuario]) -> dict[str, Any]:
    """Avance de la verificación de la versión vigente del TDR.

    Un paso queda cumplido cuando su persona marcó CONFORME esta versión
    (una nueva versión tras una observación vuelve a empezar desde el paso 1).

    Si después se cambiaron los anexos (revisión ANEXOS_ACTUALIZADOS), solo
    cuentan las conformidades posteriores: lo verificado ya no es lo mismo y
    se vuelve a empezar desde el paso 1. No se sube la versión porque la
    versión identifica al PDF firmado, que no cambió (y con ella se nombran
    los archivos y se ofrece "Ver PDF de la versión N"). Se compara por id
    (entero, monótono), igual que la ronda de aprobación del expediente.
    """
    # Los documentos cargados como PDF también pueden haber adoptado una
    # ruta por roles al modificarse el flujo mientras estaban en revisión.
    # En ese caso, TdrRevisionPaso es la fuente vigente aunque el documento
    # no provenga del formulario estructurado.
    if any(p.version == tdr.version for p in getattr(tdr, "revision_pasos", ())):
        from app.services.documentos_tecnicos import progreso
        return progreso(tdr)
    decisiones = decisiones_tdr_vigentes(tdr)
    conformes = {uid for uid, r in decisiones.items() if r.accion == "CONFORME"}
    detalle = [{"orden": i, "usuario": u, "aprobado": u.id in conformes,
                "resuelto": u.id in decisiones, "observado": u.id in decisiones and decisiones[u.id].accion == "OBSERVADO"}
               for i, u in enumerate(personas, 1)]
    actual = next((d for d in detalle if not d["resuelto"]), None)
    return {
        "secuencial": False,
        "pasos": detalle,
        "total": len(detalle),
        "paso_actual": actual["orden"] if actual else None,
        "persona_actual": actual["usuario"] if actual else None,
        "completo": bool(detalle) and all(d["aprobado"] for d in detalle),
    }


def le_toca_verificar(tdr: TdrFirmado, usuario: Usuario, personas: list[Usuario]) -> bool:
    """True si el usuario puede decidir ahora sobre el TDR pendiente."""
    if tdr.estado != "PENDIENTE_VERIFICACION":
        return False
    if any(p.version == tdr.version for p in getattr(tdr, "revision_pasos", ())):
        from app.services.documentos_tecnicos import puede_revisar
        return puede_revisar(tdr, usuario)
    if not personas:
        return False
    aprobados = set(decisiones_tdr_vigentes(tdr))
    return (usuario.activo and usuario.id in {p.id for p in personas} and usuario.id not in aprobados
        and usuario.id != tdr.cargado_por_id
        and (tdr.analista_revisor_id is None or permissions.ANALISTA not in permissions.get_role_codes(usuario)
             or tdr.analista_revisor_id == usuario.id))


def persona_actual_tdr(tdr: TdrFirmado, personas: list[Usuario]) -> Optional[Usuario]:
    tiene_ruta = any(p.version == tdr.version for p in getattr(tdr, "revision_pasos", ()))
    return progreso_tdr(tdr, personas)["persona_actual"] if personas or tiene_ruta else None


def verificacion_completa(tdr: TdrFirmado, personas: list[Usuario]) -> bool:
    """True si ya no queda nadie del flujo por dar conformidad a la versión
    vigente (sin flujo, una conformidad basta). Se usa tras registrar una
    conformidad para decidir si el TDR pasa a CONFORME: no basta con mirar
    si el paso en curso era el último, porque si el flujo cambió (se quitó,
    desactivó o reordenó a alguien que ya había aprobado) el paso en curso
    puede no ser el último y, aun así, no quedar nadie pendiente."""
    if any(p.version == tdr.version for p in getattr(tdr, "revision_pasos", ())):
        return progreso_tdr(tdr, personas)["completo"]
    return not personas or progreso_tdr(tdr, personas)["completo"]


CIERRE_AUTOMATICO = "Validación completada automáticamente al cambiar el flujo de verificación"

# Estado del TDR validado sin observaciones que espera las firmas del área
# usuaria y de su jefe en el aplicativo (migración 2026-10-20).
PENDIENTE_FIRMA = "PENDIENTE_FIRMA"


def pasar_a_firma(db: Session, tdr: TdrFirmado, verificador_id: Optional[int]) -> None:
    """Validación completa: el TDR pasa a PENDIENTE_FIRMA con sus pasos de
    firma (1 quien lo cargó, 2 su jefe, 3 el gerente). No hace commit."""
    from app.services import firma_orden

    tdr.estado = PENDIENTE_FIRMA
    tdr.verificado_por_id = verificador_id
    tdr.fecha_verificacion = datetime.now()
    tdr.observacion_verificacion = None
    firma_orden.crear_pasos_tdr(db, tdr)


def cerrar_tdr_completos(db: Session, actor: Usuario, motivo: str) -> list[TdrFirmado]:
    """Pasa a firma los TDR pendientes que, con el flujo vigente, ya tienen
    la conformidad de todas sus personas.

    Se llama después de modificar el flujo TDR o a sus participantes (quitar
    o reordenar pasos, desactivar a un usuario, quitarle el rol): sin esto
    el TDR quedaría pendiente sin que a nadie le toque decidir. Registra en
    el historial una revisión CONFORME de `actor` (quien cambió el flujo)
    con el comentario de cierre automático. Las modificaciones del flujo
    deben estar enviadas a la BD (flush) antes de llamarla; no hace commit.
    Sin flujo configurado no cierra nada: cualquier analista puede decidir.
    """
    personas = pasos(db, "TDR")
    if not personas:
        return []
    pendientes = db.scalars(
        select(TdrFirmado)
        .options(selectinload(TdrFirmado.revisiones))
        .where(TdrFirmado.estado == "PENDIENTE_VERIFICACION")
    ).all()
    return [tdr for tdr in pendientes if cerrar_tdr_si_completo(db, tdr, personas, actor, motivo)]


def cerrar_tdr_si_completo(
    db: Session, tdr: TdrFirmado, personas: list[Usuario], actor: Usuario, motivo: str
) -> bool:
    """Pasa a firma un TDR pendiente cuya validación ya está completa con el
    flujo `personas`. Devuelve True si lo hizo."""
    if getattr(tdr, "datos_json", None):
        return False  # El flujo de cada versión está congelado; no se autoaprueba al cambiar roles.
    if tdr.estado != "PENDIENTE_VERIFICACION" or not personas:
        return False
    progreso = progreso_tdr(tdr, personas)
    if not progreso["completo"]:
        return False
    # Quien dio la última conformidad vigente queda como verificador.
    ultima = max(
        (r for r in tdr.revisiones if r.version == tdr.version and r.accion == "CONFORME" and r.id),
        key=lambda r: r.id,
        default=None,
    )
    tdr.revisiones.append(
        TdrFirmadoRevision(
            tdr_id=tdr.id,
            version=tdr.version,
            accion="CONFORME",
            comentario=f"{CIERRE_AUTOMATICO} ({motivo}); ya no quedaba nadie del flujo por dar conformidad.",
            usuario_id=actor.id,
        )
    )
    pasar_a_firma(db, tdr, ultima.usuario_id if ultima else actor.id)
    return True
