"""Destinatarios en copia al enviar la orden al proveedor ganador."""

import re
from email.utils import parseaddr


def preparar(correo_principal: str, correo_analista: str | None,
             copiar_analista: str, correos_adicionales: str) -> list[str]:
    if copiar_analista not in ("si", "no"):
        raise ValueError("Indique si el analista recibirá una copia.")
    adicionales = [correo.strip().lower() for correo in re.split(r"[,;\n]+", correos_adicionales)
                   if correo.strip()]
    if len(adicionales) > 5 or len(correos_adicionales) > 1300:
        raise ValueError("Puede añadir hasta cinco direcciones en copia.")
    copias = ([correo_analista.strip().lower()] if copiar_analista == "si" and correo_analista else []) + adicionales
    resultado: list[str] = []
    vistos = {correo_principal.strip().lower()}
    for correo in copias:
        if len(correo) > 254 or parseaddr(correo)[1] != correo or "@" not in correo:
            raise ValueError("Revise las direcciones en copia; una no es válida.")
        if correo not in vistos:
            resultado.append(correo)
            vistos.add(correo)
    return resultado
