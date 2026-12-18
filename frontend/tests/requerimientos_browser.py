r"""Regresión visual con datos sintéticos, sin iniciar sesión ni llamar al ERP.

Con Vite en ejecución: .venv\Scripts\python.exe frontend/tests/requerimientos_browser.py
Requiere Playwright y Edge. --compiled comprueba los artefactos de npm run build.
"""

import argparse
import html
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
TITLE = ("SERVICIO DE ALQUILER DE CAMIONETA 4X4 A TODO COSTO, CON CONDUCTOR "
         "INCLUIDO, PARA TRASLADO DE PERSONAL DE LA SEDE OPERATIVA Y SUS PROYECTOS")


def fixture(available=False):
    option = {"id": 7, "codigo": "TDR-QA-7", "tipo": "TDR", "nombre": "Documento QA",
              "fecha": "11/12/2026", "area": "Departamento QA", "sugerido": True}
    base = {"compania": "QA", "estado": "AP", "tipo": "TDR", "area": "Departamento QA",
            "solicitante": "Persona de prueba", "fecha": "11/12/2026", "monto": "S/ 13,000.00",
            "tdrsArea": [option] if available else [], "tdrsOtras": []}
    items = [{**base, "numero": "QA-001", "objeto": TITLE},
             {**base, "numero": "QA-002", "objeto": "Servicio de evaluación de la calidad del agua y seguimiento de los proyectos de la sede operativa",
              "expedienteId": 99, "expedienteCodigo": "EXP-QA-99", "expedienteAccesible": True},
             {**base, "numero": "QA-003", "objeto": "Suministro y configuración de equipo " + "REFERENCIA" * 22,
              "tipo": "EETT"}]
    return {"source": "erp", "canCreate": True, "hasTdr": available, "items": items,
            "filters": {"year": "2026", "years": [2026, 2025]}, "exportUrl": "/exportar/qa",
            "pagination": {"total_items": 191, "desde": 1, "hasta": 20, "page": 1,
                           "total_pages": 10, "has_next": True}}


def fixture_html(compiled, available=False, read_only=False):
    data = fixture(available)
    if read_only:
        data['canCreate'] = False
    state = html.escape(json.dumps(data, ensure_ascii=False), quote=True)
    entry = "/static/vue/requerimientos.js" if compiled else "/src/requerimientos.js"
    css = '<link rel="stylesheet" href="/static/vue/requerimientos.css">' if compiled else ""
    return f"""<!doctype html><html lang="es"><meta charset="utf-8">
      <meta name="viewport" content="width=device-width,initial-scale=1">
      <link rel="stylesheet" href="/static/app.css">
      <link rel="stylesheet" href="/static/ui-refinada.css">
      <link rel="stylesheet" href="/static/tutorial.css">
      <link rel="stylesheet" href="/static/mobile.css">
      <link rel="stylesheet" href="/static/modern-guidance.css">{css}
      <link rel="stylesheet" href="/static/design-system.css">
      <style>.qa-shell{{max-width:1480px;margin:auto;padding:28px}}
      @media(max-width:600px){{.qa-shell{{padding:16px}}}}</style>
      <main class="qa-shell" style="margin:0 auto"><header><h1>Requerimientos</h1>
      <p>Consulte los requerimientos aprobados y genere sus expedientes.</p></header>
      <div id="rq-vue-root" data-state="{state}"></div></main>
      <script type="module" src="{entry}"></script></html>"""


def static_asset(route):
    relative = unquote(urlparse(route.request.url).path).removeprefix("/static/")
    root = (ROOT / "app/static").resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or path.suffix not in {".js", ".css"} or not path.is_file():
        route.abort()
        return
    mime = "text/javascript" if path.suffix == ".js" else "text/css"
    route.fulfill(body=path.read_bytes(), content_type=mime)


def contrast(first, second):
    def luminance(color):
        channels = [int(value) / 255 for value in re.findall(r"\d+", color)[:3]]
        linear = [value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4
                  for value in channels]
        return sum(value * weight for value, weight in zip(linear, (.2126, .7152, .0722)))
    bright, dark = sorted((luminance(first), luminance(second)), reverse=True)
    return (bright + .05) / (dark + .05)


