"""Validación y consulta de propuestas de proveedores por versión de TDR."""
from collections.abc import Mapping, Sequence
from dataclasses import asdict, replace

from sqlalchemy.orm import Session

from app.domain.proveedores_propuestos import ProveedorPropuesto
from app.models import TdrFirmado, Usuario
from app.repositories import proveedores_propuestos as repo


def desde_formulario(form: Mapping[str, object]) -> tuple[ProveedorPropuesto, ...]:
    indices = sorted({int(k.split("_")[1]) for k in form
                      if k.startswith("proveedor_") and k.split("_")[1].isdigit()})
    if not 1 <= len(indices) <= 10:
        raise ValueError("Registre entre uno y diez proveedores.")
    resultado = []
    for indice in indices:
        def campo(nombre: str) -> str:
            return str(form.get(f"proveedor_{indice}_{nombre}") or "").strip()
        ruc, dni = campo("ruc"), campo("dni")
        if bool(ruc) == bool(dni):
            raise ValueError(f"Indique solo un RUC o DNI para el proveedor {indice}.")
        resultado.append(ProveedorPropuesto(campo("nombre"), ruc or dni,
            "RUC" if ruc else "DNI", campo("contacto"), campo("correo"), campo("telefono"), campo("sustento")))
    validar(resultado)
    return tuple(resultado)


def validar(proveedores: Sequence[ProveedorPropuesto]) -> None:
    vistos = set()
    for p in proveedores:
        longitud = 11 if p.tipo == "RUC" else 8 if p.tipo == "DNI" else 0
        if not longitud or not p.documento.isascii() or not p.documento.isdigit() or len(p.documento) != longitud:
            raise ValueError("Revise el RUC o DNI de los proveedores propuestos.")
        if not p.razon_social or not p.sustento:
            raise ValueError("Complete el nombre y sustento de cada proveedor propuesto.")
        for texto, limite in ((p.razon_social, 250), (p.persona_contacto, 250),
                              (p.correo, 250), (p.telefono, 50), (p.sustento, 1500)):
            if len(texto) > limite or "\x00" in texto:
                raise ValueError("Uno de los datos del proveedor supera el largo permitido o contiene caracteres inválidos.")
        if p.documento in vistos:
            raise ValueError("No repita el mismo RUC o DNI dentro de la propuesta.")
        vistos.add(p.documento)


def guardar(db: Session, tdr: TdrFirmado, usuario: Usuario, modo: str,
            proveedores: Sequence[ProveedorPropuesto]) -> tuple[ProveedorPropuesto, ...]:
    if modo not in {"generar", "adjuntar", "ninguno"} or (modo != "generar" and proveedores):
        raise ValueError("Seleccione un modo válido para la propuesta de proveedores.")
    if modo == "generar" and not 1 <= len(proveedores) <= 10:
        raise ValueError("Registre entre uno y diez proveedores.")
    validar(proveedores)
    propuesta = repo.crear(db, tdr.id, tdr.version, tdr.edicion, modo, usuario.id)
    resultado = []
    for orden, dato in enumerate(proveedores, 1):
        identidad = repo.identidad(db, dato)
        if not identidad.activo:
            raise ValueError("Uno de los proveedores está inactivo en el directorio. Solicite su revisión.")
        repo.agregar(db, propuesta, orden, dato, identidad)
        resultado.append(replace(dato, id=identidad.id))
    db.flush()
    return tuple(resultado)


def consultar(db: Session, tdr: TdrFirmado) -> tuple[ProveedorPropuesto, ...]:
    propuesta = repo.vigente(db, tdr.id, tdr.version)
    if propuesta is None and tdr.correccion_de_id:
        original = db.get(TdrFirmado, tdr.correccion_de_id)
        return consultar(db, original) if original else ()
    if propuesta is None or propuesta.modo != "generar":
        return ()
    return tuple(ProveedorPropuesto(p.razon_social, p.documento, p.tipo, p.persona_contacto,
        p.correo, p.telefono, p.sustento, p.proveedor_id, p.representante_legal,
        p.representante_documento, p.domicilio_legal) for p in propuesta.proveedores)


def para_documento(proveedores: Sequence[ProveedorPropuesto]) -> list[dict[str, str | int | None]]:
    """Adaptador de salida para la plantilla institucional y vistas existentes."""
    return [dict(asdict(p), ruc=p.ruc, dni=p.dni) for p in proveedores]
