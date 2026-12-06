"""Firmantes por cargo de Microsoft 365.

Con mucha rotación de personal, quién firma la orden de servicio y la ficha
presupuestal como Jefe de Logística, Gerente o Presupuesto no se asigna a
mano: sale del cargo («jobTitle») de la cuenta en Microsoft 365. Para cada
rol, cm.CargoFirma guarda el cargo que lo define (editable en Administración
> Flujos de aprobación). `aplicar` asigna el rol a quien tiene ese cargo y se
lo quita a los demás; todo lo que ya funciona por rol (bandeja «Por firmar»,
avisos al siguiente firmante, permisos) sigue igual, y lo que esperaba la
firma de la persona anterior pasa a la nueva sin trámite.

El cargo se compara sin tildes, mayúsculas ni la marca de encargatura «(e)»;
si la cuenta tiene varios cargos («Gerente de Operaciones (e) - Jefe de
OPMC»), basta que uno coincida. Si Microsoft 365 no encuentra a nadie con el
cargo o no responde, no se cambia nada (quien tiene el rol lo conserva) y la
pantalla lo advierte.
"""

from __future__ import annotations

import logging
import json
import re
import time
import unicodedata
import uuid
from typing import Any, Optional

import httpx
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app import permissions
from app.models import Auditoria, CargoFirma, Usuario, UsuarioRol

logger = logging.getLogger(__name__)

# Roles que firman la orden o la ficha, en el orden en que se muestran.
ROLES: tuple[tuple[str, str], ...] = (
    (permissions.JEFE_LOGISTICA, "Jefe del Departamento de Administración y Logística"),
    (permissions.GERENTE, "Gerente de Administración y Finanzas"),
    (permissions.PRESUPUESTO, "Presupuesto"),
)
ETIQUETAS = dict(ROLES)

_ENCARGO = re.compile(r"\(\s*e\.?\s*\)|\bencargad[oa]\b")
_SEPARADORES = re.compile(r"\s+[-/|]\s+")

# Directorio de Microsoft 365 en memoria: (momento, cuentas o None). Son
# unas 700 cuentas (1-2 s): se lee completo y se compara aquí, porque Graph
# solo busca el cargo por su comienzo y no encontraría «… - Jefe de OPMC».
_DIRECTORIO: Optional[tuple[float, list[dict]]] = None
_DIRECTORIO_TTL = 10 * 60


def normalizar(texto: Optional[str]) -> str:
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFKD", texto or "") if not unicodedata.combining(c)
    ).lower()
    sin_encargo = _ENCARGO.sub(" ", sin_tildes)
    return " ".join(re.sub(r"[^a-z0-9 \-/|]", " ", sin_encargo).split())


def coincide(cargo_cuenta: Optional[str], cargo: Optional[str]) -> bool:
    """True si alguno de los cargos de la cuenta es `cargo`."""
    buscado = normalizar(cargo)
    if not buscado:
        return False
    partes = _SEPARADORES.split(normalizar(cargo_cuenta))
    return any(p.strip() == buscado for p in partes)


def directorio(forzar: bool = False) -> Optional[list[dict]]:
    """Todas las cuentas de Microsoft 365: [{"id", "nombre", "correo", "upn",
    "cargo", "activa"}]. None si Graph no respondió."""
    global _DIRECTORIO
    if not forzar and _DIRECTORIO and time.monotonic() - _DIRECTORIO[0] < _DIRECTORIO_TTL:
        return _DIRECTORIO[1]

    from app.integrations.graph_directory import _acquire_app_token_sync

    token = _acquire_app_token_sync()
    if not token:
        return None
    url: Optional[str] = "https://graph.microsoft.com/v1.0/users"
    params: Optional[dict] = {
        "$select": "id,displayName,mail,userPrincipalName,jobTitle,accountEnabled",
        "$top": "999",
    }
    cuentas: list[dict] = []
    try:
        while url:
            respuesta = httpx.get(url, params=params, timeout=30, headers={"Authorization": f"Bearer {token}"})
            if respuesta.status_code != 200:
                logger.warning("Graph directorio completo (%s): %s", respuesta.status_code, respuesta.text[:200])
                return None
            datos = respuesta.json()
            for u in datos.get("value", []):
                upn = (u.get("userPrincipalName") or "").strip().lower()
                mail = (u.get("mail") or "").strip().lower()
                cuentas.append({
                    "id": u.get("id"), "nombre": u.get("displayName") or "",
                    "correo": mail or upn, "upn": upn, "cargo": u.get("jobTitle") or "",
                    "activa": bool(u.get("accountEnabled")),
                })
            url, params = datos.get("@odata.nextLink"), None
    except httpx.HTTPError as error:
        logger.warning("Graph directorio completo: sin respuesta (%s).", error)
        return None
    _DIRECTORIO = (time.monotonic(), cuentas)
    return cuentas


