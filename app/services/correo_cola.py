"""Identidad y valores de plantilla conservados al encolar un aviso."""
from dataclasses import dataclass
import json
from collections.abc import Mapping
from sqlalchemy.orm import Session
from app.domain.tipos_correo import POR_CODIGO, desde_clave, evento_tdr
from app.models import TdrAviso
from app.repositories import tipos_correo as repo
from app.services.notificaciones import CorreoAviso


@dataclass(frozen=True)
class DatosCorreoCola:
    tipo_correo: str
    valores_plantilla: tuple[tuple[str, str], ...]
    responder_a: tuple[str, ...]


def metadatos(cuerpo: str | None, evento: str) -> DatosCorreoCola:
    return DatosCorreoCola(getattr(cuerpo, "tipo_correo", evento_tdr(evento)),
        getattr(cuerpo, "valores_plantilla", ()), tuple(getattr(cuerpo, "responder_a", ())))


def codigo(aviso: TdrAviso) -> str:
    destino = json.loads(aviso.destinatarios)
    tipo = destino.get("tipo_correo") or desde_clave(aviso.clave)
    return tipo if tipo in POR_CODIGO else "otros"


def habilitado(db: Session, aviso: TdrAviso) -> bool:
    config = repo.vigente(codigo(aviso))
    if config.habilitado:
        return True
    if config.disponible:
        repo.omitir(db, aviso.id)
    return False


def recuperar(cuerpo: str, destino: Mapping[str, object]) -> str:
    valores = destino.get("valores_plantilla")
    if not isinstance(valores, list) or not valores:
        return cuerpo
    if not all(isinstance(p, list) and len(p) == 2 and all(isinstance(s, str) for s in p) for p in valores):
        return cuerpo
    aviso = CorreoAviso(cuerpo)
    aviso.valores_plantilla = tuple((p[0], p[1]) for p in valores)
    responder_a = destino.get("responder_a")
    aviso.responder_a = [s for s in responder_a if isinstance(s, str)] if isinstance(responder_a, list) else []
    return aviso
