"""Comprueba el HTML real con datos sintéticos y servicios externos simulados."""
import time
from urllib.parse import unquote, urlsplit

from playwright.sync_api import expect, sync_playwright
from requerimientos_browser import ROOT
from review_contrast_browser import readable

OUTPUT = ROOT / 'tmp/proveedores-workspace'


def suppliers():
    return {'estado': 'LISTO', 'puede_buscar': True, 'fecha_fin': '29/12/2026', 'resultado': {
        'meses': 6, 'proveedores': [{'nombre': f'EMPRESA DE SERVICIOS TECNOLÓGICOS QA {i}',
            'ruc': f'2098765432{i}', 'nivel': 2, 'adjudicaciones': 2, 'monto_pen': 18000,
            'antecedentes': [{'descripcion': 'Servicio de soporte y mantenimiento de plataformas institucionales',
                'entidad': 'Entidad de prueba', 'fecha': '2026-12-01', 'monto': 18000, 'moneda': 'PEN'}]}
            for i in range(5)]}}


def proposal(page, width, theme, count=1):
    detalle = page.locator('.exp-proposed-disclosure')
    expect(detalle).to_have_attribute('open', '')
    expect(detalle.locator('.exp-referido-item').first).to_be_visible()
    expect(detalle.locator('.exp-referido-item')).to_have_count(count)
    documento = '20987654321' if count == 1 else f'2087654{count:02d}{count - 1:02d}'
    expect(detalle.locator('.exp-referido-documento').last).to_have_text(f'RUC {documento}')
    expect(detalle.get_by_role('link', name='Ver documento', exact=True)).to_be_visible()
    readable(detalle.locator('.exp-referido-identidad strong').first, detalle.locator('.exp-referido-item').first)
    assert detalle.locator('.exp-referidos-lista').evaluate('node => node.scrollWidth <= node.clientWidth')
    for item in detalle.locator('.exp-referido-item').all():
        assert item.evaluate('node => node.scrollHeight <= node.clientHeight + 1 && node.scrollWidth <= node.clientWidth')
    detalle.screenshot(path=str(OUTPUT / f'propuesta-{count}-{width}-{theme}.png'))
    detalle.get_by_role('button', name='Usar proveedor').last.click()
    expect(page.locator('#provider-ruc')).to_have_value(documento)
    expect(page.locator('#provider-nombre')).to_have_value('Empresa seleccionada QA')


def save_button(page, width, theme, identity='NUEVO'):
    desfase = page.locator('.exp-proveedor-summary-icon').evaluate('''node => {
        const marco = node.getBoundingClientRect(), icono = node.querySelector('svg').getBoundingClientRect();
        return [icono.x + icono.width/2 - marco.x - marco.width/2, icono.y + icono.height/2 - marco.y - marco.height/2];
    }''')
    assert all(abs(valor) < 1 for valor in desfase), desfase
    if width >= 1200:
        registro = page.locator('.agregar-proveedor>summary').bounding_box()
        oece = page.locator('#explorar-oece>summary').bounding_box()
        assert abs(registro['height'] - oece['height']) < 2, (registro, oece)
    label = {'NUEVO': 'Guardar proveedor', 'DIRECTORIO': 'Vincular proveedor', 'EXPEDIENTE': 'Actualizar datos'}[identity]
    button = page.get_by_role('button', name=label, exact=True)
    if identity != 'NUEVO':
        notice = page.locator('.provider-existing')
        expect(notice).to_contain_text('Este RUC ya')
        expect(notice).to_contain_text('ficha compartida')
        readable(notice.locator('strong'), notice)
        notice.screenshot(path=str(OUTPUT / f'aviso-{identity}-{width}-{theme}.png'))
        ruc = page.locator('#provider-ruc').input_value()
        page.locator('#provider-ruc').fill('123')
        expect(notice).not_to_be_visible()
        page.locator('#provider-ruc').fill(ruc)
        page.locator('#provider-ruc').blur()
        expect(button).to_be_enabled()
    expect(button).to_be_enabled()
    expect(button.locator('svg')).to_have_count(1)
    readable(button, button)
    button.screenshot(path=str(OUTPUT / f'guardar-{width}-{theme}.png'))
    page.locator('#provider-form').evaluate("node => node.addEventListener('submit', event => event.preventDefault(), {once:true})")
    button.click()
    working = {'NUEVO': 'Guardando proveedor…', 'DIRECTORIO': 'Vinculando proveedor…', 'EXPEDIENTE': 'Actualizando datos…'}[identity]
    saving = page.get_by_role('button', name=working, exact=True)
    expect(saving).to_be_disabled()
    expect(saving).to_have_attribute('aria-busy', 'true')
    expect(saving.locator('.provider-save-spinner')).to_be_visible()


