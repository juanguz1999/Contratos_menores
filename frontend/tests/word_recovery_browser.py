"""Recuperación Vue ante proxy caído, carga fallida y permisos; motor simulado."""
import time
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright
from continuidad_browser import editor_html
from word_editor_browser import configuration
from requerimientos_browser import ROOT, static_asset
from review_contrast_browser import readable

FAKE = """window.DocsAPI={DocEditor:class {
 constructor(id,c){window.__qaRecoveryEvents=c.events;this.node=document.getElementById(id);this.node.textContent='Editor QA recuperado';
 setTimeout(()=>c.events.onDocumentReady(),30)}
 destroyEditor(){this.node.textContent=''}
}}"""


def mount(page, scenario, mode):
    counts = {'open': 0, 'script': 0}
    errors = []
    page.add_init_script(f'document.addEventListener("DOMContentLoaded",()=>{{document.documentElement.dataset.theme="{mode}";document.documentElement.dataset.effectiveTheme="{mode}"}})')
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/static/**', static_asset)
    now = int(time.time())
    page.route('**/sesion/renovar', lambda r: r.fulfill(json={
        'usuario': 7, 'inicio': now, 'ahora': now, 'absoluta': now + 28800, 'inactividad': now + 1800}))
    page.route('**/tdr-eett/6227/revision-ia', lambda r: r.fulfill(json={'estado': 'SIN_REVISION'}))

    def document(route):
        with patch('continuidad_browser.config', return_value=configuration('TDR')):
            route.fulfill(body=editor_html('TDR', 'clave-sintetica-recuperacion'), content_type='text/html')

    def opening(route):
        counts['open'] += 1
        if scenario == 'permission':
            route.fulfill(status=403, json={'detail': 'No tiene permiso para editar este documento.'})
        elif (scenario == 'transient' and counts['open'] == 1) or (scenario == 'outage' and counts['open'] <= 3):
            route.fulfill(status=502, body='<html>Gateway unavailable</html>', content_type='text/html')
        else:
            route.fulfill(json={'server': 'http://127.0.0.1:5177/__qa/recovery-engine',
                                'config': {'document': {'title': 'Recuperación QA.docx'}}, 'edicion': 2})

    def script(route):
        counts['script'] += 1
        if scenario == 'script' and counts['script'] == 1:
            route.fulfill(status=503, body='unavailable')
        else:
            route.fulfill(body=FAKE, content_type='application/javascript')

    page.route('**/documentos-tecnicos/6227/editar*', document)
    page.route('**/documentos-tecnicos/6227/word/abrir', opening)
    page.route('**/__qa/recovery-engine/web-apps/apps/api/documents/api.js', script)
    page.goto('http://127.0.0.1:5177/documentos-tecnicos/6227/editar?word=1#paso-envio', wait_until='networkidle')
    return counts, errors


def exercise(browser, scenario, width, mode):
    page = browser.new_page(viewport={'width': width, 'height': 950})
    counts, errors = mount(page, scenario, mode)
    dialog = page.get_by_role('dialog', name='Editar documento Word')
    expect(dialog).to_be_visible()
    if scenario == 'permission':
        expect(dialog.get_by_role('alert')).to_contain_text('No tiene permiso')
        readable(dialog.get_by_role('alert').locator('strong'), dialog.get_by_role('alert'))
        retry = dialog.get_by_role('button', name='Reintentar abrir Word')
        readable(retry, retry)
        assert counts['open'] == 1
        expect(dialog.get_by_role('button', name='Volver al formulario')).to_be_visible()
    else:
        if scenario in ('outage', 'script'):
            expect(dialog.get_by_role('alert')).to_be_visible(timeout=10000)
            assert counts['open'] == (3 if scenario == 'outage' else 1)
            dialog.get_by_role('button', name='Reintentar abrir Word').click()
        expect(dialog.get_by_role('button', name='Guardar y volver')).to_be_visible(timeout=10000)
        assert counts['open'] == {'transient': 2, 'outage': 4, 'script': 1, 'pending': 1}[scenario]
        expect(dialog.get_by_text('Editor QA recuperado')).to_be_visible()
        if scenario == 'pending':
            page.evaluate('window.__qaRecoveryEvents.onDocumentStateChange({data:true});window.__qaRecoveryEvents.onError({})')
            expect(dialog.get_by_role('alert')).to_contain_text('cambios pendientes')
            expect(dialog.get_by_role('button', name='Reintentar abrir Word')).to_have_count(0)
            expect(dialog.get_by_role('button', name='Guardar y volver')).to_be_visible()
            expect(dialog.get_by_text('Editor QA recuperado')).to_be_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    output = ROOT / 'tmp/word-recovery'
    output.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(output / f'{scenario}-{width}-{mode}.png'))
    assert not errors, errors
    page.close()


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge', headless=True)
        for width, mode in ((1440, 'light'), (390, 'dark')):
            for scenario in ('transient', 'outage', 'script', 'permission', 'pending'):
                exercise(browser, scenario, width, mode)
        browser.close()
    print('10 escenarios: recuperación, sesión reutilizada, permisos, cambios pendientes, claro/oscuro y móvil.')


if __name__ == '__main__':
    main()
