"""
Mantenimiento de logs/: evita que la carpeta crezca sin límite.

- IIS crea un `iis_<fecha>_<pid>.log` nuevo en cada arranque del proceso
  (ver web.config): se borran los de más de DIAS_IIS días.
- `servidor.log` y `servidor.err.log` (servidor de desarrollo, ver
  reiniciar_servidor.py) se abren en modo "agregar": al pasar de
  MAX_BYTES se renombran a `.1`, `.2`, ... y se conservan COPIAS.

Se llama al arrancar (run_iis.py y reiniciar_servidor.py), cuando el
proceso anterior ya no tiene los archivos abiertos. También se puede
ejecutar a mano:  .venv\\Scripts\\python.exe limpiar_logs.py
"""

import time
from pathlib import Path

LOGS = Path(__file__).resolve().parent / "logs"
DIAS_IIS = 30
MAX_BYTES = 5 * 1024 * 1024
COPIAS = 3
ROTABLES = ("servidor.log", "servidor.err.log")


def limpiar_logs(carpeta: Path = LOGS) -> list[str]:
    """Aplica la limpieza y devuelve qué hizo (para mostrarlo)."""
    hechos: list[str] = []
    if not carpeta.is_dir():
        return hechos

    limite = time.time() - DIAS_IIS * 24 * 60 * 60
    for log in carpeta.glob("iis_*.log"):
        try:
            if log.stat().st_mtime < limite:
                log.unlink()
                hechos.append(f"borrado {log.name}")
        except OSError:
            # En uso por un proceso vivo o sin permiso: se intenta la próxima vez.
            continue

    for nombre in ROTABLES:
        log = carpeta / nombre
        try:
            if not log.exists() or log.stat().st_size <= MAX_BYTES:
                continue
            (carpeta / f"{nombre}.{COPIAS}").unlink(missing_ok=True)
            for n in range(COPIAS - 1, 0, -1):
                anterior = carpeta / f"{nombre}.{n}"
                if anterior.exists():
                    anterior.rename(carpeta / f"{nombre}.{n + 1}")
            log.rename(carpeta / f"{nombre}.1")
            hechos.append(f"rotado {nombre}")
        except OSError:
            continue

    return hechos


if __name__ == "__main__":
    for hecho in limpiar_logs() or ["nada que limpiar"]:
        print(hecho)
