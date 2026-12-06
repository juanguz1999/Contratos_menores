"""
Reinicia el servidor de desarrollo de Contratos Menores (puerto 8000).

Detiene SOLO los procesos de Python de esta app (run.py, sus workers
spawn_main y el que escucha en el puerto 8000), vuelve a lanzar
.venv\\Scripts\\python.exe run.py en segundo plano y espera a que responda.
Salida del servidor: logs/servidor.log (errores en logs/servidor.err.log).

Uso: .venv\\Scripts\\python.exe reiniciar_servidor.py
"""

import ssl
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import psutil

from limpiar_logs import limpiar_logs

RAIZ = Path(__file__).resolve().parent
PYTHON = RAIZ / ".venv" / "Scripts" / "python.exe"
PUERTO = 8000


def procesos_de_la_app() -> list[psutil.Process]:
    encontrados: dict[int, psutil.Process] = {}
    for proc in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            nombre = (proc.info["name"] or "").lower()
            linea = " ".join(proc.info["cmdline"] or [])
            if nombre.startswith("python") and ("run.py" in linea or "spawn_main" in linea):
                encontrados[proc.pid] = proc
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    for conexion in psutil.net_connections(kind="tcp"):
        if conexion.laddr and conexion.laddr.port == PUERTO and conexion.status == psutil.CONN_LISTEN and conexion.pid:
            try:
                encontrados[conexion.pid] = psutil.Process(conexion.pid)
            except psutil.NoSuchProcess:
                pass
    encontrados.pop(psutil.Process().pid, None)  # nunca a sí mismo
    return list(encontrados.values())


def esquema() -> str:
    """https si run.py va a usar el certificado de certs/ (ver run.py)."""
    certs = RAIZ / "certs"
    return "https" if (certs / "servidor.crt").exists() and (certs / "servidor.key").exists() else "http"


def responde() -> bool:
    try:
        # Conexión local: no se valida el certificado (puede ser autofirmado).
        contexto = ssl._create_unverified_context()
        with urllib.request.urlopen(f"{esquema()}://localhost:{PUERTO}/login", timeout=5, context=contexto) as r:
            return r.status == 200
    except Exception:
        return False


def main() -> int:
    for proc in procesos_de_la_app():
        try:
            proc.kill()
            print(f"Detenido proceso {proc.pid}")
        except psutil.NoSuchProcess:
            pass
    time.sleep(2)

    logs = RAIZ / "logs"
    logs.mkdir(exist_ok=True)
    for hecho in limpiar_logs(logs):
        print(f"Logs: {hecho}")
    salida = open(logs / "servidor.log", "ab")
    errores = open(logs / "servidor.err.log", "ab")
    subprocess.Popen(
        [str(PYTHON), "run.py"],
        cwd=RAIZ,
        stdout=salida,
        stderr=errores,
        stdin=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW,
    )

    for intento in range(60):
        if responde():
            print(f"Servidor listo en {esquema()}://localhost:{PUERTO} (tras {intento * 2 + 2} s)")
            return 0
        time.sleep(2)
    print("El servidor no respondió en 2 minutos. Revise logs/servidor.err.log")
    return 1


if __name__ == "__main__":
    sys.exit(main())
