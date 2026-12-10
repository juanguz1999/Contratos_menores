"""TDR / EETT: validación y firma previas al requerimiento.

Apartado independiente del generador de TDR (`app.routes.tdr`). Flujo:

1. El área usuaria sube el PDF SIN FIRMAR (con sus anexos) e indica al jefe
   del área que firmará después (PENDIENTE_VERIFICACION).
2. Lo validan, en el orden del flujo TDR (Administración > Flujos), personas
   con rol Analista de compras, Contabilidad o Presupuesto. Cualquiera puede
   observarlo: el área sube una versión corregida y se valida de nuevo.
3. Sin observaciones pasa a firma en el aplicativo (PENDIENTE_FIRMA): firma
   quien lo cargó y luego el jefe del área (`app.routes.firma_orden`).
4. Con las dos firmas queda CONFORME y termina el proceso. Solo un TDR/EETT
   CONFORME y todavía no usado permite crear un expediente desde un
   requerimiento del ERP (ver `create_expediente` en `app/routes/web/requerimientos.py`).
"""

import hashlib
import html
import json
import logging
import secrets
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional

import anyio
import fitz  # PyMuPDF
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import case, exists, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased, selectinload

from app import areas, permissions
from app.config import cfg
from app.db import get_db
from app.flash import flash
from app.integrations import graph_directory, graph_mail
from app.models import Auditoria, FirmaOrden, TdrFirmado, TdrFirmadoRevision, TdrRevisionPaso, TipoDocumento, Usuario, UsuarioRol
from app.routes.web import _correo_aviso_html, _marcar_expedientes_de_requerimientos, ctx
from app.routes.web.comun import _reservar_correlativo
from app.services import cargos_firma, emparejar_tdr, flujos, gerente_tdr, save_pdf
from app.services import firma_digital
from app.services import firma_orden as fo
from app.services import revision_documento_ia

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).parents[1] / "templates"))
settings = cfg()
logger = logging.getLogger(__name__)

ESTADOS = {
    "BORRADOR": "Borrador",
    "PENDIENTE_VERIFICACION": "Pendiente de validación",
    "OBSERVADO": "Observado",
    "PENDIENTE_FIRMA": "Validado, en firma",
    "CONFORME": "Conforme (firmado)",
    "SUSTITUIDO": "Sustituido por corrección",
}
# Filtro de la bandeja que no es un estado guardado: CONFORME y todavía sin
# expediente. Es el mismo criterio del contador "Conformes disponibles".
FILTRO_DISPONIBLES = "DISPONIBLE"

# Roles que ven la bandeja completa (todos los TDR, no solo los propios).
ROLES_BANDEJA = {
    permissions.ADMIN, permissions.ANALISTA,
    permissions.GERENTE_GENERAL,
    permissions.CONTABILIDAD, permissions.PRESUPUESTO, permissions.SSOMA,
}
# Pueden validar el TDR si están en el flujo TDR (sin flujo, solo analistas).
ROLES_VALIDAN = tuple(flujos.FLUJOS["TDR"]["roles"])


def _tipos_tdr(db: Session, solo_activos: bool = False) -> list[TipoDocumento]:
    """Tipos de documento técnico del catálogo cm.TipoDocumento (TDR, EETT):
    los activos se ofrecen al cargar; todos sirven para mostrar y filtrar."""
    query = select(TipoDocumento).where(TipoDocumento.permite_tdr_firmado == True)  # noqa: E712
    if solo_activos:
        query = query.where(TipoDocumento.activo == True)  # noqa: E712
    return list(db.scalars(query.order_by(TipoDocumento.orden, TipoDocumento.codigo)))


def _nombres_tipos_tdr(db: Session) -> dict[str, str]:
    """{"TDR": "Términos de referencia", ...} para títulos y filtros."""
    return {t.codigo: t.nombre for t in _tipos_tdr(db)}


def _next_codigo(db: Session, tipo: str) -> str:
    """Correlativo por tipo y año: TDR-2026-000001, EETT-2026-000001."""
    _reservar_correlativo(db, f"tdr.{tipo}")
    prefix = f"{tipo}-{datetime.now().year}-"
    last_code = db.scalar(
        select(TdrFirmado.codigo)
        .where(TdrFirmado.codigo.like(f"{prefix}%"))
        .order_by(TdrFirmado.codigo.desc())
        .limit(1)
    )
    sequence = 1
    if last_code:
        try:
            sequence = int(last_code.rsplit("-", 1)[1]) + 1
        except (ValueError, IndexError):
            sequence = 1
    return f"{prefix}{sequence:06d}"


def _cargar_tdr(db: Session, tid: int, usuario: Usuario) -> TdrFirmado:
    """Devuelve el TDR si el usuario puede verlo (quien lo cargó, el jefe
    que lo firma o un rol de bandeja)."""
    tdr = db.scalar(
        select(TdrFirmado)
        .options(
            selectinload(TdrFirmado.cargado_por),
            selectinload(TdrFirmado.verificado_por),
            selectinload(TdrFirmado.jefe_area),
            selectinload(TdrFirmado.expediente),
            selectinload(TdrFirmado.revisiones).selectinload(TdrFirmadoRevision.usuario),
        )
        .where(TdrFirmado.id == tid)
    )
    if tdr is None:
        raise HTTPException(status_code=404, detail="TDR/EETT no encontrado.")

    roles = permissions.get_role_codes(usuario)
    rol_en_ruta = bool(roles and (db.scalar(select(TdrRevisionPaso.id).where(
        TdrRevisionPaso.tdr_id == tdr.id, TdrRevisionPaso.version == tdr.version,
        TdrRevisionPaso.rol.in_(roles)
    ).limit(1)) or db.scalar(select(FirmaOrden.id).where(
        FirmaOrden.tdr_id == tdr.id, FirmaOrden.rol.in_(roles)
    ).limit(1))))
    if usuario.id not in (tdr.cargado_por_id, tdr.jefe_area_id) and not (roles & ROLES_BANDEJA) and not rol_en_ruta:
        raise HTTPException(status_code=403, detail="No tiene acceso a este documento.")
    return tdr


def _es_documento_estructurado(tdr: TdrFirmado) -> bool:
    if not tdr.datos_json:
        return False
    from app.services import documentos_tecnicos as dt
    return not dt.cargar(tdr.datos_json).get("_solo_anexos")


def _auditar(request: Request, db: Session, usuario: Usuario, tdr: TdrFirmado, evento: str, detalle: str) -> None:
    db.add(
        Auditoria(
            usuario_id=usuario.id,
            usuario_correo=usuario.correo,
            expediente_id=tdr.expediente_id,
            evento=evento,
            entidad="TDR_FIRMADO",
            entidad_id=str(tdr.id),
            detalle=detalle,
            direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            resultado="EXITOSO",
        )
    )


