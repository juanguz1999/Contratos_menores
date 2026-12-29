"""Regresión: el destino del guardado existe después del montaje de las fichas Vue."""
import json

from playwright.sync_api import expect, sync_playwright
from proveedores_workspace_browser import OUTPUT, serve_fixture


def exercise(browser, width, operation):
    markup = (OUTPUT / f'navegacion-{operation}.html').read_text(encoding='utf-8')
    target = json.loads((OUTPUT / f'navegacion-{operation}.json').read_text(encoding='utf-8'))['url']
    page = browser.new_page(viewport={'width': width, 'height': 1000})
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/*', lambda route: serve_fixture(route, markup, [], 'NUEVO'))
    page.goto(f'http://cm.test{target}', wait_until='networkidle')
    provider = page.locator(target[target.index('#'):])
    expect(page.locator('#tabbtn-proveedores')).to_have_attribute('aria-selected', 'true')
    expect(page.locator('#tabbtn-seleccion')).to_have_attribute('aria-selected', 'false')
    expect(provider).to_be_visible()
    expect(provider).to_be_in_viewport()
    page.reload(wait_until='networkidle')
    expect(page.locator('#tabbtn-proveedores')).to_have_attribute('aria-selected', 'true')
    expect(provider).to_be_visible()
    page.locator('#tabbtn-seleccion').click()
    expect(page.locator('#tabbtn-seleccion')).to_have_attribute('aria-selected', 'true')
    page.reload(wait_until='networkidle')
    expect(page.locator('#tabbtn-seleccion')).to_have_attribute('aria-selected', 'true')
    assert not errors, errors
    page.close()


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for width in (1440, 390):
            for operation in ('nuevo', 'actualizado'):
                exercise(browser, width, operation)
                print(f'{width}px {operation}: permanece en Proveedores tras guardar y recargar', flush=True)
        browser.close()


if __name__ == '__main__':
    main()
