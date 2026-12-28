"""Login con recursos reales y datos ficticios, sin iniciar sesi?n."""
import html
import json
import mimetypes
from urllib.parse import urlsplit
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[2]


def documento(error=False):
    estado = dict(next="/expedientes/1", flashes=[], error="No fue posible validar su cuenta. Intente nuevamente." if error else "", supportCode="AADSTS00000" if error else "")
    estilos = ''.join(f'<link rel="stylesheet" href="/static/{p}">' for p in
        ['app.css', 'mobile.css', 'modern-guidance.css', 'design-system.css', 'login.css'])
    return '<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">' + estilos + '<body class="login"><main id="login-vue" data-state="' + html.escape(json.dumps(estado), quote=True) + '"></main><script type="module" src="/static/vue/login.js"></script></body>'


def ejecutar(page, width, theme, error):
    errores = []
    page.on('pageerror', lambda e: errores.append(str(e)))
    def servir(route):
        path = urlsplit(route.request.url).path
        archivo = ROOT / 'app' / path.lstrip('/')
        if path.startswith('/static/'):
            route.fulfill(path=str(archivo), content_type=mimetypes.guess_type(str(archivo))[0] or 'text/javascript') if archivo.is_file() else route.abort()
        else:
            route.fulfill(body=documento(error), content_type='text/html')
    page.route('**/*', servir)
    page.goto('https://example.invalid/login', wait_until='networkidle')
    expect(page.locator('.signin-shell')).to_be_visible()
    expect(page.locator('.signin-microsoft')).to_have_attribute('href', '/auth/login?next=%2Fexpedientes%2F1')
    logo = page.get_by_role('img', name='AMSAC')
    assert logo.evaluate('e=>e.complete && e.naturalWidth>0')
    assert logo.evaluate('e=>getComputedStyle(e).backgroundColor') == 'rgba(0, 0, 0, 0)'
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    if width >= 900 and not error:
        assert page.locator('.signin-shell').bounding_box()['height'] < 750
    if error:
        expect(page.get_by_role('alert')).to_contain_text('AADSTS00000')
    page.locator('.signin-microsoft').focus()
    assert page.locator('.signin-microsoft').evaluate('e=>e===document.activeElement')
    assert not errores, errores
    salida = ROOT / 'tmp/login-redesign'
    salida.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(salida / f'{theme}-{width}{"-error" if error else ""}.png'), full_page=True)


def main():
    with sync_playwright() as motor:
        navegador = motor.chromium.launch(channel='msedge', headless=True)
        for theme in ('light', 'dark'):
            for width in (1440, 900, 390, 320):
                page = navegador.new_page(viewport=dict(width=width, height=950), color_scheme=theme)
                ejecutar(page, width, theme, width == 390)
                page.close()
        navegador.close()
    print('Login: ocho escenarios, logo transparente, enlace, errores, teclado y ancho correctos. Sin autenticar.')


if __name__ == '__main__':
    main()