def buscar_en_entra(cargo: str) -> Optional[list[dict]]:
    """Cuentas activas de Microsoft 365 con ese cargo. None si Graph no
    respondió (no es lo mismo que «nadie tiene el cargo»)."""
    if not normalizar(cargo):
        return []
    cuentas = directorio()
    if cuentas is None:
        return None
    return [c for c in cuentas if c["activa"] and coincide(c["cargo"], cargo)]


def usuario_de_entra(db: Session, datos: dict, crear: bool = False) -> Optional[Usuario]:
    """Usuario del aplicativo de una cuenta de Microsoft 365 (por correo, UPN o
    id). Si aún no ingresó, con `crear` se lo registra con el rol de área
    usuaria, para que pueda firmar o aprobar cuando entre."""
    correos = {c for c in (datos.get("correo"), datos.get("upn")) if c}
    try:
        oid = uuid.UUID(str(datos.get("id"))) if datos.get("id") else None
    except ValueError:
        oid = None  # la columna es uniqueidentifier: un id mal formado haría fallar la consulta
    if not correos and not oid:
        return None
    condicion = func.lower(Usuario.correo).in_(correos) if correos else None
    if oid:
        por_id = Usuario.entra_object_id == oid
        condicion = por_id if condicion is None else or_(condicion, por_id)
    usuario = db.scalars(select(Usuario).where(condicion)).first()
    if usuario is None and crear and datos.get("correo"):
        usuario = Usuario(
            correo=datos["correo"],
            nombre_completo=datos.get("nombre") or None,
            entra_object_id=oid,
            activo=True,
        )
        db.add(usuario)
        db.flush()
        db.add(UsuarioRol(usuario_id=usuario.id, rol=permissions.USUARIO))
        db.flush()
    return usuario


def cargo_de_usuario(usuario: Optional[Usuario]) -> Optional[str]:
    """Cargo actual (jobTitle) de la cuenta del firmante en Microsoft 365."""
    if usuario is None:
        return None
    cuentas = directorio()
    if cuentas is None:
        return None
    correo = (usuario.correo or "").strip().lower()
    object_id = str(usuario.entra_object_id or "").lower()
    for cuenta in cuentas:
        if object_id and str(cuenta.get("id") or "").lower() == object_id:
            return (cuenta.get("cargo") or "").strip() or None
        if correo and correo in {
            (cuenta.get("correo") or "").strip().lower(),
            (cuenta.get("upn") or "").strip().lower(),
        }:
            return (cuenta.get("cargo") or "").strip() or None
    return None


def nombre(rol: str, cargo: Optional[str]) -> str:
    """Cómo se muestra el rol: el cargo configurado tal cual o, sin cargo,
    su nombre por defecto."""
    return " ".join((cargo or "").split()) or ETIQUETAS.get(rol, rol)


def cargos(db: Session) -> dict[str, Optional[str]]:
    """{rol: cargo o None} de los roles de firma."""
    guardados = {c.rol: c.cargo for c in db.scalars(select(CargoFirma)).all()}
    return {rol: (guardados.get(rol) or None) for rol, _ in ROLES}


def firmantes_seleccionados(db: Session, rol: str) -> list[str]:
    fila = db.get(CargoFirma, rol)
    if fila is None or not fila.firmantes_entra:
        return []
    try:
        valores = json.loads(fila.firmantes_entra)
    except (TypeError, ValueError):
        logger.warning("CargoFirma %s: lista de firmantes no válida.", rol)
        return []
    return list(dict.fromkeys(str(valor) for valor in valores if valor)) if isinstance(valores, list) else []


