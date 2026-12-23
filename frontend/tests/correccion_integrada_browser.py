"""Observación y respuesta juntas en la tarjeta de su especialidad."""
import html
import json
import re

from playwright.sync_api import expect, sync_playwright

from requerimientos_browser import ROOT, static_asset
from revision_paralela_browser import fixture


def documento():
    contenido = fixture()
    patron = r'(<div id="documento-revision-vue" data-state=")([^"]+)(")'
    match = re.search(patron, contenido)
    estado = json.loads(html.unescape(match[2]))
    estado['version'] = 2
    estado['steps'][2]['attention'] = {
        'version': 1, 'fieldLabel': 'Forma de pago', 'observation': 'Precisar el plazo de pago.',
        'reviewer': 'Revisor de Presupuesto', 'response': 'Se precisó el plazo solicitado.',
        'author': 'Elaborador de prueba', 'submitted': '21/12/2026 17:00', 'general': False,
    }
    payload = html.escape(json.dumps(estado, ensure_ascii=False), quote=True)
    return contenido[:match.start(2)] + payload + contenido[match.end(2):]


def main():
    salida = ROOT / 'tmp/correccion-integrada'
    salida.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for width in (1440, 390):
            for theme in ('light', 'dark'):
                page = browser.new_page(viewport={'width': width, 'height': 1100}, reduced_motion='reduce')
                errores = []
                page.on('pageerror', lambda error: errores.append(str(error)))
                page.add_init_script(f'document.addEventListener("DOMContentLoaded",()=>{{document.documentElement.dataset.theme="{theme}";document.documentElement.dataset.effectiveTheme="{theme}"}})')
                page.route('**/static/**', static_asset)
                page.route('**/__qa/correccion', lambda route: route.fulfill(body=documento(), content_type='text/html'))
                page.goto('http://127.0.0.1:5177/__qa/correccion', wait_until='networkidle')
                hilo = page.locator('.dv-correction-thread')
                expect(hilo).to_have_count(1)
                expect(hilo).to_have_attribute('open', '')
                expect(hilo).to_contain_text('Precisar el plazo de pago.')
                expect(hilo).to_contain_text('Se precisó el plazo solicitado.')
                expect(hilo.locator('..').get_by_role('heading', name='Presupuesto')).to_be_visible()
                expect(hilo).to_contain_text('Elaborador de prueba')
                page.screenshot(path=str(salida / f'{width}-{theme}.png'), full_page=True, animations='disabled')
                hilo.locator('summary').click()
                expect(hilo.locator('article').first).not_to_be_visible()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                assert not errores, errores
                page.close()
        browser.close()
    print('Observación y respuesta integradas: escritorio, móvil y ambos temas correctos.')


if __name__ == '__main__':
    main()
