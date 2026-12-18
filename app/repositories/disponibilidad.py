"""Consulta acotada del esquema para la sonda de disponibilidad."""
from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

from app.db import build_database_url


@lru_cache(maxsize=1)
def _engine_sonda():
    return create_engine(build_database_url(), poolclass=NullPool,
                         connect_args={"login_timeout": 3, "timeout": 3})


def migraciones_aplicadas() -> set[str]:
    with _engine_sonda().connect() as conexion:
        conexion.execute(text("SELECT 1"))
        return set(conexion.execute(text("SELECT Archivo FROM cm.MigracionAplicada")).scalars())
