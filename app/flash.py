"""Mensajes temporales (flash) almacenados en la sesión."""

from fastapi import Request


def flash(request: Request, message: str, level: str = "success") -> None:
    """Registra un mensaje para mostrarse una única vez en la próxima página."""
    messages = request.session.setdefault("_flashes", [])
    messages.append({"message": message, "level": level})


def pop_flashes(request: Request) -> list[dict]:
    """Devuelve y limpia los mensajes pendientes de la sesión."""
    return request.session.pop("_flashes", [])
