"""Administración Vue de plantillas con API simulada: borrador, conflicto y activación."""
import html
import json
import mimetypes
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from requerimientos_browser import ROOT, static_asset
from review_contrast_browser import readable


def state():
    result = []
    for tipo, name in (('TDR', 'Servicios · TDR'), ('EETT', 'Bienes · EETT')):
        result.append({'tipo': tipo, 'nombre': name, 'vigente': '1' * 64, 'identificador': '',
                       'marcadores': ['denominacion', 'area_usuaria'], 'versiones': [], 'historial': []})
    return result


def exercise(browser, width, mode):
    page = browser.new_page(viewport={'width': width, 'height': 1050})
    data = state()
    errors, operations = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.add_init_script(f'document.addEventListener("DOMContentLoaded",()=>{{document.documentElement.dataset.theme="{mode}";document.documentElement.dataset.effectiveTheme="{mode}"}})')
    page.route('**/static/**', static_asset)
    build = (ROOT / 'tmp/plantillas-admin-build').resolve()

    def asset(route):
        name = urlsplit(route.request.url).path.split('/static/vue/', 1)[1]
        path = (build / name).resolve()
        if not path.is_relative_to(build) or not path.is_file():
            route.abort(); return
        route.fulfill(path=str(path), content_type=mimetypes.guess_type(str(path))[0] or 'text/javascript')

    page.route('**/static/vue/**', asset)
    styles = ''.join(f'<link rel="stylesheet" href="/static/{name}">' for name in [
        'app.css', 'ui-refinada.css', 'design-system.css', 'vue/plantillas_admin.css'])
    payload = html.escape(json.dumps(data, ensure_ascii=False), quote=True)
    document = f'''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{styles}
      <body><main style="margin:0;padding:16px"><div id="plantillas-admin-vue" data-state='{payload}'></div></main>
      <script type="module" src="/static/vue/plantillas_admin.js"></script></body></html>'''
    page.route('**/__qa/templates', lambda r: r.fulfill(body=document, content_type='text/html'))
    page.route('**/admin/plantillas/estado', lambda r: r.fulfill(json=data))

    def upload(route):
        version = {'tipo': 'TDR', 'nombre': 'actualizada.docx', 'identificador': 'a' * 32, 'sha256': '2' * 64,
                   'creada': '2026-12-21T10:00:00', 'autor': 7, 'motivo': 'Actualización de prueba',
                   'marcadores': ['denominacion', 'area_usuaria'], 'niveles': [25, 30, 6]}
        data[0]['versiones'].append(version)
        route.fulfill(json=version)

    def activate(route):
        operations.append(route.request.post_data_json)
        if len(operations) == 1:
            data[0]['vigente'] = '3' * 64
            route.fulfill(status=409, json={'detail': 'Otra persona cambió la plantilla. Recargue antes de activar.'})
        else:
            data[0]['vigente'] = '2' * 64
            data[0]['identificador'] = 'a' * 32
            data[0]['historial'].insert(0, {'tipo': 'TDR', 'identificador': 'a' * 32,
                'fecha': '2026-12-21T11:00:00', 'autor': 7, 'motivo': operations[-1]['motivo']})
            route.fulfill(json=data)

    page.route('**/admin/plantillas/TDR/versiones', upload)
    page.route('**/admin/plantillas/TDR/versiones/*/activar', activate)
    page.route('**/admin/plantillas/TDR/versiones/*/pdf', lambda r: r.fulfill(
        body=b'%PDF-1.4\n%%EOF', content_type='application/pdf'))
    run_flow(page)
    assert operations[0]['esperada'] == '1' * 64
    assert operations[1]['esperada'] == '3' * 64
    heading = page.get_by_role('heading', name='Cómo afecta una actualización')
    readable(heading, page.locator('.scope'))
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not errors, errors
    output = ROOT / 'tmp/plantillas-admin'
    output.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(output / f'{width}-{mode}.png'), full_page=True)
    page.close()


def run_flow(page):
    page.goto('http://127.0.0.1:5177/__qa/templates', wait_until='networkidle')
    expect(page.get_by_role('heading', name='Plantillas TDR/EETT')).to_be_visible()
    page.locator('#plantilla-archivo').set_input_files({'name': 'actualizada.docx', 'mimeType': 'application/octet-stream', 'buffer': b'API simulada'})
    page.locator('#plantilla-motivo').fill('Actualización institucional de prueba')
    page.get_by_role('button', name='Bienes · EETT').click()
    expect(page.get_by_role('alert')).to_contain_text('Guarde o descarte')
    expect(page.locator('#plantilla-motivo')).to_have_value('Actualización institucional de prueba')
    page.get_by_role('button', name='Validar y registrar').click()
    expect(page.get_by_role('status')).to_contain_text('Todavía no está activa')
    expect(page.get_by_role('button', name='Revisar activación')).to_be_disabled()
    expect(page.get_by_text('25 / 30 / 6', exact=False)).to_be_visible()
    expect(page.locator('iframe')).to_have_count(0)
    page.get_by_role('button', name='Ver PDF de prueba').click()
    expect(page.get_by_title('PDF de prueba de la plantilla')).to_be_visible()
    page.get_by_role('button', name='Ver PDF de prueba').click()
    page.get_by_label('He revisado el PDF, los campos y los niveles de esta plantilla.').check()
    page.locator('#plantilla-activar-motivo').fill('Activación institucional revisada')
    page.get_by_role('button', name='Revisar activación').click()
    page.get_by_role('button', name='Confirmar activación').click()
    expect(page.get_by_role('dialog').get_by_role('alert')).to_contain_text('Otra persona')
    page.get_by_role('dialog').get_by_role('button', name='Actualizar estado').click()
    expect(page.get_by_role('dialog')).not_to_be_visible()
    expect(page.get_by_role('button', name='Revisar activación')).to_be_disabled()
    page.get_by_label('He revisado el PDF, los campos y los niveles de esta plantilla.').check()
    page.get_by_role('button', name='Revisar activación').click()
    page.get_by_role('button', name='Confirmar activación').click()
    expect(page.get_by_role('dialog')).not_to_be_visible()
    expect(page.get_by_role('status')).to_contain_text('Plantilla activada')
    expect(page.get_by_text('Esta es la plantilla vigente.', exact=True)).to_be_visible()
    expect(page.locator('ol')).to_contain_text('Activación institucional revisada')

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge', headless=True)
        for width in (1440, 390, 320):
            for mode in ('light', 'dark'):
                exercise(browser, width, mode)
        browser.close()
    print('6 escenarios Edge: cargar sin activar, conservar edición pendiente, conflicto, confirmación, claro/oscuro y móvil.')


if __name__ == '__main__':
    main()
