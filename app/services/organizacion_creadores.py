"""Origen histórico y consulta del directorio; las autorizaciones viven aparte."""

from dataclasses import dataclass
import logging

from httpx import HTTPError
from requests import RequestException

from app.integrations import graph_directory
from app.models import Expediente, TdrFirmado, Usuario

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OrganizacionCreador:
    gerencia: str | None
    area: str | None


@dataclass(frozen=True)
class CreadorVista:
    nombre: str | None
    gerencia: str | None
    area: str | None


def para_vista(documento: Expediente | TdrFirmado) -> CreadorVista:
    """Presenta únicamente el origen guardado, sin consultar el directorio actual."""
    creador = documento.creado_por if isinstance(documento, Expediente) else documento.cargado_por
    return CreadorVista(
        (creador.nombre_completo or creador.correo) if creador else None,
        documento.creador_gerencia, documento.creador_area,
    )


def _nombre(valor: object) -> str | None:
    if not isinstance(valor, str):
        return None
    nombre = valor.strip()
    return nombre if nombre and len(nombre) <= 300 else None


def consultar(usuario: Usuario) -> OrganizacionCreador:
    """Conserva lo disponible; nunca deduce la gerencia del área ni de un rol."""
    try:
        perfil = graph_directory.perfil_de(usuario.correo)
    except (HTTPError, RequestException, ValueError):
        logger.warning("No se pudo consultar la organización del creador en el directorio.")
        perfil = None
    if not perfil:
        return OrganizacionCreador(None, None)
    return OrganizacionCreador(_nombre(perfil.get("gerencia")), _nombre(perfil.get("departamento")))


def registrar(documento: Expediente | TdrFirmado, creador: Usuario,
              origen: OrganizacionCreador | None = None) -> None:
    """Captura únicamente al crear; ediciones y reasignaciones no alteran el origen."""
    if documento.id is not None:
        raise ValueError("La organización de un documento existente es histórica.")
    autor_id = documento.creado_por_id if isinstance(documento, Expediente) else documento.cargado_por_id
    if autor_id != creador.id:
        raise ValueError("La organización debe corresponder al creador del documento.")
    if origen is None:
        origen = consultar(creador)
    documento.creador_gerencia = origen.gerencia
    documento.creador_area = origen.area