def serve_fixture(route, markup, requests, identity):
    path = unquote(urlsplit(route.request.url).path)
    if path.startswith('/static/'):
        root = (ROOT / 'app/static').resolve()
        asset = (root / path.removeprefix('/static/')).resolve()
        if asset.is_relative_to(root) and asset.is_file():
            mime = {'.css': 'text/css', '.js': 'text/javascript', '.mjs': 'text/javascript', '.svg': 'image/svg+xml'}.get(asset.suffix)
            route.fulfill(body=asset.read_bytes(), content_type=mime or 'application/octet-stream')
        else:
            route.abort()
    elif path.endswith('/proveedores/coincidencia'):
        assert route.request.method == 'POST' and not urlsplit(route.request.url).query
        assert len(route.request.post_data_json['ruc']) == 11
        route.fulfill(json={'estado': identity, 'razon_social': 'Empresa QA ya registrada', 'activo': True, 'participante_id': 71 if identity == 'EXPEDIENTE' else None})
    elif '/sugerencias-seace' in path:
        requests.append(path)
        route.fulfill(json=suppliers())
    elif path.startswith('/api/proveedores/ruc/'):
        route.fulfill(json={'razon_social': 'Empresa seleccionada QA', 'rnp': {'apto_contratar': True}})
    elif path == '/sesion/renovar':
        ahora = int(time.time())
        route.fulfill(json={'usuario': 7, 'inicio': ahora, 'ahora': ahora,
            'absoluta': ahora + 28800, 'inactividad': ahora + 1800})
    elif path.startswith('/expedientes/'):
        route.fulfill(body=markup, content_type='text/html')
    else:
        route.abort()


def exercise(browser, width, theme, count=1, identity='NUEVO'):
    page = browser.new_page(viewport={'width': width, 'height': 1050})
    errors, requests = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    markup = (OUTPUT / ('fixture.html' if count == 1 else f'fixture-{count}.html')).read_text(encoding='utf-8')
    page.route('**/*', lambda route: serve_fixture(route, markup, requests, identity))
    page.goto('http://cm.test/expedientes/99#tab-proveedores', wait_until='networkidle')
    page.evaluate('theme => {document.documentElement.dataset.theme=theme; document.documentElement.dataset.effectiveTheme=theme}', theme)
    expect(page.locator('#provider-ruc')).to_be_visible()
    form, oece = page.locator('#expediente-proveedor-registro-vue'), page.locator('#explorar-oece')
    left, right = form.bounding_box(), oece.bounding_box()
    if width >= 1200:
        assert right['x'] >= left['x'] + left['width'] + 16, (left, right)
        assert abs(left['y'] - right['y']) < 8, (left, right)
    else:
        assert not requests, 'La búsqueda móvil debe esperar a que se abra el OECE'
        assert right['y'] >= left['y'] + left['height']
        oece.locator('summary').first.click()
    expect(page.locator('.seace-sug-item:visible')).to_have_count(3)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (width, theme)
    readable(page.locator('label[for="provider-ruc"]'), page.locator('.agregar-proveedor'))
    readable(page.locator('.seace-sug-nombre').first, page.locator('.seace-sug-item').first)
    proposal(page, width, theme, count)
    expect(page.locator('.seace-sug-ant').first).not_to_be_visible()
    page.locator('.seace-sug-contract>summary').first.click()
    expect(page.locator('.seace-sug-ant').first).to_be_visible()
    page.locator('.seace-sug-contract>summary').first.click()
    page.locator('#tab-proveedores').screenshot(path=str(OUTPUT / f'proveedores-{width}-{theme}.png'))
    page.locator('#seace-sug-ver-mas').click()
    expect(page.locator('.seace-sug-item:visible')).to_have_count(5)
    page.get_by_role('button', name='Usar este RUC').first.click()
    expect(page.locator('#provider-ruc')).to_have_value('20987654320')
    expect(page.locator('#provider-nombre')).to_have_value('Empresa seleccionada QA')
    assert not errors, errors
    save_button(page, width, theme, identity)
    page.close()


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for width in (1440, 390):
            for theme in ('light', 'dark'):
                exercise(browser, width, theme)
                print(f'{width}px {theme}: orden, contraste, consulta y selección correctos', flush=True)
        for count in (3, 6, 10):
            for width in (1440, 1920, 390):
                for theme in ('light', 'dark'):
                    exercise(browser, width, theme, count)
            print(f'{count} propuestos: nombres largos, acciones y distribución correctos en ambos temas', flush=True)
        browser.close()


if __name__ == '__main__':
    main()
