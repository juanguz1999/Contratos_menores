"""Firma en rojo vino: componentes Vue reales y controles compartidos, sin firmar documentos.

Ejecutar después de npm run build con .venv/Scripts/python.exe.
"""
import html
import json

from playwright.sync_api import expect, sync_playwright

from borradores_browser import document as workspace_html, fixture as workspace_state
from requerimientos_browser import ROOT, contrast, static_asset


WINE = 'rgb(123, 35, 66)'
HOVER = 'rgb(99, 27, 53)'
DISABLED = 'rgb(121, 86, 102)'
SELECTOR = '.btn-signature, .btn-firma, [data-firmar-url], [data-firmar-orden]'


def root(identifier, state):
    payload = html.escape(json.dumps(state, ensure_ascii=False), quote=True)
    return f'<div id="{identifier}" data-state="{payload}"></div>'


def states():
    methods = [{'id': 'firmaperu', 'name': 'Firma Perú'}, {'id': 'refirma', 'name': 'ReFirma'}]
    signatures = [{'number': 1, 'role': 'Responsable QA', 'description': 'Persona de prueba',
                   'signed': False, 'current': True}]
    shared = {'visible': True, 'canSign': True, 'currentSigner': 'Responsable QA',
              'methods': methods, 'signatures': signatures, 'urls': {'sign': '/firmas/fichas/7/iniciar'}}
    sheet = {**shared, 'sheet': {'state': 'PENDIENTE_FIRMA', 'pdf': '/__qa/pdf'}}
    order = {**shared, 'order': {'id': 8, 'number': 'QA-8', 'type': 'Orden QA'},
             'documents': [], 'form': {}}
    tdr = {'id': 9, 'code': 'TDR-QA-9', 'type': 'TDR', 'canSign': True,
           'methods': ['firmaperu', 'refirma'], 'steps': [{'role': 'Responsable QA', 'status': 'PENDIENTE'}]}
    overview = {**tdr, 'title': 'Servicio de prueba', 'status': 'PENDIENTE_FIRMA',
                'statusLabel': 'Pendiente de firma'}
    provider = {'id': 9, 'status': 'CONFORME', 'canSignProviders': True, 'providerPdf': '/__qa/pdf'}
    return sheet, order, tdr, overview, provider


def detail_html():
    sheet, order, tdr, overview, provider = states()
    styles = ['app.css', 'ui-refinada.css', 'mobile.css', 'documento_detalle.css',
              'expediente_detalle.css', 'vue/documento_detalle.css', 'vue/expediente_resumen.css',
              'design-system.css']
    content = root('documento-detalle-vue', overview) + root('documento-firmas-vue', tdr)
    content += root('documento-opcionales-vue', provider)
    content += '<div id="tab-ficha">' + root('expediente-ficha-vue', sheet) + '</div>'
    content += '<div id="tab-orden">' + root('expediente-orden-vue', order) + '</div>'
    content += '''<section class="card"><h2>Proveedores y controles compartidos</h2>
      <button class="btn" data-firmar-url="/firmas/proveedores/9/iniciar" data-metodo="firmaperu">Firmar proveedores</button>
      <button class="btn ghost" data-firmar-url="/firmas/proveedores/9/iniciar" data-metodo="refirma">Firmar proveedores con ReFirma</button>
      <button class="btn" id="qa-neutral">Guardar documento</button></section>'''
    return document_html(styles, content, ['documento_detalle', 'expediente_resumen'])


def document_html(styles, content, scripts):
    links = ''.join(f'<link rel="stylesheet" href="/static/{name}">' for name in styles)
    modules = ''.join(f'<script type="module" src="/static/vue/{name}.js"></script>' for name in scripts)
    return f'''<!doctype html><html lang="es"><meta charset="utf-8">
      <meta name="viewport" content="width=device-width,initial-scale=1">{links}
      <style>main.qa{{margin:0 auto;padding:20px;max-width:1280px}}main.qa>div{{margin-bottom:20px}}
      @media(max-width:600px){{main.qa{{padding:12px}}}}</style><body>
      <main class="qa dv-documento">{content}</main>{modules}</body></html>'''


def inbox_html():
    item = {'key': 'qa-9', 'title': 'TDR QA', 'object': 'Servicio de prueba', 'code': 'QA-9',
            'role': 'Responsable QA', 'amount': 'S/ 100.00', 'steps': [], 'expedientUrl': '#qa',
            'signUrl': '/firmas/tdr/9/iniciar', 'document': {'label': 'Documento QA', 'url': '/__qa/pdf'}}
    state = {'pending': [item], 'signed': [{**item, 'key': 'qa-10', 'date': '18/12/2026'}],
             'methods': ['firmaperu', 'refirma']}
    return document_html(['app.css', 'firmas.css', 'design-system.css'],
                         root('firmas-vue-root', state), ['firmas_intro'])


def workspace():
    state = workspace_state()
    item = {**state['lists']['mis'][0], 'status': 'Pendiente de firma', 'canDelete': False,
            'action': 'Firmar documento', 'actionUrl': '/tdr-eett/9#firma-tdr'}
    state['lists'] = {'mis': [item], 'firmar': [item], 'bandeja': []}
    return workspace_html(state=state)


