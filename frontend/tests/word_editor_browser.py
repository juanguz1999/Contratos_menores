"""Contrato de la interfaz con la API documental simulada; no prueba el motor Word."""
import time
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright
from continuidad_browser import config, editor_html
from requerimientos_browser import ROOT, static_asset


def configuration(tipo, manual=False):
    data = config(tipo)
    data.update(tid=6227, edicion=1, word_editor_disponible=True, word_editado=manual)
    data['datos'].update(denominacion='Documento QA de edición Word', finalidad_publica='Texto original conservado')
    return data


def word_tools_on_review(page, manual=False):
    navigation = page.get_by_role('navigation', name='Pasos de elaboración')
    if manual:
        # El Word vigente protege los campos y mantiene la comprobación final.
        expect(navigation).to_have_count(0)
        expect(page.get_by_role('heading', name='Revisar y enviar', exact=True)).to_be_visible()
    else:
        buttons = navigation.get_by_role('button')
        for index in range(4):
            buttons.nth(index).click()
            expect(page.get_by_role('button', name='Editar Word', exact=True)).to_have_count(0)
            expect(page.get_by_role('button', name='Volver a editar campos', exact=True)).to_have_count(0)
            expect(page.get_by_role('region', name='Edición del documento Word')).to_have_count(0)
        buttons.nth(4).click()
    tools = page.get_by_role('region', name='Edición del documento Word')
    expect(tools).to_be_visible()
    expect(tools.get_by_role('heading', name='Últimos ajustes antes de enviar')).to_be_visible()
    expect(tools.get_by_text('Cambios conservados', exact=True)).to_have_count(1 if manual else 0)
    expect(tools.get_by_role('button', name='Editar Word', exact=True)).to_be_visible()
    expect(tools.get_by_role('button', name='Volver a editar campos', exact=True)).to_have_count(1 if manual else 0)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')


def capture_review(page, output, tipo, width):
    tools = page.get_by_role('region', name='Edición del documento Word')
    edit = tools.get_by_role('button', name='Editar Word', exact=True)
    reset = tools.get_by_role('button', name='Volver a editar campos', exact=True)
    edit.focus()
    page.keyboard.press('Tab')
    expect(reset).to_be_focused()
    reset.evaluate('el => el.blur()')
    for theme in ('light', 'dark'):
        page.evaluate('theme => document.documentElement.dataset.theme = theme', theme)
        for button in (edit, reset):
            assert button.evaluate('el => { const b = el.getBoundingClientRect(); '
                                  'return b.left >= 0 && b.right <= innerWidth && b.height >= 36; }')
        tools.screenshot(path=str(output / f'tarjeta-word-{tipo}-{width}-{theme}.png'))
    page.evaluate('document.documentElement.dataset.theme = "light"')
    page.screenshot(path=str(output / f'revision-word-{tipo}-{width}.png'), full_page=True)


def inspect_word_header(page, dialog, tipo, width, output):
    header = dialog.get_by_role('group', name='Controles del documento Word')
    expect(header.get_by_role('heading', name=f'{tipo}-QA-6227.docx', exact=True)).to_be_visible()
    expect(header.get_by_role('status')).to_have_text('Editor listo')
    page.evaluate('window.__qaWordEvents.onDocumentStateChange({data: true})')
    expect(header.get_by_role('status')).to_have_text('Sincronizando…')
    page.evaluate('window.__qaWordEvents.onDocumentStateChange({data: false})')
    expect(header.get_by_role('status')).to_have_text('Editor listo')
    button = header.get_by_role('button', name='Guardar y volver')
    header.screenshot(path=str(output / f'cabecera-word-{tipo}-{width}-layout.png'))
    bounds = header.evaluate('el => { const h = el.getBoundingClientRect(); '
                             'const b = el.querySelector("button").getBoundingClientRect(); '
                             'return { gap: h.right - b.right, left: b.left - h.left, height: b.height }; }')
    assert bounds['gap'] <= 32 and bounds['left'] >= 0 and bounds['height'] >= 42, bounds
    button.focus()
    expect(button).to_be_focused()
    button.evaluate('el => el.blur()')
    for theme in ('light', 'dark'):
        page.evaluate('theme => document.documentElement.dataset.theme = theme', theme)
        header.screenshot(path=str(output / f'cabecera-word-{tipo}-{width}-{theme}.png'))
    page.evaluate('document.documentElement.dataset.theme = "light"')


