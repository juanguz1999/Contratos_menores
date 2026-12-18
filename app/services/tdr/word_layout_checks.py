"""Recuerda comprobaciones de disposición por huella, sin guardar documentos."""
from collections import OrderedDict
from threading import RLock

from app.services.tdr.template_layout import corregir_copia

_lock = RLock()
_checked: OrderedDict[str, None] = OrderedDict()


def registrar(sha256: str) -> None:
    with _lock:
        _checked[sha256] = None
        _checked.move_to_end(sha256)
        while len(_checked) > 128:
            _checked.popitem(last=False)


def compatible(raw: bytes, sha256: str) -> bool:
    # El llamador debe haber comprobado la huella del archivo antes de llegar aquí.
    with _lock:
        if sha256 in _checked:
            _checked.move_to_end(sha256)
            return True
    if corregir_copia(raw) != raw:
        return False
    registrar(sha256)
    return True
