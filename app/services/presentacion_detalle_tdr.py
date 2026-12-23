"""Organización visual del trámite completado del TDR/EETT."""
from dataclasses import dataclass

from app.models import TdrFirmado


@dataclass(frozen=True)
class PresentacionDetalleTdr:
    tramite_compacto: bool


def para_documento(tdr: TdrFirmado) -> PresentacionDetalleTdr:
    return PresentacionDetalleTdr(
        tramite_compacto=tdr.estado == "CONFORME" and bool(tdr.anexos_confirmados))
