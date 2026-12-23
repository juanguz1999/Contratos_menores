"""Casos de uso de configuración individual, con versión y auditoría por evento."""
from dataclasses import dataclass
import re
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from app import permissions
from app.config import cfg
from app.domain.plantilla_correo import MARCADORES, validar
from app.domain.tipos_correo import ConfiguracionTipoCorreo, obtener
from app.models import Auditoria, Usuario
from app.repositories import correos_config, tipos_correo as repo
from app.services import configuracion_correos as comun


@dataclass(frozen=True)
class PantallaTipoCorreo:
    codigo: str
    nombre: str
    descripcion: str
    critico: bool
    habilitado: bool
    html: str
    asunto: str
    hereda: bool
    version: int
    transporte_habilitado: bool
    global_habilitado: bool
    predeterminada: str
    marcadores: tuple[str, ...]
    historial: tuple[comun.RevisionCorreo, ...]


def pantalla(db: Session, codigo: str) -> PantallaTipoCorreo:
    tipo = obtener(codigo)
    config = repo.leer(db, codigo)
    general = correos_config.leer(db)
    base = comun.actualizar_diseno_institucional(general.html)
    return PantallaTipoCorreo(codigo, tipo.nombre, tipo.descripcion, tipo.critico, config.habilitado,
        comun.actualizar_diseno_institucional(config.html) if config.html else base, config.asunto, not bool(config.html), config.version, bool(cfg().graph_mail_enabled),
        general.habilitado, base, MARCADORES, tuple(comun.RevisionCorreo(v.version, v.habilitado, v.motivo, v.fecha.isoformat())
                              for v in repo.historial(db, codigo)))


def version(db: Session, codigo: str, numero: int) -> ConfiguracionTipoCorreo:
    obtener(codigo)
    fila = repo.version(db, codigo, numero)
    if fila is None:
        raise LookupError("La versión solicitada no existe para este tipo de correo.")
    return ConfiguracionTipoCorreo(codigo, fila.habilitado, fila.html, fila.asunto, fila.version)


def validar_asunto(asunto: str) -> None:
    if not 1 <= len(asunto) <= 500 or any(ord(c) < 32 for c in asunto):
        raise ValueError("El asunto debe tener hasta 500 caracteres y no admite saltos de línea.")
    if "__ASUNTO__" not in asunto or set(re.findall(r"__([A-Z_]+)__", asunto)) - {"ASUNTO"}:
        raise ValueError("Conserve __ASUNTO__ para mantener el código y los datos del asunto original.")
    if "{{" in asunto or "{%" in asunto:
        raise ValueError("El asunto no admite expresiones de código.")


def guardar(db: Session, actor: Usuario, config: ConfiguracionTipoCorreo, motivo: str) -> PantallaTipoCorreo:
    obtener(config.codigo)
    if not actor.activo or permissions.ADMIN not in permissions.get_role_codes(actor):
        raise PermissionError("Solo Administración puede configurar los correos.")
    if config.html:
        validar(config.html)
    validar_asunto(config.asunto)
    motivo = motivo.strip()
    if not 10 <= len(motivo) <= 500:
        raise ValueError("Indique un motivo de entre 10 y 500 caracteres.")
    try:
        if not repo.guardar(db, config, actor.id, motivo):
            db.rollback()
            raise comun.ConflictoCorreo("Otra persona cambió este tipo de correo. Recargue antes de guardar.")
        db.add(Auditoria(usuario_id=actor.id, evento="TIPO_CORREO_CONFIGURADO", entidad="TIPO_CORREO",
            entidad_id=config.codigo, resultado="EXITOSO",
            detalle=f"Versión {config.version+1}. Envío: {config.habilitado}. Motivo: {motivo}"))
        db.commit()
        repo.publicar(ConfiguracionTipoCorreo(config.codigo, config.habilitado, config.html, config.asunto, config.version+1))
        db.expire_all()
        return pantalla(db, config.codigo)
    except SQLAlchemyError as error:
        db.rollback()
        repo.invalidar(config.codigo)
        raise comun.GuardadoNoConfirmado("No se pudo confirmar el cambio. Recargue y compruebe la versión antes de reintentar.") from error


def previsualizar(codigo: str, html: str, asunto: str, tono: str = "info") -> tuple[str, str]:
    tipo = obtener(codigo)
    validar_asunto(asunto)
    titulo = f"Ejemplo: {tipo.nombre}"
    detalle = "Código de acceso de ejemplo: 123456. Válido durante el plazo indicado." if tipo.critico else tipo.descripcion
    contenido = comun.previsualizar(html, tono, titulo=titulo, detalle=detalle)
    return asunto.replace("__ASUNTO__", f"{tipo.nombre} · TDR-2026-000001"), contenido
