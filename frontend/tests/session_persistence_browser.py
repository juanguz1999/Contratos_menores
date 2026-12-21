"""Permanencia de la interfaz sin expiración local, con revocación y contenido conservado."""
from datetime import datetime, timezone

from playwright.sync_api import expect, sync_playwright
from continuidad_browser import Server
from requerimientos_browser import ROOT, static_asset


def exercise(browser, tipo, width, theme):
    context = browser.new_context(viewport={'width': width, 'height': 1000})
    page = context.new_page()
    server = Server()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.clock.install(time=datetime.fromtimestamp(server.now, timezone.utc))
    page.add_init_script(f'document.addEventListener("DOMContentLoaded",()=>{{document.documentElement.dataset.theme="{theme}";document.documentElement.dataset.effectiveTheme="{theme}"}})')
    page.route('**/static/**', static_asset)
    page.route('**/__qa/persistent', lambda route: server.editor(route, tipo))

    def heartbeat(route):
        server.heartbeats += 1
        route.fulfill(status=401 if server.expired else 200, json={
            'usuario': 7, 'inicio': server.start, 'ahora': server.now,
            'absoluta': server.now + 365 * 86400, 'inactividad': server.now + 365 * 86400,
            'persistente': True,
        })

    page.route('**/sesion/renovar', heartbeat)
    page.goto('http://127.0.0.1:5177/__qa/persistent', wait_until='networkidle')
    title = page.locator('[name="denominacion"]')
    title.fill('Contenido que debe permanecer')
    server.now += 2 * 86400
    page.clock.fast_forward(2 * 86400000)
    expect(page.locator('.amsac-sesion')).to_have_count(0)
    expect(title).to_have_value('Contenido que debe permanecer')
    server.expired = True
    title.press('End')
    page.clock.fast_forward(60000)
    expect(page.locator('.amsac-sesion.vencida')).to_be_visible()
    expect(title).to_have_value('Contenido que debe permanecer')
    assert '/__qa/persistent' in page.url
    assert not errors, errors
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    output = ROOT / 'tmp/sesion-permanente'
    output.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(output / f'{tipo}-{theme}.png'), full_page=True)
    context.close()


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge', headless=True)
        for tipo, width, theme in (('TDR', 390, 'dark'), ('EETT', 1440, 'light')):
            exercise(browser, tipo, width, theme)
        browser.close()
    print('2 escenarios Edge: 48 horas sin expiración local, revocación y texto conservado, claro/oscuro.')


if __name__ == '__main__':
    main()
