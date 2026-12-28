"""Firma digital de la orden de servicio y de la ficha presupuestal con
Firma Perú (componente web) o, como alternativa, ReFirma Invoker de RENIEC
(ver la sección ReFirma).

La orden de servicio la firman en secuencia, sobre el mismo PDF:
  1. el analista responsable del expediente (Especialista de Logística),
  2. un usuario con rol JEFE_LOGISTICA,
  3. un usuario con rol GERENTE.
Sin las tres firmas no se puede notificar y cerrar el expediente.

La ficha presupuestal: 1. analista, 2. JEFE_LOGISTICA, 3. PRESUPUESTO, cuya
firma es la aprobación de la ficha (el expediente pasa a registrar la orden).

El TDR/EETT, ya validado por el flujo TDR: 1. quien lo cargó (área usuaria),
2. el jefe del área que indicó y 3. la persona con rol Gerente; con las tres firmas queda CONFORME. Aún no
tiene expediente: el PDF vigente es TdrFirmado.url_archivo (sin Documento).

Cada paso es una fila de cm.FirmaOrden con OrdenExpedienteId,
FichaPresupuestalId o TdrFirmadoId.

Protocolo (documento "firmador-componente-web" de la SGTD-PCM, v4.0.0):
el navegador llama a startSignature(puerto, param) de firmaperu.min.js; el
firmador que se instala en la PC pide por POST los parámetros de firma a
`param_url` (con un token de un solo uso), descarga `documentToSign`, firma
con el DNIe o el certificado del usuario (PAdES) y sube el PDF firmado a
`uploadDocumentSigned` (campo multipart "signed_file"). El token de acceso
al servicio se pide a Firma Perú con el client_id/client_secret del
fwAuthorization.json que entrega la PCM.

Cada firma se valida antes de aceptarla: el PDF devuelto debe empezar con
los mismos bytes del que se envió (firma incremental: nada de lo anterior
cambió), tener exactamente una firma más y que todas estén íntegras.
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import re
import unicodedata
from collections import Counter
import secrets
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional

import httpx
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import permissions
from app.config import cfg
from app.models import ConfiguracionFirmaPaso, Documento, Expediente, FirmaOrden, OrdenExpediente, SelloFirma, TdrFirmado, Usuario

logger = logging.getLogger(__name__)
settings = cfg()
RAZONES_FIRMA = {
    "vb": "Doy V° B°",
    "autor": "Soy autor del documento",
    "conformidad": "En señal de conformidad",
}

TIPOS_CON_FIRMA = {"ORDEN_DE_SERVICIO"}

# (paso, rol que firma, cómo se muestra, rol en el sello de la firma)
PASOS: tuple[tuple[int, str, str, str], ...] = (
    (1, permissions.ANALISTA, "Especialista de Logística (analista)", "Especialista de Logística"),
    (2, permissions.JEFE_LOGISTICA, "Jefe del Departamento de Administración y Logística", "Jefe del Departamento de Administración y Logística"),
    (3, permissions.GERENTE, "Gerente de Administración y Finanzas", "Gerente de Administración y Finanzas"),
)
ETIQUETA_PASO = {p: etiqueta for p, _, etiqueta, _ in PASOS}
ROL_SELLO = {p: sello for p, _, _, sello in PASOS}

# Ficha presupuestal: la firma de Presupuesto (paso 3) es su aprobación.
PASOS_FICHA: tuple[tuple[int, str, str, str], ...] = (
    (1, permissions.ANALISTA, "Analista de compras", "Especialista de Logística"),
    (2, permissions.JEFE_LOGISTICA, "Jefe del Departamento de Administración y Logística", "Jefe del Departamento de Administración y Logística"),
    (3, permissions.PRESUPUESTO, "Presupuesto", "Área de Presupuesto"),
)
ETIQUETA_PASO_FICHA = {p: etiqueta for p, _, etiqueta, _ in PASOS_FICHA}
ROL_SELLO_FICHA = {p: sello for p, _, _, sello in PASOS_FICHA}

# TDR/EETT: no son roles de aplicación; el paso 1 lo firma quien cargó el
# documento y el 2 el jefe que indicó (TdrFirmado.jefe_area_id).
FIRMA_AREA = "AREA_USUARIA"
FIRMA_JEFE_AREA = "JEFE_AREA"
FIRMA_GERENTE_AREA = "GERENTE_AREA_USUARIA"
PASOS_TDR: tuple[tuple[int, str, str, str], ...] = (
    (1, FIRMA_AREA, "Área usuaria", "Área usuaria"),
    (2, FIRMA_JEFE_AREA, "Jefe del área usuaria", "Jefe del área usuaria"),
    (3, FIRMA_GERENTE_AREA, "Gerente del área usuaria", "Gerente del área usuaria"),
)
ETIQUETA_PASO_TDR = {p: etiqueta for p, _, etiqueta, _ in PASOS_TDR}
ROL_SELLO_TDR = {p: sello for p, _, _, sello in PASOS_TDR}
ETIQUETA_PASO_TDR[3] = "Gerente del área usuaria"
ROL_SELLO_TDR[3] = "Gerente del área usuaria"
ESTADO_TDR_EN_FIRMA = "PENDIENTE_FIRMA"

TIPOS_FIRMA = ("ORDEN", "FICHA", "TDR")
ACTORES_ESPECIALES = {
    FIRMA_AREA: "Área usuaria (quien elaboró)",
    FIRMA_JEFE_AREA: "Jefe del área usuaria",
    FIRMA_GERENTE_AREA: "Gerente de la aplicación",
}


def plantilla_firma(db: Session, tipo: str) -> list[tuple[int, str, str, str]]:
    """Ruta vigente. Las rutas ya iniciadas viven en FirmaOrden."""
    tipo = tipo.upper()
    filas = list(db.scalars(select(ConfiguracionFirmaPaso).where(
        ConfiguracionFirmaPaso.tipo == tipo
    ).order_by(ConfiguracionFirmaPaso.orden, ConfiguracionFirmaPaso.id)))
    if filas:
        return [(i, f.rol, ACTORES_ESPECIALES.get(f.rol, permissions.role_label(f.rol)),
                 ACTORES_ESPECIALES.get(f.rol, permissions.role_label(f.rol))) for i, f in enumerate(filas, 1)]
    return list(PASOS_TDR if tipo == "TDR" else PASOS_FICHA if tipo == "FICHA" else PASOS)


def etiquetas(es_ficha: bool, es_tdr: bool = False) -> dict[int, str]:
    if es_tdr:
        return ETIQUETA_PASO_TDR
    return ETIQUETA_PASO_FICHA if es_ficha else ETIQUETA_PASO


def etiqueta(paso: Optional[FirmaOrden]) -> str:
    """Quién firma ese paso (el cargo, "Presupuesto"…)."""
    if not paso:
        return ""
    return ACTORES_ESPECIALES.get(paso.rol, permissions.role_label(paso.rol))


def _roles_sello(es_ficha: bool, es_tdr: bool = False) -> dict[int, str]:
    if es_tdr:
        return ROL_SELLO_TDR
    return ROL_SELLO_FICHA if es_ficha else ROL_SELLO


def rol_sello(paso: FirmaOrden) -> str:
    return ACTORES_ESPECIALES.get(paso.rol, permissions.role_label(paso.rol))


def nombre_documento(paso: FirmaOrden) -> str:
    if paso.es_tdr:
        return "EETT" if paso.tdr and paso.tdr.tipo_documento == "EETT" else "TDR"
    return "ficha presupuestal" if paso.es_ficha else "orden de servicio"


class FirmaError(Exception):
    """Error con un mensaje apto para mostrar al usuario."""


# ------------------------------------------------------------------
# Pasos
# ------------------------------------------------------------------
def requiere_firma(orden: Optional[OrdenExpediente]) -> bool:
    return bool(orden and orden.tipo_orden in TIPOS_CON_FIRMA)


def crear_pasos(db: Session, orden: OrdenExpediente) -> None:
    """Los tres pasos de firma, pendientes (al registrar la orden de servicio)."""
    if not requiere_firma(orden):
        return
    existentes = {f.paso for f in pasos(db, orden.id)}
    for paso, rol, _, _ in plantilla_firma(db, "ORDEN"):
        if paso not in existentes:
            db.add(FirmaOrden(orden_id=orden.id, paso=paso, rol=rol, estado="PENDIENTE"))


def pasos(db: Session, orden_id: int) -> list[FirmaOrden]:
    return list(db.scalars(
        select(FirmaOrden).where(FirmaOrden.orden_id == orden_id).order_by(FirmaOrden.paso)
    ).all())


def paso_actual(lista: list[FirmaOrden]) -> Optional[FirmaOrden]:
    return next((f for f in lista if f.estado != "FIRMADA"), None)


def firmas_completas(db: Session, orden: Optional[OrdenExpediente]) -> bool:
    """True si la orden no requiere firma o ya tiene las tres."""
    if not requiere_firma(orden):
        return True
    lista = pasos(db, orden.id)
    return bool(lista) and paso_actual(lista) is None


def firmo_otro_paso(usuario: Optional[Usuario], paso: Optional[FirmaOrden]) -> bool:
    """Impide que una persona firme dos pasos del mismo documento."""
    if usuario is None or paso is None or usuario.id is None:
        return False
    from sqlalchemy.orm import object_session

    db = object_session(paso)
    if db is None:
        return False
    return any(
        anterior.id != paso.id
        and anterior.estado == "FIRMADA"
        and anterior.usuario_id == usuario.id
        for anterior in pasos_del_documento(db, paso)
    )


def puede_firmar(usuario: Optional[Usuario], expediente: Optional[Expediente], paso: Optional[FirmaOrden]) -> bool:
    """El paso 1 lo firma el analista responsable; el 2 y el 3, quien tenga el rol.
    En el TDR: quien lo cargó y luego el jefe del área que indicó."""
    if usuario is None or not usuario.activo or paso is None or paso.estado == "FIRMADA":
        return False
    if not paso.es_tdr and firmo_otro_paso(usuario, paso):
        return False
    if paso.es_tdr:
        tdr = paso.tdr
        if tdr is None or tdr.estado != ESTADO_TDR_EN_FIRMA:
            return False
        if paso.rol == FIRMA_AREA:
            return (tdr.elaborador_id or tdr.cargado_por_id) == usuario.id
        if paso.rol == FIRMA_JEFE_AREA:
            return tdr.jefe_area_id is not None and tdr.jefe_area_id == usuario.id
        if paso.rol == FIRMA_GERENTE_AREA or (paso.rol == permissions.GERENTE and paso.paso == 3):
            from app.services import gerente_tdr
            from sqlalchemy.orm import object_session
            db = object_session(paso)
            if db is None:
                return False
            gerente, _ = gerente_tdr.resolver(db, tdr.cargado_por)
            return gerente is not None and gerente.id == usuario.id
        return paso.rol in permissions.get_role_codes(usuario)
    # Ficha: solo mientras está en curso (observada o ya decidida, no se firma).
    if paso.es_ficha and (paso.ficha is None or paso.ficha.estado != "PENDIENTE"):
        return False
    if paso.rol == permissions.ANALISTA:
        return expediente.analista_responsable_id == usuario.id
    return paso.rol in permissions.get_role_codes(usuario)


def documento_original(db: Session, orden: OrdenExpediente) -> Optional[Documento]:
    """El PDF de la orden tal como se registró (el primero de su tipo)."""
    return db.scalar(
        select(Documento)
        .where(Documento.expediente_id == orden.expediente_id, Documento.tipo_documento == orden.tipo_orden)
        .order_by(Documento.id)
    )


def documento_actual(db: Session, orden: OrdenExpediente, lista: Optional[list[FirmaOrden]] = None) -> Optional[Documento]:
    """El PDF vigente de la orden: el de la última firma o, sin firmas, el original."""
    lista = pasos(db, orden.id) if lista is None else lista
    firmados = [f for f in lista if f.estado == "FIRMADA" and f.documento_id]
    if firmados:
        return db.get(Documento, firmados[-1].documento_id)
    return documento_original(db, orden)


# --- Ficha presupuestal -------------------------------------------------
def pasos_ficha(db: Session, ficha_id: int) -> list[FirmaOrden]:
    return list(db.scalars(
        select(FirmaOrden).where(FirmaOrden.ficha_id == ficha_id).order_by(FirmaOrden.paso)
    ).all())


def crear_pasos_ficha(db: Session, ficha) -> None:
    """Pasos de firma de la ficha recién enviada (o reenviada tras una
    observación: las firmas anteriores eran de otro PDF y se descartan)."""
    for anterior in pasos_ficha(db, ficha.id):
        db.delete(anterior)
    db.flush()
    for paso, rol, _, _ in plantilla_firma(db, "FICHA"):
        db.add(FirmaOrden(ficha_id=ficha.id, paso=paso, rol=rol, estado="PENDIENTE"))


def documento_actual_ficha(db: Session, ficha, lista: Optional[list[FirmaOrden]] = None) -> Optional[Documento]:
    """PDF vigente de la ficha: el de la última firma o el que se envió."""
    lista = pasos_ficha(db, ficha.id) if lista is None else lista
    firmados = [f for f in lista if f.estado == "FIRMADA" and f.documento_id]
    if firmados:
        return db.get(Documento, firmados[-1].documento_id)
    return db.get(Documento, ficha.documento_id) if ficha.documento_id else None


# --- TDR / EETT validado ------------------------------------------------
def pasos_tdr(db: Session, tdr_id: int) -> list[FirmaOrden]:
    return list(db.scalars(
        select(FirmaOrden).where(FirmaOrden.tdr_id == tdr_id).order_by(FirmaOrden.paso)
    ).all())


def asegurar_tercer_paso_tdr(db: Session, tdr: TdrFirmado) -> bool:
    """Completa documentos que ya estaban en firma con la ruta antigua de dos pasos."""
    if tdr.estado != ESTADO_TDR_EN_FIRMA:
        return False
    existentes = pasos_tdr(db, tdr.id)
    if len(existentes) != 2 or {f.paso for f in existentes} != {1, 2}:
        return False
    from app.services import gerente_tdr
    rol = gerente_tdr.rol_del_elaborador(tdr.cargado_por)
    if not rol:
        return False
    db.add(FirmaOrden(tdr_id=tdr.id, paso=3, rol=rol, estado="PENDIENTE"))
    db.flush()
    return True


def crear_pasos_tdr(db: Session, tdr: TdrFirmado) -> None:
    """Pasos de firma del TDR recién validado (o validado de nuevo: las
    firmas anteriores eran de otro PDF y se descartan). El PDF que firma
    el usuario conserva exactamente sus páginas originales."""
    borrar_pasos_tdr(db, tdr)
    ruta = plantilla_firma(db, "TDR")
    if not ruta:
        raise FirmaError("Configure al menos un firmante para el TDR/EETT.")
    for paso, rol, _, _ in ruta:
        db.add(FirmaOrden(tdr_id=tdr.id, paso=paso, rol=rol, estado="PENDIENTE"))


def actualizar_pasos_tdr_sin_firmas(db: Session, tdr_id: Optional[int] = None) -> int:
    """Aplica la ruta vigente a TDR en firma que todavía no han comenzado.

    Los documentos con alguna firma o con un token de firma aún válido
    conservan su ruta para no invalidar una operación en curso.
    """
    ruta = plantilla_firma(db, "TDR")
    esperada = [(orden, rol) for orden, rol, _, _ in ruta]
    actualizados = 0
    consulta = select(TdrFirmado).where(TdrFirmado.estado == ESTADO_TDR_EN_FIRMA)
    if tdr_id is not None:
        consulta = consulta.where(TdrFirmado.id == tdr_id)
    for tdr in list(db.scalars(consulta)):
        pasos = pasos_tdr(db, tdr.id)
        if not pasos or any(
            paso.estado != "PENDIENTE" or
            (paso.token_hash and paso.token_expira and paso.token_expira > datetime.now())
            for paso in pasos
        ):
            continue
        if [(paso.paso, paso.rol) for paso in pasos] == esperada:
            continue
        crear_pasos_tdr(db, tdr)
        actualizados += 1
    return actualizados


def borrar_pasos_tdr(db: Session, tdr: TdrFirmado) -> int:
    """Quita los pasos de firma del TDR (al volver a validación). Devuelve
    cuántas firmas ya hechas se descartaron."""
    anteriores = pasos_tdr(db, tdr.id)
    for anterior in anteriores:
        db.delete(anterior)
    db.flush()
    return sum(1 for f in anteriores if f.estado == "FIRMADA")


def tdr_por_firmar(db: Session, usuario: Usuario) -> list[TdrFirmado]:
    """TDR/EETT validados cuyo paso de firma en curso le toca al usuario."""
    candidatos = db.scalars(select(TdrFirmado).where(
        TdrFirmado.estado == ESTADO_TDR_EN_FIRMA
    ).order_by(TdrFirmado.id)).all()
    return [t for t in candidatos if puede_firmar(usuario, None, paso_actual(pasos_tdr(db, t.id)))]


def agregar_hoja_firmas(tdr: TdrFirmado, pasos_ruta=None) -> None:
    """Agrega una página «Hoja de firmas» al final del PDF del TDR con un
    recuadro «Firma digital» por firmante (ahí van los sellos, ver
    `posicion_sello`). Solo si el PDF no tiene firmas: reescribirlo
    invalidaría las que tuviera (TDR cargados ya firmados antes del cambio
    de flujo); en ese caso los sellos van al pie de la última página."""
    import fitz

    from app.services.pdf import save_pdf_bytes

    ruta_archivo = Path(tdr.url_archivo or "")
    if not ruta_archivo.is_file():
        return
    raw = ruta_archivo.read_bytes()
    if _cantidad_firmas(raw):
        return
    tipo = "Especificaciones Técnicas" if tdr.tipo_documento == "EETT" else "Términos de Referencia"
    with fitz.open(stream=raw, filetype="pdf") as pdf:
        ancho, alto = (pdf[-1].rect.width, pdf[-1].rect.height) if len(pdf) else (595, 842)
        ruta = list(pasos_ruta or PASOS_TDR)
        for inicio in range(0, len(ruta), 6):
            pagina = pdf.new_page(width=ancho, height=alto)
            pagina.insert_text((60, 70), "HOJA DE FIRMAS", fontsize=15, fontname="helv")
            pagina.insert_textbox(fitz.Rect(60, 85, ancho - 60, 155),
                f"{tipo} {tdr.codigo} (versión {tdr.version})\n{tdr.denominacion}\nÁrea usuaria: {tdr.area_usuaria or '-'}",
                fontsize=10, fontname="helv")
            ancho_caja = (ancho - 140) / 2
            for pos, (_, _, etiqueta_paso, _) in enumerate(ruta[inicio:inicio + 6]):
                fila, columna = divmod(pos, 2)
                x0, y0 = 60 + columna * (ancho_caja + 20), 185 + fila * 170
                pagina.draw_rect(fitz.Rect(x0, y0, x0 + ancho_caja, y0 + 105), color=(0.6, 0.6, 0.6), width=0.6)
                pagina.insert_textbox(fitz.Rect(x0, y0 + 110, x0 + ancho_caja, y0 + 126), "Firma digital", fontsize=8, fontname="helv", align=fitz.TEXT_ALIGN_CENTER)
                pagina.insert_textbox(fitz.Rect(x0, y0 + 128, x0 + ancho_caja, y0 + 153), etiqueta_paso, fontsize=8, fontname="helv", align=fitz.TEXT_ALIGN_CENTER)
        nuevo = pdf.tobytes(deflate=True)
    ruta_nueva, sha, _ = save_pdf_bytes(nuevo, tdr.codigo, f"v{tdr.version}_para_firma", fecha_tdr=tdr.fecha_creacion)
    tdr.url_archivo = ruta_nueva
    tdr.hash_sha256 = sha
    tdr.tamano_bytes = Path(ruta_nueva).stat().st_size


# --- Genéricas (orden, ficha o TDR, según el paso) -------------------------
def pasos_del_documento(db: Session, paso: FirmaOrden) -> list[FirmaOrden]:
    if paso.es_tdr:
        return pasos_tdr(db, paso.tdr_id)
    return pasos_ficha(db, paso.ficha_id) if paso.es_ficha else pasos(db, paso.orden_id)


def documento_de(db: Session, paso: FirmaOrden) -> Optional[Documento]:
    """PDF vigente del documento al que pertenece el paso (el TDR no tiene
    Documento: su PDF vigente es `tdr.url_archivo`)."""
    if paso.es_tdr:
        return None
    if paso.es_ficha:
        return documento_actual_ficha(db, paso.ficha)
    return documento_actual(db, paso.orden)


def expediente_de(paso: FirmaOrden) -> Optional[Expediente]:
    if paso.es_tdr:
        return paso.tdr.expediente if paso.tdr else None
    return paso.ficha.expediente if paso.es_ficha else paso.orden.expediente


# ------------------------------------------------------------------
# Sello de cada usuario (imagen y cargo)
# ------------------------------------------------------------------
MAX_SELLO_BYTES = 2 * 1024 * 1024


def sello_de(db: Session, usuario_id: Optional[int]) -> Optional[SelloFirma]:
    return db.get(SelloFirma, usuario_id) if usuario_id else None


def nombre_sello(db: Session, usuario: Usuario) -> str:
    """Nombre preferido para la estampa; Entra ID es el valor inicial."""
    sello = sello_de(db, usuario.id)
    return (sello.nombre if sello and sello.nombre else usuario.nombre_completo or "").strip()


def _logo_sello() -> Path:
    from PIL import Image

    from app.services.formato_requerimiento import LOGO

    tamano_logo = 150
    destino = settings.upload_dir / "_sellos" / "logo-amsac-firma.png"
    if destino.exists() and destino.stat().st_mtime >= LOGO.stat().st_mtime:
        with Image.open(destino) as actual:
            if actual.size == (tamano_logo, tamano_logo):
                return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(f"logo-amsac-firma-{secrets.token_hex(6)}.png")
    try:
        with Image.open(LOGO) as logo:
            logo = logo.convert("RGBA")
            logo.thumbnail((tamano_logo, tamano_logo), Image.Resampling.LANCZOS)
            logo.save(temporal, format="PNG")
        temporal.replace(destino)
    finally:
        temporal.unlink(missing_ok=True)
    return destino


def imagen_sello(db: Session, usuario_id: Optional[int]) -> Path:
    """PNG del sello del usuario o, si no subió uno, el logo de AMSAC."""
    sello = sello_de(db, usuario_id)
    if sello and sello.imagen_ruta and Path(sello.imagen_ruta).exists():
        return Path(sello.imagen_ruta)
    return _logo_sello()


def cargo_sello(db: Session, usuario_id: Optional[int], paso: int, es_ficha: bool = False,
                es_tdr: bool = False) -> str:
    """Cargo preferido para la estampa; jobTitle de Entra ID por defecto."""
    from app.services import cargos_firma

    sello = sello_de(db, usuario_id)
    if sello and sello.cargo:
        return sello.cargo
    usuario = db.get(Usuario, usuario_id) if usuario_id else None
    return cargos_firma.cargo_de_usuario(usuario) or ""


def guardar_imagen_sello(usuario_id: int, raw: bytes) -> Path:
    """Valida la imagen subida (PNG, JPG…), la normaliza a PNG de hasta
    600x300 px y la guarda en uploads/_sellos. Lanza FirmaError."""
    from io import BytesIO
    from uuid import uuid4

    from PIL import Image, UnidentifiedImageError

    if not raw:
        raise FirmaError("Elija una imagen.")
    if len(raw) > MAX_SELLO_BYTES:
        raise FirmaError("La imagen supera 2 MB.")
    try:
        with Image.open(BytesIO(raw)) as imagen:
            imagen.load()
            imagen = imagen.convert("RGBA")
            imagen.thumbnail((600, 300))
            salida = BytesIO()
            imagen.save(salida, format="PNG")
    except (UnidentifiedImageError, OSError, ValueError):
        raise FirmaError("El archivo no es una imagen válida (use PNG o JPG).") from None
    carpeta = settings.upload_dir / "_sellos"
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{usuario_id}_{uuid4().hex[:10]}.png"
    ruta.write_bytes(salida.getvalue())
    return ruta


# ------------------------------------------------------------------
# Documentos que se revisan junto con la orden (ficha y TDR/EETT)
# ------------------------------------------------------------------
TIPOS_DOC_TECNICO = ("TDR", "EETT", "DOCUMENTO_TECNICO")
DOCUMENTOS_RELACIONADOS = ("ficha", "tdr")


def _archivo(ruta: Optional[str]) -> bool:
    return bool(ruta) and Path(ruta).is_file()


def documento_relacionado(db: Session, expediente_id: int, tipo: str) -> Optional[tuple[str, str]]:
    """(ruta, nombre) del PDF a previsualizar con la orden, o None:
    - "ficha": la ficha presupuestal vigente (la aprobada, si ya se aprobó);
    - "tdr": el TDR/EETT firmado del módulo de TDR firmados o, si el
      expediente no viene de ahí, su documento técnico principal."""
    from app.models import FichaPresupuestal, TdrFirmado

    if tipo == "ficha":
        ficha = db.scalar(select(FichaPresupuestal).where(FichaPresupuestal.expediente_id == expediente_id))
        documento = db.get(Documento, ficha.documento_id) if ficha and ficha.documento_id else None
        if documento and _archivo(documento.url_archivo):
            return documento.url_archivo, documento.nombre_archivo
        return None
    if tipo == "tdr":
        tdr = db.scalar(
            select(TdrFirmado).where(TdrFirmado.expediente_id == expediente_id).order_by(TdrFirmado.id.desc())
        )
        if tdr and _archivo(tdr.url_archivo):
            return tdr.url_archivo, tdr.nombre_archivo
        for documento in db.scalars(
            select(Documento)
            .where(Documento.expediente_id == expediente_id, Documento.tipo_documento.in_(TIPOS_DOC_TECNICO))
            .order_by(Documento.id.desc())
        ):
            if _archivo(documento.url_archivo):
                return documento.url_archivo, documento.nombre_archivo
    return None


def documentos_relacionados(db: Session, expediente_id: int) -> dict[str, bool]:
    """{"ficha": hay PDF, "tdr": hay PDF} para mostrar las previsualizaciones."""
    return {tipo: documento_relacionado(db, expediente_id, tipo) is not None for tipo in DOCUMENTOS_RELACIONADOS}


# ------------------------------------------------------------------
# Enlace de un solo uso para el firmador
# ------------------------------------------------------------------
def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def emitir_token(paso: FirmaOrden, usuario: Usuario, razon_firma: str = "",
                 nombre_visible: str = "") -> str:
    """Token para que el firmador pida los parámetros, baje el PDF y suba el
    firmado. Reemplaza a cualquier token anterior del paso."""
    codigo = next((clave for clave, razon in RAZONES_FIRMA.items() if razon == razon_firma), "")
    # IIS puede tratar un sufijo con punto como extensión de archivo y
    # rechazar el PDF antes de que la petición llegue a esta aplicación.
    token = (f"fp{codigo}_" if codigo else "") + secrets.token_urlsafe(32)
    paso.token_hash = _hash(token)
    paso.token_usuario_id = usuario.id
    paso.token_expira = datetime.now() + timedelta(minutes=max(1, settings.firmaperu_firma_minutos))
    # Mientras está pendiente, Firmante conserva el nombre que el usuario
    # declara para la estampa. Al registrar la firma se reemplaza por el CN
    # comprobado del certificado.
    paso.firmante = " ".join((nombre_visible or usuario.nombre_completo or "").split())[:150] or None
    return token


def paso_por_token(db: Session, token: str) -> FirmaOrden:
    if not token or len(token) > 200:
        raise FirmaError("Enlace de firma no válido.")
    paso = db.scalar(select(FirmaOrden).where(FirmaOrden.token_hash == _hash(token)))
    if paso is None or paso.estado == "FIRMADA":
        raise FirmaError("El enlace de firma no es válido o ya se usó.")
    if not paso.token_expira or paso.token_expira < datetime.now():
        raise FirmaError("El enlace de firma venció. Vuelva a pulsar «Firmar».")
    return paso


# ------------------------------------------------------------------
# Credencial y token de Firma Perú
# ------------------------------------------------------------------
_TOKEN_FP: dict[str, Any] = {"valor": None, "expira": 0.0}


def credencial() -> Optional[dict[str, str]]:
    """Credenciales directas de configuración o del fwAuthorization.json."""
    directa = {
        "client_id": (settings.firmaperu_firma_client_id or "").strip(),
        "client_secret": (settings.firmaperu_firma_client_secret or "").strip(),
        "token_url": (settings.firmaperu_firma_token_url or "").strip(),
    }
    if all(directa.values()):
        return directa

    ruta = (settings.firmaperu_firma_credencial or "").strip()
    if not ruta:
        return None
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        logger.warning("Firma Perú: no se pudo leer la credencial %s", ruta)
        return None
    if not all(datos.get(k) for k in ("client_id", "client_secret", "token_url")):
        return None
    return datos


def firma_disponible() -> bool:
    return credencial() is not None


def _vence_jwt(token: str) -> float:
    try:
        carga = token.split(".")[1]
        carga += "=" * (-len(carga) % 4)
        return float(json.loads(base64.urlsafe_b64decode(carga)).get("exp") or 0)
    except Exception:  # noqa: BLE001
        return 0.0


def token_firmaperu() -> str:
    """Token de acceso al servicio de Firma Perú; se reutiliza hasta un
    minuto antes de que venza (lo recomienda la guía de PCM)."""
    if _TOKEN_FP["valor"] and _TOKEN_FP["expira"] - 60 > time.time():
        return _TOKEN_FP["valor"]
    cred = credencial()
    if cred is None:
        raise FirmaError("Falta configurar las credenciales de Firma Perú: avise al administrador.")
    try:
        respuesta = httpx.post(
            cred["token_url"],
            data={"client_id": cred["client_id"], "client_secret": cred["client_secret"]},
            timeout=30,
        )
        respuesta.raise_for_status()
    except httpx.HTTPError as error:
        logger.warning("Firma Perú: no se obtuvo el token (%s)", type(error).__name__)
        raise FirmaError("Firma Perú no respondió al pedir el acceso. Vuelva a intentarlo en unos minutos.") from error
    token = respuesta.text.strip().strip('"')
    if token.startswith("{"):
        try:
            datos = json.loads(token)
            token = datos.get("token") or datos.get("access_token") or ""
        except ValueError:
            token = ""
    if not token:
        raise FirmaError("Firma Perú no devolvió el token de acceso.")
    vence = _vence_jwt(token)
    _TOKEN_FP.update(valor=token, expira=vence or time.time() + 300)
    return token


# ------------------------------------------------------------------
# Parámetros para el firmador
# ------------------------------------------------------------------
def url_base() -> str:
    return (settings.firmaperu_firma_url_base or settings.app_base_url).rstrip("/")


def param_inicio(token: str) -> str:
    """El `param` de startSignature: JSON en Base64 con la URL de parámetros."""
    datos = {
        "param_url": f"{url_base()}/firmaperu/orden/param",
        "param_token": token,
        "document_extension": "pdf",
    }
    return base64.b64encode(json.dumps(datos).encode()).decode()


def _posicion(paso: int) -> tuple[int, int]:
    try:
        x, y = (settings.firmaperu_firma_posiciones or "").split(";")[paso - 1].split(",")
        return int(float(x)), int(float(y))
    except (ValueError, IndexError):
        return 20, 20


def motivo(paso: FirmaOrden) -> str:
    """Razón de la firma que queda en el certificado y el sello."""
    if paso.es_tdr:
        if paso.rol == FIRMA_AREA:
            return f"Soy autor del {nombre_documento(paso)} del área usuaria"
        if paso.rol == FIRMA_JEFE_AREA:
            return f"Doy V° B° al {nombre_documento(paso)} como jefe del área usuaria"
        if paso.rol == FIRMA_GERENTE_AREA or (paso.rol == permissions.GERENTE and paso.paso == 3):
            return f"Doy conformidad al {nombre_documento(paso)} como gerente del área usuaria"
        return f"Doy conformidad al {nombre_documento(paso)} como {permissions.role_label(paso.rol)}"
    if paso.es_ficha:
        if paso.rol == permissions.PRESUPUESTO:
            return "Confirmo la disponibilidad presupuestal"
        return "Doy V° B° a la ficha presupuestal"
    return "Doy V° B° a la orden de servicio"


def motivo_elegido(token: str, paso: FirmaOrden) -> str:
    """El motivo viaja con el token de un solo uso, incluso si IIS reinicia."""
    codigo = next((clave for clave in RAZONES_FIRMA if token.startswith(f"fp{clave}_")), "")
    return RAZONES_FIRMA.get(codigo) or motivo(paso)


def clave_documento(paso: FirmaOrden) -> str:
    if paso.es_tdr:
        return f"tdr-{paso.tdr_id}"
    return f"ficha-{paso.ficha_id}" if paso.es_ficha else f"orden-{paso.orden_id}"


def parametros_firma(paso: FirmaOrden, token: str, total_paginas: int, cargo: str = "") -> str:
    """Parámetros de firma PAdES (Base64) que pide el firmador. El sello lleva
    el logo y el texto generado por el firmador desde el certificado."""
    x, y = _posicion(paso.paso)
    nivel = (settings.firmaperu_firma_nivel or "B").upper()
    datos = {
        "signatureFormat": "PAdES",
        "signatureLevel": nivel if nivel in ("B", "T", "LTA") else "B",
        "signaturePackaging": "enveloped",
        "documentToSign": f"{url_base()}/firmaperu/orden/documento/{token}",
        "certificateFilter": ".*",
        "webTsa": settings.firmaperu_firma_tsa_url or "",
        "userTsa": settings.firmaperu_firma_tsa_usuario or "",
        "passwordTsa": settings.firmaperu_firma_tsa_clave or "",
        "theme": "claro",
        "visiblePosition": bool(settings.firmaperu_firma_posicion_visual),
        "contactInfo": f"{clave_documento(paso)}-paso-{paso.paso}",
        # En un flujo integrado Firma Perú recibe el motivo del sistema;
        # su selector permanece bloqueado en el cliente de escritorio.
        "signatureReason": motivo_elegido(token, paso),
        "bachtOperation": False,
        "oneByOne": True,
        "signatureStyle": 1,
        "imageToStamp": f"{url_base()}/firmaperu/orden/sello/{token}.png",
        "stampTextSize": 14,
        "stampWordWrap": 37,
        "role": cargo or "",
        "stampPage": max(1, total_paginas),
        "positionx": x,
        "positiony": y,
        "uploadDocumentSigned": f"{url_base()}/firmaperu/orden/subir/{token}",
        "certificationSignature": False,
        "token": token_firmaperu(),
    }
    return base64.b64encode(json.dumps(datos).encode()).decode()


# ------------------------------------------------------------------
# ReFirma Invoker (RENIEC)
# ------------------------------------------------------------------
# Protocolo según el demo oficial RENIEC/SEGDI-PCM (github.com/
# gobiernodigitalperu/invoker): la página llama a initInvoker('W'); el
# componente pide los argumentos con el evento `getArguments` y la página
# responde dispatchEventClient('sendArguments', <JSON en Base64>); el
# componente descarga `fileDownloadUrl`, firma y sube el PDF a
# `fileUploadUrl` en el campo multipart `idFile`; al terminar dispara
# `invokerOk` (o `invokerCancel`).
CAMPO_SUBIDA = "signed_file"  # mismo campo que usa Firma Perú: un solo receptor


def refirma_disponible() -> bool:
    return False


def metodos_disponibles() -> list[str]:
    """Solo se ofrecen métodos de firma institucional configurados."""
    return ["firmaperu"] if firma_disponible() else []


def posicion_sello(raw: bytes, paso: int, es_ficha: bool = False, es_tdr: bool = False) -> tuple[int, int, int]:
    """(página base 0, x, y) del sello en puntos desde la esquina inferior
    izquierda, sobre el recuadro del firmante:
    - TDR: el recuadro i-ésimo de la hoja de firmas (`agregar_hoja_firmas`)
      o, si el PDF no la tiene, el pie de la última página;
    - orden: el i-ésimo rótulo "Firma digital" de izquierda a derecha;
    - ficha: los cargos del especialista y del jefe (o los rótulos de PDFs
      anteriores) y, para Presupuesto, la línea de "AREA DE PRESUPUESTO:"."""
    if es_tdr:
        import fitz

        with fitz.open(stream=raw, filetype="pdf") as pdf:
            marcas = []
            for numero, pagina in enumerate(pdf):
                if pagina.search_for("HOJA DE FIRMAS"):
                    for r in sorted(pagina.search_for("Firma digital"), key=lambda m: (m.y0, m.x0)):
                        marcas.append((numero, pagina.rect.height, r))
            if len(marcas) >= paso:
                numero, alto, r = marcas[paso - 1]
                # Sello de ~176 x 50 pt centrado dentro del recuadro, encima del rótulo.
                return numero, int((r.x0 + r.x1) / 2 - 75), int(alto - r.y0 + 30)
            ultima = len(pdf) - 1
            return ultima, 40 + ((paso - 1) % 2) * 200, 30 + ((paso - 1) // 2) * 65
    if not es_ficha:
        try:
            x, y = (settings.refirma_posiciones or "").split(";")[paso - 1].split(",")
            return 0, int(float(x)), int(float(y))
        except (ValueError, IndexError):
            pass
    import fitz

    with fitz.open(stream=raw, filetype="pdf") as pdf:
        for numero in range(len(pdf) - 1, -1, -1):
            pagina = pdf[numero]
            alto = pagina.rect.height
            if es_ficha and paso == 3:
                presupuesto = pagina.search_for("AREA DE PRESUPUESTO")
                if presupuesto:
                    r = presupuesto[0]
                    # A la derecha del rótulo, apoyado sobre la línea de firma.
                    return numero, int(r.x1 + 20), int(alto - r.y1 - 1)
                continue
            if es_ficha and paso in (1, 2):
                cargo = "ESPECIALISTA DE LOGÍSTICA" if paso == 1 else "JEFE DEL DEPARTAMENTO DE ADMINISTRACIÓN Y LOGÍSTICA"
                marcas_cargo = pagina.search_for(cargo)
                if marcas_cargo:
                    r = marcas_cargo[0]
                    return numero, int((r.x0 + r.x1) / 2 - 75), int(alto - r.y0 + 26)
            marcas = sorted(pagina.search_for("Firma digital"), key=lambda r: r.x0)
            if len(marcas) >= paso:
                r = marcas[paso - 1]
                centro = (r.x0 + r.x1) / 2
                if es_ficha:
                    # Justo encima del rótulo "Firma digital", sin taparlo.
                    return numero, int(centro - 75), int(alto - r.y0 + 2)
                # Sello de ~150 x 45 pt justo encima del rótulo "Firma digital".
                return numero, int(centro - 75), int(alto - r.y0 + 4)
    return 0, 20, 20


def argumentos_refirma(paso: FirmaOrden, token: str, raw: bytes, cargo: str = "") -> str:
    """Argumentos de ReFirma Invoker (JSON en Base64) para firmar desde la web,
    con la imagen del sello del firmante."""
    pagina, x, y = posicion_sello(raw, paso.paso, paso.es_ficha, paso.es_tdr)
    base = url_base()
    datos = {
        "app": "pdf",
        "clientId": settings.refirma_client_id,
        "clientSecret": settings.refirma_client_secret,
        "idFile": CAMPO_SUBIDA,
        "type": "W",
        "protocol": "S" if base.startswith("https") else "T",
        "fileDownloadUrl": f"{base}/refirma/orden/documento/{token}",
        "fileDownloadLogoUrl": f"{base}/firmaperu/orden/sello.png",
        "fileDownloadStampUrl": f"{base}/firmaperu/orden/sello/{token}.png",
        "fileUploadUrl": f"{base}/refirma/orden/subir/{token}",
        "contentFile": f"{clave_documento(paso)}.pdf",
        "reason": f"{motivo(paso)} ({cargo or rol_sello(paso)})",
        "isSignatureVisible": "true",
        "stampAppearanceId": "0",
        "pageNumber": str(pagina),
        "posx": str(x),
        "posy": str(y),
        "fontSize": "7",
        "dcfilter": ".*FIR.*|.*FAU.*",
        "timestamp": "false",
        "outputFile": f"{clave_documento(paso)}-firmada-{paso.paso}.pdf",
        "maxFileSize": str(settings.max_pdf_mb * 1024 * 1024),
    }
    return base64.b64encode(json.dumps(datos).encode()).decode()


# ------------------------------------------------------------------
# Validación del PDF firmado
# ------------------------------------------------------------------
def _cantidad_firmas(raw: bytes) -> int:
    from io import BytesIO

    from pyhanko.pdf_utils.reader import PdfFileReader

    try:
        return len(list(PdfFileReader(BytesIO(raw), strict=False).embedded_signatures))
    except Exception as error:  # noqa: BLE001
        logger.warning("No se pudieron leer las firmas del PDF (%s); se cuentan 0.", error)
        return 0


def validar_firmado(anterior: bytes, firmado: bytes) -> dict[str, Any]:
    """Comprueba el PDF incremental con el validador oficial de Firma Perú."""

    if not firmado.startswith(b"%PDF"):
        raise FirmaError("Lo recibido no es un PDF.")
    if not firmado.startswith(anterior) or len(firmado) <= len(anterior):
        raise FirmaError("El PDF firmado no corresponde a la orden enviada (su contenido cambió).")
    if not settings.firmaperu_web_enabled:
        raise FirmaError(
            "El validador web oficial de Firma Perú está deshabilitado. "
            "No se puede confirmar la firma en este momento."
        )
    from app.integrations import firmaperu_web

    try:
        resultado_anterior = firmaperu_web.validar(anterior, "documento-original.pdf")
        resultado = firmaperu_web.validar(firmado, "documento-firmado.pdf")
    except Exception as error:  # noqa: BLE001 - sin respuesta oficial no se acepta
        logger.warning("Validador oficial de Firma Perú no disponible (%s).", type(error).__name__)
        raise FirmaError(
            "No se pudo verificar el PDF con el validador oficial de Firma Perú. "
            "Intente nuevamente más tarde."
        ) from error

    firmas_anteriores = resultado_anterior.get("firmas") or []
    firmas = resultado.get("firmas") or []
    antes = len(firmas_anteriores)
    despues = len(firmas)
    if despues != antes + 1:
        raise FirmaError(
            f"Se esperaba una firma nueva; Firma Perú identificó {despues} "
            f"(antes {antes})."
        )
    if resultado.get("estado") != "VALIDA":
        resumen = resultado.get("resumen") or resultado.get("estado") or "sin resultado"
        logger.warning(
            "Firma Perú rechazó la firma nueva: estado=%s, firmas=%s, PDF=%s.",
            resultado.get("estado"), len(firmas), despues,
        )
        raise FirmaError(f"Firma Perú no confirmó todas las firmas del documento: {resumen}")

    nueva = firmas[-1]
    resultado["firmante"] = nueva.get("firmante")
    resultado["firma_nueva"] = nueva
    return resultado


def validar_nombre_estampa(nombre: str, resultado: dict[str, Any]) -> None:
    """Evita atribuir visualmente la firma a alguien distinto del certificado."""
    def palabras(valor: str) -> Counter:
        valor = re.split(r"\s+(?:FAU|FIR|DNI:|RUC:)", valor or "", maxsplit=1, flags=re.IGNORECASE)[0]
        normal = unicodedata.normalize("NFKD", valor)
        normal = "".join(c for c in normal if not unicodedata.combining(c)).casefold()
        return Counter(re.findall(r"[^\W\d_]+", normal))

    esperado = palabras(nombre)
    nueva = resultado.get("firma_nueva") or {}
    candidatos = [nueva.get("nombre_persona"), nueva.get("firmante"), resultado.get("firmante")]
    if sum(esperado.values()) >= 2 and any(palabras(c) == esperado for c in candidatos if c):
        return
    titular = next((str(c).strip() for c in candidatos if c), "")
    titular = re.split(r"\s+(?:FAU|FIR|DNI:|RUC:)", titular, maxsplit=1, flags=re.IGNORECASE)[0]
    raise FirmaError(
        f"La estampa muestra «{nombre}», pero el certificado pertenece a «{titular or 'otro titular'}». "
        "Para evitar atribuir la firma a otra persona, no se guardó este PDF. "
        "Abra Mi firma digital, cambie el nombre visible por el nombre completo del certificado y vuelva a firmar."
    )


def validar_identidad(resultado: dict[str, Any], usuario: Usuario) -> None:
    """Contrasta el titular certificado con la cuenta autenticada de Entra."""
    nueva = resultado.get("firma_nueva") or {}
    correo = (usuario.correo or "").strip().casefold()
    correos = {str(c).strip().casefold() for c in nueva.get("correos", []) if c}
    if correos:
        if correo and correo in correos:
            return
        raise FirmaError("El correo del certificado no corresponde a su cuenta. Seleccione su propio certificado.")

    def palabras(valor):
        normal = unicodedata.normalize("NFKD", valor or "")
        normal = "".join(c for c in normal if not unicodedata.combining(c)).casefold()
        return Counter(re.findall(r"[^\W\d_]+", normal))

    esperado = palabras(usuario.nombre_completo)
    nombres = [nueva.get("firmante"), nueva.get("nombre_persona")]
    if sum(esperado.values()) >= 2 and any(palabras(n) == esperado for n in nombres if n):
        return
    raise FirmaError("El titular del certificado no coincide con su nombre registrado. Seleccione su certificado o solicite revisar su nombre en Entra ID.")


def consumir_token(db: Session, paso: FirmaOrden) -> None:
    """Reserva atómica del token, con bloqueo hasta commit o rollback."""
    consulta = update(FirmaOrden).where(
        FirmaOrden.id == paso.id,
        FirmaOrden.token_hash == paso.token_hash,
        FirmaOrden.token_usuario_id == paso.token_usuario_id,
        FirmaOrden.token_expira >= datetime.now(),
        FirmaOrden.estado != "FIRMADA",
    ).values(token_hash=None, token_expira=None).execution_options(synchronize_session=False)
    if not paso.token_hash or db.execute(consulta).rowcount != 1:
        raise FirmaError("El enlace venció, ya fue usado o hay otra firma en curso. Actualice la página para comprobar el estado.")