def dashboard_html():
    state = {'erpAvailable': True, 'counts': {'todas': 2, 'documentos': 2},
             'tasks': [{'url': '/tdr-eett/9#firma-tdr', 'boton': 'Firmar', 'accion': 'Firmar el TDR'},
                       {'url': '/tdr-eett/10', 'boton': 'Revisar', 'accion': 'Revisar documento'}]}
    content = root('mt-vue-root', state) + '<div id="mt-jinja-fallback"></div>'
    return document_html(['app.css', 'design-system.css'], content, ['dashboard'])


def check_color(button, background=WINE):
    expect(button).to_have_css('background-color', background)
    expect(button).to_have_css('background-image', 'none')
    expect(button).to_have_css('color', 'rgb(255, 255, 255)')
    assert contrast('rgb(255, 255, 255)', background) >= 4.5
    for child in button.locator('span, svg').all():
        expect(child).to_have_css('color', 'rgb(255, 255, 255)')


def check_states(page, button):
    button.hover()
    check_color(button, HOVER)
    button.evaluate('el => el.focus()')
    # Keyboard focus must remain visible on either surface.
    page.keyboard.press('Tab')
    page.keyboard.press('Shift+Tab')
    expect(button).to_be_focused()
    expect(button).to_have_css('outline-style', 'solid')
    expect(button).to_have_css('outline-width', '3px')
    button.evaluate('el => {el.disabled=true;el.setAttribute("aria-busy","true")}')
    check_color(button, DISABLED)
    expect(button).to_be_disabled()
    expect(button).to_have_css('cursor', 'progress')
    button.evaluate('el => {el.disabled=false;el.removeAttribute("aria-busy")}')
    page.mouse.move(0, 0)


def detail(page):
    page.goto('http://127.0.0.1:5177/__qa/detail', wait_until='networkidle')
    buttons = page.locator('[data-firmar-url], [data-firmar-orden]')
    expect(buttons).to_have_count(8)
    expect(page.locator('.btn-signature')).to_have_count(2)
    for button in page.locator(SELECTOR).all():
        check_color(button)
    expect(page.locator('#qa-neutral')).not_to_have_css('background-color', WINE)
    expect(page.locator('#tab-ficha [data-metodo="refirma"]')).to_have_attribute('data-firmar-url', '/firmas/fichas/7/iniciar')
    expect(page.locator('#tab-orden [data-metodo="firmaperu"]')).to_have_attribute('data-firmar-orden', '8')
    check_states(page, buttons.first)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')


def inbox(page):
    page.goto('http://127.0.0.1:5177/__qa/inbox', wait_until='networkidle')
    open_button = page.get_by_role('button', name='Revisar y firmar')
    check_color(open_button)
    open_button.click()
    page.mouse.move(0, 0)
    dialog = page.get_by_role('dialog')
    expect(dialog).to_be_visible()
    for button in dialog.locator('[data-firmar-url]').all():
        check_color(button)
    check_states(page, dialog.locator('[data-firmar-url]').first)
    page.get_by_role('button', name='Cerrar revisión').click()
    page.get_by_role('tab', name='Firmados').click()
    view = page.get_by_role('button', name='Ver documento')
    expect(view).not_to_have_class('btn-signature')
    expect(view).not_to_have_css('background-color', WINE)


def listing(page):
    page.goto('http://127.0.0.1:5177/__qa/workspace#mis', wait_until='networkidle')
    check_color(page.get_by_role('link', name='Firmar documento'))
    page.locator('.tw-tabs button').filter(has_text='Por firmar').click()
    check_color(page.get_by_role('link', name='Firmar documento'))


def dashboard(page):
    page.goto('http://127.0.0.1:5177/__qa/dashboard', wait_until='networkidle')
    check_color(page.get_by_role('link', name='Firmar', exact=True))
    expect(page.get_by_role('link', name='Revisar', exact=True)).not_to_have_css('background-color', WINE)


def exercise(browser, width, theme, output):
    context = browser.new_context(viewport={'width': width, 'height': 1000}, reduced_motion='reduce')
    page = context.new_page()
    errors = []
    requests = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda request: requests.append(request) if request.method != 'GET' else None)
    page.add_init_script(f'document.addEventListener("DOMContentLoaded",()=>{{document.documentElement.dataset.theme="{theme}";document.documentElement.dataset.effectiveTheme="{theme}"}})')
    page.route('**/static/**', static_asset)
    page.route('**/__qa/detail', lambda route: route.fulfill(body=detail_html(), content_type='text/html'))
    page.route('**/__qa/inbox', lambda route: route.fulfill(body=inbox_html(), content_type='text/html'))
    page.route('**/__qa/workspace', lambda route: route.fulfill(body=workspace(), content_type='text/html'))
    page.route('**/__qa/dashboard', lambda route: route.fulfill(body=dashboard_html(), content_type='text/html'))
    page.route('**/__qa/pdf', lambda route: route.fulfill(status=204))
    detail(page)
    page.locator('#documento-firmas-vue').screenshot(path=str(output / f'tdr-{width}-{theme}.png'))
    inbox(page)
    page.screenshot(path=str(output / f'inbox-{width}-{theme}.png'), full_page=True)
    listing(page)
    dashboard(page)
    assert not errors, errors
    assert not requests, 'Las comprobaciones de diseño no deben iniciar firmas'
    context.close()


def main():
    output = ROOT / 'tmp/signature-buttons'
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for width in (1440, 390, 320):
            for theme in ('light', 'dark'):
                exercise(browser, width, theme, output)
        browser.close()
    print('Firma rojo vino: TDR, fichas, órdenes, proveedores, bandejas, diálogo y estados; ambos temas y 3 anchos correctos.')


if __name__ == '__main__':
    main()
