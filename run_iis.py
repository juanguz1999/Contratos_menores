"""
Punto de entrada en IIS (AspNetCoreModuleV2, ver web.config).

IIS atiende el HTTPS público con su propio certificado y reenvía las
solicitudes a este proceso por http en 127.0.0.1, en el puerto que le asigna
(variable ASPNETCORE_PORT; HTTP_PLATFORM_PORT si se usa HttpPlatformHandler).
A diferencia de run.py: sin recarga
automática, sin certificado propio y con un solo proceso (los certificados
elegidos al firmar, las búsquedas del SEACE y el resumen semanal viven en
memoria del proceso).
"""

import asyncio
import os

import uvicorn


if __name__ == "__main__":
    # En Windows el ProactorEventLoop puede cerrar definitivamente el socket
    # de escucha tras un WinError 64 de un cliente desconectado. IIS conserva
    # entonces el proceso vivo, pero todas las solicitudes reciben 502.3.
    if os.name == "nt":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    # .env, uploads/ y logs/ se resuelven contra el directorio actual: fijarlo
    # a la carpeta del proyecto sin depender de con cuál lo lance IIS.
    os.chdir(os.path.dirname(os.path.abspath(__file__)))

    # IIS deja un logs/iis_*.log por arranque: borrar los viejos.
    from limpiar_logs import limpiar_logs

    for hecho in limpiar_logs():
        print(f"[INICIO] Logs: {hecho}")

    puerto = os.environ.get("ASPNETCORE_PORT") or os.environ.get(
        "HTTP_PLATFORM_PORT", "8000"
    )
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=int(puerto),
        workers=1,
        # IIS es el proxy: la IP real de la PC y el https llegan en las
        # cabeceras X-Forwarded-*.
        proxy_headers=True,
        forwarded_allow_ips="127.0.0.1",
        timeout_graceful_shutdown=5,
        log_level="info",
    )
