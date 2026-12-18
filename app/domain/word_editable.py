"""Invariantes de una copia Word editada; independientes de web y almacenamiento."""
from dataclasses import dataclass
import hashlib
import json


class ErrorWord(ValueError):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class SesionWord:
    clave: str
    autor: int
    edicion: int
    vence: int
    origen: str
    huella: str
    guardados: int = 0
    cerrada: bool = False


def huella_campos(datos: dict, campos: set[str]) -> str:
    contenido = {key: datos.get(key) or "" for key in sorted(campos)}
    return hashlib.sha256(json.dumps(contenido, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def comprobar_campos(esperada: str, datos: dict, campos: set[str]) -> None:
    if huella_campos(datos, campos) != esperada:
        raise ErrorWord("Este documento tiene cambios hechos directamente en Word. Abra Editar Word para conservarlos; para cambiar los campos, restaure primero la versión del formulario.")
