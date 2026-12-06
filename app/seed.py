"""Catálogos mínimos de configuración para una base recién vaciada."""

from sqlalchemy import select

from app.db import Session
from app.models import TipoDocumento


# Son tipos de documento, no usuarios, roles ni datos de demostración.
TIPOS_DOCUMENTO = (
    ("TDR", "Términos de referencia", "servicios", True),
    ("EETT", "Especificaciones técnicas", "bienes", True),
    ("DOCUMENTO_TECNICO", "Documento técnico general", None, False),
    ("FORMATO_REQUERIMIENTO", "Formato de requerimiento", None, False),
    ("PROVEEDORES_PROPUESTOS", "Documento de proveedores propuestos o referidos", None, False),
    ("INFORME_TECNICO_PREVIO", "Informe técnico previo", None, False),
    ("CV", "CV", None, False),
    ("COTIZACION", "Cotización", None, False),
    ("DOC_POSTOR", "Documento del postor", None, False),
    ("FICHA_TECNICA", "Ficha técnica", None, False),
    ("CATALOGO", "Catálogo", None, False),
    ("CERTIFICADO", "Certificado", None, False),
    ("FICHA_RUC", "Ficha RUC", None, False),
    ("RNP", "Constancia RNP", None, False),
    ("DECLARACION_JURADA", "Declaración jurada", None, False),
    ("SUBSANACION", "Subsanación", None, False),
    ("FICHA_PRESUPUESTAL", "Ficha presupuestal", None, False),
    ("ORDEN_DE_COMPRA", "Orden de compra", None, False),
    ("ORDEN_DE_SERVICIO", "Orden de servicio", None, False),
    ("CONTRATO", "Contrato", None, False),
    ("OTRO", "Otro documento", None, False),
)


def seed() -> int:
    """Repone tipos obligatorios ausentes sin crear datos operativos."""
    with Session() as db:
        existentes = set(db.scalars(select(TipoDocumento.codigo)))
        pendientes = [
            TipoDocumento(codigo=codigo, nombre=nombre, aplica_a=aplica_a,
                          permite_tdr_firmado=permite_tdr, orden=orden * 10, activo=True)
            for orden, (codigo, nombre, aplica_a, permite_tdr) in enumerate(TIPOS_DOCUMENTO, 1)
            if codigo not in existentes
        ]
        if pendientes:
            db.add_all(pendientes)
            db.commit()
        return len(pendientes)