def guardar_cargo(
    db: Session, rol: str, cargo: Optional[str], autor: Usuario,
    firmantes_entra: Optional[list[str]] = None,
) -> None:
    cargo = " ".join((cargo or "").split())[:200] or None
    fila = db.get(CargoFirma, rol)
    anterior = fila.cargo if fila else None
    if fila is None:
        fila = CargoFirma(rol=rol)
        db.add(fila)
    fila.cargo = cargo
    if firmantes_entra is not None:
        ids = list(dict.fromkeys(str(valor).strip() for valor in firmantes_entra if str(valor).strip()))
        fila.firmantes_entra = json.dumps(ids) if ids else None
    fila.modificado_por = autor.correo
    fila.fecha_modificacion = func.sysdatetime()
    db.add(Auditoria(
        usuario_id=autor.id, usuario_correo=autor.correo, evento="CARGO_FIRMA_MODIFICADO",
        entidad="CARGO_FIRMA", entidad_id=rol, resultado="EXITOSO",
        detalle=f"{ETIQUETAS.get(rol, rol)}: cargo «{anterior or 'por rol'}» -> «{cargo or 'por rol'}».",
    ))


def _con_rol(db: Session, rol: str) -> list[Usuario]:
    return list(db.scalars(
        select(Usuario).join(UsuarioRol, UsuarioRol.usuario_id == Usuario.id)
        .where(UsuarioRol.rol == rol, Usuario.activo == True)  # noqa: E712
        .order_by(Usuario.nombre_completo, Usuario.correo)
    ).unique().all())


def estado(db: Session, rol: str, cargo: Optional[str]) -> dict[str, Any]:
    """Lo que muestra la pantalla para un rol: quién lo tiene hoy, a quién
    encuentra Microsoft 365 con el cargo y qué cambiaría al sincronizar."""
    hoy = _con_rol(db, rol)
    seleccionados = firmantes_seleccionados(db, rol)
    cuentas = directorio()
    sugerencias = None if cuentas is None else [
        cuenta for cuenta in cuentas if cuenta["activa"] and coincide(cuenta["cargo"], cargo)
    ]
    cuentas_por_id = {str(cuenta.get("id")): cuenta for cuenta in (cuentas or []) if cuenta.get("id")}
    ids_sugeridos = {str(cuenta["id"]) for cuenta in (sugerencias or [])}
    opciones = [
        {**cuenta, "sugerida": str(cuenta.get("id")) in ids_sugeridos}
        for cuenta in (cuentas or [])
        if cuenta.get("id") and (cuenta["activa"] or str(cuenta["id"]) in seleccionados)
    ]
    opciones.sort(key=lambda cuenta: (not cuenta["sugerida"], not cuenta["activa"], cuenta["nombre"].casefold()))
    resultado: dict[str, Any] = {
        "rol": rol, "etiqueta": nombre(rol, cargo), "cargo": cargo,
        "hoy": hoy, "entra": sugerencias, "agregar": [], "quitar": [], "aviso": None,
        "firmante_ids": seleccionados, "manual": bool(seleccionados),
        "opciones": opciones, "directorio_disponible": cuentas is not None,
    }
    if cuentas is None:
        resultado["aviso"] = "Microsoft 365 no respondió; se conserva la asignación actual."
        return resultado
    if seleccionados:
        if any(
            identificador not in cuentas_por_id or not cuentas_por_id[identificador]["activa"]
            for identificador in seleccionados
        ):
            resultado["aviso"] = "Una persona seleccionada ya no está activa en Microsoft 365; revise la selección."
            return resultado
        personas = [cuentas_por_id[identificador] for identificador in seleccionados]
    elif not cargo:
        if not hoy:
            resultado["aviso"] = "Nadie tiene este rol: seleccione personas o asigne el rol en Usuarios y roles."
        return resultado
    else:
        personas = sugerencias or []
    if not personas:
        resultado["aviso"] = ("Nadie tiene ese cargo en Microsoft 365. Revise la redacción del cargo; "
                              "mientras tanto se mantiene a quien tiene el rol.")
        return resultado
    if len(personas) > 1 and not seleccionados:
        resultado["aviso"] = (f"{len(personas)} personas tienen ese cargo en Microsoft 365: "
                              "todas podrán firmar este paso.")
    ids_hoy = {u.id for u in hoy}
    vigentes = []
    for p in personas:
        u = usuario_de_entra(db, p)
        vigentes.append((p, u))
        if u is not None and not u.activo:
            resultado["aviso"] = (f"{p['nombre']} tiene el cargo pero está desactivado en el aplicativo: "
                                  "actívelo en Usuarios y roles para que pueda firmar.")
        elif u is None or u.id not in ids_hoy:
            resultado["agregar"].append(p)
    ids_vigentes = {u.id for _, u in vigentes if u is not None}
    resultado["quitar"] = [u for u in hoy if u.id not in ids_vigentes]
    return resultado


