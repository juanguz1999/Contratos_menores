"""Verifica HTML sintético exportado por test_revision_vistas_integral con Edge."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
STATIC = (ROOT / "app/static").resolve()


def servir(route, html):
    parsed = urlsplit(route.request.url)
    if parsed.path == "/auditoria":
        route.fulfill(body=html, content_type="text/html")
    elif parsed.path.startswith("/static/"):
        file = (STATIC / parsed.path.removeprefix("/static/")).resolve()
        if file.is_relative_to(STATIC) and file.is_file():
            route.fulfill(path=file)
        else:
            route.fulfill(status=404)
    elif parsed.path.startswith("/notificaciones"):
        route.fulfill(body='{"items":[],"avisos":[],"no_leidos":0}', content_type="application/json")
    else:
        route.fulfill(body='{"detail":"Integración simulada para revisión visual"}',
                      content_type="application/json", status=503)


def comprobar(page, archivo, ancho, tema):
    errors = []
    handler = lambda error: errors.append(str(error))
    page.on("pageerror", handler)
    page.set_viewport_size({"width": ancho, "height": 950})
    page.emulate_media(color_scheme=tema)
    html = archivo.read_text(encoding="utf8")
    page.route("**/*", lambda route: servir(route, html))
    page.goto("http://revision.test/auditoria", wait_until="domcontentloaded")
    page.evaluate("""tema => {
        document.documentElement.dataset.theme = tema;
        document.documentElement.dataset.effectiveTheme = tema;
    }""", tema)
    page.wait_for_timeout(150)
    medidas = page.evaluate("""() => ({
        ancho: document.documentElement.clientWidth,
        contenido: document.documentElement.scrollWidth,
        montajes: document.querySelectorAll('[data-v-app]').length,
        cabeceras: [...document.querySelectorAll('main .ds-view-hero, main .ds-page-feature')]
          .map(e=>({fondo:getComputedStyle(e).backgroundColor, imagen:getComputedStyle(e).backgroundImage})),
        titulo: document.title,
        texto: document.body.innerText.length
    })""")
    page.unroute_all(behavior="wait")
    page.remove_listener("pageerror", handler)
    return {"archivo": archivo.name, "ancho": ancho, "tema": tema,
            "errores": errors, **medidas}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("carpeta", type=Path)
    args = parser.parse_args()
    output = args.carpeta / "navegador.json"
    resultados = json.loads(output.read_text(encoding="utf8")) if output.exists() else []
    terminados = {r["archivo"] for r in resultados}
    archivos = [f for f in sorted(args.carpeta.glob("*.html")) if f.name not in terminados]
    lock = Lock()

    def revisar_lote(lote):
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page()
            try:
                for archivo in lote:
                    mediciones = [comprobar(page, archivo, ancho, tema)
                                  for ancho in (390, 1280) for tema in ("light", "dark")]
                    with lock:
                        resultados.extend(mediciones)
                        output.write_text(json.dumps(resultados, ensure_ascii=False, indent=2), encoding="utf8")
                        print(archivo.name, flush=True)
            finally:
                browser.close()

    with ThreadPoolExecutor(max_workers=4) as executor:
        list(executor.map(revisar_lote, (archivos[i::4] for i in range(4))))
    errores = [r for r in resultados if r["errores"] or r["contenido"] > r["ancho"] + 1
               or any(h["imagen"] != "none" for h in r.get("cabeceras", []))]
    print(json.dumps({"comprobaciones": len(resultados), "incidencias": len(errores),
                      "informe": str(output)}, ensure_ascii=False))
    if errores:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
