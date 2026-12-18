"""Áreas con personal activo obtenidas exclusivamente desde ERP Spring."""

import logging
import threading
import time
from typing import Any


logger = logging.getLogger(__name__)
_TTL_OK = 3600.0
_TTL_ERROR = 60.0
_lock = threading.Lock()
_cache: tuple[float, list[tuple[str, str]], bool] | None = None
_usuarios_cache: tuple[float, dict[str, tuple[str, str]], bool] | None = None


def _texto(valor: Any) -> str:
    if isinstance(valor, bytes):
        for encoding in ("cp1252", "latin-1", "utf-8"):
            try:
                return " ".join(valor.decode(encoding).strip().split())
            except UnicodeDecodeError:
                continue
    return " ".join(str(valor or "").strip().split())


def _consultar() -> list[tuple[str, str]]:
    from app.integrations.erp import get_erp_connection

    connection = get_erp_connection()
    try:
        cursor = connection.cursor(as_dict=True)
        cursor.execute(
            """
            SELECT DISTINCT
                   RTRIM(E.CentroCostos) AS codigo,
                   CONVERT(
                       VARBINARY(MAX),
                       COALESCE(
                           NULLIF(LTRIM(RTRIM(AC.LocalName)), ''),
                           'AREA DE PERSONA NO IDENTIFICADA'
                       )
                   ) AS nombre_bytes
            FROM dbo.EmpleadoMast AS E
            INNER JOIN dbo.PersonaMast AS P
                    ON P.Persona = E.Empleado
            LEFT JOIN dbo.AC_CostCenterMst AS AC
                   ON LTRIM(RTRIM(AC.CostCenter)) = LTRIM(RTRIM(E.CentroCostos))
            WHERE E.CompaniaSocio = '00000000'
              AND E.TipoPlanilla = 'EM'
              AND E.Sucursal = 'LIMA'
              AND E.Estado = 'A'
              AND E.FechaCese IS NULL
              AND NULLIF(LTRIM(RTRIM(E.CentroCostos)), '') IS NOT NULL
            ORDER BY nombre_bytes, codigo
            """
        )
        areas = [
            (_texto(row.get("nombre_bytes")), _texto(row.get("codigo")))
            for row in cursor.fetchall()
        ]
        areas = [(nombre, codigo) for nombre, codigo in areas if nombre and codigo]
        if not areas:
            raise RuntimeError("Spring no devolvió áreas con personal activo.")
        return areas
    finally:
        connection.close()


def area_de_usuario(dni: str = "") -> tuple[str, str] | None:
    """Resuelve el área activa por DNI o correo en PersonaMast."""
    global _usuarios_cache
    identificador = str(dni or "").strip().lower()
    clave = identificador if "@" in identificador else "".join(ch for ch in identificador if ch.isdigit())
    if not clave:
        return None

    import time

    ahora = time.monotonic()
    with _lock:
        if _usuarios_cache is not None:
            guardado, usuarios, error = _usuarios_cache
            if ahora - guardado < (_TTL_ERROR if error else _TTL_OK):
                return usuarios.get(clave)
        try:
            from app.integrations.erp import get_erp_connection

            connection = get_erp_connection()
            try:
                cursor = connection.cursor(as_dict=True)
                cursor.execute(
                    """
                    SELECT DISTINCT
                           LTRIM(RTRIM(P.CorreoElectronico)) AS correo,
                           LTRIM(RTRIM(P.Documento)) AS dni,
                           RTRIM(E.CentroCostos) AS codigo,
                           CONVERT(
                               VARBINARY(MAX),
                               COALESCE(NULLIF(LTRIM(RTRIM(AC.LocalName)), ''),
                                        'AREA DE PERSONA NO IDENTIFICADA')
                           ) AS nombre_bytes
                    FROM dbo.EmpleadoMast AS E
                    INNER JOIN dbo.PersonaMast AS P
                            ON P.Persona = E.Empleado
                    LEFT JOIN dbo.AC_CostCenterMst AS AC
                           ON LTRIM(RTRIM(AC.CostCenter)) = LTRIM(RTRIM(E.CentroCostos))
                    WHERE E.CompaniaSocio = '00000000'
                      AND E.TipoPlanilla = 'EM'
                      AND E.Sucursal = 'LIMA'
                      AND E.Estado = 'A'
                      AND E.FechaCese IS NULL
                      AND NULLIF(LTRIM(RTRIM(P.CorreoElectronico)), '') IS NOT NULL
                      AND NULLIF(LTRIM(RTRIM(E.CentroCostos)), '') IS NOT NULL
                    """
                )
                usuarios = {}
                for row in cursor.fetchall():
                    area = (_texto(row.get("nombre_bytes")), _texto(row.get("codigo")))
                    dni_row = "".join(ch for ch in _texto(row.get("dni")) if ch.isdigit())
                    correo_row = _texto(row.get("correo")).lower()
                    if dni_row:
                        usuarios[dni_row] = area
                    if correo_row:
                        usuarios[correo_row] = area
                error = False
            finally:
                connection.close()
        except Exception as exc:
            logger.warning("No se pudo resolver el área del usuario desde Spring: %s", exc)
            usuarios = {}
            error = True
        _usuarios_cache = (ahora, usuarios, error)
        return usuarios.get(clave)


def obtener() -> list[tuple[str, str]]:
    """Devuelve exclusivamente las áreas activas de Spring, con caché."""
    global _cache
    ahora = time.monotonic()
    with _lock:
        if _cache is not None:
            guardado, catalogo, error = _cache
            if ahora - guardado < (_TTL_ERROR if error else _TTL_OK):
                return list(catalogo)
        try:
            catalogo = _consultar()
            error = False
        except Exception as exc:
            logger.warning("No se pudo cargar el catálogo de áreas desde Spring: %s", exc)
            catalogo = []
            error = True
        _cache = (ahora, catalogo, error)
        return list(catalogo)
