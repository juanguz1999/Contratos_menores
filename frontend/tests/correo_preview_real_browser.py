"""Renderiza la plantilla institucional real, con logo local y aislamiento del iframe."""
import mimetypes
import re
import sys
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from correos_admin_browser import fixture
from requerimientos_browser import ROOT, static_asset

sys.path.insert(0, str(ROOT))
from app.services.configuracion_correos import previsualizar


def exercise(browser, width, mode):
    page = browser.new_page(viewport={'width': width, 'height': 1100}, reduced_motion='reduce', color_scheme=mode)
    errors, external = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda request: external.append(request.url) if 'example.invalid' in request.url else None)
    page.add_init_script(f'document.addEventListener("DOMContentLoaded",()=>{{document.documentElement.dataset.theme="{mode}";document.documentElement.dataset.effectiveTheme="{mode}"}})')
    document, state = fixture()
    page.route('**/static/**', static_asset)
    build = (ROOT / 'app/static/vue').resolve()

    def asset(route):
        path = (build / urlsplit(route.request.url).path.split('/static/vue/', 1)[1]).resolve()
        if not path.is_relative_to(build) or not path.is_file():
            route.abort(); return
        route.fulfill(path=str(path), content_type=mimetypes.guess_type(str(path))[0] or 'text/javascript')

    page.route('**/static/vue/**', asset)
    page.route('**/__qa/mail-preview-real', lambda r: r.fulfill(body=document, content_type='text/html'))
    # La imagen externa y el script deben seguir bloqueados por CSP y sandbox.
    rendered = previsualizar(state['html']) + '<img src="https://example.invalid/tracker.png"><script>parent.previewExecuted=true</script>'
    page.route('**/admin/correos/previsualizar', lambda r: r.fulfill(json={'html': rendered}))
    page.goto('http://127.0.0.1:5177/__qa/mail-preview-real', wait_until='networkidle')
    page.get_by_role('button', name='Validar y previsualizar').click()
    frame = page.frame_locator('iframe')
    expect(frame.locator('img[alt="AMSAC"]')).to_have_count(2)
    logo = frame.locator('img[alt="AMSAC"]:visible')
    expect(logo).to_have_count(1)
    expect(logo).to_be_visible()
    expect(logo).to_have_attribute('src', re.compile(r'^data:image/png;base64,'))
    assert logo.evaluate('img => img.decode().then(() => img.naturalWidth > 0)')
    expect(frame.locator('.email-logo-dark')).to_be_visible() if mode == 'dark' else expect(frame.locator('.email-logo-light')).to_be_visible()
    iframe = page.locator('iframe')
    expect(iframe).to_have_attribute('sandbox', '')
    assert iframe.evaluate('el => {const a=el.getBoundingClientRect(),b=el.parentElement.getBoundingClientRect();return a.left>=b.left&&a.right<=b.right;}')
    assert frame.locator('body').evaluate('el => el.scrollWidth <= innerWidth')
    assert not page.evaluate('Boolean(window.previewExecuted)')
    assert not external, external
    assert not errors, errors
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    output = ROOT / 'tmp/correo-preview-real'
    output.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(output / f'{width}-{mode}.png'), full_page=True)
    page.close()


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge', headless=True)
        for width in (1800, 1100, 390, 320):
            for mode in ('light', 'dark'):
                exercise(browser, width, mode)
        browser.close()
    print('8 escenarios Edge: plantilla real, logo cargado, ancho ajustado y bloqueo de scripts e imágenes externas.')


if __name__ == '__main__':
    main()
