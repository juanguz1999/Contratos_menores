"""Recurso institucional en línea, sin acceder a servicios externos."""
from functools import lru_cache
from pathlib import Path
from typing import TypedDict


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