def check_header(page):
    header = page.locator('.rq-page__intro')
    expect(header).to_have_css('background-color', 'rgb(18, 53, 74)')
    expect(header).to_have_css('background-image', 'none')
    expect(page.locator('.rq-page__finder')).to_have_css('background-image', 'none')
    background = header.evaluate('n=>getComputedStyle(n).backgroundColor')
    for selector in ['h2', 'p', '.rq-page__eyebrow']:
        foreground = header.locator(selector).evaluate('n=>getComputedStyle(n).color')
        assert contrast(foreground, background) >= 4.5
    if header.locator('small').count():
        foreground, background = header.locator('small').evaluate('n=>[getComputedStyle(n).color,getComputedStyle(n).backgroundColor]')
        assert contrast(foreground, background) >= 4.5


def check_layout(page, width, theme, output):
    page.set_viewport_size({"width": width, "height": 1200})
    page.evaluate("theme => { document.documentElement.dataset.theme = theme; document.documentElement.dataset.effectiveTheme = theme; }", theme)
    page.locator(".rq-item h3").first.wait_for()
    check_header(page)
    page.screenshot(path=str(output / f"requerimientos-{width}-{theme}.png"), full_page=True, animations="disabled")
    search = page.locator('.rq-vue-search button[type="submit"]')
    expect(search).to_be_enabled()
    colors = search.evaluate("el => [getComputedStyle(el).color, getComputedStyle(el).backgroundColor]")
    assert contrast(*colors) >= 4.5, colors
    title = page.locator(".rq-item h3").first
    assert title.inner_text() == TITLE, "El título debe conservar todo el contenido"
    sizes = title.evaluate("el => ({title: el.getBoundingClientRect().width, card: el.closest('article').getBoundingClientRect().width, clamp: getComputedStyle(el).webkitLineClamp, overflow: getComputedStyle(el).overflow, font: getComputedStyle(el).fontFamily})")
    if width >= 900:
        assert sizes["title"] > sizes["card"] * .90, sizes
    assert sizes["clamp"] in {"none", "unset"} and sizes["overflow"] != "hidden", sizes
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Desbordamiento horizontal"
    for item in page.locator(".rq-item").all():
        assert item.evaluate("el => el.scrollWidth <= el.clientWidth + 1"), "Una tarjeta desborda"
        expect(item.locator('.rq-item__details dt')).to_have_text(['Área solicitante', 'Solicitado por', 'Aprobado el', 'Monto del pedido'])
        for field in item.locator('.rq-item__details > div').all():
            label, value = field.locator('dt').bounding_box(), field.locator('dd').bounding_box()
            assert value['y'] >= label['y'] + label['height'] + 4, 'Cada dato debe quedar debajo de su etiqueta'
            assert field.evaluate('n => n.scrollWidth <= n.clientWidth + 1'), 'Los datos no deben desbordarse'
        assert item.locator('.rq-item__amount').evaluate('n => n.clientHeight <= parseFloat(getComputedStyle(n).lineHeight) + 1'), 'La moneda y el importe deben permanecer en la misma línea'
    expect(page.locator('.rq-page__finder .rq-page__notice--guide')).to_have_count(1)
    if width >= 900:
        assert page.locator('.rq-page__finder').bounding_box()['height'] < 300, 'La búsqueda debe ser compacta'
    print(json.dumps({"width": width, "theme": theme, **sizes}))


def check_interaction(page, output):
    toggle = page.locator(".rq-item").first.locator('button[aria-controls]')
    toggle.click()
    expect(toggle).to_have_attribute("aria-expanded", "true")
    form = page.locator(".rq-item__form").first
    assert form.is_visible()
    assert form.locator('select[name="tdr_firmado_id"]').input_value() == "7"
    assert form.locator('[name="compania"]').input_value() == "QA"
    assert form.locator('button[type="submit"]').is_enabled()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "El formulario desborda"
    page.locator(".rq-item").first.screenshot(path=str(output / "crear-expediente.png"), animations="disabled")
    toggle.click()
    expect(page.locator(".rq-item__form")).to_have_count(0)
    assert page.get_by_role("link", name="Ver expediente EXP-QA-99").get_attribute("href") == "/expedientes/99"
    page.get_by_role("button", name="Más filtros").click()
    expect(page.locator("#rq-vue-more")).to_be_visible()


