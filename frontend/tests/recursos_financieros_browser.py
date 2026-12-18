"""Selectores dependientes con presupuesto sintético y el Vue compilado."""
from playwright.sync_api import expect, sync_playwright

from editor_rendimiento_browser import full_config, mount


def run(browser, width):
    page = browser.new_page(viewport={'width': width, 'height': 1000})
    errors = []
    page.on('pageerror', lambda failure: errors.append(str(failure)))
    rows = [dict(centro_costo=c, centro_nombre='Centro QA', clasificador=k,
                 clasificador_nombre='Clasificador QA', fuente_financiamiento='F1',
                 fuente_nombre='Fuente QA', cuenta_contable='A1', cuenta_nombre='Cuenta QA',
                 cod_proyecto='P1', proyecto_nombre='Proyecto QA', componente='X1', componente_nombre='Etapa QA')
            for c, k in [('C1', 'K1'), ('C2', 'K2')]]
    page.route('**/tdr-eett/catalogos/recursos-financieros', lambda route: route.fulfill(json={'anio': 2026, 'recursos': rows}))
    mount(page, full_config('TDR'))
    page.get_by_role('navigation', name='Pasos de elaboración').get_by_role('button').nth(3).click()
    centro = page.locator('#finance-centro_costo')
    clasificador = page.locator('#finance-clasificador')
    fuente = page.locator('#finance-fuente_financiamiento')
    cuenta = page.locator('#finance-cuenta_contable')
    expect(clasificador).to_be_disabled()
    centro.select_option('C1')
    expect(clasificador).to_be_enabled()
    assert clasificador.locator('option').all_text_contents() == ['Seleccione una opción', 'K1 · Clasificador QA']
    clasificador.select_option('K1')
    fuente.select_option('F1')
    cuenta.select_option('A1')
    proyecto = page.locator('#finance-cod_proyecto')
    componente = page.locator('#finance-componente')
    expect(proyecto).to_be_enabled()
    expect(componente).to_be_disabled()
    proyecto.select_option('P1')
    componente.select_option('X1')
    expect(page.locator('[name="cod_proyecto"]')).to_have_value('P1')
    expect(page.locator('[name="componente"]')).to_have_value('X1')
    expect(page.locator('#sec-consideraciones .de-live-preview')).to_contain_text('P1')
    expect(page.locator('#sec-consideraciones .de-live-preview')).to_contain_text('X1')
    expect(page.locator('[name="cuenta_contable"]')).to_have_value('A1')
    centro.select_option('C2')
    expect(clasificador).to_have_value('')
    expect(fuente).to_be_disabled()
    expect(page.locator('[name="cuenta_contable"]')).to_have_value('')
    expect(page.locator('[name="cod_proyecto"]')).to_have_value('')
    expect(page.locator('[name="componente"]')).to_have_value('')
    assert clasificador.locator('option').all_text_contents() == ['Seleccione una opción', 'K2 · Clasificador QA']
    assert not errors, errors
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.close()


def historical_failure(browser):
    page = browser.new_page()
    data = full_config('TDR')
    data['datos'].update(centro_costo='Centro histórico', clasificador='Clasificador histórico')
    requests = []

    def unavailable(route):
        requests.append(route)
        route.fulfill(status=503, json={'detail': 'No disponible'})

    page.route('**/tdr-eett/catalogos/recursos-financieros', unavailable)
    mount(page, data)
    page.get_by_role('navigation', name='Pasos de elaboración').get_by_role('button').nth(3).click()
    expect(page.get_by_role('button', name='Actualizar desde SPRING')).to_be_visible()
    assert not requests
    page.get_by_role('button', name='Actualizar desde SPRING').click()
    expect(page.get_by_role('alert')).to_contain_text('No se pudo consultar SPRING')
    expect(page.locator('#finance-centro_costo')).to_be_disabled()
    page.get_by_role('button', name='Conservar datos anteriores').click()
    expect(page.locator('[name="centro_costo"]')).to_have_value('Centro histórico')
    expect(page.locator('[name="clasificador"]')).to_have_value('Clasificador histórico')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for width in (1440, 390):
            run(browser, width)
            print(f'OK {width}px: opciones relacionadas, campos bloqueados y limpieza de dependencias')
        historical_failure(browser)
        print('OK: conservación de históricos y recuperación ante indisponibilidad de SPRING')
        browser.close()
