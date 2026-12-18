"""Consulta OSV con nombres/versiones públicos; no envía configuración ni código."""
import importlib.metadata
import json
import urllib.request


def consultar(paquetes: list[tuple[str, str]]) -> list[tuple[str, str, list[str]]]:
    consultas = [{"package": {"name": nombre, "ecosystem": "PyPI"}, "version": version}
                 for nombre, version in paquetes]
    request = urllib.request.Request("https://api.osv.dev/v1/querybatch",
        data=json.dumps({"queries": consultas}).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=45) as respuesta:
        resultados = json.load(respuesta)["results"]
    if len(resultados) != len(paquetes):
        raise ValueError("OSV devolvió un resultado incompleto.")
    return [(nombre, version, [aviso["id"] for aviso in resultado.get("vulns", [])])
            for (nombre, version), resultado in zip(paquetes, resultados) if resultado.get("vulns")]


def main() -> int:
    paquetes = sorted((d.metadata["Name"], d.version) for d in importlib.metadata.distributions()
                      if d.metadata.get("Name"))
    try:
        afectados = consultar(paquetes)
    except Exception:
        print("No se pudo completar la consulta OSV; seguridad de dependencias no verificada.")
        return 2
    for nombre, version, avisos in afectados:
        print(nombre, version, ", ".join(avisos))
    print(f"{len(paquetes)} paquetes consultados; {len(afectados)} con avisos OSV.")
    return 1 if afectados else 0


if __name__ == "__main__":
    raise SystemExit(main())
