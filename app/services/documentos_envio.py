"""Adjuntos vigentes que acompañan los requisitos del envío a aprobación."""
from dataclasses import dataclass
from collections.abc import Iterable

from app.models import Documento


@dataclass(frozen=True)
class AdjuntoEnvio:
    id: int
    name: str
    label: str
    url: str


def adicionales(documentos: Iterable[Documento], expediente_id: int) -> list[AdjuntoEnvio]:
    cubiertos = {"TDR", "EETT", "DOCUMENTO_TECNICO", "FORMATO_REQUERIMIENTO"}
    etiquetas = {"PROVEEDORES_PROPUESTOS": "Proveedores propuestos",
                 "INFORME_TECNICO_PREVIO": "Documento adicional"}
    return [AdjuntoEnvio(
        doc.id, doc.nombre_archivo, etiquetas.get(doc.tipo_documento, doc.tipo_documento.replace("_", " ").capitalize()),
        f"/expedientes/{expediente_id}/documentos/{doc.id}/archivo",
    ) for doc in documentos if doc.estado_documento == "VIGENTE" and doc.url_archivo
            and doc.tipo_documento not in cubiertos]
