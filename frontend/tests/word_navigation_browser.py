"""Regresión del primer clic en Word, con guardado HTTP y documentos sintéticos."""
import time
import re
from email import policy
from email.parser import BytesParser
from urllib.parse import parse_qs
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright
from continuidad_browser import editor_html
from word_editor_browser import configuration
from requerimientos_browser import static_asset


def posted_fields(route):
    content_type = route.request.headers.get('content-type', '')
    if not content_type.startswith('multipart/form-data'):
        return parse_qs(route.request.post_data, keep_blank_values=True)
    message = BytesParser(policy=policy.default).parsebytes(
        f'Content-Type: {content_type}\r\n\r\n'.encode() + route.request.post_data_buffer)
    fields = {}
    for part in message.iter_parts():
        name = part.get_param('name', header='content-disposition')
        fields.setdefault(name, []).append(part.get_payload(decode=True).decode('utf-8'))
    return fields


class NavigationServer:
    def __init__(self, tipo, existing, manual=False):
        self.data = configuration(tipo, manual)
        self.data.update(tid=6227 if existing else None)
        self.posts = []
        self.opens = 0
        self.reject = False

    def html(self, route):
        with patch('continuidad_browser.config', return_value=self.data):
            route.fulfill(body=editor_html(self.data['datos']['tipo'], 'clave-sintetica-word'), content_type='text/html')

    def save(self, route):
        fields = posted_fields(route)
        self.posts.append(fields)
        if self.reject:
            self.reject = False
            with patch('continuidad_browser.config', return_value={**self.data, 'error': 'Revise el plazo de prueba.'}):
                route.fulfill(status=422, body=editor_html(self.data['datos']['tipo'], 'clave-sintetica-word'), content_type='text/html')
            return
        self.data['datos'].update({key: fields[key][0] for key in ('denominacion', 'finalidad_publica')})
        self.data.update(tid=6227, edicion=2)
        # Representa la página final del guardado, sin parámetros de navegación.
        self.html(route)

    def open(self, route):
        assert posted_fields(route)['edicion'] == [str(self.data['edicion'])]
        self.opens += 1
        self.data['edicion'] += 1
        route.fulfill(json={'server': 'http://127.0.0.1:5177/__qa/word-engine',
                            'config': {}, 'edicion': self.data['edicion'], 'key': 'qa-navegacion', 'guardados': 0})


def prepare(page, server):
    page.route('**/static/**', static_asset)
    now = int(time.time())
    page.route('**/sesion/renovar', lambda route: route.fulfill(json={
        'usuario': 7, 'inicio': now, 'ahora': now, 'absoluta': now + 28800, 'inactividad': now + 1800}))
    page.route('**/tdr-eett/6227/revision-ia', lambda route: route.fulfill(json={'estado': 'SIN_REVISION'}))
    page.route('**/documentos-tecnicos/6227/editar*', server.html)
    page.route('**/tdr-eett/nuevo', server.html)
    page.route('**/documentos-tecnicos/guardar', server.save)
    page.route('**/documentos-tecnicos/6227/word/abrir', server.open)
    page.route('**/documentos-tecnicos/6227/word/guardar', lambda route: route.fulfill(json={'sin_cambios': True}))
    page.route('**/__qa/word-engine/web-apps/apps/api/documents/api.js', lambda route: route.fulfill(
        body='window.DocsAPI={DocEditor:class{constructor(id,c){setTimeout(()=>c.events.onDocumentReady(),10)}destroyEditor(){}}}',
        content_type='application/javascript'))
    page.on('dialog', lambda dialog: dialog.accept())


def check(browser, tipo, existing, reject=False):
    context = browser.new_context(viewport={'width': 1400, 'height': 950})
    page = context.new_page()
    errors = []; page.on('pageerror', lambda error: errors.append(str(error)))
    server = NavigationServer(tipo, existing)
    server.reject = reject
    prepare(page, server)
    url = '/documentos-tecnicos/6227/editar' if existing else '/tdr-eett/nuevo'
    page.goto('http://127.0.0.1:5177' + url, wait_until='networkidle')
    page.locator('[name="denominacion"]').fill('Documento cambiado antes de abrir Word')
    page.get_by_role('navigation', name='Pasos de elaboración').get_by_role('button').nth(4).click()
    page.evaluate('window.__qaEditorPage = "original"')
    page.get_by_role('button', name='Editar Word', exact=True).click()
    if reject:
        failure = page.get_by_role('dialog', name='No se pudo abrir Word', exact=True)
        expect(failure).to_be_visible()
        expect(page.get_by_role('alert')).to_contain_text('Revise el plazo de prueba.')
        expect(page.get_by_role('navigation', name='Pasos de elaboración').get_by_role('button').nth(4)).to_have_attribute('aria-current', 'step')
        expect(page.locator('[name="denominacion"]')).to_have_value('Documento cambiado antes de abrir Word')
        assert server.opens == 0
        failure.get_by_role('button', name='Reintentar abrir Word', exact=True).click()
    dialog = page.get_by_role('dialog', name='Editar documento Word')
    expect(dialog).to_be_visible()
    expect(dialog.get_by_role('button', name='Guardar y volver')).to_be_visible()
    assert len(server.posts) == (2 if reject else 1), server.posts
    assert server.posts[0]['abrir_word'] == ['1'], server.posts[0]
    assert server.posts[0]['paso_ui'] == ['envio'], server.posts[0]
    assert server.opens == 1
    assert page.evaluate('window.__qaEditorPage') == 'original', 'Abrir Word no debe recargar la página'
    expect(page).to_have_url('http://127.0.0.1:5177/documentos-tecnicos/6227/editar?word=1#paso-envio')
    expect(page.get_by_role('navigation', name='Pasos de elaboración').get_by_role('button').nth(4)).to_have_attribute('aria-current', 'step')
    expect(page.locator('[name="denominacion"]')).to_have_value('Documento cambiado antes de abrir Word')
    dialog.get_by_role('button', name='Guardar y volver').click()
    expect(page).to_have_url(re.compile(r'/documentos-tecnicos/6227/editar\?word_guardado=\d+#paso-envio$'))
    expect(page.get_by_role('navigation', name='Pasos de elaboración').get_by_role('button').nth(4)).to_have_attribute('aria-current', 'step')
    expect(page.get_by_role('dialog')).to_have_count(0)
    assert not errors, errors
    context.close()
    print(f'{tipo}, existente={existing}, rechazo inicial={reject}: guarda y abre Word sin salir del paso 5')


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for tipo in ('TDR', 'EETT'):
            for existing in (True, False):
                check(browser, tipo, existing)
        check(browser, 'TDR', True, reject=True)
        check_legacy_entry(browser)
        for tipo in ('TDR', 'EETT'):
            check_manual_reload(browser, tipo)
        for mode in ('error', 'timeout', 'sin-documento', 'solicitud'):
            check_engine_failure(browser, mode)
        browser.close()


