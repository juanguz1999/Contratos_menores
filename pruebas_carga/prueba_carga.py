"""
Prueba de carga de Contratos Menores: N usuarios simulados navegando a la vez.

Cada usuario virtual inicia sesión con una cookie firmada con APP_SECRET_KEY
(la misma que crea /auth/callback, sin pasar por Microsoft) y recorre páginas
de solo lectura como lo haría una persona: dashboard, mis expedientes,
listado y detalle de expedientes, aprobaciones, avisos, etc. Cada página va
acompañada de /auth/foto y del contador de avisos, como en el navegador.

Mide:
  * tiempo de respuesta por ruta (p50, p95, máximo) y errores;
  * si el servidor sigue atendiendo: consulta /api/health cada segundo
    (si tarda, el event loop está bloqueado);
  * que la prueba no escribió nada: compara las escrituras por tabla de la
    base antes y después.

Seguridad:
  * Solo GET, y nunca rutas que modifican datos (p. ej. /notificaciones/{id}/abrir).
  * Se detiene sola si más del 20 % de las respuestas de los últimos 30 s
    son errores, o si /api/health deja de responder 30 s.
  * Solo se permite un entorno de pruebas con base _Test y cuentas sintéticas.

Uso (desde la carpeta del proyecto):
  .venv\\Scripts\\python.exe pruebas_carga\\prueba_carga.py --url http://localhost:8000 --sin-erp
  .venv\\Scripts\\python.exe pruebas_carga\\prueba_carga.py --url http://localhost:8000 --usuarios 2 --duracion 20 --sin-erp
Opciones: --url, --usuarios, --duracion (s), --rampa (s), --pausa-min/--pausa-max (s
entre páginas), --sin-erp (omite /requerimientos, que consulta el ERP).

Resultados: pruebas_carga/resultados/carga_<fecha>.json (y el resumen en pantalla).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import statistics
import sys
import time
from base64 import b64encode
from collections import defaultdict, deque
from datetime import datetime
from pathlib import Path

import httpx
import itsdangerous

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from sqlalchemy import text  # noqa: E402

from app.config import cfg  # noqa: E402
from app.db import engine  # noqa: E402

COOKIE = "contratos_menores_session"  # ver SessionMiddleware en app/main.py

# Páginas de solo lectura y su peso (qué tan seguido las abre una persona).
PAGINAS = [
    ("/", 20),
    ("/mis-expedientes", 15),
    ("/expedientes", 15),
    ("/expedientes/{eid}", 25),
    ("/aprobaciones", 5),
    ("/notificaciones", 5),
    ("/tdr-firmados", 5),
    ("/requerimientos", 10),  # consulta el ERP
]

# Error grave de la prueba: se cuenta aparte de los errores de la app.
UMBRAL_ERRORES = 0.20
VENTANA_ERRORES = 30
HEALTH_MAX_SIN_RESPUESTA = 30


def leer_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", required=True, help="Destino localhost/staging/pruebas/test")
    p.add_argument("--usuarios", type=int, default=50)
    p.add_argument("--duracion", type=int, default=600, help="segundos de carga plena")
    p.add_argument("--rampa", type=int, default=120, help="segundos para llegar a todos los usuarios")
    p.add_argument("--pausa-min", type=float, default=5.0)
    p.add_argument("--pausa-max", type=float, default=15.0)
    p.add_argument("--sin-erp", action="store_true")
    return p.parse_args()


# ----------------------------------------------------------------------
# Datos de la base
# ----------------------------------------------------------------------
def usuarios_activos() -> list[dict]:
    with engine.connect() as c:
        filas = c.execute(text(
            "SELECT Correo, NombreCompleto, EntraObjectId FROM cm.Usuario "
            "WHERE Activo = 1 AND Correo LIKE '%@example.invalid' ORDER BY UsuarioId"
        )).all()
    return [{"correo": f[0], "nombre": f[1] or f[0], "oid": str(f[2] or "")} for f in filas]


def expedientes() -> list[int]:
    with engine.connect() as c:
        return [f[0] for f in c.execute(text(
            "SELECT TOP 200 ExpedienteId FROM cm.Expediente ORDER BY ExpedienteId DESC"
        )).all()]


def escrituras_por_tabla() -> dict[str, int]:
    """Filas por tabla del esquema cm y, si el permiso lo permite, las
    actualizaciones registradas por SQL Server desde su último reinicio."""
    with engine.connect() as c:
        filas = dict(c.execute(text(
            "SELECT t.name, SUM(p.rows) FROM sys.tables t "
            "JOIN sys.schemas s ON s.schema_id = t.schema_id AND s.name = 'cm' "
            "JOIN sys.partitions p ON p.object_id = t.object_id AND p.index_id IN (0, 1) "
            "GROUP BY t.name"
        )).all())
        try:
            cambios = dict(c.execute(text(
                "SELECT OBJECT_NAME(object_id), SUM(user_updates) FROM sys.dm_db_index_usage_stats "
                "WHERE database_id = DB_ID() AND OBJECT_SCHEMA_NAME(object_id) = 'cm' "
                "GROUP BY object_id"
            )).all())
        except Exception:
            cambios = {}
    resultado = {f"filas:{k}": int(v) for k, v in filas.items()}
    resultado.update({f"updates:{k}": int(v) for k, v in cambios.items()})
    return resultado


# ----------------------------------------------------------------------
# Sesión simulada
# ----------------------------------------------------------------------
def cookie_de(usuario: dict) -> str:
    """Cookie con el mismo contenido que deja /auth/callback."""
    from sqlalchemy import select
    from app.db import Session
    from app.models import Usuario
    from app.services.sesiones import emitir
    with Session() as db:
        cuenta = db.scalar(select(Usuario).where(Usuario.correo == usuario["correo"]))
        sid = emitir(db, cuenta, False)
    sesion = {
        "authenticated": True,
        "_sid": sid,
        "_started_at": int(time.time()),
        "_last_seen": int(time.time()),
        "user": {
            "name": usuario["nombre"],
            "email": usuario["correo"],
            "object_id": usuario["oid"],
            "tenant_id": cfg().entra_tenant_id,
            "username": usuario["correo"],
            "app_roles": ["users.cm"],
        },
    }
    firmante = itsdangerous.TimestampSigner(str(cfg().app_secret_key))
    return firmante.sign(b64encode(json.dumps(sesion).encode("utf-8"))).decode("utf-8")


class Medicion:
    def __init__(self) -> None:
        self.tiempos: dict[str, list[float]] = defaultdict(list)
        self.codigos: dict[str, dict[int, int]] = defaultdict(lambda: defaultdict(int))
        self.recientes: deque[tuple[float, bool]] = deque()
        self.health: list[tuple[float, float]] = []
        self.inicio = time.monotonic()
        self.motivo_parada: str | None = None

    def anotar(self, ruta: str, segundos: float, codigo: int) -> None:
        self.tiempos[ruta].append(segundos)
        self.codigos[ruta][codigo] += 1
        ahora = time.monotonic()
        self.recientes.append((ahora, codigo == 0 or codigo >= 500))
        while self.recientes and self.recientes[0][0] < ahora - VENTANA_ERRORES:
            self.recientes.popleft()

    def tasa_errores_reciente(self) -> float:
        if len(self.recientes) < 20:
            return 0.0
        return sum(1 for _, e in self.recientes if e) / len(self.recientes)


async def pedir(cliente: httpx.AsyncClient, ruta: str, nombre: str, m: Medicion) -> None:
    t = time.monotonic()
    try:
        r = await cliente.get(ruta)
        codigo = r.status_code
    except httpx.HTTPError:
        codigo = 0  # sin respuesta (timeout o conexión cortada)
    m.anotar(nombre, time.monotonic() - t, codigo)


async def usuario_virtual(n: int, usuario: dict, eids: list[int], paginas: list[tuple[str, int]],
                          args: argparse.Namespace, m: Medicion, fin: float) -> None:
    await asyncio.sleep(args.rampa * n / max(args.usuarios, 1))
    async with httpx.AsyncClient(
        base_url=args.url, cookies={COOKIE: cookie_de(usuario)},
        timeout=60, follow_redirects=False,
    ) as cliente:
        rutas = [p for p, _ in paginas]
        pesos = [w for _, w in paginas]
        while time.monotonic() < fin and not m.motivo_parada:
            plantilla = random.choices(rutas, pesos)[0]
            ruta = plantilla.format(eid=random.choice(eids)) if "{eid}" in plantilla else plantilla
            # Lo que pide el navegador al abrir una página.
            await asyncio.gather(
                pedir(cliente, ruta, plantilla, m),
                pedir(cliente, "/auth/foto", "/auth/foto", m),
                pedir(cliente, "/notificaciones/contador", "/notificaciones/contador", m),
            )
            await asyncio.sleep(random.uniform(args.pausa_min, args.pausa_max))


async def vigilar_health(args: argparse.Namespace, m: Medicion, fin: float) -> None:
    async with httpx.AsyncClient(base_url=args.url, verify=False, timeout=HEALTH_MAX_SIN_RESPUESTA) as cliente:
        while time.monotonic() < fin and not m.motivo_parada:
            t = time.monotonic()
            try:
                await cliente.get("/api/health")
                m.health.append((t - m.inicio, time.monotonic() - t))
            except httpx.HTTPError:
                m.motivo_parada = f"/api/health no respondió en {HEALTH_MAX_SIN_RESPUESTA} s"
                return
            if m.tasa_errores_reciente() > UMBRAL_ERRORES:
                m.motivo_parada = (
                    f"más del {UMBRAL_ERRORES:.0%} de errores en los últimos {VENTANA_ERRORES} s"
                )
                return
            await asyncio.sleep(max(0.0, 1 - (time.monotonic() - t)))


async def avance(m: Medicion, fin: float) -> None:
    while time.monotonic() < fin and not m.motivo_parada:
        await asyncio.sleep(15)
        total = sum(len(v) for v in m.tiempos.values())
        ultimos = [s for _, s in m.health[-15:]]
        print(
            f"  {time.monotonic() - m.inicio:5.0f} s | {total:6d} solicitudes | "
            f"errores recientes {m.tasa_errores_reciente():.0%} | "
            f"health máx. últimos 15 s: {max(ultimos, default=0):.2f} s",
            flush=True,
        )


# ----------------------------------------------------------------------
# Resumen
# ----------------------------------------------------------------------
def percentil(valores: list[float], p: float) -> float:
    if not valores:
        return 0.0
    orden = sorted(valores)
    return orden[min(len(orden) - 1, int(round(p / 100 * (len(orden) - 1))))]


def resumen(m: Medicion, duracion: float, antes: dict, despues: dict, args) -> dict:
    filas = []
    for ruta, tiempos in sorted(m.tiempos.items(), key=lambda kv: -len(kv[1])):
        codigos = dict(m.codigos[ruta])
        errores = sum(n for c, n in codigos.items() if c == 0 or c >= 500)
        filas.append({
            "ruta": ruta, "n": len(tiempos), "errores": errores, "codigos": codigos,
            "p50": percentil(tiempos, 50), "p95": percentil(tiempos, 95), "max": max(tiempos),
        })
    cambios = {k: despues.get(k, 0) - v for k, v in antes.items() if despues.get(k, 0) != v}
    cambios.update({k: v for k, v in despues.items() if k not in antes})
    health = [s for _, s in m.health]
    total = sum(f["n"] for f in filas)
    return {
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "url": args.url, "usuarios": args.usuarios, "duracion_s": round(duracion),
        "motivo_parada": m.motivo_parada,
        "solicitudes": total,
        "solicitudes_por_s": round(total / duracion, 2) if duracion else 0,
        "errores": sum(f["errores"] for f in filas),
        "health": {
            "p50": percentil(health, 50), "p95": percentil(health, 95),
            "max": max(health, default=0), "media": statistics.fmean(health) if health else 0,
        },
        "rutas": filas,
        "escrituras_en_bd_durante_la_prueba": cambios,
    }


def imprimir(r: dict) -> None:
    print()
    print(f"Prueba de carga: {r['usuarios']} usuarios, {r['duracion_s']} s, {r['url']}")
    if r["motivo_parada"]:
        print(f"*** DETENIDA ANTES DE TIEMPO: {r['motivo_parada']} ***")
    print(f"{r['solicitudes']} solicitudes ({r['solicitudes_por_s']}/s), {r['errores']} con error (5xx o sin respuesta)")
    h = r["health"]
    print(f"/api/health (¿el servidor atiende?): p50 {h['p50']:.2f} s, p95 {h['p95']:.2f} s, máx {h['max']:.2f} s")
    print()
    print(f"{'ruta':32} {'n':>6} {'err':>5} {'p50':>7} {'p95':>7} {'máx':>7}  códigos")
    for f in r["rutas"]:
        print(f"{f['ruta']:32} {f['n']:6d} {f['errores']:5d} {f['p50']:7.2f} {f['p95']:7.2f} {f['max']:7.2f}  {f['codigos']}")
    print()
    if r["escrituras_en_bd_durante_la_prueba"]:
        print("Cambios en la base durante la prueba (pueden ser de usuarios reales):")
        for k, v in sorted(r["escrituras_en_bd_durante_la_prueba"].items()):
            print(f"  {k}: {v:+d}")
    else:
        print("La base no registró escrituras durante la prueba.")


async def main() -> int:
    args = leer_args()
    from pruebas_carga.seguridad import validar_destino
    validar_destino(args.url, cfg().app_database_name)
    paginas = [p for p in PAGINAS if not (args.sin_erp and p[0] == "/requerimientos")]
    usuarios = usuarios_activos()
    eids = expedientes()
    if not usuarios or not eids:
        print("No hay usuarios activos o expedientes para simular.")
        return 1

    print(f"{args.usuarios} usuarios virtuales (rotando {len(usuarios)} cuentas sintéticas), "
          f"rampa {args.rampa} s, duración {args.duracion} s, contra {args.url}")
    antes = escrituras_por_tabla()
    m = Medicion()
    fin = time.monotonic() + args.rampa + args.duracion
    tareas = [
        usuario_virtual(i, usuarios[i % len(usuarios)], eids, paginas, args, m, fin)
        for i in range(args.usuarios)
    ]
    await asyncio.gather(vigilar_health(args, m, fin), avance(m, fin), *tareas)
    duracion = time.monotonic() - m.inicio
    despues = escrituras_por_tabla()

    r = resumen(m, duracion, antes, despues, args)
    imprimir(r)
    carpeta = Path(__file__).resolve().parent / "resultados"
    carpeta.mkdir(exist_ok=True)
    archivo = carpeta / f"carga_{datetime.now():%Y%m%d_%H%M}.json"
    archivo.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nResultado guardado en {archivo}")
    return 2 if r["motivo_parada"] else 0


if __name__ == "__main__":
    import warnings

    warnings.filterwarnings("ignore")
    sys.exit(asyncio.run(main()))
