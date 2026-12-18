"""Interfaz compilada SSOMA: elección al aprobar, configuración y errores de red."""
import html
import json

from playwright.sync_api import expect, sync_playwright

from requerimientos_browser import ROOT, static_asset
from review_contrast_browser import readable


def fixture(admin=False, eligible=True, legacy=False):
    state = {"habilitado": True, "version": 0} if admin else {
        "id": 7, "canReview": True, "reviewRole": "SSOMA" if eligible else "Contabilidad",
        "edition": 1, "version": 1, "ssomaNotificationOption": eligible,
        "fields": [{"value": "general", "label": "Documento en general"}]}
    if legacy:
        state["reviewUrl"] = "/tdr-eett/7/verificar"
    root = "ssoma-config-vue" if admin else "documento-acciones-vue"
    entry = "notificaciones_ssoma" if admin else "documento_detalle"
    payload = html.escape(json.dumps(state, ensure_ascii=False), quote=True)
    styles = ["app.css", "ui-refinada.css", "mobile.css", "documento_detalle.css",
              f"vue/{entry}.css", "design-system.css"]
    links = "".join(f'<link rel="stylesheet" href="/static/{s}">' for s in styles)
    return f'''<!doctype html><html lang="es"><meta charset="utf-8">
      <meta name="viewport" content="width=device-width,initial-scale=1">{links}<body>
      <main style="max-width:1100px;margin:auto;padding:16px"><div class="dv-documento">
      <div id="{root}" data-state="{payload}"></div></div></main>
      <script type="module" src="/static/vue/{entry}.js"></script></body></html>'''


def theme(page, value):
    page.evaluate("theme=>{document.documentElement.dataset.theme=theme;document.documentElement.dataset.effectiveTheme=theme}", value)


def review(page, eligible, legacy, mode, output):
    page.route("**/__qa/ssoma/review", lambda r: r.fulfill(
        body=fixture(eligible=eligible, legacy=legacy), content_type="text/html"))
    page.goto("http://127.0.0.1:5177/__qa/ssoma/review", wait_until="networkidle")
    theme(page, mode)
    choices = page.locator(".dv-review-choice button")
    choices.first.click()
    check = page.locator('input[name="notificar_orden_ssoma"]')
    expect(check).to_have_count(1 if eligible else 0)
    if eligible:
        expect(check).not_to_be_checked()
        check.check()
        box = page.locator(".ssoma-order-choice")
        readable(box.locator("strong"), box)
        readable(box.locator("small"), box)
        page.screenshot(path=str(output / f"ssoma-review-{page.viewport_size['width']}-{mode}.png"), full_page=True)
    form = page.locator("form[data-revision-documento]")
    expect(form).to_have_attribute("action", "/tdr-eett/7/verificar" if legacy else "/documentos-tecnicos/7/revisar")
    page.evaluate('''document.querySelector('form[data-revision-documento]').addEventListener('submit',e=>{
      e.preventDefault();window.qaSubmission=Object.fromEntries(new FormData(e.target,e.submitter));})''')
    page.get_by_role("button", name="Dar conformidad a esta versión", exact=True).click()
    submitted = page.evaluate("window.qaSubmission")
    assert submitted["decision"] == "CONFORME"
    assert submitted.get("notificar_orden_ssoma") == ("1" if eligible else None)
    choices.nth(1).click()
    expect(check).to_have_count(0)
    page.get_by_label("Detalle o corrección solicitada").fill("Precisar alcance")
    page.get_by_role("button", name="Registrar observación", exact=True).click()
    assert "notificar_orden_ssoma" not in page.evaluate("window.qaSubmission")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.unroute("**/__qa/ssoma/review")


def configuration(page, mode, output):
    requests = []
    def save(route):
        requests.append(route.request.post_data_json)
        if len(requests) == 1:
            route.fulfill(json={"habilitado": False, "version": 1})
        elif len(requests) == 2:
            route.fulfill(status=409, json={"detail": "Otro administrador cambió esta opción. Recargue la página."})
        else:
            route.abort("failed")
    page.route("**/__qa/ssoma/admin", lambda r: r.fulfill(body=fixture(admin=True), content_type="text/html"))
    page.route("**/admin/flujos/notificaciones-ssoma", save)
    page.goto("http://127.0.0.1:5177/__qa/ssoma/admin", wait_until="networkidle")
    theme(page, mode)
    switch = page.get_by_role("switch")
    expect(switch).to_have_attribute("aria-checked", "true")
    assert requests == [], "No debe consultar ni guardar al montar el componente"
    box = page.locator(".ssoma-setting")
    readable(box.locator("h2"), box)
    readable(box.locator("#ssoma-setting-description"), box)
    switch.click()
    expect(switch).to_have_attribute("aria-checked", "false")
    expect(page.get_by_role("status")).to_contain_text("deshabilitados")
    assert requests == [{"habilitado": False, "version": 0}]
    switch.click()
    expect(page.get_by_role("alert")).to_contain_text("Otro administrador")
    expect(switch).to_have_attribute("aria-checked", "false")
    switch.click()
    expect(page.get_by_role("alert")).to_contain_text("problema de conexión")
    expect(switch).to_be_enabled()
    readable(page.get_by_role("alert"), box)
    assert requests[1:] == [{"habilitado": True, "version": 1}] * 2
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.screenshot(path=str(output / f"ssoma-config-{page.viewport_size['width']}-{mode}.png"), full_page=True)
    page.unroute("**/__qa/ssoma/admin")
    page.unroute("**/admin/flujos/notificaciones-ssoma")


def main():
    output = ROOT / "tmp" / "ssoma-notificaciones"
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        for width in (1440, 390, 320):
            page = browser.new_page(viewport={"width": width, "height": 1000})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.route("**/static/**", static_asset)
            for mode in ("light", "dark"):
                review(page, True, False, mode, output)
                review(page, True, True, mode, output)
                review(page, False, False, mode, output)
                configuration(page, mode, output)
            assert not errors, errors
            page.close()
        browser.close()
    print("SSOMA Vue: elección, formularios, guardado, conflictos, red y contraste correctos en 1440/390/320, claro/oscuro.")


if __name__ == "__main__":
    main()
