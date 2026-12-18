"""
Migraciones automáticas de BD_CONTRATOS_MENORES.

Al arrancar la aplicación se aplican, en orden de nombre, los scripts de
db/migrations que aún no figuran en cm.MigracionAplicada. Así publicar una
versión nueva es copiar el código y reiniciar: la base se actualiza sola.

Reglas:
  * Cada script corre en una transacción: si falla, se deshace completo, se
    registra en el log y no se aplican los siguientes (el arranque se cancela).
  * Los scripts se dividen en sentencias por líneas "GO" y por ";" al final
    de línea (SQL Server no admite usar en el mismo lote una columna que se
    acaba de agregar).
  * Los scripts anteriores a este mecanismo no eran repetibles (y el del
    2026-10-05 modifica datos): para ellos hay una comprobación de que su
    efecto ya existe; si existe, se anotan como aplicados SIN ejecutarlos.
  * Un candado de SQL Server (sp_getapplock) evita que dos procesos los
    apliquen a la vez.
  * Los scripts nuevos deben escribirse repetibles (IF NOT EXISTS ...).

Se desactiva con AUTO_MIGRAR=false en el .env.
"""

from __future__ import annotations

import hashlib
import logging
import re
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

logger = logging.getLogger("app.migraciones")

CARPETA = Path(__file__).resolve().parents[1] / "db" / "migrations"

# Scripts previos al mecanismo -> condición SQL que es verdadera si su efecto
# ya está en la base (en ese caso no se ejecutan, solo se anotan).
YA_APLICADO = {
    "2026-09-16_orden_expediente.sql":
        "OBJECT_ID('cm.OrdenExpediente', 'U') IS NOT NULL",
    "2026-09-16_revision_supervisor_seleccion_proveedor.sql":
        "OBJECT_ID('cm.RevisionSupervisor', 'U') IS NOT NULL",
    "2026-09-17_cuadro_necesidades.sql":
        "OBJECT_ID('cm.CuadroNecesidades', 'U') IS NOT NULL",
    "2026-10-02_tdr_firmado.sql":
        "OBJECT_ID('cm.TdrFirmado', 'U') IS NOT NULL",
    "2026-10-02_tdr_firmado_validacion_firma.sql":
        "COL_LENGTH('cm.TdrFirmado', 'FirmaEstado') IS NOT NULL",
    "2026-10-05_aprobacion_escalonada_expediente.sql":
        "COL_LENGTH('cm.Usuario', 'NivelAprobacion') IS NOT NULL",
}

_CREAR_CONTROL = """
IF OBJECT_ID('cm.MigracionAplicada', 'U') IS NULL
CREATE TABLE cm.MigracionAplicada (
    Archivo NVARCHAR(200) NOT NULL,
    HashSHA256 VARCHAR(64) NOT NULL,
    Modo VARCHAR(20) NOT NULL,
    FechaAplicacion DATETIME2 NOT NULL CONSTRAINT DF_MigracionAplicada_Fecha DEFAULT (SYSDATETIME()),
    CONSTRAINT PK_MigracionAplicada PRIMARY KEY (Archivo)
)
"""


def _sentencias(sql: str) -> list[str]:
    """Divide un script en sentencias ejecutables una a una."""
    lotes = re.split(r"^\s*GO\s*$", sql, flags=re.IGNORECASE | re.MULTILINE)
    sentencias: list[str] = []
    for lote in lotes:
        for parte in re.split(r";\s*$", lote, flags=re.MULTILINE):
            limpia = "\n".join(
                linea for linea in parte.splitlines() if not linea.strip().startswith("--")
            ).strip()
            if limpia:
                sentencias.append(limpia)
    return sentencias


def _aplicadas(con: Connection) -> set[str]:
    return set(con.execute(text("SELECT Archivo FROM cm.MigracionAplicada")).scalars().all())


def _adquirir_candado(con: Connection) -> None:
    codigo = con.execute(text(
        "DECLARE @codigo INT; "
        "EXEC @codigo = sp_getapplock @Resource = 'cm_migraciones', "
        "@LockMode = 'Exclusive', @LockOwner = 'Session', @LockTimeout = 120000; "
        "SELECT @codigo"
    )).scalar()
    if codigo is None or codigo < 0:
        raise RuntimeError("No se obtuvo el candado exclusivo de migraciones.")


def aplicar_pendientes(engine: Engine) -> dict[str, list[str]]:
    """Aplica las migraciones pendientes. Devuelve qué se ejecutó, qué se
    anotó como ya presente y qué falló (para el log y las pruebas)."""
    resultado: dict[str, list[str]] = {"ejecutadas": [], "ya_presentes": [], "fallidas": []}
    if not CARPETA.exists():
        return resultado
    archivos = sorted(CARPETA.glob("*.sql"))

    with engine.connect() as candado:
        # Candado de sesión: otro proceso que arranque a la vez espera aquí.
        _adquirir_candado(candado)
        try:
            with engine.begin() as con:
                con.execute(text(_CREAR_CONTROL))
            with engine.connect() as con:
                hechas = _aplicadas(con)

            for archivo in archivos:
                if archivo.name in hechas:
                    continue
                contenido = archivo.read_text(encoding="utf-8")
                huella = hashlib.sha256(contenido.encode("utf-8")).hexdigest()
                try:
                    with engine.begin() as con:
                        condicion = YA_APLICADO.get(archivo.name)
                        presente = condicion and con.execute(
                            text(f"SELECT CASE WHEN {condicion} THEN 1 ELSE 0 END")
                        ).scalar()
                        if presente:
                            modo = "YA_PRESENTE"
                        else:
                            for sentencia in _sentencias(contenido):
                                con.execute(text(sentencia))
                            modo = "EJECUTADA"
                        con.execute(
                            text("INSERT INTO cm.MigracionAplicada (Archivo, HashSHA256, Modo) "
                                 "VALUES (:a, :h, :m)"),
                            {"a": archivo.name, "h": huella, "m": modo},
                        )
                    if modo == "EJECUTADA":
                        resultado["ejecutadas"].append(archivo.name)
                        logger.warning("[MIGRACIONES] Aplicada: %s", archivo.name)
                    else:
                        resultado["ya_presentes"].append(archivo.name)
                        logger.info("[MIGRACIONES] Ya presente en la base: %s", archivo.name)
                except Exception:
                    resultado["fallidas"].append(archivo.name)
                    logger.exception(
                        "[MIGRACIONES] Falló %s; se deshizo y no se aplican las siguientes. "
                        "Revise el script y reinicie la aplicación.", archivo.name,
                    )
                    break
        finally:
            candado.execute(text(
                "EXEC sp_releaseapplock @Resource = 'cm_migraciones', @LockOwner = 'Session'"
            ))
    return resultado