def check_search(page, url, compiled):
    requests = []
    def serve(route):
        requests.append(route.request.url)
        route.fulfill(body=fixture_html(compiled, available=True), content_type='text/html')
    page.route(url + '/requerimientos?**', serve)
    page.get_by_role('searchbox', name='¿Qué requerimiento busca?').fill('A&B #texto')
    for selector, value in [('#rq-vue-class', 'Servicios'), ('#rq-vue-year', '2025'),
                            ('#rq-vue-sort', 'Monto: mayor primero')]:
        page.locator(selector).click()
        page.get_by_role('option', name=value, exact=True).click()
    page.locator('#rq-vue-completed').check()
    page.get_by_role('button', name='Aplicar filtros', exact=True).click()
    page.wait_for_url('**/requerimientos?**')
    expected = {'q': ['A&B #texto'], 'clasificacion': ['SER'], 'year': ['2025'],
                'sort': ['monto'], 'incluir_completados': ['true']}
    assert parse_qs(urlsplit(requests[-1]).query) == expected
    next_url = page.get_by_role('link', name='Siguiente', exact=True).get_attribute('href')
    assert parse_qs(urlsplit(next_url).query) == {**expected, 'page': ['2']}
    expect(page.get_by_role('link', name='Exportar a Excel')).to_have_attribute('href', '/exportar/qa')


def check_read_only(page, url, compiled, output):
    page.route('**/__qa/requerimientos-readonly', lambda route: route.fulfill(
        body=fixture_html(compiled, available=True, read_only=True), content_type='text/html'))
    page.goto(url + '/__qa/requerimientos-readonly', wait_until='networkidle')
    expect(page.get_by_text('Vista de consulta', exact=True)).to_be_visible()
    expect(page.locator('.rq-item button')).to_have_count(0)
    expect(page.locator('.rq-item__form')).to_have_count(0)
    for width in [1440, 320]:
        page.set_viewport_size({'width': width, 'height': 1100})
        for theme in ['light', 'dark']:
            page.evaluate('theme => {document.documentElement.dataset.theme=theme;document.documentElement.dataset.effectiveTheme=theme}', theme)
            check_header(page)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.screenshot(path=str(output / f'consulta-{width}-{theme}.png'), full_page=True, animations='disabled')


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--url", default="http://127.0.0.1:5177")
    args.add_argument("--compiled", action="store_true")
    args.add_argument("--output", default="tmp/requerimientos-vista")
    options = args.parse_args()
    assert urlparse(options.url).hostname in {"localhost", "127.0.0.1"}, "Solo servidor local de pruebas"
    output = (ROOT / options.output).resolve()
    assert output.is_relative_to(ROOT / "tmp"), "Guardar capturas solo bajo tmp/"
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/static/**", static_asset)
        page.route("**/__qa/requerimientos*", lambda route: route.fulfill(
            body=fixture_html(options.compiled, "available=1" in route.request.url), content_type="text/html"))
        page.goto(options.url + "/__qa/requerimientos", wait_until="networkidle")
        for width in (1440, 900, 390, 320):
            for theme in ("light", "dark"):
                check_layout(page, width, theme, output)
        page.goto(options.url + "/__qa/requerimientos?available=1", wait_until="networkidle")
        check_interaction(page, output)
        check_search(page, options.url, options.compiled)
        check_read_only(page, options.url, options.compiled, output)
        assert not errors, errors
        browser.close()
    print("Cabecera, diseño, filtros, paginación y consulta correctos; sin crear expedientes ni consultar el ERP.")


if __name__ == "__main__":
    main()
