"""Arranque y disponibilidad; los errores externos nunca se exponen al cliente."""
from dataclasses import dataclass
from pathlib import Path
import tempfile

from app.repositories.disponibilidad import migraciones_aplicadas


@dataclass(frozen=True)
class Disponibilidad:
    database: bool
    migrations: bool
    storage: bool

    @property
    def ready(self) -> bool:
        return self.database and self.migrations and self.storage


def comprobar(upload_dir: Path, migraciones: Path) -> Disponibilidad:
    database, schema, storage = False, False, False
    try:
        aplicadas = migraciones_aplicadas()
        database = True
        schema = {p.name for p in migraciones.glob("*.sql")} <= aplicadas
    except Exception:
        pass
    try:
        # El mismo usuario del proceso debe poder crear, leer y eliminar.
        with tempfile.TemporaryFile(dir=upload_dir) as archivo:
            archivo.write(b"ready")
            archivo.seek(0)
            storage = archivo.read() == b"ready"
    except OSError:
        pass
    return Disponibilidad(database, schema, storage)


def preparar_esquema(engine, aplicar) -> None:
    try:
        resultado = aplicar(engine)
    except Exception:
        raise RuntimeError("No se pudo comprobar el esquema; arranque cancelado.") from None
    if resultado["fallidas"]:
        raise RuntimeError("Falló una migración obligatoria; arranque cancelado.")
