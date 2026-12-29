"""Datos históricos de un proveedor en una propuesta TDR/EETT."""
from dataclasses import dataclass


@dataclass(frozen=True)
class ProveedorPropuesto:
    razon_social: str
    documento: str
    tipo: str
    persona_contacto: str = ""
    correo: str = ""
    telefono: str = ""
    sustento: str = ""
    id: int | None = None
    representante_legal: str = ""
    representante_documento: str = ""
    domicilio_legal: str = ""

    @property
    def ruc(self) -> str:
        return self.documento if self.tipo == "RUC" else ""

    @property
    def dni(self) -> str:
        return self.documento if self.tipo == "DNI" else ""
