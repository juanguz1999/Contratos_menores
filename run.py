"""
Punto de entrada de Contratos Menores AMSAC.

El almacén nativo de certificados de Windows (truststore) se activa en
app/main.py, NO aquí: inyectarlo antes de uvicorn.run hace que el contexto
SSL del propio servidor HTTPS se cree con truststore y el servidor cierra
cada conexión sin responder. Uvicorn crea su contexto SSL antes de importar
la app, así que el servidor queda con el ssl estándar y los clientes
salientes (MSAL, Graph) siguen usando el almacén de Windows.
"""

import socket
import ssl
import sys
import urllib.error
import urllib.request
from pathlib import Path

import uvicorn


# Certificado HTTPS. Microsoft Entra solo acepta http:// para localhost, así
# que para entrar desde otras PCs la app debe servirse por https. Si estos
# archivos existen se usan; si no, el servidor arranca en http como antes.
# Para cambiar al certificado de la CA de AMSAC basta con reemplazarlos.
CERTS = Path(__file__).resolve().parent / "certs"
SSL_CERTFILE = CERTS / "servidor.crt"
SSL_KEYFILE = CERTS / "servidor.key"
USA_HTTPS = SSL_CERTFILE.exists() and SSL_KEYFILE.exists()
ESQUEMA = "https" if USA_HTTPS else "http"


def _rechazar_si_ya_esta_corriendo(port: int) -> None:
    """
    Evita apilar una segunda instancia sobre una que ya ocupa el puerto.

    Si el puerto ya está en uso:
    - y responde de forma saludable, no se abre una nueva instancia;
      solo se informa que ya está disponible.
    - y NO responde (proceso colgado de un arranque anterior), se
      detiene el arranque con instrucciones para cerrarlo, en vez de
      sumar otro proceso duplicado al problema.
    """

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(1)
        puerto_ocupado = sock.connect_ex(("127.0.0.1", port)) == 0

    if not puerto_ocupado:
        return

    try:
        # Conexión local: no se valida el certificado (puede ser autofirmado).
        with urllib.request.urlopen(
            f"{ESQUEMA}://127.0.0.1:{port}/api/health",
            timeout=3,
            context=ssl._create_unverified_context(),
        ) as response:
            if response.status == 200:
                print(
                    f"[INICIO] La aplicación ya está en ejecución y "
                    f"respondiendo en {ESQUEMA}://localhost:{port}"
                )
                print(
                    "[INICIO] No se inició una segunda instancia. "
                    "Abre esa URL en el navegador."
                )
                sys.exit(0)

    except (urllib.error.URLError, TimeoutError, OSError):
        pass

    print(
        f"[INICIO] ERROR: el puerto {port} ya está ocupado por otro "
        "proceso que no responde (probablemente una instancia anterior "
        "colgada)."
    )
    print(
        "[INICIO] Ciérralo antes de continuar. En PowerShell:"
    )
    print(
        f"[INICIO]   Get-NetTCPConnection -LocalPort {port} | "
        "Select OwningProcess"
    )
    print("[INICIO]   Stop-Process -Id <PID> -Force")
    sys.exit(1)


if __name__ == "__main__":
    _rechazar_si_ya_esta_corriendo(8000)

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        # Solo vigilar el código fuente. Si se vigila toda la carpeta del
        # proyecto, cada PDF guardado en uploads/ (o archivo generado en
        # __pycache__/data/etc.) se interpreta como un cambio de código y
        # reinicia el servidor en plena solicitud, cortando al usuario.
        reload_dirs=["app"],
        # Sin límite, la recarga espera indefinidamente a que el navegador
        # cierre sus conexiones abiertas (p. ej. el visor de un PDF) y el
        # servidor queda colgado con el código anterior.
        timeout_graceful_shutdown=5,
        log_level="info",
        ssl_certfile=str(SSL_CERTFILE) if USA_HTTPS else None,
        ssl_keyfile=str(SSL_KEYFILE) if USA_HTTPS else None,
    )