"""Configuración administrativa y vista previa de la plantilla común."""
from dataclasses import dataclass
from pathlib import Path
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from app import permissions
from app.config import cfg
from app.domain.plantilla_correo import ConfiguracionCorreo, MARCADORES, validar
from app.domain.tipos_correo import TipoCorreo, TIPOS
from app.models import Auditoria, Usuario
from app.repositories import correos_config as repo

PREDETERMINADA = (Path(__file__).parents[1] / "templates/mail/aviso.html").read_text(encoding="utf-8")


def actualizar_diseno_institucional(html: str) -> str:
    """Sustituye copias del marco institucional anterior, sin mutar el historial."""
    import re
    comparable = re.sub(r"\s+", "", html).casefold()
    anterior = all(marca.casefold() in comparable for marca in (
        'email-container', 'email-heading', 'email-footer', '__PARRAFOS__',
        '__LOGO_URL__', 'height:3px', 'ActivosMinerosS.A.C.'))
    return PREDETERMINADA if not html or (anterior and '__titulo_corto__' not in comparable) else html


def plantilla_vigente() -> str:
    return actualizar_diseno_institucional(repo.instantanea().html)


@dataclass(frozen=True)
class RevisionCorreo:
    version: int
    habilitado: bool
    motivo: str
    fecha: str


@dataclass(frozen=True)
class PantallaCorreos:
    habilitado: bool
    html: str
    version: int
    transporte_habilitado: bool
    predeterminada: str
    marcadores: tuple[str, ...]
    historial: tuple[RevisionCorreo, ...]
    tipos: tuple[TipoCorreo, ...] = TIPOS


def pantalla(db: Session) -> PantallaCorreos:
    datos = repo.leer(db)
    return PantallaCorreos(datos.habilitado, actualizar_diseno_institucional(datos.html), datos.version,
        bool(cfg().graph_mail_enabled), PREDETERMINADA, MARCADORES, tuple(
            RevisionCorreo(v.version, v.habilitado, v.motivo, v.fecha.isoformat())
            for v in repo.historial(db)))


@dataclass(frozen=True)
class DetalleVersionCorreo:
    version: int
    habilitado: bool
    html: str


def version(db: Session, numero: int) -> DetalleVersionCorreo:
    fila = repo.version(db, numero)
    if fila is None:
        raise LookupError("La versión solicitada no existe.")
    return DetalleVersionCorreo(fila.version, fila.habilitado, fila.html or PREDETERMINADA)


def guardar(db: Session, actor: Usuario, html: str, habilitado: bool, version: int, motivo: str) -> PantallaCorreos:
    if not actor.activo or permissions.ADMIN not in permissions.get_role_codes(actor):
        raise PermissionError("Solo Administración puede configurar los correos.")
    validar(html)
    motivo = motivo.strip()
    if not 10 <= len(motivo) <= 500:
        raise ValueError("Indique un motivo de entre 10 y 500 caracteres.")
    try:
        _confirmar(db, actor, ConfiguracionCorreo(habilitado, html, version), motivo)
        repo.publicar(ConfiguracionCorreo(habilitado, html, version+1))
        db.expire_all()
        return pantalla(db)
    except SQLAlchemyError as error:
        db.rollback()
        repo.invalidar()
        raise GuardadoNoConfirmado("No se pudo confirmar el guardado. Recargue para comprobar la versión antes de reintentar.") from error


def _confirmar(db: Session, actor: Usuario, datos: ConfiguracionCorreo, motivo: str) -> None:
    if not repo.guardar(db, datos, actor.id, motivo):
        db.rollback()
        raise ConflictoCorreo("Otra persona cambió la configuración. Recargue antes de guardar.")
    db.add(Auditoria(usuario_id=actor.id, evento="CORREOS_CONFIGURADOS", entidad="CONFIGURACION_CORREO",
        entidad_id="1", resultado="EXITOSO", detalle=f"Versión {datos.version+1}. Envío: {datos.habilitado}. Motivo: {motivo}"))
    db.commit()


class ConflictoCorreo(ValueError):
    pass


class GuardadoNoConfirmado(RuntimeError):
    pass


def previsualizar(html: str, tipo: str = "info", *, titulo: str = "Documento de ejemplo pendiente de revisión",
                  detalle: str = "Este mensaje muestra cómo se verá su plantilla.") -> str:
    validar(html)
    html = actualizar_diseno_institucional(html)
    from app.integrations.logo_correo import para_vista_previa
    import html as html_lib
    from app.domain.presentacion_correo import presentar, colores
    presentacion = presentar(titulo, [], tipo)
    paleta = colores(tipo)
    valores = {"TITULO": html_lib.escape(titulo), "PREHEADER": "Ejemplo sin envío real",
        "TITULO_CORTO": presentacion.titulo, "REFERENCIA": presentacion.referencia, "ICONO": presentacion.icono,
        "PARRAFOS": f"<p>{html_lib.escape(detalle)}</p><p>Documento: TDR de ejemplo.</p>",
        "BOTON_TEXTO": "Ver documento", "BOTON_URL": "#",
        "PIE": "<p>Aviso automático de ejemplo. No contiene información de usuarios.</p>", "FIRMA": "",
        "LOGO_URL": para_vista_previa(), "LOGO_OSCURO_URL": para_vista_previa("blanco"), "ACCENT": paleta.accent,
        "SUAVE": paleta.suave, "TEXTO_SUAVE": paleta.texto_suave, "ETIQUETA": "Vista previa"}
    import re
    return re.sub(r"__([A-Z_]+)__", lambda m: valores[m[1]], html)
