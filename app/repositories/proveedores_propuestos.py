"""Persistencia de propuestas inmutables y referencias al directorio."""
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Proveedor, TdrPropuestaProveedores, TdrProveedorPropuesto
from app.domain.proveedores_propuestos import ProveedorPropuesto


def vigente(db: Session, tdr_id: int, version: int) -> TdrPropuestaProveedores | None:
    return db.scalar(select(TdrPropuestaProveedores).options(
        selectinload(TdrPropuestaProveedores.proveedores),
    ).where(TdrPropuestaProveedores.tdr_id == tdr_id,
            TdrPropuestaProveedores.version <= version).order_by(
        TdrPropuestaProveedores.version.desc(), TdrPropuestaProveedores.edicion.desc(),
    ).limit(1))


def identidad(db: Session, dato: ProveedorPropuesto) -> Proveedor:
    consulta = select(Proveedor).where(Proveedor.numero_documento == dato.documento)
    proveedor = db.scalar(consulta.with_hint(Proveedor, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql"))
    if proveedor is None:
        proveedor = Proveedor(razon_social=dato.razon_social, numero_documento=dato.documento,
            tipo_documento=dato.tipo, correo=dato.correo or None,
            telefono=dato.telefono if len(dato.telefono) <= 30 else None,
            origen_registro="PROPUESTO", activo=True)
        db.add(proveedor)
        db.flush()
    return proveedor


def agregar(db: Session, propuesta: TdrPropuestaProveedores, orden: int,
            dato: ProveedorPropuesto, proveedor: Proveedor) -> None:
    db.add(TdrProveedorPropuesto(propuesta_id=propuesta.id, proveedor_id=proveedor.id,
        orden=orden, razon_social=dato.razon_social, documento=dato.documento, tipo=dato.tipo,
        persona_contacto=dato.persona_contacto, correo=dato.correo, telefono=dato.telefono,
        sustento=dato.sustento, representante_legal=dato.representante_legal,
        representante_documento=dato.representante_documento, domicilio_legal=dato.domicilio_legal))


def crear(db: Session, tdr_id: int, version: int, edicion: int, modo: str,
          usuario_id: int) -> TdrPropuestaProveedores:
    propuesta = TdrPropuestaProveedores(tdr_id=tdr_id, version=version, edicion=edicion,
        modo=modo, usuario_id=usuario_id, origen="FORMULARIO")
    db.add(propuesta)
    db.flush()
    return propuesta
