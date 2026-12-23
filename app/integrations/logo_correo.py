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


@lru_cache(maxsize=2)
def adjunto(variante: str = "color") -> AdjuntoLogo | None:
    if variante not in ("color", "blanco"):
        raise ValueError("Variante de logo no válida.")
    nombre = "logo-amsac-blanco.png" if variante == "blanco" else "logo-amsac.png"
    ruta = Path(__file__).parents[1] / "static/img" / nombre
    try:
        contenido = ruta.read_bytes()
    except OSError:
        return None
    return {"nombre": nombre, "tipo": "image/png", "contenido": contenido,
            "content_id": nombre.removesuffix(".png")} if contenido else None


def para_vista_previa(variante: str = "color") -> str:
    logo = adjunto(variante)
    if logo is not None:
        return 'data:image/png;base64,' + b64encode(logo['contenido']).decode('ascii')
    # Mantiene una imagen válida si el recurso institucional no está instalado.
    fallback = b'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"><rect width="48" height="48" rx="24" fill="#087f70"/><text x="24" y="32" text-anchor="middle" font-family="Arial" font-size="25" fill="white">A</text></svg>'
    return 'data:image/svg+xml;base64,' + b64encode(fallback).decode('ascii')


def adjuntos_para_html(html: str) -> list[AdjuntoLogo]:
    return [logo for variante in ("color", "blanco")
            if (logo := adjunto(variante)) is not None and f'cid:{logo["content_id"]}' in html]