def _revisar_pdf(file: UploadFile) -> bytes:
    """Comprueba que el archivo sea un PDF dentro del límite de tamaño y
    devuelve su contenido. Son las mismas reglas que aplica `save_pdf` al
    guardar, pero antes y con un mensaje que dice qué hacer: la usan la carga
    y la validación previa al elegir cada archivo (`validar_archivo`)."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise ValueError("Solo se permiten archivos PDF. Elija el documento en formato PDF.")
    file.file.seek(0)
    raw = file.file.read()
    file.file.seek(0)
    if not raw.startswith(b"%PDF"):
        raise ValueError(
            "El archivo no es un PDF válido (puede estar dañado o ser otro formato "
            "renombrado). Vuelva a exportarlo a PDF y elíjalo de nuevo."
        )
    if len(raw) > settings.max_pdf_mb * 1024 * 1024:
        raise ValueError(
            f"El PDF pesa {len(raw) / (1024 * 1024):.1f} MB y el máximo es "
            f"{settings.max_pdf_mb} MB. Redúzcalo (p. ej. escaneando a menor resolución) "
            "y elíjalo de nuevo."
        )
    # `save_pdf` abre el PDF para contar sus páginas: uno dañado fallaría
    # recién al guardar (con un error genérico), por eso se prueba aquí.
    try:
        fitz.open(stream=raw, filetype="pdf").close()
    except Exception:
        raise ValueError(
            "El PDF está dañado y no se puede abrir. Vuelva a generarlo o exportarlo "
            "a PDF y elíjalo de nuevo."
        ) from None
    return raw


def _validar_firma(file: UploadFile) -> dict:
    """Revisa el PDF antes de guardarlo y devuelve el análisis de firma.

    El TDR se carga SIN FIRMAR: se firma en el aplicativo cuando ya está
    validado. Rechaza (ValueError) los archivos que no son PDF o superan el
    límite y cualquier PDF que ya tenga firma digital. También rechaza los
    archivos cuya ausencia de firmas no se pueda comprobar.
    """
    raw = _revisar_pdf(file)

    analisis = firma_digital.validar_pdf(raw, file.filename)
    if analisis["estado"] != "SIN_FIRMA":
        if analisis["estado"] == "NO_VERIFICABLE":
            raise ValueError(
                "No se pudo comprobar que el TDR/EETT esté sin firmar. "
                "Exporte nuevamente el PDF sin firmas digitales e inténtelo de nuevo."
            )
        raise ValueError(
            "No se puede registrar un TDR/EETT que ya contiene firmas digitales. "
            "Suba el PDF sin firmar; se firmará en el aplicativo después de la validación."
        )
    return analisis


def _guardar_archivo(file: UploadFile, codigo: str, version: int, fecha_creacion: datetime) -> tuple[str, str, Optional[int]]:
    """Guarda el PDF sin firmar ya validado. Devuelve (ruta, hash, tamaño)."""
    file.file.seek(0)
    ruta, sha, _paginas = save_pdf(file, codigo, f"v{version}", fecha_tdr=fecha_creacion)
    saved = Path(ruta)
    return ruta, sha, (saved.stat().st_size if saved.exists() else None)


# Anexos del TDR que revisa el gerente al aprobar el expediente. Clave del
# formulario -> (prefijo de columnas en TdrFirmado, tipo de Documento al
# copiarse al expediente, nombre para el usuario).
ANEXOS = {
    "proveedores": ("proveedores", "PROVEEDORES_PROPUESTOS", "Proveedores propuestos o referidos"),
    "informe": ("informe", "INFORME_TECNICO_PREVIO", "Documento adicional"),
}


def _hay_archivo(file: Optional[UploadFile]) -> bool:
    return file is not None and bool((file.filename or "").strip())


def _guardar_anexo(tdr: TdrFirmado, clave: str, file: UploadFile) -> None:
    """Guarda un anexo (PDF, sin exigir firma digital) y lo deja en el TDR.
    Lanza ValueError con un mensaje para el usuario si el archivo no sirve."""
    prefijo, _tipo, nombre = ANEXOS[clave]
    try:
        _revisar_pdf(file)
        ruta, sha, _paginas = save_pdf(file, tdr.codigo, f"{prefijo}_v{tdr.version}", fecha_tdr=tdr.fecha_creacion)
    except ValueError as error:
        raise ValueError(f"{nombre}: {error}") from error
    setattr(tdr, f"{prefijo}_nombre_archivo", file.filename)
    setattr(tdr, f"{prefijo}_url_archivo", ruta)
    setattr(tdr, f"{prefijo}_hash_sha256", sha)


def _firmantes(analisis: dict) -> str:
    nombres = [f.get("firmante") for f in analisis.get("firmas", []) if f.get("firmante")]
    return ", ".join(nombres) if nombres else "sin firmante identificado"


def _texto_firma(analisis: dict) -> str:
    """Firma del PDF cargado para el historial: lo normal es que no tenga."""
    if analisis["estado"] == "SIN_FIRMA":
        return "PDF sin firmar (se firma en el aplicativo cuando esté validado)."
    return f"Firma digital: {analisis['etiqueta']} ({_firmantes(analisis)})."


def _jefes_posibles(db: Session, excluir_id: Optional[int] = None) -> list[Usuario]:
    """Usuarios activos que pueden figurar como jefe del área (cualquiera,
    salvo quien carga el documento)."""
    return [
        u for u in db.scalars(
            select(Usuario).where(Usuario.activo == True)  # noqa: E712
            .order_by(Usuario.nombre_completo, Usuario.correo)
        ).all()
        if u.id != excluir_id
    ]


def _jefe_valido(db: Session, jefe_id: Optional[int], cargador_id: int) -> Optional[Usuario]:
    if not jefe_id:
        return None
    jefe = db.get(Usuario, jefe_id)
    if jefe is None or not jefe.activo or jefe.id == cargador_id:
        return None
    return jefe


def _jefe_entra(db: Session, usuario: Usuario, crear: bool = False) -> tuple[Optional[dict], Optional[Usuario]]:
    """Jefe del usuario según Entra ID (su «manager»): (datos de Entra,
    Usuario del aplicativo). Si el jefe aún no ingresó al aplicativo, con
    `crear` se lo registra como área usuaria para que pueda firmar (sin
    `crear`, el Usuario es None). (None, None) si Entra no le asigna jefe."""
    datos = graph_directory.jefe_de(usuario.correo)
    if not datos or not datos.get("correo"):
        return None, None
    jefe = cargos_firma.usuario_de_entra(db, datos, crear=crear)
    return datos, jefe


# ============================================================
# LISTADO Y CARGA
# ============================================================

BANDEJA_POR_PAGINA = 25

# Clave de sesión con lo escrito en el formulario de carga cuando el PDF fue
# rechazado (p. ej. sin firma digital), para precargarlo y no perderlo.
_FORM_PREVIO_KEY = "tdr_firmado_form_previo"
_CAMPOS_FORM = ("tipo_documento", "denominacion", "area_usuaria", "jefe_area_id")
# Campos del formulario de carga que pueden causar el rechazo; la pantalla
# pone el foco en el que falló (no siempre en el TDR firmado).
_CAMPOS_ERROR = {"tipo_documento", "denominacion", "area_usuaria", "jefe_area_id", "file", "proveedores", "informe"}


def _rechazar_carga(request: Request, mensaje: str, valores: dict, campo_error: str = "file") -> RedirectResponse:
    """Vuelve al formulario con el aviso y conservando lo que se escribió."""
    previo = {campo: str(valores.get(campo) or "")[:500] for campo in _CAMPOS_FORM}
    previo["campo_error"] = campo_error if campo_error in _CAMPOS_ERROR else "file"
    request.session[_FORM_PREVIO_KEY] = previo
    flash(request, mensaje, "warning")
    return RedirectResponse(url="/tdr-eett/subir", status_code=303)


def _enviar_correo(destinatarios: list[str], asunto: str, cuerpo_html: str, *, crear_notificacion: bool = True) -> bool:
    """Envía un aviso desde una ruta síncrona (corre en el threadpool de
    Starlette, por eso usa `anyio.from_thread`). Nunca lanza excepción.
    También deja el aviso en la campana del sistema, aunque el correo falle."""
    from app.services import notificaciones

    if crear_notificacion:
        notificaciones.desde_correo(destinatarios, asunto, cuerpo_html)
    try:
        return bool(anyio.from_thread.run(
            graph_mail.send_mail, destinatarios, asunto, cuerpo_html
        ))
    except Exception:
        logger.exception("No se pudo enviar el correo de aviso: %s", asunto)
        return False


def _url_tdr(tdr: TdrFirmado) -> str:
    return f"{settings.app_base_url.rstrip('/')}/tdr-eett/{tdr.id}"


def _avisar_analistas(
    db: Session, tdr: TdrFirmado, nueva_version: bool, anexos: bool = False, respuesta: str = ""
) -> bool:
    """Avisa que hay un TDR/EETT por verificar: con verificación secuencial,
    solo a quien le toca; si no hay flujo configurado, a todos los analistas.
    Con `anexos`, el aviso es porque se reemplazaron los anexos de un
    documento ya verificado y la verificación empieza de nuevo."""
    from app.services import correccion_tdr_expediente
    codigo = correccion_tdr_expediente.codigo_visible(db, tdr)
    secuencia = flujos.pasos(db, "TDR")
    from app.services import documentos_tecnicos as dt
    paso_ruta = dt.actual(tdr) if tdr.revision_pasos else None
    if paso_ruta:
        aprobadores = {p.usuario_id for p in dt.pasos_vigentes(tdr) if p.estado == "CONFORME"}
        correos = sorted({
            u.correo for u in db.scalars(
                select(Usuario)
                .join(UsuarioRol, UsuarioRol.usuario_id == Usuario.id)
                .where(UsuarioRol.rol == paso_ruta.rol, Usuario.activo == True)  # noqa: E712
            ).all()
            if u.correo and u.id != tdr.cargado_por_id and u.id not in aprobadores
        })
    elif secuencia and not tdr.revision_pasos:
        actual = flujos.persona_actual_tdr(tdr, secuencia)
        correos = [actual.correo] if actual and actual.correo else []
    elif not tdr.revision_pasos:
        correos = sorted({
            u.correo for u in db.scalars(
                select(Usuario)
                .join(UsuarioRol, UsuarioRol.usuario_id == Usuario.id)
                .where(UsuarioRol.rol == permissions.ANALISTA, Usuario.activo == True)  # noqa: E712
            ).all()
            if u.correo
        })
    else:
        correos = []
    if not correos:
        return False

    if anexos:
        que = "los anexos actualizados"
    elif nueva_version:
        que = f"la versión {tdr.version} corregida"
    elif (paso_ruta and paso_ruta.orden > 1) or (
        not tdr.revision_pasos and secuencia and
        (flujos.progreso_tdr(tdr, secuencia)["paso_actual"] or 1) > 1
    ):
        # Paso intermedio: el documento ya pasó por los verificadores anteriores.
        que = "un documento"
    else:
        que = "un nuevo documento"
    intermedio = que == "un documento"
    parrafos = [
        f"Tiene pendiente la verificación de {que} de "
        f"{html.escape(tdr.tipo.nombre if tdr.tipo else tdr.tipo_documento)} sin firmar"
        + (", que ya dieron conforme los pasos anteriores" if intermedio else "")
        + (" (le toca a su especialidad en la ruta de revisión)." if paso_ruta else
           " (le toca a usted en la secuencia de verificación)." if secuencia else "."),
        f"<b>{html.escape(codigo)}</b> — {html.escape(tdr.denominacion)}"
        + (f"<br>Área usuaria: {html.escape(tdr.area_usuaria)}" if tdr.area_usuaria else ""),
    ]
    if anexos:
        parrafos.append(
            "Se reemplazaron los anexos (proveedores propuestos o documento adicional) "
            "después de la verificación: las conformidades registradas quedaron sin efecto "
            "y la verificación empieza de nuevo desde el paso 1."
        )
    if respuesta:
        parrafos.append(
            "<b>Respuesta del área a la observación:</b><br>"
            + html.escape(respuesta).replace("\n", "<br>")
        )
    parrafos.append(
        "Revíselo sin firmar y márquelo CONFORME u OBSERVADO. Cuando todos den su "
        "conformidad, comenzará la ruta de firmas configurada en el aplicativo."
    )
    if anexos:
        etiqueta = "Anexos actualizados"
    else:
        etiqueta = "Nueva versión" if nueva_version else "TDR/EETT por verificar"
    cuerpo = _correo_aviso_html(
        f"{html.escape(codigo)} pendiente de verificación",
        parrafos,
        "Revisar documento",
        _url_tdr(tdr),
        tipo="info",
        etiqueta=etiqueta,
    )
    return _enviar_correo(
        correos,
        f"[Contratos Menores] {codigo} pendiente de verificación",
        cuerpo,
    )


def _avisar_verificacion(db: Session, tdr: TdrFirmado, observacion: str, cierre_por_flujo: bool = False) -> bool:
    """Avisa a quien cargó el TDR/EETT el resultado de la validación: que
    ya puede firmarlo (validado sin observaciones) o qué debe corregir.

    Con `cierre_por_flujo`, la validación se completó automáticamente al
    actualizarse el flujo de verificación (admin.py, _cerrar_tdr_completos)."""
    autor = tdr.cargado_por
    from app.services import correccion_tdr_expediente
    codigo = correccion_tdr_expediente.codigo_visible(db, tdr)
    if autor is None or not autor.correo:
        return False

    validado = tdr.estado == flujos.PENDIENTE_FIRMA
    if validado and cierre_por_flujo:
        detalle = (
            f"<b>{html.escape(codigo)}</b> — {html.escape(tdr.denominacion)} "
            f"(versión {tdr.version}) quedó <b>validado</b> al actualizarse el flujo de "
            "verificación: ya tenía la conformidad de todas las personas del flujo vigente."
        )
    elif validado:
        detalle = (
            f"<b>{html.escape(codigo)}</b> — {html.escape(tdr.denominacion)} "
            f"(versión {tdr.version}) recibió la conformidad de todos los validadores, sin observaciones."
        )
    else:
        detalle = (
            f"Se revisó <b>{html.escape(codigo)}</b> "
            f"— {html.escape(tdr.denominacion)} (versión {tdr.version}) y se marcó <b>OBSERVADO</b>."
        )
    parrafos = [
        f"Hola {html.escape(autor.nombre_completo or autor.correo)}:",
        detalle,
    ]
    if validado:
        parrafos.append("<b>Ya puede comenzar la firma en el aplicativo.</b> Los firmantes intervienen en el orden configurado. Al completar la ruta termina el proceso.")
    else:
        parrafos.append(f"<b>Observación:</b> {html.escape(observacion)}")
        parrafos.append("Corrija lo indicado y suba una nueva versión (sin firmar) desde el sistema.")

    cuerpo = _correo_aviso_html(
        f"{html.escape(codigo)} {'validado: pendiente de firma' if validado else 'observado'}",
        parrafos,
        "Firmar documento" if validado else "Ver documento",
        _url_tdr(tdr),
        tipo="success" if validado else "warning",
        etiqueta="Validado" if validado else "Observado",
    )
    return _enviar_correo(
        [autor.correo],
        f"[Contratos Menores] {codigo} {'validado: pendiente de firma' if validado else 'OBSERVADO'}",
        cuerpo,
    )


def avisar_firma_tdr(db: Session, tdr: TdrFirmado) -> bool:
    """Tras una firma del TDR: avisa al siguiente firmante o,
    con todas las firmas, a quien lo cargó y a los analistas que el proceso
    terminó (CONFORME). Corre en el threadpool (usa `_enviar_correo`)."""
    db.refresh(tdr)
    url = _url_tdr(tdr)
    from app.services import correccion_tdr_expediente
    codigo = correccion_tdr_expediente.codigo_visible(db, tdr)
    datos = (f"<b>{html.escape(codigo)}</b> — {html.escape(tdr.denominacion)}"
             + (f"<br>Área usuaria: {html.escape(tdr.area_usuaria)}" if tdr.area_usuaria else ""))
    if tdr.estado == "CONFORME":
        if not tdr.correccion_de_id:
            # La etapa posterior se avisa al elaborador desde la cola de avisos
            # al registrar la última firma. El analista espera su confirmación.
            return False
        correos = {tdr.cargado_por.correo} if tdr.cargado_por and tdr.cargado_por.correo else set()
        correos |= {
            u.correo for u in db.scalars(
                select(Usuario).join(UsuarioRol, UsuarioRol.usuario_id == Usuario.id)
                .where(UsuarioRol.rol == permissions.ANALISTA, Usuario.activo == True)  # noqa: E712
            ).all() if u.correo
        }
        if not correos:
            return False
        cuerpo = _correo_aviso_html(
            f"{html.escape(codigo)} firmado y conforme",
            [datos, "Ya tiene la validación y todas las firmas de la ruta configurada: el proceso terminó.",
             ("La corrección ya respalda el expediente. El analista debe revisar el PDF actualizado y responder la observación antes de reenviarlo."
              if tdr.correccion_de_id else "Ya puede usarse como respaldo para crear el expediente de contratación.")],
            "Ver documento", url, tipo="success", etiqueta="Conforme",
        )
        return _enviar_correo(sorted(correos), f"[Contratos Menores] {codigo} firmado y CONFORME", cuerpo)
    actual = fo.paso_actual(fo.pasos_tdr(db, tdr.id))
    if actual is None:
        return False
    if actual.rol == fo.FIRMA_AREA:
        siguiente = tdr.cargado_por
        cargo = "elaborador del documento"
    elif actual.rol == fo.FIRMA_JEFE_AREA:
        siguiente = tdr.jefe_area
        cargo = "jefe del área"
    elif actual.rol == fo.FIRMA_GERENTE_AREA or (actual.rol == permissions.GERENTE and actual.paso == 3):
        siguiente, _ = gerente_tdr.resolver(db, tdr.cargado_por)
        cargo = "gerente del área"
    else:
        correos = [u.correo for u in db.scalars(
            select(Usuario).join(UsuarioRol, UsuarioRol.usuario_id == Usuario.id)
            .where(UsuarioRol.rol == actual.rol, Usuario.activo == True)  # noqa: E712
        ).all() if u.correo]
        if not correos:
            return False
        cuerpo = _correo_aviso_html(
            f"Tiene un {html.escape(tdr.tipo_documento)} por firmar", [datos,
             f"Le corresponde firmarlo como {html.escape(permissions.role_label(actual.rol))}."],
            "Firmar documento", url, tipo="info", etiqueta="Firma digital",
        )
        return _enviar_correo(correos, f"[Contratos Menores] {codigo} pendiente de firma", cuerpo)
    if siguiente is None or not siguiente.correo:
        return False
    cuerpo = _correo_aviso_html(
        f"Tiene un {html.escape(tdr.tipo_documento)} por firmar",
        [f"Hola {html.escape(siguiente.nombre_completo or siguiente.correo)}:", datos,
         f"Le toca firmarlo como {cargo}."],
        "Firmar documento", url, tipo="info", etiqueta="Firma digital",
    )
    return _enviar_correo([siguiente.correo], f"[Contratos Menores] {codigo} pendiente de su firma", cuerpo)




@router.get("/tdr-eett/nuevo", response_class=HTMLResponse)
def elaborar_nuevo(request: Request, db: Session = Depends(get_db)):
    from app.routes.documentos_tecnicos import nuevo
    return nuevo(request, db)


@router.get("/tdr-eett", response_class=HTMLResponse)
@router.get("/tdr-eett/subir", response_class=HTMLResponse)
def listado(
    request: Request,
    db: Session = Depends(get_db),
    q: str = "",
    estado: str = "",
    tipo: str = "",
    page: int = 1,
):
    if not isinstance(request.session.get("user"), dict):
        return RedirectResponse(url="/login", status_code=303)
    usuario = permissions.require_login(request, db)
    roles = permissions.get_role_codes(usuario)
    ve_bandeja = bool(roles & ROLES_BANDEJA)
    upload_only = request.url.path.rstrip("/") == "/tdr-eett/subir"

    base_query = select(TdrFirmado).options(
        selectinload(TdrFirmado.cargado_por),
        selectinload(TdrFirmado.verificado_por),
        selectinload(TdrFirmado.expediente),
        selectinload(TdrFirmado.revisiones),
        selectinload(TdrFirmado.revision_pasos),
    )

    mis_tdr_todos = db.scalars(
        base_query.where(TdrFirmado.cargado_por_id == usuario.id)
        .order_by(TdrFirmado.id.desc())
    ).all()
    # Una corrección es otra fila para conservar PDFs y firmas, pero en la
    # bandeja representa el mismo documento. Se muestra solo la versión activa.
    origenes_con_correccion = {t.correccion_de_id for t in mis_tdr_todos if t.correccion_de_id}
    mis_tdr = [t for t in mis_tdr_todos if t.id not in origenes_con_correccion]

    q = q.strip()[:100]
    estado = estado.strip().upper()
    tipo = tipo.strip().upper()
    if estado not in ESTADOS and estado != FILTRO_DISPONIBLES:
        estado = ""
    tipos = _nombres_tipos_tdr(db)
    if tipo not in tipos:
        tipo = ""
    page = max(1, page)

    bandeja: list[TdrFirmado] = []
    resumen = {"pendientes": 0, "observados": 0, "en_firma": 0, "conformes_disponibles": 0}
    pagination = {
        "page": 1, "per_page": BANDEJA_POR_PAGINA, "total_items": 0, "total_pages": 0,
        "has_prev": False, "has_next": False, "prev_page": None, "next_page": None,
    }
    if ve_bandeja:
        # Indicadores: siempre sobre el universo completo, no sobre el filtro.
        resumen = {
            "pendientes": db.scalar(
                select(func.count(TdrFirmado.id))
                .where(TdrFirmado.estado == "PENDIENTE_VERIFICACION")
            ) or 0,
            "observados": db.scalar(
                select(func.count(TdrFirmado.id)).where(TdrFirmado.estado == "OBSERVADO")
            ) or 0,
            "en_firma": db.scalar(
                select(func.count(TdrFirmado.id)).where(TdrFirmado.estado == flujos.PENDIENTE_FIRMA)
            ) or 0,
            "conformes_disponibles": db.scalar(
                select(func.count(TdrFirmado.id)).where(
                    TdrFirmado.estado == "CONFORME",
                    TdrFirmado.anexos_confirmados == True,
                    TdrFirmado.expediente_id.is_(None),
                )
            ) or 0,
        }

        hijo = aliased(TdrFirmado)
        # La bandeja es para documentos que aún requieren seguimiento en el
        # flujo TDR/EETT. Los ya vinculados se consultan en Expedientes.
        conditions = [
            ~exists(select(hijo.id).where(hijo.correccion_de_id == TdrFirmado.id)),
            TdrFirmado.expediente_id.is_(None),
        ]
        if q:
            like = f"%{q}%"
            conditions.append(or_(
                TdrFirmado.codigo.ilike(like),
                TdrFirmado.denominacion.ilike(like),
                TdrFirmado.area_usuaria.ilike(like),
                TdrFirmado.especialista_firmante.ilike(like),
            ))
        if estado == FILTRO_DISPONIBLES:
            conditions.append(TdrFirmado.estado == "CONFORME")
            conditions.append(TdrFirmado.anexos_confirmados == True)
            conditions.append(TdrFirmado.expediente_id.is_(None))
        elif estado:
            conditions.append(TdrFirmado.estado == estado)
        if tipo:
            conditions.append(TdrFirmado.tipo_documento == tipo)

        total_items = db.scalar(
            select(func.count(TdrFirmado.id)).where(*conditions)
        ) or 0
        total_pages = (total_items + BANDEJA_POR_PAGINA - 1) // BANDEJA_POR_PAGINA
        if total_pages and page > total_pages:
            page = total_pages

        # Primero los que esperan decisión del analista.
        orden_estado = case(
            (TdrFirmado.estado == "PENDIENTE_VERIFICACION", 0),
            (TdrFirmado.estado == "OBSERVADO", 1),
            (TdrFirmado.estado == flujos.PENDIENTE_FIRMA, 2),
            (TdrFirmado.estado == "CONFORME", 3),
            else_=9,
        )
        bandeja = db.scalars(
            base_query.where(*conditions)
            .order_by(orden_estado, TdrFirmado.id.desc())
            .offset((page - 1) * BANDEJA_POR_PAGINA)
            .limit(BANDEJA_POR_PAGINA)
        ).all()

        pagination = {
            "page": page,
            "per_page": BANDEJA_POR_PAGINA,
            "total_items": total_items,
            "total_pages": total_pages,
            "has_prev": page > 1,
            "has_next": page < total_pages,
            "prev_page": page - 1 if page > 1 else None,
            "next_page": page + 1 if page < total_pages else None,
        }

    # Verificación secuencial: a quién le toca cada pendiente y si es a mí.
    secuencia = flujos.pasos(db, "TDR")
    turnos = {}
    for t in list(bandeja) + list(mis_tdr):
        if t.estado == "PENDIENTE_VERIFICACION" and t.id not in turnos:
            progreso = flujos.progreso_tdr(t, secuencia)
            turnos[t.id] = {
                "mio": flujos.le_toca_verificar(t, usuario, secuencia),
                "persona": progreso["persona_actual"],
                "paso": progreso["paso_actual"],
                "total": progreso["total"],
            }

    ids_origen = {t.correccion_de_id for t in list(mis_tdr) + list(bandeja) if t.correccion_de_id}
    correcciones_origen = {t.id: t for t in mis_tdr_todos if t.id in ids_origen}
    faltantes = ids_origen - set(correcciones_origen)
    if faltantes:
        correcciones_origen.update({t.id: t for t in db.scalars(
            select(TdrFirmado).where(TdrFirmado.id.in_(faltantes))
        ).all()})
    from app.services import correccion_tdr_expediente
    codigos_visibles = {t.id: correccion_tdr_expediente.codigo_visible(db, t)
                       for t in list(mis_tdr) + list(bandeja) if t.correccion_de_id}

    por_firmar = fo.tdr_por_firmar(db, usuario)
    puede_cargar = permissions.puede_cargar_tdr(usuario)
    area_sugerida = None
    if puede_cargar:
        try:
            from app.integrations import graph_directory
            perfil = graph_directory.perfil_de(usuario.correo) or {}
            area_sugerida = areas.area_usuario(perfil.get("dni"))
            if not area_sugerida and perfil.get("departamento"):
                area_sugerida = areas.canonica(perfil["departamento"])
        except Exception:
            logger.warning("No se pudo sugerir el área para la carga de TDR/EETT.", exc_info=True)
    try:
        jefe_entra, jefe_sugerido = _jefe_entra(db, usuario, crear=True) if puede_cargar else (None, None)
        if jefe_sugerido and _jefe_valido(db, jefe_sugerido.id, usuario.id):
            db.commit()
        else:
            jefe_sugerido = None
    except Exception:
        db.rollback()
        logger.warning("No se pudo proponer el manager para la carga del documento.", exc_info=True)
        jefe_entra, jefe_sugerido = None, None
    from app.template_filters import estado_label, fecha

    ids_firma = {t.id for t in por_firmar}

    def _tarjeta_vue(t):
        turno = turnos.get(t.id) or {}
        origen = correcciones_origen.get(t.correccion_de_id) if t.correccion_de_id else None
        if t.estado == "CONFORME":
            situacion = ("En expediente", "info") if t.expediente_id else ("Conforme", "success")
        else:
            situacion = {
                "OBSERVADO": ("Observado", "danger"),
                "PENDIENTE_FIRMA": ("Pendiente de firma", "warning"),
                "PENDIENTE_VERIFICACION": ("En validación", "info"),
            }.get(t.estado, (estado_label(t.estado), ""))
        persona = turno.get("persona")
        persona_nombre = (persona.nombre_completo or persona.correo) if persona else ""
        siguiente = ""
        if t.estado == "OBSERVADO":
            siguiente = "Atienda la observación" if t.cargado_por_id == usuario.id else "En espera de la corrección del área usuaria"
        elif t.estado == "PENDIENTE_VERIFICACION":
            siguiente = "Es su turno de revisar" if turno.get("mio") else (f"En revisión por {persona_nombre}" if persona_nombre else "En revisión por el equipo responsable")
            if (turno.get("total") or 0) > 1:
                siguiente += f" · Revisión {turno['paso']} de {turno['total']}"
        elif t.estado == "PENDIENTE_FIRMA":
            siguiente = "Tiene una firma pendiente" if t.id in ids_firma else "En espera de completar las firmas"
        elif t.estado == "CONFORME" and not t.expediente_id:
            siguiente = "Disponible para crear el expediente" if t.anexos_confirmados else "Pendiente de confirmar documentos opcionales"
        elif t.expediente:
            siguiente = f"Vinculado al expediente {t.expediente.codigo}"
        opcionales_pendientes = t.estado == "CONFORME" and not t.expediente_id and not t.anexos_confirmados
        puede_confirmar_opcionales = opcionales_pendientes and t.cargado_por_id == usuario.id
        return {
            "id": t.id, "code": codigos_visibles.get(t.id, t.codigo), "type": t.tipo_documento,
            "version": t.version, "date": fecha(t.fecha_carga, ""), "title": t.denominacion,
            "area": t.area_usuaria or "", "author": t.especialista_firmante or "",
            "originId": origen.id if origen else None,
            "originLabel": ("Corrección en curso" if t.estado != "CONFORME" else "Versión corregida") if origen else "",
            "status": situacion[0], "statusClass": situacion[1], "next": siguiente,
            "optionalPending": opcionales_pendientes,
            "canConfirmOptional": puede_confirmar_opcionales,
            "caseId": t.expediente.id if t.expediente else None,
            "caseCode": t.expediente.codigo if t.expediente else "",
            "providersAttached": bool(t.proveedores_url_archivo), "extraAttached": bool(t.informe_url_archivo),
            "action": ("Firmar documento" if t.id in ids_firma else
                       "Validar documento" if turno.get("mio") else
                       "Atender observación" if t.estado == "OBSERVADO" and t.cargado_por_id == usuario.id else
                       "Confirmar documentos" if puede_confirmar_opcionales else ""),
            "actionUrl": (f"/tdr-eett/{t.id}/documentos-posteriores" if puede_confirmar_opcionales else
                          f"/tdr-eett/{t.id}" + ("#firma-tdr" if t.id in ids_firma else "")),
        }

    vue_listas = {"firmar": [_tarjeta_vue(t) for t in por_firmar],
                  "bandeja": [_tarjeta_vue(t) for t in bandeja],
                  "mis": [_tarjeta_vue(t) for t in mis_tdr]}
    jefes = _jefes_posibles(db, usuario.id)
    previo = request.session.pop(_FORM_PREVIO_KEY, None) or {}
    tipos_carga = _tipos_tdr(db, solo_activos=True)
    if upload_only and not puede_cargar:
        return RedirectResponse(url="/tdr-eett", status_code=303)
    vue_state = {
        "uploadOnly": upload_only, "lists": vue_listas, "canUpload": puede_cargar, "showQueue": ve_bandeja,
        "isReviewer": bool(roles & set(ROLES_VALIDAN)),
        "summary": resumen, "filters": {"q": q, "estado": estado, "tipo": tipo},
        "pagination": pagination, "types": list(tipos.keys()),
        "uploadTypes": [{"code": t.codigo, "name": t.nombre, "appliesTo": t.aplica_a or ""} for t in tipos_carga],
        "areas": areas.opciones(), "suggestedArea": area_sugerida or "",
        "supervisors": [{"id": jefe.id, "name": jefe.nombre_completo or jefe.correo,
                         "email": jefe.correo} for jefe in jefes],
        "suggestedSupervisorId": jefe_sugerido.id if jefe_sugerido else None,
        "author": usuario.nombre_completo or usuario.correo,
        "previous": previo, "maxPdfMb": settings.max_pdf_mb,
    }
    return templates.TemplateResponse(
        "tdr_eett.html",
        ctx(
            request,
            "tdr_eett",
            vue_state=vue_state,
        ),
    )




@router.post("/tdr-eett/subir")
def subir(
    request: Request,
    db: Session = Depends(get_db),
    tipo_documento: str = Form(""),
    denominacion: str = Form(...),
    area_usuaria: Optional[str] = Form(None),
    jefe_area_id: Optional[str] = Form(None),
    file: UploadFile = File(...),
    proveedores: Optional[UploadFile] = File(None),
    informe: Optional[UploadFile] = File(None),
):
    usuario = permissions.require_login(request, db)
    if not permissions.puede_cargar_tdr(usuario):
        raise HTTPException(
            status_code=403,
            detail=(
                "Su perfil actual no permite cargar TDR/EETT "
                "sin firmar. Los registra el área usuaria que genera el requerimiento."
            ),
        )

    tipo = tipo_documento.strip().upper()
    denominacion = denominacion.strip()
    valores = {
        "tipo_documento": tipo,
        "denominacion": denominacion,
        "area_usuaria": area_usuaria,
        "jefe_area_id": jefe_area_id,
    }
    if tipo not in {t.codigo for t in _tipos_tdr(db, solo_activos=True)}:
        return _rechazar_carga(request, "Indique si el documento es un TDR o unas EETT.", valores, "tipo_documento")
    if not denominacion:
        return _rechazar_carga(request, "La denominación de la contratación es obligatoria.", valores, "denominacion")
    # El área se elige del catálogo vigente de Spring y se guarda con
    # el nombre mostrado, para que la bandeja de requerimientos la reconozca.
    area_oficial = areas.canonica(area_usuaria)
    if area_oficial is None:
        return _rechazar_carga(request, "Seleccione el área usuaria de la lista.", valores, "area_usuaria")
    seleccionado = (jefe_area_id or "").strip()
    if seleccionado:
        jefe = _jefe_valido(db, int(seleccionado) if seleccionado.isdigit() else None, usuario.id)
    else:
        _, jefe = _jefe_entra(db, usuario, crear=True)
        jefe = _jefe_valido(db, jefe.id, usuario.id) if jefe else None
    ruta_firma = fo.plantilla_firma(db, "TDR")
    roles_firma = {rol for _, rol, _, _ in ruta_firma}
    if fo.FIRMA_JEFE_AREA in roles_firma and jefe is None:
        return _rechazar_carga(
            request,
            "Seleccione al jefe del área usuaria: firma el documento después de usted, cuando esté validado.",
            valores,
            "jefe_area_id",
        )
    if any(rol == fo.FIRMA_GERENTE_AREA or (paso == 3 and rol == permissions.GERENTE) for paso, rol, _, _ in ruta_firma):
        gerente, aviso_gerente = gerente_tdr.resolver(db, usuario)
        if gerente is None:
            return _rechazar_carga(request, aviso_gerente, valores, "jefe_area_id")
    # Los PDF subidos usan la misma ruta por roles que los documentos elaborados.
    # Sin pasos, la ficha anuncia un revisor pero no habilita su decisión.
    if not flujos.ruta_revision(db, tipo):
        return _rechazar_carga(
            request,
            f"Administración no configuró una ruta de revisión para {tipo}.",
            valores,
            "tipo_documento",
        )

    try:
        analisis = _validar_firma(file)
    except ValueError as error:
        return _rechazar_carga(request, str(error), valores, "file")

    codigo = _next_codigo(db, tipo)
    fecha_creacion = datetime.now()
    try:
        ruta, sha, tamano = _guardar_archivo(file, codigo, 1, fecha_creacion)
    except ValueError as error:
        return _rechazar_carga(request, str(error), valores, "file")

    tdr = TdrFirmado(
        codigo=codigo,
        fecha_creacion=fecha_creacion,
        tipo_documento=tipo,
        denominacion=denominacion,
        area_usuaria=area_oficial,
        # Lo elaboró quien lo sube (firma el paso 1).
        especialista_firmante=usuario.nombre_completo or usuario.correo,
        estado="PENDIENTE_VERIFICACION",
        version=1,
        nombre_archivo=file.filename,
        url_archivo=ruta,
        hash_sha256=sha,
        tamano_bytes=tamano,
        firma_estado=analisis["estado"],
        firma_analisis=json.dumps(analisis, ensure_ascii=False),
        cargado_por_id=usuario.id,
        jefe_area_id=jefe.id if jefe else None,
    )
    db.add(tdr)
    db.flush()
    from app.services import documentos_tecnicos as dt
    dt.preparar_pasos(db, tdr, {})
    db.add(
        TdrFirmadoRevision(
            tdr_id=tdr.id,
            version=1,
            accion="CARGA",
            comentario=_texto_firma(analisis),
            nombre_archivo=file.filename,
            url_archivo=ruta,
            hash_sha256=sha,
            usuario_id=usuario.id,
        )
    )
    detalle_jefe = "Jefe del área que firma asignado. " if fo.FIRMA_JEFE_AREA in roles_firma else ""
    _auditar(
        request, db, usuario, tdr,
        "TDR_FIRMADO_CARGADO",
        f"{codigo} ({tipo}) cargado para validación: {denominacion} — {file.filename}. "
        f"{_texto_firma(analisis)} {detalle_jefe}"
        "La propuesta de proveedores se registrará después de la aprobación del TDR/EETT.",
    )
    db.commit()

    if _avisar_analistas(db, tdr, nueva_version=False):
        flash(
            request,
            f"{codigo} registrado. Queda pendiente de validación; se avisó por correo a "
            "quien le toca revisarlo. Cuando esté validado sin observaciones, lo firmarán "
            "usted y su jefe en el aplicativo.",
        )
    else:
        flash(
            request,
            f"{codigo} registrado y pendiente de validación. No se pudo avisar por "
            "correo a quien le toca revisarlo: lo verá en su bandeja.",
            "info",
        )
    return RedirectResponse(url=f"/tdr-eett/{tdr.id}", status_code=303)




@router.post("/tdr-eett/validar-firma")
def validar_archivo(
    request: Request,
    db: Session = Depends(get_db),
    campo: str = Form("file"),
    file: UploadFile = File(...),
):
    """Validación previa de un archivo del formulario de carga, al elegirlo:
    el TDR/EETT con las mismas reglas de la carga (PDF, tamaño y firma
    digital, `_validar_firma`) y los anexos solo como PDF y tamaño
    (`_revisar_pdf`). No guarda nada. Responde JSON para que la pantalla
    avise junto al campo antes de enviar, sin perder los demás archivos.
    """
    try:
        usuario = permissions.require_login(request, db)
    except HTTPException as error:
        return JSONResponse({"ok": False, "mensaje": error.detail}, status_code=error.status_code)
    if not permissions.puede_cargar_tdr(usuario):
        return JSONResponse(
            {"ok": False, "mensaje": "Su rol no permite cargar TDR/EETT sin firmar."},
            status_code=403,
        )

    try:
        if campo == "file":
            _validar_firma(file)
            return JSONResponse({"ok": True, "mensaje": "PDF válido, sin firmar: se firma en el "
                                                        "aplicativo cuando esté validado."})
        _revisar_pdf(file)
    except ValueError as error:
        return JSONResponse({"ok": False, "mensaje": str(error)})
    return JSONResponse({"ok": True, "mensaje": "PDF válido."})


# ============================================================
# DETALLE, ARCHIVO, VERIFICACIÓN Y NUEVA VERSIÓN
# ============================================================

_FORMATOS_FECHA_FIRMA = (
    "%d/%m/%Y %H:%M:%S%z", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y",
    "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M:%S%z", "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M:%S", "%Y-%m-%d",
)


def _fecha_legible(valor, solo_fecha: bool = False):
    """Convierte las fechas de texto del análisis de firma (p. ej.
    "08/10/2026 10:22:33+0000" o ISO) a "dd/mm/aaaa hh:mm" en hora local.
    Si no se reconoce el formato, devuelve el texto tal cual."""
    if not isinstance(valor, str) or not valor.strip():
        return valor
    texto = valor.strip()
    fecha = None
    for formato in _FORMATOS_FECHA_FIRMA:
        try:
            fecha = datetime.strptime(texto, formato)
            break
        except ValueError:
            continue
    if fecha is None:
        try:
            fecha = datetime.fromisoformat(texto.replace("Z", "+00:00"))
        except ValueError:
            return valor
    if fecha.tzinfo is not None:
        # Hora del servidor (Perú), sin el desfase "+0000".
        fecha = fecha.astimezone().replace(tzinfo=None)
    return fecha.strftime("%d/%m/%Y" if solo_fecha else "%d/%m/%Y %H:%M")


def _fechas_legibles(firma: dict) -> None:
    """Formatea en el sitio las fechas del análisis de firma para mostrarlas."""
    firma["fecha_validacion"] = _fecha_legible(firma.get("fecha_validacion"))
    for item in firma.get("firmas") or []:
        if not isinstance(item, dict):
            continue
        item["fecha"] = _fecha_legible(item.get("fecha"))
        item["sello_tiempo"] = _fecha_legible(item.get("sello_tiempo"))
        vigencia = item.get("vigencia")
        if isinstance(vigencia, str) and " – " in vigencia:
            item["vigencia"] = " – ".join(
                _fecha_legible(parte, solo_fecha=True) for parte in vigencia.split(" – ")
            )

def _requerimientos_candidatos(
    db: Session, tdr: TdrFirmado, usuario: Usuario
) -> tuple[Optional[list[dict]], Optional[str]]:
    """Requerimientos aprobados en el ERP, sin expediente, que podrían
    corresponder a un TDR/EETT conforme (del más parecido al menos), para
    generar el expediente desde su detalle. (None, None) si no aplica;
    (None, mensaje) si el ERP no respondió."""
    if tdr.estado != "CONFORME" or not tdr.anexos_confirmados or tdr.expediente_id is not None or not settings.erp_enabled:
        return None, None
    if not (permissions.get_role_codes(usuario) & {permissions.ANALISTA, permissions.ADMIN}):
        return None, None
    from app.integrations.erp import get_approved_requirements

    try:
        reqs = get_approved_requirements(limit=1000, estados=["AP"])
    except Exception:  # noqa: BLE001 - la página se muestra igual, con un aviso
        logger.exception("No se pudieron consultar los requerimientos del ERP para %s", tdr.codigo)
        return None, "No se pudieron consultar los requerimientos del ERP Spring en este momento."
    _marcar_expedientes_de_requerimientos(db, usuario, reqs)
    libres = [r for r in reqs if not r.get("expediente_id")]
    candidatos = []
    for req, puntos in emparejar_tdr.candidatos(tdr, libres)[:1]:
        candidatos.append({
            "numero": req.get("numero"),
            "compania": req.get("compania"),
            "objeto": emparejar_tdr.objeto_req(req) or "Requerimiento sin descripción",
            "area": emparejar_tdr.area_req(req) or "Área no identificada",
            "fecha": req.get("fecha_aprobacion"),
            "monto": req.get("monto"),
            "moneda": req.get("moneda_codigo") or req.get("moneda") or "LO",
            "tipo_esperado": req.get("tipo_documento_tecnico"),
            "puntaje": puntos,
            "diferencias": emparejar_tdr.diferencias(tdr, req),
            "sugerido": True,
        })
    # Solo uno destacado como "Sugerido": el primero, y si supera al
    # segundo con claridad (mismo criterio que en Requerimientos).
    for i, c in enumerate(candidatos):
        c["sugerido"] = (
            i == 0 and c["sugerido"]
            and (len(candidatos) == 1
                 or c["puntaje"] - candidatos[1]["puntaje"] >= emparejar_tdr.MARGEN_SUGERIDO)
        )
    return candidatos, None




@router.get("/tdr-eett/{tid}", response_class=HTMLResponse)
def detalle(tid: int, request: Request, db: Session = Depends(get_db)):
    if not isinstance(request.session.get("user"), dict):
        return RedirectResponse(url="/login", status_code=303)
    usuario = permissions.require_login(request, db)
    tdr = _cargar_tdr(db, tid, usuario)
    if _es_documento_estructurado(tdr):
        return RedirectResponse(f"/documentos-tecnicos/{tid}", status_code=303)
    from app.services import correccion_tdr_expediente
    codigo_visible = correccion_tdr_expediente.codigo_visible(db, tdr)
    version_visible = correccion_tdr_expediente.version_visible(db, tdr)
    roles = permissions.get_role_codes(usuario)

    secuencia = flujos.pasos(db, "TDR")
    puede_verificar = flujos.le_toca_verificar(tdr, usuario, secuencia)
    progreso = flujos.progreso_tdr(tdr, secuencia)
    puede_subir_version = tdr.estado == "OBSERVADO" and (
        tdr.cargado_por_id == usuario.id or permissions.ADMIN in roles
    )
    puede_revalidar = bool(roles & {permissions.ANALISTA, permissions.ADMIN})

    try:
        firma = json.loads(tdr.firma_analisis) if tdr.firma_analisis else None
    except ValueError:
        firma = None
    if isinstance(firma, dict):
        _fechas_legibles(firma)

    candidatos, candidatos_error = _requerimientos_candidatos(db, tdr, usuario)

    puede_desvincular = False
    if permissions.ADMIN in roles and tdr.expediente_id:
        from app.routes.admin import puede_desvincular_tdr
        puede_desvincular = puede_desvincular_tdr(db, tdr)

    firma_pasos = fo.pasos_tdr(db, tdr.id) if tdr.estado in (flujos.PENDIENTE_FIRMA, "CONFORME") else []
    firma_actual = fo.paso_actual(firma_pasos) if tdr.estado == flujos.PENDIENTE_FIRMA else None
    gerente_firmante, gerente_aviso = gerente_tdr.resolver(db, tdr.cargado_por) if any(p.rol == fo.FIRMA_GERENTE_AREA or (p.paso == 3 and p.rol == permissions.GERENTE) for p in firma_pasos) else (None, "")

    return templates.TemplateResponse(
        "tdr_firmado_detalle.html",
        ctx(
            request,
            "tdr_eett",
            tdr=tdr,
            codigo_visible=codigo_visible,
            version_visible=version_visible,
            firma=firma,
            firma_etiquetas=firma_digital.ETIQUETAS,
            puede_verificar=puede_verificar,
            progreso=progreso,
            puede_subir_version=puede_subir_version,
            puede_revalidar=puede_revalidar,
            puede_revisar_ia=(tdr.cargado_por_id == usuario.id or permissions.ADMIN in roles
                             or flujos.le_toca_verificar(tdr, usuario, secuencia)),
            ia_disponible=settings.groq_enabled,
            puede_editar_anexos=_puede_editar_anexos(tdr, usuario),
            puede_registrar_posteriores=(tdr.estado == "CONFORME"
                and not (tdr.anexos_confirmados or tdr.proveedores_firmado)
                and (tdr.expediente_id is None or (tdr.expediente and tdr.expediente.estado == "PENDIENTE_ENVIO_APROBACION"))
                and tdr.cargado_por_id == usuario.id),
            puede_vincular=bool(roles & {permissions.ANALISTA, permissions.ADMIN}),
            puede_desvincular=puede_desvincular,
            puede_firmar_proveedores=bool(tdr.estado == "CONFORME" and tdr.proveedores_url_archivo and not tdr.proveedores_firmado and not tdr.expediente_id and tdr.cargado_por_id == usuario.id),
            firma_pasos=firma_pasos,
            gerente_firmante=gerente_firmante,
            gerente_aviso=gerente_aviso,
            firma_actual=firma_actual,
            firma_etiquetas_tdr={p.paso: fo.rol_sello(p) for p in firma_pasos},
            puede_firmar_tdr=fo.puede_firmar(usuario, None, firma_actual),
            firma_metodos=fo.metodos_disponibles(),
            refirma_script=settings.refirma_script_url,
            puede_cambiar_jefe=_puede_cambiar_jefe(tdr, usuario, firma_pasos),
            jefes=_jefes_posibles(db, tdr.cargado_por_id),
            # Cambiar los anexos ahora anularía conformidades: se avisa antes.
            anexos_reinician=_conformidades_vigentes(tdr, progreso) > 0,
            respuesta_area=_respuesta_area(tdr),
            candidatos=candidatos,
            candidatos_error=candidatos_error,
            separar_comentario=_separar_comentario,
            respuesta_max=RESPUESTA_MAX,
            max_pdf_mb=settings.max_pdf_mb,
            tipos=_nombres_tipos_tdr(db),
            estados=ESTADOS,
        ),
    )




@router.post("/tdr-eett/{tid}/revalidar-firma")
def revalidar_firma(tid: int, request: Request, db: Session = Depends(get_db)):
    """Vuelve a validar la firma del PDF vigente (p. ej. tras habilitar el
    validador Firma Perú, para obtener el resultado oficial)."""
    usuario = permissions.require_roles(request, db, permissions.ANALISTA, permissions.ADMIN)
    tdr = _cargar_tdr(db, tid, usuario)

    ruta = Path(tdr.url_archivo)
    if not ruta.exists():
        flash(request, "No se encontró el archivo PDF para revalidar.", "warning")
        return RedirectResponse(url=f"/tdr-eett/{tid}", status_code=303)

    analisis = firma_digital.validar_pdf(ruta.read_bytes(), tdr.nombre_archivo)
    tdr.firma_estado = analisis["estado"]
    tdr.firma_analisis = json.dumps(analisis, ensure_ascii=False)
    _auditar(
        request, db, usuario, tdr,
        "TDR_FIRMADO_FIRMA_REVALIDADA",
        f"{tdr.codigo} v{tdr.version}: firma digital revalidada ({analisis['fuente']}): "
        f"{analisis['etiqueta']} ({_firmantes(analisis)}).",
    )
    db.commit()

    nivel = "warning" if analisis["estado"] in {"NO_VALIDA", "SIN_FIRMA", "NO_VERIFICABLE"} else "success"
    flash(request, f"Firma revalidada: {analisis['etiqueta']}. {analisis['resumen']}", nivel)
    return RedirectResponse(url=f"/tdr-eett/{tid}", status_code=303)




@router.get("/tdr-eett/{tid}/archivo")
def archivo(
    tid: int,
    request: Request,
    db: Session = Depends(get_db),
    rev: Optional[int] = None,
):
    """Muestra el PDF vigente o, con `rev`, el de una versión anterior."""
    usuario = permissions.require_login(request, db)
    tdr = _cargar_tdr(db, tid, usuario)

    ruta_archivo = tdr.url_archivo
    nombre = tdr.nombre_archivo
    if rev is not None:
        revision = next((r for r in tdr.revisiones if r.id == rev and r.url_archivo), None)
        if revision is None:
            raise HTTPException(status_code=404, detail="Versión no encontrada.")
        ruta_archivo, nombre = revision.url_archivo, revision.nombre_archivo or nombre

    ruta = Path(ruta_archivo)
    if not ruta_archivo or not ruta.is_file():
        raise HTTPException(status_code=404, detail="Archivo no encontrado.")

    return FileResponse(
        ruta,
        media_type="application/pdf",
        filename=Path(nombre).name,
        content_disposition_type="inline",
    )


async def _revision_previa_en_segundo_plano(auditoria_id: int, ruta: str, tipo: str) -> None:
    try:
        await revision_documento_ia.ejecutar(auditoria_id, ruta, tipo)
    finally:
        Path(ruta).unlink(missing_ok=True)


async def _revision_borrador_en_segundo_plano(auditoria_id: int, datos: dict, codigo: str, version: int, tipo: str) -> None:
    """Genera el PDF temporal fuera de la solicitud y luego analiza el borrador."""
    ruta = None
    try:
        from app.services import plantillas_tecnicas as pt
        pdf = await anyio.to_thread.run_sync(lambda: pt.pdf_desde_docx(pt.generar_docx(datos), codigo, version))
        with tempfile.NamedTemporaryFile(prefix="revision_borrador_tdr_", suffix=".pdf", delete=False) as archivo:
            archivo.write(pdf)
            ruta = Path(archivo.name)
        await revision_documento_ia.ejecutar(auditoria_id, str(ruta), tipo)
    except Exception:
        logger.exception("No se pudo preparar el borrador para su revisión con IA")
        from app.db import Session as DbSession
        with DbSession() as db:
            fila = db.get(Auditoria, auditoria_id)
            if fila:
                detalle = json.loads(fila.detalle or "{}")
                detalle.update(estado="ERROR", error="No se pudo preparar el PDF del borrador. Revise sus datos y vuelva a intentarlo.")
                fila.detalle = json.dumps(detalle, ensure_ascii=False)
                db.commit()
    finally:
        if ruta:
            ruta.unlink(missing_ok=True)


@router.post("/tdr-eett/revision-ia-previa")
def iniciar_revision_previa(
    request: Request, background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    tipo_documento: str = Form("TDR"),
    file: UploadFile = File(...),
):
    usuario = permissions.require_login(request, db)
    if not permissions.puede_cargar_tdr(usuario):
        raise HTTPException(status_code=403, detail="No tiene permiso para revisar este documento.")
    if not settings.groq_enabled:
        return JSONResponse({"error": "La revisión con IA no está disponible en este momento."}, status_code=503)
    tipo = tipo_documento.strip().upper()
    if tipo not in {t.codigo for t in _tipos_tdr(db, solo_activos=True)}:
        return JSONResponse({"error": "Seleccione TDR o EETT antes de revisar."}, status_code=400)
    try:
        raw = _revisar_pdf(file)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    token = secrets.token_urlsafe(24)
    with tempfile.NamedTemporaryFile(prefix="revision_tdr_", suffix=".pdf", delete=False) as temporal:
        temporal.write(raw)
        ruta = temporal.name
    try:
        fila = Auditoria(
            usuario_id=usuario.id, usuario_correo=usuario.correo,
            evento="REVISION_PREVIA_TDR_IA", entidad="REVISION_PREVIA_TDR", entidad_id=token,
            resultado="EXITOSO", detalle=json.dumps({
                "estado": "EN_CURSO", "archivo_nombre": Path(file.filename or "documento.pdf").name,
                "hash": hashlib.sha256(raw).hexdigest(), "tipo": tipo,
                "bloques_revisados": 0, "total_bloques": 0, "hallazgos": [],
            }, ensure_ascii=False),
            direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
        )
        db.add(fila)
        db.commit()
        db.refresh(fila)
    except Exception:
        Path(ruta).unlink(missing_ok=True)
        raise
    background_tasks.add_task(_revision_previa_en_segundo_plano, fila.id, ruta, tipo)
    return JSONResponse({"token": token, "estado": "EN_CURSO"}, status_code=202)


@router.get("/tdr-eett/revision-ia-previa/ultima")
def ultima_revision_previa(request: Request, db: Session = Depends(get_db)):
    usuario = permissions.require_login(request, db)
    fila = db.scalars(select(Auditoria).where(
        Auditoria.evento == "REVISION_PREVIA_TDR_IA",
        Auditoria.usuario_id == usuario.id,
    ).order_by(Auditoria.id.desc()).limit(1)).first()
    if fila is None:
        return JSONResponse({"estado": "SIN_REVISION"})
    datos = json.loads(fila.detalle or "{}")
    if datos.get("estado") == "EN_CURSO" and (datetime.now() - fila.fecha_evento).total_seconds() >= 1800:
        return JSONResponse({"estado": "ERROR", "error": "La revisión se interrumpió. Puede iniciarla de nuevo."})
    return JSONResponse({"token": fila.entidad_id, "estado": datos.get("estado", fila.resultado), **datos})


@router.get("/tdr-eett/revision-ia-previa/{token}")
def estado_revision_previa(token: str, request: Request, db: Session = Depends(get_db)):
    usuario = permissions.require_login(request, db)
    fila = db.scalars(select(Auditoria).where(
        Auditoria.evento == "REVISION_PREVIA_TDR_IA",
        Auditoria.entidad_id == token,
        Auditoria.usuario_id == usuario.id,
    ).limit(1)).first()
    if fila is None:
        raise HTTPException(status_code=404, detail="Revisión no encontrada.")
    datos = json.loads(fila.detalle or "{}")
    if datos.get("estado") == "EN_CURSO" and (datetime.now() - fila.fecha_evento).total_seconds() >= 1800:
        return JSONResponse({"estado": "ERROR", "error": "La revisión se interrumpió. Puede iniciarla de nuevo."})
    return JSONResponse({"estado": datos.get("estado", fila.resultado), **datos})


@router.post("/tdr-eett/{tid}/revision-ia")
def iniciar_revision_integral(
    tid: int, request: Request, background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    usuario = permissions.require_login(request, db)
    tdr = _cargar_tdr(db, tid, usuario)
    from app.services import documentos_tecnicos as dt
    puede_revisar_documento = dt.puede_revisar(tdr, usuario) if _es_documento_estructurado(tdr) else flujos.le_toca_verificar(tdr, usuario, flujos.pasos(db, "TDR"))
    if tdr.cargado_por_id != usuario.id and permissions.ADMIN not in permissions.get_role_codes(usuario) and not puede_revisar_documento:
        raise HTTPException(status_code=403, detail="Solo el elaborador o el revisor de turno puede iniciar esta revisión.")
    if not settings.groq_enabled:
        return JSONResponse({"error": "La revisión con IA no está disponible en este momento."}, status_code=503)
    ruta = Path(tdr.url_archivo or "") if tdr.url_archivo else None
    datos_borrador = None
    if tdr.estado in ("BORRADOR", "OBSERVADO"):
        from app.services import documentos_tecnicos as dt
        datos_borrador = dt.cargar(tdr.datos_json)
        hash_documento = hashlib.sha256(tdr.datos_json.encode("utf-8")).hexdigest()
    elif ruta is not None and ruta.is_file():
        hash_documento = tdr.hash_sha256 or hashlib.sha256(ruta.read_bytes()).hexdigest()
    else:
        return JSONResponse({"error": "No se encontró el PDF vigente."}, status_code=404)
    anterior = db.scalars(select(Auditoria).where(
        Auditoria.evento == revision_documento_ia.EVENTO,
        Auditoria.entidad == "TDR_FIRMADO",
        Auditoria.entidad_id == str(tid),
    ).order_by(Auditoria.id.desc()).limit(1)).first()
    if anterior and json.loads(anterior.detalle or "{}").get("estado") == "EN_CURSO" and (datetime.now() - anterior.fecha_evento).total_seconds() < 1800:
        return JSONResponse({"error": "Ya hay una revisión en curso para este documento."}, status_code=409)
    fila = Auditoria(
        usuario_id=usuario.id, usuario_correo=usuario.correo,
        evento=revision_documento_ia.EVENTO, entidad="TDR_FIRMADO", entidad_id=str(tid),
        resultado="EXITOSO", detalle=json.dumps({
            "estado": "EN_CURSO",
            "version": tdr.version, "edicion": tdr.edicion,
            "hash": hash_documento, "tipo": tdr.tipo_documento,
            "bloques_revisados": 0, "total_bloques": 0, "hallazgos": [],
        }, ensure_ascii=False),
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    db.add(fila)
    db.commit()
    db.refresh(fila)
    if datos_borrador is not None:
        background_tasks.add_task(_revision_borrador_en_segundo_plano, fila.id, datos_borrador, tdr.codigo, tdr.version, tdr.tipo_documento)
    else:
        background_tasks.add_task(revision_documento_ia.ejecutar, fila.id, str(ruta), tdr.tipo_documento)
    return JSONResponse({"id": fila.id, "estado": "EN_CURSO"}, status_code=202)


@router.get("/tdr-eett/{tid}/revision-ia")
def estado_revision_integral(tid: int, request: Request, db: Session = Depends(get_db)):
    usuario = permissions.require_login(request, db)
    tdr = _cargar_tdr(db, tid, usuario)
    fila = db.scalars(select(Auditoria).where(
        Auditoria.evento == revision_documento_ia.EVENTO,
        Auditoria.entidad == "TDR_FIRMADO",
        Auditoria.entidad_id == str(tid),
    ).order_by(Auditoria.id.desc()).limit(1)).first()
    if fila is None:
        return JSONResponse({"estado": "SIN_REVISION"})
    datos = json.loads(fila.detalle or "{}")
    if tdr.estado in ("BORRADOR", "OBSERVADO"):
        hash_actual = hashlib.sha256(tdr.datos_json.encode("utf-8")).hexdigest()
    else:
        hash_actual = tdr.hash_sha256
    version_actual = datos.get("version") == tdr.version and bool(hash_actual) and datos.get("hash") == hash_actual
    if not version_actual:
        return JSONResponse({"estado": "SIN_REVISION"})
    if datos.get("estado") == "EN_CURSO" and (datetime.now() - fila.fecha_evento).total_seconds() >= 1800:
        return JSONResponse({"estado": "ERROR", "error": "La tarea se interrumpió antes de terminar. Inicie una nueva revisión."})
    return JSONResponse({"id": fila.id, "estado": datos.get("estado", fila.resultado),
                         **datos, "version_actual": version_actual,
                         "evaluado_por": fila.usuario_correo})




@router.post("/tdr-eett/{tid}/verificar")
def verificar(
    tid: int,
    request: Request,
    db: Session = Depends(get_db),
    decision: str = Form(...),
    observacion: Optional[str] = Form(None),
):
    usuario = permissions.require_login(request, db)
    tdr = _cargar_tdr(db, tid, usuario)
    if _es_documento_estructurado(tdr):
        raise HTTPException(status_code=409, detail="Edite o revise este TDR/EETT desde su formulario estructurado.")

    if tdr.estado != "PENDIENTE_VERIFICACION":
        # Idempotente: un doble envío o una segunda pestaña no cambia nada.
        quien = (
            (tdr.verificado_por.nombre_completo or tdr.verificado_por.correo)
            if tdr.verificado_por else None
        )
        cuando = tdr.fecha_verificacion.strftime("%d/%m/%Y %H:%M") if tdr.fecha_verificacion else None
        detalle = " ".join(filter(None, [
            f"por {quien}" if quien else None,
            f"el {cuando}" if cuando else None,
        ]))
        flash(
            request,
            f"{tdr.codigo} ya fue validado{(' ' + detalle) if detalle else ''}: está "
            f"{ESTADOS.get(tdr.estado, tdr.estado)}. No se registró ningún cambio.",
            "info",
        )
        return RedirectResponse(url=f"/tdr-eett/{tid}", status_code=303)

    decision = decision.strip().upper()
    observacion = (observacion or "").strip()
    if decision not in {"CONFORME", "OBSERVADO"}:
        raise HTTPException(status_code=400, detail="Decisión no válida.")
    if decision == "OBSERVADO" and not observacion:
        flash(request, "Indique qué debe corregir el área para poder observar el documento.", "warning")
        return RedirectResponse(url=f"/tdr-eett/{tid}", status_code=303)

    # Verificación secuencial (Administración > Flujos de aprobación): solo
    # decide la persona del paso en curso.
    secuencia = flujos.pasos(db, "TDR")
    if not flujos.le_toca_verificar(tdr, usuario, secuencia):
        actual = flujos.persona_actual_tdr(tdr, secuencia)
        flash(
            request,
            f"No le corresponde verificar {tdr.codigo} en este momento"
            + (f": el paso en curso es de {actual.nombre_completo or actual.correo}." if actual else "."),
            "warning",
        )
        return RedirectResponse(url=f"/tdr-eett/{tid}", status_code=303)
    progreso = flujos.progreso_tdr(tdr, secuencia)
    paso_txt = f" (paso {progreso['paso_actual']} de {progreso['total']})" if progreso["secuencial"] else ""

    # Un PDF cargado antes de existir el editor estructurado puede tener una
    # ruta moderna por roles si Administración cambió el flujo mientras el
    # documento seguía en revisión. Registre la decisión en ese paso para que
    # el contador y el avance utilicen una sola fuente de verdad.
    paso_ruta = None
    if any(p.version == tdr.version for p in tdr.revision_pasos):
        from app.services import documentos_tecnicos as dt
        paso_ruta = dt.actual(tdr)
        if paso_ruta is None:
            raise HTTPException(status_code=409, detail="La ruta de revisión ya no tiene un paso pendiente.")
        paso_ruta.estado = decision
        paso_ruta.usuario_id = usuario.id
        paso_ruta.fecha = datetime.now()
        paso_ruta.observacion = observacion or None

    # La revisión se agrega a la colección y se envía a la BD (flush) para
    # que tenga id: `progreso_tdr` solo cuenta conformidades con id posterior
    # a la última revisión ANEXOS_ACTUALIZADOS.
    tdr.revisiones.append(
        TdrFirmadoRevision(
            tdr_id=tdr.id,
            version=tdr.version,
            accion=decision,
            comentario=((observacion or "") + paso_txt).strip() or None,
            usuario_id=usuario.id,
        )
    )
    db.flush()
    # ¿Es la última conformidad? Se recalcula con la conformidad recién
    # registrada en lugar de comparar `paso_actual == total`: si el flujo
    # cambió (se quitó o reordenó a alguien que ya aprobó), el paso en curso
    # puede no ser el último aunque ya no quede nadie pendiente.
    ultimo_paso = flujos.verificacion_completa(tdr, secuencia)
    # Un paso intermedio conforme no cambia el estado: pasa al siguiente. La
    # última conformidad no lo deja CONFORME: pasa a la firma del área
    # usuaria y su jefe (CONFORME llega con la última firma).
    intermedio = decision == "CONFORME" and not ultimo_paso
    if decision == "CONFORME" and not intermedio:
        flujos.pasar_a_firma(db, tdr, usuario.id)
    elif not intermedio:
        tdr.estado = decision
        tdr.verificado_por_id = usuario.id
        tdr.fecha_verificacion = datetime.now()
        tdr.observacion_verificacion = observacion or None
    _auditar(
        request, db, usuario, tdr,
        f"TDR_FIRMADO_{decision}",
        f"{tdr.codigo} v{tdr.version} marcado {decision}{paso_txt}."
        + (" Validación completa: pasa a firma del área usuaria y su jefe."
           if decision == "CONFORME" and not intermedio else "")
        + (f" Observación: {observacion}" if observacion else ""),
    )
    db.commit()

    if intermedio:
        db.refresh(tdr)
        siguiente = flujos.persona_actual_tdr(tdr, secuencia)
        avisado = _avisar_analistas(db, tdr, nueva_version=False)
        nombre = (siguiente.nombre_completo or siguiente.correo) if siguiente else "el siguiente verificador"
        flash(
            request,
            f"Conformidad registrada{paso_txt}. Ahora le toca a {nombre}"
            + (", a quien se avisó por correo." if avisado else "; no se pudo avisar por correo."),
            "success" if avisado else "warning",
        )
        return RedirectResponse(url=f"/tdr-eett/{tid}", status_code=303)

    db.refresh(tdr)
    avisado = _avisar_verificacion(db, tdr, observacion)
    aviso = (
        " Se avisó por correo a quien lo cargó." if avisado
        else " No se pudo avisar por correo a quien lo cargó; comuníqueselo por otro medio."
    )
    if decision == "CONFORME":
        flash(
            request,
            f"{tdr.codigo} validado sin observaciones{paso_txt}. Pasa a la firma del área usuaria "
            "y de su jefe en el aplicativo." + aviso,
            "success" if avisado else "warning",
        )
    else:
        flash(
            request,
            f"{tdr.codigo} observado. El área deberá subir una versión corregida." + aviso,
            "warning",
        )
    return RedirectResponse(url=f"/tdr-eett/{tid}", status_code=303)


# Respuesta del área a la observación: va al inicio del comentario de la
# revisión NUEVA_VERSION, antes de la línea "Firma digital: …".
RESPUESTA_PREFIJO = "Respuesta del área: "
RESPUESTA_MAX = 2000


def _separar_comentario(comentario: Optional[str]) -> tuple[str, str]:
    """(texto para el usuario, detalle técnico de la firma) de un comentario
    del historial; el detalle empieza en la línea "Firma digital:"."""
    # Los comentarios antiguos de anexos usaban una flecha.
    texto = (comentario or "").strip().replace(" → ", " reemplazado por ")
    if texto.startswith("Firma digital:"):
        return "", texto
    antes, sep, despues = texto.partition("\nFirma digital:")
    return antes.strip(), (("Firma digital:" + despues).strip() if sep else "")


def _respuesta_area(tdr: TdrFirmado) -> Optional[dict]:
    """Observación del analista y respuesta del área de la versión vigente,
    para mostrarlas juntas a quien verifica la versión corregida."""
    if tdr.estado != "PENDIENTE_VERIFICACION":
        return None
    revisiones = sorted(tdr.revisiones, key=lambda r: r.id)
    carga = next(
        (r for r in reversed(revisiones) if r.accion == "NUEVA_VERSION" and r.version == tdr.version),
        None,
    )
    if carga is None:
        return None
    texto, _ = _separar_comentario(carga.comentario)
    observado = next(
        (r for r in reversed(revisiones) if r.accion == "OBSERVADO" and r.id < carga.id),
        None,
    )
    return {
        "respuesta": texto[len(RESPUESTA_PREFIJO):] if texto.startswith(RESPUESTA_PREFIJO) else texto,
        "observacion": observado.comentario if observado else None,
    }




@router.post("/tdr-eett/{tid}/nueva-version")
def nueva_version(
    tid: int,
    request: Request,
    db: Session = Depends(get_db),
    file: UploadFile = File(...),
    proveedores: Optional[UploadFile] = File(None),
    informe: Optional[UploadFile] = File(None),
    respuesta: Optional[str] = Form(None),
):
    usuario = permissions.require_login(request, db)
    tdr = _cargar_tdr(db, tid, usuario)
    if _es_documento_estructurado(tdr):
        raise HTTPException(status_code=409, detail="Edite o revise este TDR/EETT desde su formulario estructurado.")
    roles = permissions.get_role_codes(usuario)
    respuesta = (respuesta or "").strip()[:RESPUESTA_MAX]

    if tdr.estado != "OBSERVADO":
        flash(request, "Solo se puede subir una nueva versión cuando el documento está observado.", "warning")
        return RedirectResponse(url=f"/tdr-eett/{tid}", status_code=303)
    if tdr.cargado_por_id != usuario.id and permissions.ADMIN not in roles:
        raise HTTPException(status_code=403, detail="Solo quien cargó el documento puede subir una nueva versión.")

    nueva = tdr.version + 1
    try:
        analisis = _validar_firma(file)
        ruta, sha, tamano = _guardar_archivo(file, tdr.codigo, nueva, tdr.fecha_creacion)
        tdr.version = nueva
    except ValueError as error:
        db.rollback()
        flash(request, str(error), "warning")
        return RedirectResponse(url=f"/tdr-eett/{tid}", status_code=303)

    # El archivo anterior queda referenciado desde su revisión de carga, por
    # eso no se borra: el analista puede comparar versiones.
    tdr.version = nueva
    tdr.nombre_archivo = file.filename
    tdr.url_archivo = ruta
    tdr.hash_sha256 = sha
    tdr.tamano_bytes = tamano
    tdr.firma_estado = analisis["estado"]
    tdr.firma_analisis = json.dumps(analisis, ensure_ascii=False)
    tdr.estado = "PENDIENTE_VERIFICACION"
    tdr.verificado_por_id = None
    tdr.fecha_verificacion = None
    tdr.observacion_verificacion = None
    from app.services import documentos_tecnicos as dt
    dt.preparar_pasos(db, tdr, {})
    db.add(
        TdrFirmadoRevision(
            tdr_id=tdr.id,
            version=nueva,
            accion="NUEVA_VERSION",
            comentario=(
                (f"{RESPUESTA_PREFIJO}{respuesta}\n" if respuesta else "")
                + _texto_firma(analisis)
            ),
            nombre_archivo=file.filename,
            url_archivo=ruta,
            hash_sha256=sha,
            usuario_id=usuario.id,
        )
    )
    _auditar(
        request, db, usuario, tdr,
        "TDR_FIRMADO_NUEVA_VERSION",
        f"{tdr.codigo} v{nueva} cargado tras observación: {file.filename}.",
    )
    db.commit()

    if _avisar_analistas(db, tdr, nueva_version=True, respuesta=respuesta):
        flash(
            request,
            f"Versión {nueva} de {tdr.codigo} cargada. Vuelve a quedar pendiente de "
            "validación; se avisó por correo a quien le toca revisarla.",
        )
    else:
        flash(
            request,
            f"Versión {nueva} de {tdr.codigo} cargada y pendiente de validación. No se "
            "pudo avisar por correo a quien le toca revisarla: la verá en su bandeja.",
            "info",
        )
    return RedirectResponse(url=f"/tdr-eett/{tid}", status_code=303)


def _puede_editar_anexos(tdr: TdrFirmado, usuario: Usuario) -> bool:
    """Los anexos solo cambian junto con una versión corregida observada."""
    return False




@router.post("/tdr-eett/{tid}/anexos")
def actualizar_anexos(
    tid: int,
    request: Request,
    db: Session = Depends(get_db),
    proveedores: Optional[UploadFile] = File(None),
    informe: Optional[UploadFile] = File(None),
):
    """Adjunta o reemplaza los anexos sin subir otra versión del TDR (p. ej.
    TDR registrados antes de exigir el documento de proveedores)."""
    usuario = permissions.require_login(request, db)
    tdr = _cargar_tdr(db, tid, usuario)
    if _es_documento_estructurado(tdr):
        raise HTTPException(status_code=409, detail="Edite o revise este TDR/EETT desde su formulario estructurado.")
    if not _puede_editar_anexos(tdr, usuario):
        flash(
            request,
            "Los anexos solo se pueden cambiar al subir una versión corregida después de una observación.",
            "warning",
        )
        return RedirectResponse(url=f"/tdr-eett/{tid}", status_code=303)

    enviados = [(c, f) for c, f in (("proveedores", proveedores), ("informe", informe)) if _hay_archivo(f)]
    if not enviados:
        flash(request, "Seleccione al menos un archivo PDF para adjuntar.", "warning")
        return RedirectResponse(url=f"/tdr-eett/{tid}#anexos", status_code=303)

    # Lo verificado incluye los anexos: si ya había conformidades (paso
    # intermedio o CONFORME), cambiarlos las deja sin efecto y la
    # verificación vuelve al paso 1 (decisión del usuario, 2026-10-08).
    secuencia = flujos.pasos(db, "TDR")
    anuladas = _conformidades_vigentes(tdr, flujos.progreso_tdr(tdr, secuencia))
    anteriores = {
        clave: (
            getattr(tdr, f"{ANEXOS[clave][0]}_nombre_archivo"),
            getattr(tdr, f"{ANEXOS[clave][0]}_hash_sha256"),
        )
        for clave, _ in enviados
    }
    try:
        for clave, archivo_anexo in enviados:
            _guardar_anexo(tdr, clave, archivo_anexo)
    except ValueError as error:
        db.rollback()
        flash(request, str(error), "warning")
        return RedirectResponse(url=f"/tdr-eett/{tid}#anexos", status_code=303)

    def _archivo_txt(nombre: Optional[str], sha: Optional[str]) -> str:
        if not nombre:
            return "sin archivo"
        return f"{nombre} (SHA-256 {sha[:12]}…)" if sha else nombre

    # Rastro en el historial: qué archivo había y cuál lo reemplaza. Los
    # archivos anteriores no se borran del disco (su nombre lleva el hash).
    cambios = [
        f"{ANEXOS[clave][2]}: {_archivo_txt(*anteriores[clave])} reemplazado por "
        f"{_archivo_txt(getattr(tdr, f'{ANEXOS[clave][0]}_nombre_archivo'), getattr(tdr, f'{ANEXOS[clave][0]}_hash_sha256'))}"
        for clave, _ in enviados
    ]
    estado_anterior = tdr.estado
    if anuladas:
        # Si ya estaba en firma (o firmado), las firmas eran de lo validado:
        # se descartan y se vuelve al PDF sin firmar de esta versión.
        firmas_anuladas = _volver_a_validacion(db, tdr)
        cambios.append(
            f"La verificación vuelve a empezar desde el paso 1: "
            f"{'se anuló 1 conformidad' if anuladas == 1 else f'se anularon {anuladas} conformidades'}"
            + (f" y {'1 firma' if firmas_anuladas == 1 else f'{firmas_anuladas} firmas'}" if firmas_anuladas else "")
            + (" y el documento deja de estar conforme." if estado_anterior == "CONFORME" else ".")
        )
    db.add(
        TdrFirmadoRevision(
            tdr_id=tdr.id,
            version=tdr.version,
            accion=flujos.ANEXOS_ACTUALIZADOS,
            comentario="\n".join(cambios),
            usuario_id=usuario.id,
        )
    )

    nombres = ", ".join(ANEXOS[c][2] for c, _ in enviados)
    _auditar(
        request, db, usuario, tdr,
        "TDR_FIRMADO_ANEXOS",
        f"{tdr.codigo} v{tdr.version}: anexos actualizados. "
        + " ".join(
            f"{ANEXOS[clave][2]}: {anteriores[clave][0] or 'sin archivo'} "
            f"(SHA-256 {anteriores[clave][1] or '-'}) reemplazado por "
            f"{getattr(tdr, ANEXOS[clave][0] + '_nombre_archivo')} "
            f"(SHA-256 {getattr(tdr, ANEXOS[clave][0] + '_hash_sha256') or '-'})."
            for clave, _ in enviados
        )
        + (
            f" Estado anterior: {ESTADOS.get(estado_anterior, estado_anterior)}; "
            f"vuelve a verificación desde el paso 1 ({anuladas} conformidad(es) anulada(s))."
            if anuladas else ""
        ),
    )
    try:
        db.commit()
    except IntegrityError:
        # P. ej. si la migración que admite ANEXOS_ACTUALIZADOS en el
        # historial aún no se aplicó (se aplica al reiniciar el servidor).
        db.rollback()
        logger.exception("No se pudo registrar la actualización de anexos de %s", tdr.codigo)
        flash(
            request,
            "No se pudieron guardar los anexos por un problema de la base de datos. "
            "Inténtelo de nuevo más tarde o avise al administrador del sistema.",
            "warning",
        )
        return RedirectResponse(url=f"/tdr-eett/{tid}#anexos", status_code=303)

    if not anuladas:
        flash(request, f"Anexos de {tdr.codigo} actualizados: {nombres}.")
        return RedirectResponse(url=f"/tdr-eett/{tid}#anexos", status_code=303)

    db.refresh(tdr)
    primero = flujos.persona_actual_tdr(tdr, secuencia)
    avisado = _avisar_analistas(db, tdr, nueva_version=False, anexos=True)
    quien = (
        (primero.nombre_completo or primero.correo) if primero
        else "los analistas de compras"
    )
    flash(
        request,
        f"Anexos de {tdr.codigo} actualizados: {nombres}. El documento vuelve a "
        "verificación desde el paso 1 y las conformidades anteriores quedaron sin efecto"
        + (
            f"; se avisó por correo a {quien}." if avisado
            else f". No se pudo avisar por correo a {quien}: comuníqueselo por otro medio."
        ),
        "success" if avisado else "warning",
    )
    return RedirectResponse(url=f"/tdr-eett/{tid}", status_code=303)


def _volver_a_validacion(db: Session, tdr: TdrFirmado) -> int:
    """Deja el TDR pendiente de validación desde el paso 1: quita los pasos
    de firma y, si ya tenía firmas o la hoja de firmas, vuelve al PDF que se
    cargó en esta versión. Devuelve cuántas firmas se descartaron."""
    firmas = fo.borrar_pasos_tdr(db, tdr)
    carga = next(
        (r for r in sorted(tdr.revisiones, key=lambda r: r.id or 0, reverse=True)
         if r.version == tdr.version and r.accion in ("CARGA", "NUEVA_VERSION") and r.url_archivo),
        None,
    )
    if carga is not None and carga.url_archivo != tdr.url_archivo and Path(carga.url_archivo).exists():
        tdr.url_archivo = carga.url_archivo
        tdr.nombre_archivo = carga.nombre_archivo or tdr.nombre_archivo
        tdr.hash_sha256 = carga.hash_sha256
        tdr.tamano_bytes = Path(carga.url_archivo).stat().st_size
        analisis = firma_digital.validar_pdf(Path(carga.url_archivo).read_bytes(), tdr.nombre_archivo)
        tdr.firma_estado = analisis["estado"]
        tdr.firma_analisis = json.dumps(analisis, ensure_ascii=False)
    tdr.estado = "PENDIENTE_VERIFICACION"
    tdr.verificado_por_id = None
    tdr.fecha_verificacion = None
    tdr.observacion_verificacion = None
    return firmas


def _puede_cambiar_jefe(tdr: TdrFirmado, usuario: Usuario, firma_pasos: list) -> bool:
    """Quien cargó el TDR (o un administrador) puede indicar o cambiar al
    jefe que firma mientras este no haya firmado."""
    if tdr.estado == "CONFORME" or tdr.expediente_id is not None:
        return False
    if not any(f.rol == fo.FIRMA_JEFE_AREA for f in firma_pasos):
        return False
    if any(f.rol == fo.FIRMA_JEFE_AREA and f.estado == "FIRMADA" for f in firma_pasos):
        return False
    return tdr.cargado_por_id == usuario.id or permissions.ADMIN in permissions.get_role_codes(usuario)




@router.post("/tdr-eett/{tid}/jefe")
def cambiar_jefe(tid: int, request: Request, db: Session = Depends(get_db), jefe_area_id: str = Form("")):
    """Indica o cambia al jefe del área que firma el TDR después del área."""
    usuario = permissions.require_login(request, db)
    tdr = _cargar_tdr(db, tid, usuario)
    if _es_documento_estructurado(tdr):
        raise HTTPException(status_code=409, detail="Edite o revise este TDR/EETT desde su formulario estructurado.")
    if not _puede_cambiar_jefe(tdr, usuario, fo.pasos_tdr(db, tdr.id)):
        flash(request, "Ya no se puede cambiar al jefe que firma este documento.", "warning")
        return RedirectResponse(url=f"/tdr-eett/{tid}", status_code=303)
    jefe = _jefe_valido(db, int(jefe_area_id) if jefe_area_id.strip().isdigit() else None, tdr.cargado_por_id)
    if jefe is None:
        flash(request, "Seleccione al jefe del área de la lista (no puede ser quien cargó el documento).", "warning")
        return RedirectResponse(url=f"/tdr-eett/{tid}#firma-tdr", status_code=303)
    anterior = tdr.jefe_area.correo if tdr.jefe_area else "sin indicar"
    tdr.jefe_area_id = jefe.id
    _auditar(request, db, usuario, tdr, "TDR_FIRMADO_JEFE",
             f"{tdr.codigo}: jefe del área que firma {anterior} reemplazado por {jefe.correo}.")
    db.commit()
    db.refresh(tdr)
    aviso = ""
    actual = fo.paso_actual(fo.pasos_tdr(db, tdr.id)) if tdr.estado == flujos.PENDIENTE_FIRMA else None
    if actual is not None and actual.rol == fo.FIRMA_JEFE_AREA:
        aviso = (" Se le avisó por correo que le toca firmar." if avisar_firma_tdr(db, tdr)
                 else " No se le pudo avisar por correo.")
    flash(request, f"Jefe del área que firma: {jefe.nombre_completo or jefe.correo}." + aviso)
    return RedirectResponse(url=f"/tdr-eett/{tid}#firma-tdr", status_code=303)


def _conformidades_vigentes(tdr: TdrFirmado, progreso: dict) -> int:
    """Conformidades que quedarían sin efecto si se cambian los anexos: los
    pasos ya aprobados de la verificación en curso o, si el documento ya se
    validó (en firma o CONFORME), todos (al menos 1: sin flujo se verifica
    en un solo paso)."""
    aprobados = sum(1 for p in progreso["pasos"] if p["aprobado"])
    if tdr.estado in ("CONFORME", flujos.PENDIENTE_FIRMA):
        return max(1, aprobados)
    if tdr.estado == "PENDIENTE_VERIFICACION":
        return aprobados
    return 0


# Validación de firma de los anexos, por huella SHA-256 del archivo: se hace
# al verlos en el visor (no se exige ni se guarda en la base) y así no se
# consulta a Firma Perú cada vez que se cambia de documento.
_FIRMA_ANEXOS: dict[str, dict] = {}
_FIRMA_ANEXOS_MAX = 200




@router.get("/tdr-eett/{tid}/anexo/{clave}/firma", response_class=HTMLResponse)
def firma_anexo(tid: int, clave: str, request: Request, db: Session = Depends(get_db)):
    """Panel "Firma digital" de un anexo, para mostrarlo al verlo en el visor."""
    usuario = permissions.require_login(request, db)
    tdr = _cargar_tdr(db, tid, usuario)
    if clave not in ANEXOS:
        raise HTTPException(status_code=404, detail="Anexo no encontrado.")
    prefijo, _tipo, titulo = ANEXOS[clave]
    url = getattr(tdr, f"{prefijo}_url_archivo")
    if not url or not Path(url).exists():
        raise HTTPException(status_code=404, detail="Archivo no encontrado.")
    raw = Path(url).read_bytes()
    sha = getattr(tdr, f"{prefijo}_hash_sha256") or hashlib.sha256(raw).hexdigest()

    analisis = _FIRMA_ANEXOS.get(sha)
    if analisis is None:
        analisis = firma_digital.validar_pdf(raw, getattr(tdr, f"{prefijo}_nombre_archivo") or f"{clave}.pdf")
        _fechas_legibles(analisis)
        if len(_FIRMA_ANEXOS) >= _FIRMA_ANEXOS_MAX:
            _FIRMA_ANEXOS.pop(next(iter(_FIRMA_ANEXOS)))
        _FIRMA_ANEXOS[sha] = analisis

    panel = templates.env.get_template("_firma_panel.html").render(
        estado=analisis["estado"],
        firma=analisis,
        hash_sha256=sha,
        doc_titulo=titulo,
        es_anexo=True,
        revalidar_url=None,
    )
    return HTMLResponse(panel)




@router.get("/tdr-eett/{tid}/anexo/{clave}")
def ver_anexo(tid: int, clave: str, request: Request, db: Session = Depends(get_db)):
    """Muestra un anexo del TDR (proveedores propuestos o documento adicional)."""
    usuario = permissions.require_login(request, db)
    tdr = _cargar_tdr(db, tid, usuario)
    if clave not in ANEXOS:
        raise HTTPException(status_code=404, detail="Anexo no encontrado.")
    prefijo = ANEXOS[clave][0]
    url = getattr(tdr, f"{prefijo}_url_archivo")
    nombre = getattr(tdr, f"{prefijo}_nombre_archivo") or f"{clave}.pdf"
    if not url or not Path(url).exists():
        raise HTTPException(status_code=404, detail="Archivo no encontrado.")
    return FileResponse(
        Path(url),
        media_type="application/pdf",
        filename=Path(nombre).name,
        content_disposition_type="inline",
    )
