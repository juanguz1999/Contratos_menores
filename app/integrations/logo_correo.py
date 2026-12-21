"""Recurso institucional en línea, sin acceder a servicios externos."""
from functools import lru_cache
from pathlib import Path
from typing import TypedDict
from base64 import b64encode


class AdjuntoLogo(TypedDict):
    nombre: str
    tipo: str
    contenido: bytes
    content_id: str


@lru_cache(maxsize=1)
def adjunto() -> AdjuntoLogo | None:
    ruta = Path(__file__).parents[1] / "static/img/logo-amsac.png"
    try:
        contenido = ruta.read_bytes()
    except OSError:
        return None
    return {"nombre": "logo-amsac.png", "tipo": "image/png", "contenido": contenido,
            "content_id": "logo-amsac"} if contenido else None


def para_vista_previa() -> str:
    logo = adjunto()
    if logo is not None:
        return 'data:image/png;base64,' + b64encode(logo['contenido']).decode('ascii')
    # Mantiene una imagen válida si el recurso institucional no está instalado.
    fallback = b'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"><rect width="48" height="48" rx="24" fill="#087f70"/><text x="24" y="32" text-anchor="middle" font-family="Arial" font-size="25" fill="white">A</text></svg>'
    return 'data:image/svg+xml;base64,' + b64encode(fallback).decode('ascii')
