"""Barrera de publicación: inspecciona nombres de Git, nunca el contenido privado."""
from pathlib import PurePosixPath
import subprocess


def prohibido(nombre: str) -> bool:
    ruta = PurePosixPath(nombre)
    archivo = ruta.name.lower()
    return (ruta.suffix.lower() in {".key", ".pfx", ".p12"}
            or archivo == ".env" or (archivo.startswith(".env.") and archivo != ".env.example")
            or any("respaldo" in parte.lower() for parte in ruta.parts))


def main() -> int:
    resultado = subprocess.run(["git", "ls-files", "-z"], capture_output=True, check=True)
    archivos = resultado.stdout.decode("utf-8").split("\0")
    bloqueados = [nombre for nombre in archivos if nombre and prohibido(nombre)]
    if bloqueados:
        print("PUBLICACIÓN BLOQUEADA: Git rastrea material privado o respaldos.")
        print("Revisar con TI los siguientes nombres (sin abrir su contenido):")
        for nombre in bloqueados:
            print(nombre)
        return 1
    print("Nombres de archivos versionados: sin material privado conocido.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