def check(page, tipo, width, output):
    state = {'manual': False, 'saved': False, 'calls': 0}
    def html(route):
        with patch('continuidad_browser.config', return_value=configuration(tipo, state['manual'])):
            route.fulfill(body=editor_html(tipo, 'clave-sintetica-word'), content_type='text/html')
    def save(route):
        state['saved'] = True; state['manual'] = True
        route.fulfill(json={'key': 'sesion-qa', 'guardados': 0, 'sin_cambios': False})
    def status(route):
        state['calls'] += 1
        route.fulfill(json={'key': 'sesion-qa', 'edicion': 3, 'guardados': 1})
    fake = """window.DocsAPI={DocEditor:class {
      constructor(id,c){window.__qaWordEvents=c.events;this.node=document.getElementById(id);this.node.textContent='API documental simulada para probar controles';
        setTimeout(()=>c.events.onDocumentReady(),30)}
      destroyEditor(){this.node.textContent=''}
    }}"""
    errors = []; page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('dialog', lambda dialog: dialog.accept())
    page.route('**/static/**', static_asset)
    now = int(time.time())
    page.route('**/sesion/renovar', lambda route: route.fulfill(json={
        'usuario': 7, 'inicio': now, 'ahora': now, 'absoluta': now + 28800, 'inactividad': now + 1800}))
    page.route('**/tdr-eett/6227/revision-ia', lambda route: route.fulfill(json={'estado': 'SIN_REVISION'}))
    page.route('**/documentos-tecnicos/6227/editar*', html)
    page.route('**/documentos-tecnicos/6227/word/abrir', lambda route: route.fulfill(json={
        'server': 'http://127.0.0.1:5177/__qa/word-engine', 'config': {'document': {'title': f'{tipo}-QA-6227.docx'}},
        'edicion': 2, 'key': 'sesion-qa', 'guardados': 0}))
    page.route('**/__qa/word-engine/web-apps/apps/api/documents/api.js', lambda route: route.fulfill(body=fake, content_type='application/javascript'))
    page.route('**/documentos-tecnicos/6227/word/guardar', save)
    page.route('**/documentos-tecnicos/6227/word/estado', status)
    page.set_viewport_size({'width': width, 'height': 950})
    page.goto('http://127.0.0.1:5177/documentos-tecnicos/6227/editar', wait_until='networkidle')
    word_tools_on_review(page)
    page.get_by_role('button', name='Editar Word', exact=True).click()
    dialog = page.get_by_role('dialog', name='Editar documento Word')
    expect(dialog).to_be_visible()
    expect(dialog.get_by_role('button', name='Guardar y volver')).to_be_visible()
    inspect_word_header(page, dialog, tipo, width, output)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    dialog.get_by_role('button', name='Guardar y volver').click()
    expect(page.get_by_role('dialog')).to_have_count(0)
    expect(page.get_by_text('Cambios conservados', exact=True)).to_be_visible()
    word_tools_on_review(page, manual=True)
    capture_review(page, output, tipo, width)
    assert state['saved'] and state['calls'] >= 1
    expect(page.locator('[name="denominacion"]')).to_have_value('Documento QA de edición Word')
    assert page.locator('[name="denominacion"]').evaluate('el => !!el.closest("[inert]")')
    # Se requiere confirmar antes de habilitar campos que regenerarán el Word.
    page.get_by_role('button', name='Volver a editar campos').click()
    page.get_by_role('button', name='Conservar Word editado').click()
    assert page.locator('[name="denominacion"]').evaluate('el => !!el.closest("[inert]")')
    page.get_by_role('button', name='Volver a editar campos').click()
    page.get_by_role('button', name='Editar desde el formulario', exact=True).click()
    expect(page.locator('[name="descartar_word"]')).to_have_value('1')
    page.get_by_role('navigation', name='Pasos de elaboración').get_by_role('button').first.click()
    page.locator('[name="denominacion"]').fill('Formulario restaurado de prueba')
    assert not errors, errors
    page.screenshot(path=str(output / f'interfaz-{tipo}-{width}.png'), full_page=True)
    print(f'{tipo} {width}px: herramientas solo en paso 5, guardado y protección de campos verificados con API simulada')


def main():
    output = ROOT / 'tmp/word-editor'; output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for tipo, width in (('TDR', 1400), ('EETT', 390)):
            context = browser.new_context()
            check(context.new_page(), tipo, width, output)
            context.close()
        browser.close()


if __name__ == '__main__':
    main()
