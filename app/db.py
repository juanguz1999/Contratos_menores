"""
Conexión a la base propia de Contratos Menores.

Esta conexión se utiliza únicamente para la información generada
por la aplicación:

- Usuarios.
- Expedientes.
- Historial de estados.
- Documentos.
- Auditoría.
- Debida diligencia y evaluaciones, posteriormente.

La información del ERP Spring se consulta mediante una conexión
independiente y de solo lectura.
"""

from collections.abc import Generator

from fastapi import Request
from sqlalchemy import URL, create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import (
    DeclarativeBase,
    Session as SQLAlchemySession,
    sessionmaker,
)

from app.config import cfg


settings = cfg()

# Segundos máximos de una consulta, y de la espera por un bloqueo (más corta,
# para que el error sea claro: «Lock request time out period exceeded»).
QUERY_TIMEOUT = 120
LOCK_TIMEOUT_MS = 30_000


class Base(DeclarativeBase):
    """
    Clase base para los modelos SQLAlchemy de la aplicación.
    """

    pass


def build_database_url() -> URL:
    """
    Construye la conexión a SQL Server de forma segura.

    SQLAlchemy URL.create evita problemas cuando la contraseña
    contiene caracteres especiales como @, #, %, / o :.
    """

    if not settings.app_database_enabled:
        raise RuntimeError(
            "La base SQL Server de la aplicación no está habilitada. "
            "Configure APP_DATABASE_ENABLED=true en el archivo .env."
        )

    required_values = {
        "APP_DATABASE_SERVER": settings.app_database_server,
        "APP_DATABASE_NAME": settings.app_database_name,
        "APP_DATABASE_USERNAME": settings.app_database_username,
        "APP_DATABASE_PASSWORD": settings.app_database_password,
    }

    missing_values = [
        variable_name
        for variable_name, variable_value in required_values.items()
        if not variable_value
    ]

    if missing_values:
        raise RuntimeError(
            "Faltan variables para la base de la aplicación: "
            + ", ".join(missing_values)
        )

    return URL.create(
        drivername="mssql+pymssql",
        username=settings.app_database_username,
        password=settings.app_database_password,
        host=settings.app_database_server,
        port=settings.app_database_port,
        database=settings.app_database_name,
    )


def create_database_engine() -> Engine:
    """
    Crea el motor SQLAlchemy para BD_CONTRATOS_MENORES.
    """

    database_url = build_database_url()

    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_recycle=1800,
        pool_size=10,
        max_overflow=20,
        pool_timeout=30,
        connect_args={
            "login_timeout": settings.app_database_connection_timeout,
            # Límite de cada consulta. Sin él (el valor por defecto de
            # pymssql es esperar para siempre), una consulta bloqueada por
            # otra transacción retenía su conexión indefinidamente; con
            # varias así el pool se agotaba y toda la aplicación quedaba
            # colgada hasta reiniciar IIS.
            "timeout": QUERY_TIMEOUT,
        },
        echo=settings.app_env == "development"
        and False,
    )


engine = create_database_engine()


@event.listens_for(engine, "connect")
def _limitar_espera_por_bloqueos(dbapi_connection, connection_record) -> None:
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute(f"SET LOCK_TIMEOUT {LOCK_TIMEOUT_MS}")
    finally:
        cursor.close()


Session = sessionmaker(
    bind=engine,
    class_=SQLAlchemySession,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


def get_db(request: Request) -> Generator[SQLAlchemySession, None, None]:
    """
    Proporciona una sesión de base de datos por solicitud.

    La sesión siempre se cierra al finalizar la solicitud,
    incluso cuando ocurre una excepción. Queda además en
    `request.state.db` para que el contexto común de las plantillas
    (menú, contadores) use la MISMA conexión: si abriera otra, cada
    solicitud ocuparía dos conexiones del pool y, con varias solicitudes
    simultáneas, todas podían quedar esperando una segunda conexión.
    """

    database_session = Session()
    request.state.db = database_session

    try:
        yield database_session

    except Exception:
        database_session.rollback()
        raise

    finally:
        database_session.close()


def test_database_connection() -> dict[str, object]:
    """
    Verifica que la aplicación pueda conectarse a SQL Server.

    No inserta, actualiza ni elimina información.
    """

    try:
        with engine.connect() as connection:
            result = connection.execute(
                text(
                    """
                    SELECT
                        DB_NAME() AS BaseDatos,
                        SYSTEM_USER AS UsuarioConectado,
                        @@SERVERNAME AS Servidor,
                        (
                            SELECT COUNT(*)
                            FROM cm.Expediente
                        ) AS Expedientes
                    """
                )
            ).mappings().one()

        return {
            "status": "success",
            "database": result["BaseDatos"],
            "user": result["UsuarioConectado"],
            "server": result["Servidor"],
            "expedientes": int(
                result["Expedientes"] or 0
            ),
            "message": (
                "Conexión con la base de la aplicación "
                "realizada correctamente."
            ),
        }

    except Exception as error:
        return {
            "status": "error",
            "error": type(error).__name__,
            "message": str(error),
        }