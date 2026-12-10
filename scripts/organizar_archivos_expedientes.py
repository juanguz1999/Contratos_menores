"""Reubica archivos históricos y actualiza sus referencias en la base de datos.

Ejecute sin argumentos para revisar el plan; use --apply para aplicarlo.
No altera carpetas sin un expediente o TDR/EETT registrado en la base.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import cfg
from app.db import Session as SessionFactory
from app.models import Documento, Expediente, TdrDatosVersion, TdrFirmado, TdrFirmadoRevision
from app.services.storage_paths import carpeta_expediente, carpeta_tdr


def carpetas_anteriores(raiz: Path, codigo: str, fecha) -> tuple[Path, Path]:
    """Admite el esquema inicial y el esquema AAAA/MM/código."""
    return raiz / codigo, raiz / f"{fecha.year:04d}" / f"{fecha.month:02d}" / codigo


def construir_plan(db: Session, raiz: Path) -> tuple[dict[Path, Path], list[Path]]:
    movimientos: dict[Path, Path] = {}
    origenes: list[Path] = []
    registros = [
        (e.codigo, e.fecha_creacion, carpeta_expediente(e.codigo, e.fecha_creacion))
        for e in db.scalars(select(Expediente))
    ]
    registros.extend(
        (t.codigo, t.fecha_creacion, carpeta_tdr(t.codigo, t.fecha_creacion))
        for t in db.scalars(select(TdrFirmado))
    )
    for codigo, fecha, destino in registros:
        for origen in carpetas_anteriores(raiz, codigo, fecha):
            if not origen.is_dir():
                continue
            if origen.is_symlink() or not origen.resolve().is_relative_to(raiz):
                raise ValueError("Se encontró una carpeta de origen fuera del almacén.")
            origenes.append(origen)
            for archivo in origen.rglob("*"):
                if archivo.is_symlink():
                    raise ValueError("Se encontró un enlace simbólico; se detuvo la migración.")
                if archivo.is_file():
                    movimientos[archivo.resolve()] = destino / archivo.relative_to(origen)
    _agregar_carpetas_sin_registro(raiz, movimientos, origenes)
    return movimientos, origenes


def _agregar_carpetas_sin_registro(raiz: Path, movimientos: dict[Path, Path], origenes: list[Path]) -> None:
    """Ordena restos históricos sin registro usando la fecha del directorio."""
    for origen in raiz.iterdir():
        if not origen.is_dir() or origen in origenes or origen.is_symlink():
            continue
        codigo = origen.name.upper()
        if codigo.startswith(("TDR-", "EETT-")):
            carpeta = carpeta_tdr
        elif codigo.startswith(("EXP-", "QA-")):
            carpeta = carpeta_expediente
        else:
            continue
        fecha = datetime.fromtimestamp(origen.stat().st_mtime)
        destino = carpeta(origen.name, fecha)
        origenes.append(origen)
        for archivo in origen.rglob("*"):
            if archivo.is_symlink():
                raise ValueError("Se encontró un enlace simbólico; se detuvo la migración.")
            if archivo.is_file():
                movimientos[archivo.resolve()] = destino / archivo.relative_to(origen)


def _hash(ruta: Path) -> str:
    huella = hashlib.sha256()
    with ruta.open("rb") as archivo:
        for bloque in iter(lambda: archivo.read(1024 * 1024), b""):
            huella.update(bloque)
    return huella.hexdigest()


def comprobar_plan(movimientos: dict[Path, Path]) -> None:
    destinos: dict[Path, Path] = {}
    for origen, destino in movimientos.items():
        if not origen.is_file() or origen == destino.resolve():
            raise ValueError("Un archivo de origen falta o ya está en su destino.")
        previo = destinos.get(destino)
        if previo and _hash(previo) != _hash(origen):
            raise ValueError("Dos archivos diferentes ocuparían el mismo destino.")
        destinos[destino] = origen
        if destino.exists() and _hash(destino) != _hash(origen):
            raise ValueError("El destino existente tiene un contenido diferente.")


def _reescribir_ruta(valor: str | None, movimientos: dict[Path, Path], origenes: list[Path]) -> str | None:
    if not valor:
        return valor
    ruta = Path(valor)
    absoluta = ruta.resolve()
    destino = movimientos.get(absoluta)
    if destino:
        return str(destino.resolve()) if ruta.is_absolute() else str(destino)
    if any(absoluta.is_relative_to(origen.resolve()) for origen in origenes):
        raise ValueError("Una referencia apunta a un archivo antiguo que falta.")
    return valor


def _reescribir_json(valor, movimientos: dict[Path, Path], origenes: list[Path]):
    if isinstance(valor, str):
        return _reescribir_ruta(valor, movimientos, origenes)
    if isinstance(valor, list):
        return [_reescribir_json(x, movimientos, origenes) for x in valor]
    if isinstance(valor, dict):
        return {k: _reescribir_json(v, movimientos, origenes) for k, v in valor.items()}
    return valor


def actualizar_referencias(db: Session, movimientos: dict[Path, Path], origenes: list[Path]) -> int:
    cambios = 0
    for modelo, atributos in (
        (Documento, ("url_archivo",)),
        (TdrFirmado, ("url_archivo", "proveedores_url_archivo", "informe_url_archivo")),
        (TdrFirmadoRevision, ("url_archivo",)),
    ):
        for fila in db.scalars(select(modelo)):
            for atributo in atributos:
                anterior = getattr(fila, atributo)
                nuevo = _reescribir_ruta(anterior, movimientos, origenes)
                if nuevo != anterior:
                    setattr(fila, atributo, nuevo)
                    cambios += 1
    for modelo, atributo in ((Expediente, "datos_tecnicos_json"), (TdrFirmado, "datos_json"), (TdrDatosVersion, "datos_json")):
        for fila in db.scalars(select(modelo)):
            anterior = getattr(fila, atributo)
            if not anterior:
                continue
            datos = json.loads(anterior)
            nuevos = _reescribir_json(datos, movimientos, origenes)
            if nuevos != datos:
                setattr(fila, atributo, json.dumps(nuevos, ensure_ascii=False))
                cambios += 1
    return cambios


def copiar_archivos(movimientos: dict[Path, Path]) -> None:
    for origen, destino in movimientos.items():
        destino.parent.mkdir(parents=True, exist_ok=True)
        if not destino.exists():
            shutil.copy2(origen, destino)
        if _hash(destino) != _hash(origen):
            raise ValueError("La copia no coincide con el archivo original.")


def limpiar_originales(movimientos: dict[Path, Path], origenes: list[Path]) -> None:
    for origen, destino in movimientos.items():
        if _hash(destino) != _hash(origen):
            raise ValueError("Se conservó un original porque su copia cambió.")
        origen.unlink()
    for carpeta in origenes:
        for subcarpeta in sorted((p for p in carpeta.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
            subcarpeta.rmdir()
        carpeta.rmdir()


def ejecutar(aplicar: bool) -> None:
    raiz = cfg().upload_dir.resolve()
    with SessionFactory() as db:
        movimientos, origenes = construir_plan(db, raiz)
        comprobar_plan(movimientos)
        cambios = actualizar_referencias(db, movimientos, origenes)
        print(f"Plan: {len(origenes)} carpetas, {len(movimientos)} archivos, {cambios} referencias.")
        if not aplicar:
            db.rollback()
            return
        bloqueo = raiz / ".organizar_archivos.lock"
        descriptor = os.open(bloqueo, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.close(descriptor)
        try:
            copiar_archivos(movimientos)
            db.commit()
            limpiar_originales(movimientos, origenes)
            print("Migración aplicada y originales retirados después de verificar las copias.")
        finally:
            bloqueo.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Copia, actualiza la base y retira originales")
    ejecutar(parser.parse_args().apply)
