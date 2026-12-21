"""Los 38 tipos son accesibles y sus cambios quedan aislados en Vue, claro y oscuro."""
import re
from urllib.parse import urlsplit
from playwright.sync_api import expect, sync_playwright
from correos_admin_browser import fixture, TIPOS
from requerimientos_browser import ROOT, static_asset
from review_contrast_browser import readable


def mount(page, mode):
    document, state = fixture()
    stored, saves = {}, []
    page.route('**/static/**', static_asset)
    page.route('**/__qa/correos-tipos', lambda r: r.fulfill(body=document, content_type='text/html'))
    page.route('**/admin/correos/configuracion', lambda r: r.fulfill(json=state))

    def api(route):
        path = urlsplit(route.request.url).path
        code = path.split('/')[4]
        tipo = next(t for t in TIPOS if t.codigo == code)
        initial = dict(state, codigo=code, nombre=tipo.nombre, descripcion=tipo.descripcion,
                       critico=tipo.critico, global_habilitado=True, asunto='__ASUNTO__', hereda=True)
        data = stored.setdefault(code, initial)
        if path.endswith('/previsualizar'):
            route.fulfill(json={'html': f'<html><body><h1>Vista {code}</h1></body></html>', 'asunto': f'Asunto de ejemplo {code}'})
        elif '/versiones/' in path:
            route.fulfill(json=dict(initial, html='', version=1))
        elif route.request.method == 'GET':
            route.fulfill(json=data)
        else:
            body = route.request.post_data_json
            saves.append((code, body))
            data = dict(data, **{k: body[k] for k in ('html', 'habilitado', 'asunto', 'hereda')}, version=data['version']+1)
            stored[code] = data
            route.fulfill(json=data)

    page.route(re.compile(r'.*/admin/correos/tipos/[^/]+(?:/previsualizar|/versiones/1)?$'), api)
    page.goto('http://127.0.0.1:5177/__qa/correos-tipos', wait_until='networkidle')
    page.evaluate('mode=>{document.documentElement.dataset.theme=mode;document.documentElement.dataset.effectiveTheme=mode}', mode)
    return state, stored, saves


def catalog(page):
    expect(page.locator('.mail-option')).to_have_count(11)
    expect(page.locator('#correo-html')).not_to_be_visible()
    readable(page.locator('.mail-option strong').first, page.locator('.mail-option').first)
    page.get_by_label('Buscar un correo').fill('codigo')
    expect(page.locator('.mail-option')).to_have_count(1)
    page.locator('.mail-option').click()
    expect(page.locator('#correo-editor-title')).to_contain_text('Código de acceso')
    page.get_by_label('Buscar un correo').fill('sin coincidencias QA')
    expect(page.locator('.mail-option')).to_have_count(0)
    expect(page.get_by_role('status')).to_contain_text('No hay coincidencias')
    page.get_by_role('button', name='Presupuesto', exact=False).click()
    expect(page.locator('.mail-option')).to_have_count(6)
    page.locator('.quick-navigation > summary').click()
    expect(page.locator('#correo-tipo option')).to_have_count(len(TIPOS)+1)
    for tipo in TIPOS:
        page.locator('#correo-tipo').select_option(tipo.codigo)
        expect(page.locator('#correo-editor-title')).to_contain_text(tipo.nombre)
        expect(page.locator('#correo-asunto')).to_have_value('__ASUNTO__')
        expect(page.locator('#correo-html')).to_be_disabled()


def configure(page, state):
    page.locator('#correo-tipo').select_option('portal_codigo')
    expect(page.locator('.correos-status')).to_contain_text('no podrán recibirlo')
    page.get_by_label('Usar el diseño predeterminado para este tipo').uncheck()
    page.locator('.advanced-html > summary').click()
    page.locator('#correo-html').fill(state['html'].replace('Activos Mineros S.A.C.', 'Portal personalizado QA'))
    page.locator('#correo-asunto').fill('Portal QA __ASUNTO__')
    page.get_by_label('Permitir este tipo de correo').uncheck()
    page.locator('#correo-motivo').fill('Cambio individual de prueba del portal')
    page.get_by_role('button', name='Validar y previsualizar').click()
    expect(page.locator('.correos-grid')).to_contain_text('Asunto de ejemplo portal_codigo')
    page.get_by_role('navigation', name='Procesos de correos').get_by_role('button', name='TDR/EETT').click()
    page.locator('.mail-option').filter(has_text='TDR/EETT pendiente de revisión').click()
    expect(page.locator('#correo-tipo')).to_have_value('portal_codigo')
    expect(page.get_by_role('alert')).to_contain_text('Guarde o descarte')
    page.locator('#correo-tipo').select_option('tdr_revision')
    expect(page.locator('#correo-tipo')).to_have_value('portal_codigo')
    expect(page.get_by_role('alert')).to_contain_text('Guarde o descarte')
    expect(page.locator('#correo-asunto')).to_have_value('Portal QA __ASUNTO__')
    page.get_by_role('button', name='Revisar y guardar').click()
    expect(page.get_by_role('dialog')).to_contain_text('únicamente este tipo')
    page.get_by_role('button', name='Confirmar y guardar').click()
    expect(page.get_by_role('dialog')).not_to_be_visible()
    expect(page.get_by_role('status')).to_contain_text('Versión 1')


def exercise(browser, width, mode):
    page = browser.new_page(viewport={'width': width, 'height': 1000})
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    state, stored, saves = mount(page, mode)
    catalog(page)
    configure(page, state)
    assert [code for code, _ in saves] == ['portal_codigo']
    assert saves[0][1]['hereda'] is False
    page.locator('#correo-tipo').select_option('tdr_revision')
    expect(page.get_by_label('Permitir este tipo de correo')).to_be_checked()
    expect(page.locator('#correo-asunto')).to_have_value('__ASUNTO__')
    assert stored['tdr_revision']['version'] == 0
    page.locator('#correo-tipo').select_option('portal_codigo')
    expect(page.locator('#correo-asunto')).to_have_value('Portal QA __ASUNTO__')
    expect(page.get_by_label('Permitir este tipo de correo')).not_to_be_checked()
    card = page.locator('.correos-status')
    readable(card.locator('h2'), card)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    output = ROOT / 'tmp/correos-tipos'
    output.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(output / f'tipos-{width}-{mode}.png'), full_page=True)
    assert not errors, errors
    page.close()


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge', headless=True)
        for width in (1440, 390, 320):
            for mode in ('light', 'dark'):
                exercise(browser, width, mode)
        browser.close()
    print('38 tipos accesibles; edición aislada, herencia y cambios sin guardar verificados en 6 escenarios Edge.')


if __name__ == '__main__':
    main()
