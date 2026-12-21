"""Sincronización diaria con Microsoft 365 (rotación de personal).

Cada día (ENTRA_SYNC_HORA, por defecto 6:00) y cuando el administrador lo
pide desde Flujos de aprobación:

1. Desactiva en el aplicativo a quien ya no tiene cuenta activa en
   Microsoft 365 (se fue de la empresa): deja de aprobar, firmar y recibir
   tareas; los flujos de aprobación ya lo omiten.
2. Conserva los roles de la aplicación asignados por Administración.
   Las órdenes y fichas que esperaban la firma de la persona anterior pasan a
   la nueva sin trámite: el firmante se decide al firmar, por rol.
3. TDR/EETT aún sin la firma del jefe cuyo jefe ya no está activo: se vuelve
   a consultar el jefe actual de quien lo cargó en Microsoft 365.
4. Avisa a los administradores de lo que quedó a cargo de personas que se
   fueron y no se puede reasignar solo (expedientes, TDR que deben firmar).

Si Microsoft 365 no responde no se toca nada.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime
from typing import Any, Optional

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import permissions
from app.config import cfg
from app.models import Auditoria, Expediente, FirmaOrden, TdrFirmado, Usuario, UsuarioRol
from app.services import cargos_firma

logger = logging.getLogger("app.sincronizacion_entra")

_ESTADOS_CERRADOS = {"CULMINADO", "CANCELADO"}
INTERVALO_SEGUNDOS = 15 * 60
_EVENTOS_ESTADO = {
    "USUARIO_DESACTIVADO_ENTRA",
    "USUARIO_REACTIVADO_ENTRA",
    "USUARIO_DESACTIVADO",
    "USUARIO_ACTIVADO",
}


def _ultimo_evento_estado(db: Session, usuario_id: int) -> Optional[str]:
    """Último cambio de estado conocido para no deshacer una baja manual."""
    return db.scalar(
        select(Auditoria.evento)
        .where(
            Auditoria.entidad == "USUARIO",
            Auditoria.entidad_id == str(usuario_id),
            Auditoria.evento.in_(_EVENTOS_ESTADO),
        )
        .order_by(Auditoria.fecha_evento.desc(), Auditoria.id.desc())
        .limit(1)
    )


def _reactivar_usuario_entra(db: Session, usuario: Usuario, autor: str) -> bool:
    """Reactiva solo una baja causada por la sincronización de Microsoft 365.

    Una cuenta desactivada manualmente por un administrador permanece inactiva,
    aunque siga existiendo en Entra ID.
    """
    if usuario.activo or _ultimo_evento_estado(db, usuario.id) != "USUARIO_DESACTIVADO_ENTRA":
        return False
    usuario.activo = True
    db.add(Auditoria(
        usuario_correo=autor,
        evento="USUARIO_REACTIVADO_ENTRA",
        entidad="USUARIO",
        entidad_id=str(usuario.id),
        resultado="EXITOSO",
        detalle=(f"{usuario.correo} se reactiva: Microsoft 365 confirma que la cuenta "
                 "vuelve a estar activa."),
    ))
    db.flush()
    return True


def reactivar_al_iniciar_sesion(db: Session, usuario: Usuario) -> bool:
    """Corrige de inmediato una baja automática si Entra vuelve a darla activa."""
    if usuario.activo or _ultimo_evento_estado(db, usuario.id) != "USUARIO_DESACTIVADO_ENTRA":
        return False
    if _cuenta_existe((usuario.correo or "").strip().lower()) is not True:
        return False
    cambiado = _reactivar_usuario_entra(db, usuario, "inicio de sesión con Microsoft 365")
    if cambiado:
        db.commit()
    return cambiado


def _reactivar_recuperados(db: Session, cuentas: list[dict], autor: str) -> list[str]:
    por_id = {str(c["id"]): c for c in cuentas if c.get("id")}
    por_correo: dict[str, dict] = {}
    for cuenta in cuentas:
        for clave in (cuenta.get("correo"), cuenta.get("upn")):
            if clave:
                por_correo[str(clave).strip().lower()] = cuenta
    reactivados: list[str] = []
    inactivos = db.scalars(select(Usuario).where(Usuario.activo == False)).all()  # noqa: E712
    for usuario in inactivos:
        correo = (usuario.correo or "").strip().lower()
        if not correo.endswith("@amsac.pe"):
            continue
        cuenta = por_id.get(str(usuario.entra_object_id)) if usuario.entra_object_id else None
        cuenta = cuenta or por_correo.get(correo)
        if cuenta is None or not cuenta.get("activa"):
            continue
        if _reactivar_usuario_entra(db, usuario, autor):
            reactivados.append(usuario.correo)
    return reactivados


def _cuenta_existe(correo: str) -> Optional[bool]:
    """Consulta directa por correo (alias que no figuran en el listado):
    True/False, o None si Graph no respondió."""
    from app.integrations.graph_directory import _acquire_app_token_sync

    token = _acquire_app_token_sync()
    if not token:
        return None
    try:
        r = httpx.get(
            f"https://graph.microsoft.com/v1.0/users/{correo}",
            params={"$select": "accountEnabled"},
            headers={"Authorization": f"Bearer {token}"}, timeout=10,
        )
    except httpx.HTTPError:
        return None
    if r.status_code == 404:
        return False
    if r.status_code != 200:
        return None
    return bool(r.json().get("accountEnabled"))


def _desactivar_ausentes(db: Session, cuentas: list[dict], autor: str) -> list[str]:
    por_id = {c["id"]: c for c in cuentas if c.get("id")}
    por_correo: dict[str, dict] = {}
    for c in cuentas:
        for clave in (c.get("correo"), c.get("upn")):
            if clave:
                por_correo[clave] = c
    desactivados = []
    activos = db.scalars(select(Usuario).where(Usuario.activo == True)).all()  # noqa: E712
    for u in activos:
        correo = (u.correo or "").strip().lower()
        if not correo.endswith("@amsac.pe"):
            continue  # cuentas de prueba o de sistema
        cuenta = por_id.get(str(u.entra_object_id)) if u.entra_object_id else None
        cuenta = cuenta or por_correo.get(correo)
        if cuenta is not None:
            activa = cuenta["activa"]
        else:
            activa = _cuenta_existe(correo)
            if activa is None:
                continue  # sin respuesta: no se decide
        if activa:
            continue
        u.activo = False
        desactivados.append(u.correo)
        db.add(Auditoria(
            usuario_correo=autor, evento="USUARIO_DESACTIVADO_ENTRA", entidad="USUARIO",
            entidad_id=str(u.id), resultado="EXITOSO",
            detalle=f"{u.correo} se desactiva: su cuenta de Microsoft 365 ya no está activa.",
        ))
    db.flush()
    return desactivados


def _reasignar_jefes_tdr(db: Session, autor: str) -> tuple[list[str], list[str]]:
    """(reasignados, sin_jefe): TDR abiertos cuyo jefe ya no está activo."""
    from app.integrations import graph_directory

    reasignados, sin_jefe = [], []
    abiertos = db.scalars(
        select(TdrFirmado).where(TdrFirmado.estado != "CONFORME", TdrFirmado.expediente_id.is_(None))
    ).all()
    for tdr in abiertos:
        jefe = tdr.jefe_area
        if jefe is None or jefe.activo:
            continue
        firmado = db.scalar(select(FirmaOrden).where(
            FirmaOrden.tdr_id == tdr.id, FirmaOrden.paso == 2, FirmaOrden.estado == "FIRMADA"))
        if firmado is not None:
            continue
        cargador = tdr.cargado_por
        datos = graph_directory.jefe_de(cargador.correo) if cargador and cargador.activo else None
        from app.services import jefes_departamento
        nuevo = jefes_departamento.sugerido(db, cargador, datos, crear=True) if datos else None
        if nuevo is None or not nuevo.activo or nuevo.id == tdr.cargado_por_id:
            sin_jefe.append(tdr.codigo)
            continue
        tdr.jefe_area_id = nuevo.id
        reasignados.append(f"{tdr.codigo}: {jefe.correo} -> {nuevo.correo}")
        db.add(Auditoria(
            usuario_correo=autor, evento="TDR_JEFE_REASIGNADO", entidad="TDR_FIRMADO",
            entidad_id=str(tdr.id), resultado="EXITOSO",
            detalle=(f"{tdr.codigo}: firma ahora {nuevo.correo} (jefe actual en Microsoft 365); "
                     f"{jefe.correo} ya no está activo."),
        ))
    db.flush()
    return reasignados, sin_jefe


def _pendientes_de_inactivos(db: Session) -> list[str]:
    """Lo que no se reasigna solo: expedientes con analista que se fue y TDR
    que debe firmar quien los cargó."""
    lineas = []
    for e in db.scalars(
        select(Expediente).join(Usuario, Usuario.id == Expediente.analista_responsable_id)
        .where(Usuario.activo == False, Expediente.estado.notin_(_ESTADOS_CERRADOS))  # noqa: E712
    ).all():
        lineas.append(f"Expediente {e.codigo}: su analista ya no está activo; asígnele otro en Asignar analistas.")
    for t in db.scalars(
        select(TdrFirmado).join(Usuario, Usuario.id == TdrFirmado.cargado_por_id)
        .where(Usuario.activo == False, TdrFirmado.estado != "CONFORME",  # noqa: E712
               TdrFirmado.expediente_id.is_(None))
    ).all():
        lineas.append(f"{t.codigo}: quien lo cargó ya no está activo; el área debe cargarlo de nuevo.")
    return lineas


def sincronizar(db: Session, autor: str = "sincronización con Microsoft 365") -> dict[str, Any]:
    """Un ciclo completo. Devuelve el resumen; {"error": ...} si Microsoft 365
    no respondió (entonces no se cambió nada)."""
    cuentas = cargos_firma.directorio(forzar=True)
    if cuentas is None:
        return {"error": "Microsoft 365 no respondió; no se cambió nada."}
    resumen: dict[str, Any] = {
        "reactivados": _reactivar_recuperados(db, cuentas, autor),
        "desactivados": _desactivar_ausentes(db, cuentas, autor),
        "roles": {},
    }
    resumen["tdr_reasignados"], resumen["tdr_sin_jefe"] = _reasignar_jefes_tdr(db, autor)
    resumen["pendientes"] = _pendientes_de_inactivos(db)
    resumen["pendientes"] += [f"{c}: no se encontró al jefe actual en Microsoft 365; indíquelo en el documento."
                              for c in resumen["tdr_sin_jefe"]]
    db.add(Auditoria(
        usuario_correo=autor, evento="SINCRONIZACION_ENTRA", entidad="SISTEMA", resultado="EXITOSO",
        detalle=(f"Reactivados: {len(resumen['reactivados'])}; desactivados: {len(resumen['desactivados'])}; "
                 f"roles cambiados: {len(resumen['roles'])}; "
                 f"TDR reasignados: {len(resumen['tdr_reasignados'])}; pendientes: {len(resumen['pendientes'])}."),
    ))
    db.commit()
    hubo_cambios = (resumen["reactivados"] or resumen["desactivados"] or resumen["roles"]
                    or resumen["tdr_reasignados"] or resumen["pendientes"])
    if hubo_cambios:
        _avisar_administradores(db, resumen)
    logger.warning("[SINCRONIZACIÓN M365] %s", {k: v for k, v in resumen.items() if v})
    return resumen


def texto_resumen(resumen: dict[str, Any]) -> list[str]:
    lineas = []
    for correo in resumen.get("reactivados", []):
        lineas.append(f"{correo} se reactivó: Microsoft 365 confirma que la cuenta está activa.")
    for correo in resumen.get("desactivados", []):
        lineas.append(f"{correo} se desactivó: ya no tiene cuenta activa en Microsoft 365.")
    for etiqueta, cambios in resumen.get("roles", {}).items():
        for correo in cambios["agregados"]:
            lineas.append(f"{correo} ahora firma como {etiqueta} (cargo en Microsoft 365).")
        for correo in cambios["quitados"]:
            lineas.append(f"{correo} ya no firma como {etiqueta}.")
    for linea in resumen.get("tdr_reasignados", []):
        lineas.append(f"Jefe que firma el {linea}.")
    lineas += resumen.get("pendientes", [])
    return lineas


def _avisar_administradores(db: Session, resumen: dict[str, Any]) -> None:
    from app.services import notificaciones

    admins = db.scalars(
        select(Usuario.id).join(UsuarioRol, UsuarioRol.usuario_id == Usuario.id)
        .where(UsuarioRol.rol == permissions.ADMIN, Usuario.activo == True)  # noqa: E712
    ).all()
    lineas = texto_resumen(resumen)
    notificaciones.crear(
        admins, "Cambios de personal desde Microsoft 365",
        " ".join(lineas[:8]) + (" …" if len(lineas) > 8 else ""),
        url="/admin/flujos#firmas-cargos", tipo="warning" if resumen.get("pendientes") else "info",
    )


VENTANA_HORAS = 3


def ya_corrio_hoy(db: Session, hoy: date) -> bool:
    """La auditoría guarda cada sincronización: así un reinicio de IIS no la
    repite el mismo día."""
    return db.scalar(
        select(Auditoria.id).where(
            Auditoria.evento == "SINCRONIZACION_ENTRA",
            Auditoria.fecha_evento >= datetime.combine(hoy, datetime.min.time()),
        ).limit(1)
    ) is not None


def _ciclo(hoy: date) -> Optional[dict[str, Any]]:
    from app.db import Session as AppSession

    sesion = AppSession()
    try:
        if ya_corrio_hoy(sesion, hoy):
            return None
        return sincronizar(sesion)
    finally:
        sesion.close()


async def bucle_sincronizacion() -> None:
    """Tarea de fondo: una vez al día, entre ENTRA_SYNC_HORA y 3 horas
    después (fuera de esa ventana un reinicio no la dispara)."""
    while True:
        try:
            ahora = datetime.now()
            inicio = cfg().entra_sync_hora
            if inicio <= ahora.hour < inicio + VENTANA_HORAS:
                await asyncio.to_thread(_ciclo, ahora.date())
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("[SINCRONIZACIÓN M365] Falló; se reintentará en el siguiente ciclo.")
        await asyncio.sleep(INTERVALO_SEGUNDOS)
