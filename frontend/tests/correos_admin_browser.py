"""Editor de correo Vue: vista previa aislada, conflictos, restauración y temas."""
import html
import json
import sys
from dataclasses import asdict
from playwright.sync_api import expect, sync_playwright
from requerimientos_browser import ROOT, static_asset
from review_contrast_browser import readable
sys.path.insert(0, str(ROOT))
from app.domain.tipos_correo import TIPOS


def fixture():
    template = (ROOT / 'app/templates/mail/aviso.html').read_text(encoding='utf-8')
    state = dict(habilitado=True, html=template, version=0, transporte_habilitado=True,
        predeterminada=template, marcadores=['TITULO', 'PARRAFOS', 'BOTON_URL'], tipos=[asdict(t) for t in TIPOS],
        historial=[dict(version=1, habilitado=True,
                        motivo='Versión de ejemplo', fecha='2026-12-20T10:00:00')])
    payload = html.escape(json.dumps(state, ensure_ascii=False), quote=True)
    styles = ['app.css', 'ui-refinada.css', 'mobile.css', 'design-system.css', 'vue/correos_admin.css']
    links = ''.join(f'<link rel="stylesheet" href="/static/{s}">' for s in styles)
    return f'''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
        {links}<body><main style="padding:16px;max-width:1500px;margin:auto">
        <div id="correos-admin-vue" data-state="{payload}"></div></main>
        <script type="module" src="/static/vue/correos_admin.js"></script></body></html>''', state


def exercise(browser, width, mode):
    page = browser.new_page(viewport={'width': width, 'height': 1000})
    errors, saves = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    document, state = fixture()
    page.route('**/static/**', static_asset)
    page.route('**/__qa/correos', lambda route: route.fulfill(body=document, content_type='text/html'))
    page.route('**/admin/correos/previsualizar', lambda route: route.fulfill(json={'html': '<html><body><h1>Vista QA</h1><script>parent.qaScriptExecuted=true</script><a href="https://example.invalid">Enlace</a></body></html>'}))

    def save(route):
        body = route.request.post_data_json
        saves.append(body)
        if len(saves) == 1:
            route.fulfill(status=409, json={'detail': 'Otra persona cambió la configuración. Recargue.'})
        else:
            route.fulfill(json=dict(state, habilitado=body['habilitado'], html=body['html'], version=1))

    page.route('**/admin/correos', save)
    restored = []

    def version(route):
        restored.append(route.request.method)
        route.fulfill(json=dict(state['historial'][0], html=state['html']+'<!-- QA -->'))

    page.route('**/admin/correos/versiones/1', version)
    page.goto('http://127.0.0.1:5177/__qa/correos', wait_until='networkidle')
    page.evaluate('mode=>{document.documentElement.dataset.theme=mode;document.documentElement.dataset.effectiveTheme=mode}', mode)
    expect(page.get_by_role('heading', name='Correos del sistema')).to_be_visible()
    expect(page.get_by_role('button', name='Revisar y guardar')).to_be_disabled()
    page.get_by_label('Permitir envíos del sistema').uncheck()
    page.locator('#correo-motivo').fill('Pausa administrativa de prueba')
    expect(page.get_by_role('button', name='Revisar y guardar')).to_be_disabled()
    page.get_by_role('button', name='Validar y previsualizar').click()
    expect(page.locator('iframe')).to_have_attribute('sandbox', '')
    expect(page.frame_locator('iframe').get_by_role('heading', name='Vista QA')).to_be_visible()
    expect(page.get_by_role('button', name='Revisar y guardar')).to_be_enabled()
    assert not page.evaluate('Boolean(window.qaScriptExecuted)')
    page.get_by_role('button', name='Revisar y guardar').click()
    expect(page.get_by_role('dialog')).to_contain_text('códigos de acceso')
    page.get_by_role('button', name='Confirmar y guardar').click()
    expect(page.get_by_role('dialog').get_by_role('alert')).to_contain_text('Otra persona')
    page.get_by_role('button', name='Confirmar y guardar').click()
    expect(page.get_by_role('dialog')).not_to_be_visible()
    expect(page.get_by_role('status')).to_contain_text('Versión 1')
    assert saves[0]['habilitado'] is False
    assert saves[0]['version'] == 0
    assert restored == [], 'El historial no debe descargar HTML antes de solicitar una versión'
    page.locator('#correo-history').select_option('1')
    page.get_by_role('button', name='Cargar versión', exact=True).click()
    expect(page.locator('#correo-html')).to_have_value(state['html']+'<!-- QA -->')
    assert restored == ['GET']
    expect(page.get_by_role('button', name='Revisar y guardar')).to_be_disabled()
    card = page.locator('.correos-status')
    readable(card.locator('h2'), card)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), f'Overflow: {width} {mode}'
    output = ROOT / 'tmp/correos-admin'
    output.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(output / f'correos-{width}-{mode}.png'), full_page=True)
    assert not errors, errors
    page.close()


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge', headless=True)
        for width in (1440, 390, 320):
            for mode in ('light', 'dark'):
                exercise(browser, width, mode)
        browser.close()
    print('6 escenarios Edge: claro/oscuro, 1440/390/320, editor, sandbox, conflicto y restauración correctos.')


if __name__ == '__main__':
    main()