def check_legacy_entry(browser):
    context = browser.new_context()
    page = context.new_page()
    server = NavigationServer('TDR', True)
    prepare(page, server)
    page.goto('http://127.0.0.1:5177/documentos-tecnicos/6227/editar?word=1', wait_until='networkidle')
    expect(page.get_by_role('dialog', name='Editar documento Word').get_by_role('button', name='Guardar y volver')).to_be_visible()
    expect(page.get_by_role('navigation', name='Pasos de elaboración').get_by_role('button').nth(4)).to_have_attribute('aria-current', 'step')
    assert not server.posts
    assert server.opens == 1
    context.close()
    print('Apertura desde URL sin fragmento: Word y paso 5 conservados')


def check_manual_reload(browser, tipo):
    context = browser.new_context()
    page = context.new_page()
    server = NavigationServer(tipo, True, manual=True)
    prepare(page, server)
    page.goto('http://127.0.0.1:5177/documentos-tecnicos/6227/editar', wait_until='networkidle')
    navigation = page.get_by_role('navigation', name='Pasos de elaboración').get_by_role('button')
    navigation.nth(4).click()
    page.reload(wait_until='networkidle')
    expect(navigation.nth(4)).to_have_attribute('aria-current', 'step')
    expect(page.get_by_text('Cambios conservados', exact=True)).to_be_visible()
    page.get_by_role('button', name='Editar Word', exact=True).click()
    dialog = page.get_by_role('dialog', name='Editar documento Word')
    expect(dialog.get_by_role('button', name='Guardar y volver')).to_be_visible()
    assert not server.posts, 'Reabrir el Word conservado no debe regenerar el formulario'
    assert server.opens == 1
    expect(navigation.nth(4)).to_have_attribute('aria-current', 'step')
    expect(page).to_have_url('http://127.0.0.1:5177/documentos-tecnicos/6227/editar?word=1#paso-envio')
    page.reload(wait_until='networkidle')
    expect(dialog.get_by_role('button', name='Guardar y volver')).to_be_visible()
    expect(navigation.nth(4)).to_have_attribute('aria-current', 'step')
    assert server.opens == 2, 'Una recarga debe retomar el Word conservado sin pedir otro clic'
    dialog.get_by_role('button', name='Guardar y volver').click()
    expect(page.get_by_role('dialog')).to_have_count(0)
    expect(navigation.nth(4)).to_have_attribute('aria-current', 'step')
    context.close()
    print(f'{tipo}: recarga y reapertura de Word conservado mantienen el paso 5')


def check_engine_failure(browser, mode):
    context = browser.new_context()
    page = context.new_page()
    server = NavigationServer('TDR', True, manual=True)
    prepare(page, server)
    pending = []
    if mode == 'solicitud':
        page.route('**/documentos-tecnicos/6227/word/abrir', lambda route: route.abort('timedout'))
    pattern = '**/__qa/word-engine/web-apps/apps/api/documents/api.js'
    if mode == 'error':
        page.route(pattern, lambda route: route.abort())
    elif mode == 'timeout':
        page.route(pattern, lambda route: pending.append(route))
    else:
        page.route(pattern, lambda route: route.fulfill(
            body='window.DocsAPI={DocEditor:class{constructor(){window.__qaConstructed=true}destroyEditor(){}}}', content_type='application/javascript'))
    page.clock.install()
    page.goto('http://127.0.0.1:5177/documentos-tecnicos/6227/editar', wait_until='networkidle')
    page.get_by_role('navigation', name='Pasos de elaboración').get_by_role('button').nth(4).click()
    page.get_by_role('button', name='Editar Word', exact=True).click()
    dialog = page.get_by_role('dialog', name='Editar documento Word')
    expect(dialog).to_be_visible()
    if mode == 'timeout':
        page.wait_for_timeout(100)
        assert pending
        page.clock.fast_forward(21000)
    elif mode == 'sin-documento':
        page.wait_for_function('() => !!window.__qaConstructed')
        page.clock.fast_forward(46000)
    expect(dialog.locator('.dw-error')).to_be_visible()
    expect(dialog.get_by_role('button', name='Volver al formulario')).to_be_enabled()
    for route in pending:
        route.abort()
    context.close()
    print(f'Word {mode}: aviso visible y salida disponible sin perder el borrador')


if __name__ == '__main__':
    main()
