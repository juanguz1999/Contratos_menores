"""Interfaz compilada de eliminación; usa documentos y respuestas HTTP sintéticos."""
import html
import json

from playwright.sync_api import expect, sync_playwright
from requerimientos_browser import ROOT, static_asset


def fixture(deleted=False):
    draft = {'id': 1, 'code': 'TDR-QA-000001', 'type': 'TDR', 'version': 1, 'title': 'Borrador de servicio QA',
             'date': '14/12/2026', 'status': 'Borrador', 'actionUrl': '/documentos-tecnicos/1/editar',
             'canDelete': True, 'edition': 2, 'recoveryKey': 'cm-editor-recovery:v1:7:1'}
    items = ([] if deleted else [draft]) + [
        {**draft, 'id': 2, 'code': 'TDR-QA-000002', 'status': 'En expediente', 'canDelete': False,
         'title': 'Servicio de comunicaciones para las sedes operativas y soporte de los sistemas de información'},
        {**draft, 'id': 3, 'code': 'EETT-QA-000003', 'type': 'EETT', 'canDelete': False, 'title': 'Documento de otro elaborador'}]
    return {'lists': {'mis': items, 'bandeja': [], 'firmar': []}, 'canUpload': True, 'showQueue': True,
            'filters': {'q': '', 'tipo': '', 'estado': ''}, 'pagination': {'total_pages': 1, 'page': 1},
            'summary': {}, 'types': ['TDR', 'EETT'], 'areas': [], 'supervisors': [], 'uploadTypes': [], 'author': 'Persona QA'}


def document(deleted=False, state=None):
    data = state if state is not None else fixture(deleted)
    payload = html.escape(json.dumps(data, ensure_ascii=False), quote=True)
    styles = ['app.css', *(['tdr_eett.css', 'process_intro.css'] if data.get('uploadOnly') else []), 'vue/tdr_page.css', 'vue/DocumentoHallazgos.css', 'design-system.css']
    css = ''.join(f'<link rel="stylesheet" href="/static/{name}">' for name in styles)
    return f'''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
      {css}<body><main style="margin:0 auto;padding:24px;max-width:1500px"><h1>Documentos TDR/EETT</h1>
      <div id="tdr-vue-root" data-state="{payload}" data-validation-url="/static/tdr_eett_interacciones.js"
      data-ai-url="/static/tdr_eett_ai.js"></div></main><script type="module" src="/static/vue/tdr_page.js"></script></body></html>'''


def capture(page, width, output):
    assert page.locator('.tw-create').evaluate('el => getComputedStyle(el).backgroundImage') == 'none'
    assert page.locator('body').evaluate('el => getComputedStyle(el).backgroundImage') == 'none'
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    for theme in ('light', 'dark'):
        page.evaluate('theme => { document.documentElement.dataset.theme = theme; document.documentElement.dataset.effectiveTheme = theme; }', theme)
        page.screenshot(path=str(output / f'borradores-{width}-{theme}.png'), full_page=True, animations='disabled')
        page.get_by_role('button', name='Eliminar borrador', exact=True).click()
        dialog = page.get_by_role('dialog', name='Eliminar borrador')
        expect(dialog).to_contain_text('Esta acción es definitiva')
        dialog.screenshot(path=str(output / f'confirmacion-{width}-{theme}.png'), animations='disabled')
        dialog.get_by_role('button', name='Conservar borrador').click()
        expect(dialog).not_to_be_visible()


def check(browser, width, output):
    context = browser.new_context(viewport={'width': width, 'height': 1050})
    page = context.new_page()
    state = {'deleted': False, 'requests': 0, 'loads': 0}
    errors = []; page.on('pageerror', lambda error: errors.append(str(error)))
    def remove(route):
        state['requests'] += 1
        assert 'name="edicion"' in route.request.post_data and '\r\n2\r\n' in route.request.post_data
        if state['requests'] == 1:
            route.fulfill(status=409, json={'detail': 'El borrador cambió. Actualice la lista.'})
        else:
            state['deleted'] = True
            route.fulfill(json={'id': 1, 'limpieza_pendiente': False})
    page.route('**/static/**', static_asset)
    def load(route):
        state['loads'] += 1
        route.fulfill(body=document(state['deleted']), content_type='text/html')
    page.route('**/tdr-eett', load)
    page.route('**/documentos-tecnicos/1/eliminar-borrador', remove)
    page.goto('http://127.0.0.1:5177/tdr-eett#mis', wait_until='networkidle')
    page.evaluate('sessionStorage.setItem("cm-editor-recovery:v1:7:1", "copia QA")')
    expect(page.get_by_role('button', name='Eliminar borrador', exact=True)).to_have_count(1)
    capture(page, width, output)
    assert state['requests'] == 0, 'Cancelar no debe enviar ninguna eliminación'
    page.get_by_role('button', name='Eliminar borrador', exact=True).click()
    dialog = page.get_by_role('dialog', name='Eliminar borrador')
    dialog.get_by_role('button', name='Eliminar definitivamente').click()
    expect(dialog.get_by_role('alert')).to_have_text('El borrador cambió. Actualice la lista.')
    assert not state['deleted']
    navigation_count = page.evaluate('performance.getEntriesByType("navigation").length')
    dialog.get_by_role('button', name='Eliminar definitivamente').click()
    expect(page.get_by_text('TDR-QA-000001', exact=True)).to_have_count(0)
    expect(page.get_by_text('TDR-QA-000002', exact=True)).to_be_visible()
    expect(page.get_by_role('button', name='Eliminar borrador', exact=True)).to_have_count(0)
    assert page.evaluate('sessionStorage.getItem("cm-editor-recovery:v1:7:1")') is None
    assert page.evaluate('performance.getEntriesByType("navigation").length') == navigation_count
    assert state['loads'] == 1, 'La lista debe actualizarse en Vue sin recargar la página'
    expect(page.locator('.tw-tabs button').filter(has_text='Mis documentos')).to_contain_text('2')
    expect(page.get_by_role('status')).to_contain_text('Borrador y archivos asociados eliminados.')
    assert not errors, errors
    context.close()
    print(f'{width}px: colores sólidos, confirmación, cancelación, conflicto y eliminación verificados')


def main():
    output = ROOT / 'tmp/borradores'; output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for width in (1440, 390):
            check(browser, width, output)
        browser.close()


if __name__ == '__main__':
    main()
