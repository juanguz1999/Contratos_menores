from pathlib import Path

from playwright.sync_api import sync_playwright


def test_selector_tdr_cambia_archivo_titulo_y_enlace():
    root = Path(__file__).resolve().parents[1]
    template = (root / "app/templates/tdr_firmado_detalle.html").read_text(encoding="utf-8")
    assert '/static/expediente_visor.js?v=' in template
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page()
        page.route("**/archivo*", lambda route: route.fulfill(body="PDF de prueba"))
        page.set_content('''<section>
          <button data-pdf-tab data-pdf-url="/archivo/tdr" data-pdf-title="TDR">TDR</button>
          <button data-pdf-tab data-pdf-url="/archivo/proveedores" data-pdf-title="Proveedores">Proveedores</button>
          <div data-pdf-visor><iframe src="about:blank"></iframe>
          <strong data-pdf-heading>TDR</strong><a data-pdf-open></a>
          <button data-pdf-fullscreen>Ampliar visor</button></div></section>''')
        page.add_script_tag(path=str(root / "app/static/expediente_visor.js"))
        for label, url in (("Proveedores", "/archivo/proveedores"), ("TDR", "/archivo/tdr")):
            page.get_by_role("button", name=label, exact=True).click()
            assert page.locator("iframe").get_attribute("src") == url + "#toolbar=1&navpanes=0"
            assert page.locator("[data-pdf-heading]").inner_text() == label
            assert page.locator("[data-pdf-open]").get_attribute("href") == url
            assert page.get_by_role("button", name=label, exact=True).get_attribute("aria-pressed") == "true"
        browser.close()
