"""Navegación Vue, filtros, enlaces, permisos de interfaz y carga de PDF."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from borradores_browser import document, fixture
from requerimientos_browser import ROOT, static_asset


def workspace():
    state = fixture()
    state['isReviewer'] = True
    state['lists']['mis'][0]['title'] = ('SERVICIO DE INTERNET SATELITAL PARA LA SEDE PAMPAS - ÁNCASH '
        'E INTERCONEXIÓN MEDIANTE VPN SITE TO SITE CON SEDE CENTRAL DE ACTIVOS MINEROS SAC')
    state['lists']['mis'][0]['area'] = 'Ingeniería'
    state['lists']['mis'][1].update(caseId=9, caseCode='EXP-QA-9', statusClass='info', providersAttached=True)
    state['lists']['bandeja'] = [{**state['lists']['mis'][0], 'id': 7, 'code': 'TDR-QA-000007',
                                'canDelete': False, 'status': 'En validación', 'statusClass': 'info'},
                                {**state['lists']['mis'][1], 'id': 9, 'code': 'TDR-QA-000009',
                                 'canDelete': False, 'status': 'En expediente', 'statusClass': 'info'}]
    state['lists']['firmar'] = [{**state['lists']['mis'][0], 'id': 8, 'code': 'TDR-QA-000008',
                               'canDelete': False, 'status': 'Pendiente de firma', 'action': 'Firmar documento'}]
    state['pagination'] = {'page': 2, 'total_pages': 3, 'total_items': 45, 'has_prev': True, 'has_next': True}
    state['summary'] = {'pendientes': 4}
    return state


def exercise(browser, width, output):
    page = browser.new_page(viewport={'width': width, 'height': 1100})
    errors = []; page.on('pageerror', lambda error: errors.append(str(error)))
    state = workspace(); requests = []
    page.route('**/static/**', static_asset)
    def serve(route):
        requests.append(route.request.url)
        state['filters'].update({k: v[0] for k, v in parse_qs(urlsplit(route.request.url).query).items() if k in ('q', 'tipo', 'estado')})
        route.fulfill(body=document(state=state), content_type='text/html')
    page.route('**/tdr-eett*', serve)
    page.goto('http://127.0.0.1:5177/tdr-eett#mis', wait_until='networkidle')
    expect(page.locator('.tw-tabs [aria-current="page"]')).to_contain_text('Mis documentos')
    expect(page.locator('.tw-row')).to_have_count(3)
    expect(page.get_by_role('link', name='Continuar borrador').first).to_have_attribute('href', '/documentos-tecnicos/1/editar')
    expect(page.get_by_role('link', name='Ver expediente')).to_have_attribute('href', '/expedientes/9')
    for theme in ('light', 'dark'):
        page.evaluate('theme => { document.documentElement.dataset.theme = theme; document.documentElement.dataset.effectiveTheme = theme; }', theme)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path=str(output / f'workspace-{width}-{theme}.png'), full_page=True, animations='disabled')
    search = page.get_by_role('searchbox', name='Buscar documentos')
    search.fill('ingenieria'); expect(page.locator('.tw-row')).to_have_count(1)
    search.fill('inexistente'); expect(page.get_by_role('heading', name='No encontramos documentos')).to_be_visible()
    page.get_by_role('button', name='Limpiar filtros', exact=True).click()
    page.get_by_role('combobox', name='Tipo de documento').select_option('EETT')
    expect(page.locator('.tw-row')).to_have_count(1)
    page.get_by_role('button', name='Limpiar', exact=True).click()
    page.locator('.tw-tabs button').filter(has_text='Por firmar').click()
    expect(page.get_by_role('link', name='Firmar documento')).to_be_visible()
    page.evaluate('location.hash = "bandeja"')
    expect(page.locator('.tw-tabs [aria-current="page"]')).to_contain_text('Todos los documentos')
    expect(page.locator('.tw-row')).to_have_count(2)
    expect(page.locator('.tw-row').filter(has_text='En expediente')).to_have_count(1)
    expect(page.get_by_role('link', name='Página anterior')).to_have_attribute('href', '/tdr-eett#bandeja')
    page.get_by_role('searchbox', name='Buscar documentos').fill('A&B #texto')
    page.get_by_role('button', name='Buscar', exact=True).click()
    expect(page.locator('.tw-tabs [aria-current="page"]')).to_contain_text('Todos los documentos')
    assert parse_qs(urlsplit(requests[-1]).query)['q'] == ['A&B #texto']
    assert len(requests) == 2, 'Las pestañas y filtros locales no deben recargar la página'
    assert not page.locator('script[src*="tdr_eett_interacciones"], script[src*="tdr_eett_ai"]').count()
    assert not errors, errors
    page.close()


def permissions_and_upload(browser):
    page = browser.new_page()
    errors = []; page.on('pageerror', lambda error: errors.append(str(error)))
    state = fixture(); state.update(canUpload=False, showQueue=False)
    state['lists'] = {'mis': [], 'bandeja': [], 'firmar': []}
    page.route('**/static/**', static_asset)
    page.route('**/tdr-eett*', lambda route: route.fulfill(body=document(state=state), content_type='text/html'))
    page.route('**/tdr-eett/subir', lambda route: route.fulfill(body=document(state=state), content_type='text/html'))
    page.goto('http://127.0.0.1:5177/tdr-eett#no-permitido', wait_until='networkidle')
    expect(page.get_by_role('heading', name='Todavía no hay documentos aquí')).to_be_visible()
    expect(page.get_by_role('link', name='Elaborar TDR/EETT')).to_have_count(0)
    expect(page.get_by_role('link', name='Subir PDF')).to_have_count(0)
    expect(page.get_by_role('button', name='Eliminar borrador')).to_have_count(0)
    state.update(uploadOnly=True, canUpload=True, maxPdfMb=25)
    page.goto('http://127.0.0.1:5177/tdr-eett/subir', wait_until='networkidle')
    expect(page.locator('#tdrf-form')).to_be_visible()
    expect(page.locator('#tdrf-archivo')).to_have_attribute('accept', 'application/pdf,.pdf')
    expect(page.get_by_role('button', name='Enviar a validación')).to_be_visible()
    assert page.locator('script[src*="tdr_eett_interacciones"], script[src*="tdr_eett_ai"]').count() == 0
    assert not errors, errors
    page.close()


def main():
    output = ROOT / 'tmp/borradores'; output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for width in (1440, 768, 390, 320):
            exercise(browser, width, output)
            print(f'{width}px: pestañas Vue, filtros, enlaces, tema y paginación correctos')
        permissions_and_upload(browser)
        print('Permisos de interfaz y formulario de carga de PDF correctos')
        browser.close()


if __name__ == '__main__':
    main()