def aplicar(db: Session, rol: str, cargo: Optional[str], autor_correo: str = "sincronización") -> dict[str, list[str]]:
    """Deja el rol en manos de quien tiene el cargo en Microsoft 365. No cambia
    nada si el rol es «por rol», si Microsoft 365 no responde o si nadie tiene
    el cargo. Devuelve {"agregados": [...], "quitados": [...]} (correos)."""
    cambios: dict[str, list[str]] = {"agregados": [], "quitados": []}
    seleccionados = firmantes_seleccionados(db, rol)
    if seleccionados:
        cuentas = directorio()
        if cuentas is None:
            return cambios
        por_id = {str(cuenta.get("id")): cuenta for cuenta in cuentas if cuenta.get("id")}
        if any(
            identificador not in por_id or not por_id[identificador]["activa"]
            for identificador in seleccionados
        ):
            return cambios
        personas = [por_id[identificador] for identificador in seleccionados]
    elif cargo:
        personas = buscar_en_entra(cargo)
    else:
        return cambios
    if not personas:
        return cambios
    vigentes: list[Usuario] = []
    for p in personas:
        u = usuario_de_entra(db, p, crear=True)
        if u is not None and u.activo:
            vigentes.append(u)
    if not vigentes:
        return cambios
    etiqueta = ETIQUETAS.get(rol, rol)
    ids_vigentes = {u.id for u in vigentes}
    for u in vigentes:
        tiene = db.scalar(select(UsuarioRol).where(UsuarioRol.usuario_id == u.id, UsuarioRol.rol == rol))
        if tiene is None:
            db.add(UsuarioRol(usuario_id=u.id, rol=rol))
            cambios["agregados"].append(u.correo)
            db.add(Auditoria(
                usuario_correo=autor_correo, evento="ROL_ASIGNADO_POR_CARGO", entidad="USUARIO",
                entidad_id=str(u.id), resultado="EXITOSO",
                detalle=f"{u.correo} recibe el rol {etiqueta}: su cargo en Microsoft 365 es «{cargo}».",
            ))
    for fila in db.scalars(select(UsuarioRol).where(UsuarioRol.rol == rol)).all():
        if fila.usuario_id in ids_vigentes:
            continue
        usuario = db.get(Usuario, fila.usuario_id)
        db.delete(fila)
        db.flush()
        if usuario is not None and not db.scalar(select(UsuarioRol).where(UsuarioRol.usuario_id == usuario.id)):
            # Sin ningún rol no podría entrar: queda como área usuaria.
            db.add(UsuarioRol(usuario_id=usuario.id, rol=permissions.USUARIO))
        correo = usuario.correo if usuario else str(fila.usuario_id)
        cambios["quitados"].append(correo)
        db.add(Auditoria(
            usuario_correo=autor_correo, evento="ROL_QUITADO_POR_CARGO", entidad="USUARIO",
            entidad_id=str(fila.usuario_id), resultado="EXITOSO",
            detalle=f"{correo} deja el rol {etiqueta}: no tiene el cargo «{cargo}» en Microsoft 365.",
        ))
    db.flush()
    return cambios
