"""Los tres niveles OOXML llegan a la vista Vue, con contraste y sin perder títulos."""
import argparse
import mimetypes
import time
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from continuidad_browser import config, editor_html
from requerimientos_browser import ROOT, static_asset
from review_contrast_browser import readable


def fixture(tipo):
    data = config(tipo)
    sections = [['consideraciones', 'Otras consideraciones', ['modalidad_pago', 'sistema_entrega']]]
    lines = ['# Obligaciones institucionales', '## Modalidad de pago y sistema de entrega',
             '### Modalidad de pago', '{{modalidad_pago}}', '### Sistema de entrega', '{{sistema_entrega}}',
             '## Personal', '## Personal clave', 'Texto de la plantilla <script>literal</script>']
    data['secciones'] = {kind: sections for kind in ('TDR', 'EETT')}
    data['vista_editor'] = {kind: {'consideraciones': lines} for kind in ('TDR', 'EETT')}
    data['datos'].update(modalidad_pago='Pago único de prueba', sistema_entrega='Entrega de prueba')
    data['etiquetas'].update(modalidad_pago='Modalidad de pago', sistema_entrega='Sistema de entrega')
    return data


def exercise(browser, tipo, width, theme, build):
    page = browser.new_page(viewport={'width': width, 'height': 1050}, reduced_motion='reduce')
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.add_init_script(f'document.addEventListener("DOMContentLoaded",()=>{{document.documentElement.dataset.theme="{theme}";document.documentElement.dataset.effectiveTheme="{theme}"}})')
    page.route('**/static/**', static_asset)
    now = int(time.time())
    page.route('**/sesion/renovar', lambda route: route.fulfill(json={
        'usuario': 7, 'inicio': now, 'ahora': now, 'absoluta': now + 28800, 'inactividad': now + 1800}))

    def compiled(route):
        relative = urlsplit(route.request.url).path.split('/static/vue/', 1)[1]
        target = (build / relative).resolve()
        if not target.is_relative_to(build) or not target.is_file():
            route.abort()
            return
        route.fulfill(path=str(target), content_type=mimetypes.guess_type(str(target))[0] or 'application/octet-stream')

    def document(route):
        with patch('continuidad_browser.config', return_value=fixture(tipo)):
            html = editor_html(tipo, 'clave-sintetica-niveles')
            # El servidor usa tojson: reproducir el escape del cierre de script en JSON.
            html = html.replace('<script>literal</script>', r'\u003cscript\u003eliteral\u003c/script\u003e')
            route.fulfill(body=html, content_type='text/html')

    page.route('**/static/vue/**', compiled)
    page.route('**/__qa/template-headings', document)
    page.goto('http://127.0.0.1:5177/__qa/template-headings', wait_until='networkidle')
    assert not errors, errors
    page.get_by_role('navigation', name='Pasos de elaboración').get_by_role('button').nth(3).click()
    paper = page.locator('.de-live-preview__paper')
    expect(paper.locator('[data-template-level="1"]')).to_have_count(1)
    expect(paper.locator('[data-template-level="2"]')).to_have_count(3)
    expect(paper.locator('[data-template-level="3"]')).to_have_count(2)
    for level in (1, 2, 3):
        heading = paper.locator(f'[data-template-level="{level}"]').first
        expect(heading).to_have_attribute('role', 'heading')
        expect(heading).to_have_attribute('aria-level', str(level + 3))
        assert not heading.inner_text().startswith('#')
        readable(heading, paper)
    expect(paper.get_by_text('Personal', exact=True)).to_be_visible()
    expect(paper.get_by_text('Personal clave', exact=True)).to_be_visible()
    expect(paper).to_contain_text('Pago único de prueba')
    expect(paper).to_contain_text('<script>literal</script>')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not errors, errors
    output = ROOT / 'tmp/niveles-plantillas'
    output.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(output / f'{tipo}-{width}-{theme}.png'), full_page=True)
    page.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', default='app/static/vue')
    args = parser.parse_args()
    build = (ROOT / args.build_dir).resolve()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge', headless=True)
        for tipo in ('TDR', 'EETT'):
            for width, theme in ((1440, 'light'), (390, 'dark'), (320, 'light')):
                exercise(browser, tipo, width, theme, build)
        browser.close()
    print('6 escenarios Edge: tres niveles, títulos conservados, valores, escape HTML, contraste y móvil.')


if __name__ == '__main__':
    main()
