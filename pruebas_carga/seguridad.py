"""La carga solo se autoriza en un destino de pruebas y con cuentas sintéticas."""
from urllib.parse import urlsplit


def validar_destino(url: str, base_datos: str) -> None:
    partes = urlsplit(url)
    host = (partes.hostname or "").lower()
    local = host in {"localhost", "127.0.0.1", "::1"}
    pruebas = host.split(".")[0] in {"staging", "pruebas", "test"}
    if partes.scheme not in {"http", "https"} or partes.username or partes.password:
        raise ValueError("URL de pruebas inválida.")
    if not (local or pruebas) or not base_datos.endswith("_Test"):
        raise ValueError("La carga requiere localhost/staging/pruebas/test y una base exclusiva _Test.")
