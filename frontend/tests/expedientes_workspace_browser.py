"""Vista Vue de expedientes con datos sintéticos, sin sesión ni consultas al ERP."""
import html
import json
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from requerimientos_browser import ROOT, static_asset
from review_contrast_browser import readable

TITLE = ('SERVICIO DE INTERNET SATELITAL PARA LA SEDE PAMPAS – ÁNCASH E INTERCONEXIÓN '
         'MEDIANTE VPN SITE TO SITE CON SEDE CENTRAL · Capacidad ≥ 10 Mbps')


def fixture():
    item = {'id': 7, 'codigo': 'EXP-QA-007', 'requisicion': 'QA-007', 'objeto': TITLE,
            'area': 'Departamento de Ingeniería y Proyectos', 'erp_disponible': True,
            'estado_color': 'info', 'estado_texto': 'En aprobación', 'monto': 'S/ 7,000.00',
            'analista': 'Analista de prueba', 'actualizado': '14/12/2026 10:30', 'correccion_lista': True}
    return {'items': [item, {**item, 'id': 8, 'codigo': 'EXP-QA-008', 'objeto': 'Equipo ' + 'REFERENCIA' * 24,
                            'analista': 'Responsable de contrataciones del Departamento de Ingeniería y Proyectos',
                            'correccion_lista': False}], 'years': [2026, 2025], 'year': 2026,
            'currentYear': 2026, 'query': 'QA', 'status': 'EN_APROBACION', 'stage': 'aprobacion',
            'stageName': 'Aprobación', 'statusPhrase': 'en aprobación', 'erpAvailable': True,
            'statuses': [{'value': 'EN_APROBACION', 'label': 'En aprobación'}], 'process': {'total': 45},
            'statusGroups': [{'value': 'EN_APROBACION', 'label': 'En aprobación', 'count': 45,
                              'url': '/expedientes?anio=2026&q=QA&estado=EN_APROBACION', 'active': True}],
            'allStatusesUrl': '/expedientes?anio=2026&q=QA',
            'exportUrl': '/exportar/expedientes.xlsx?anio=2026&q=QA&estado=EN_APROBACION&etapa=aprobacion',
            'pagination': {'page': 2, 'per_page': 20, 'total_items': 45, 'total_pages': 3, 'desde': 21, 'hasta': 22}}


def document(state):
    payload = html.escape(json.dumps(state, ensure_ascii=False), quote=True)
    return f'''<!doctype html><html lang="es" data-theme="light" data-effective-theme="light">
      <meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
      <link rel="stylesheet" href="/static/app.css"><link rel="stylesheet" href="/static/ui-refinada.css">
      <link rel="stylesheet" href="/static/expedientes_listado.css"><link rel="stylesheet" href="/static/design-system.css">
      <style>body{{margin:0}}main.qa-shell{{width:100%;max-width:1480px;margin:0 auto;padding:24px}}
      @media(max-width:700px){{main.qa-shell{{padding:16px}}}}</style>
      <body><main class="qa-shell"><header><h1>Expedientes</h1><p>Consulte el avance de cada contratación.</p></header>
      <div id="exp-vue-root" data-state="{payload}" aria-busy="true"></div></main>
      <script type="module" src="/static/vue/expedientes.js"></script></body></html>'''


def metadata(row):
    for field in row.locator('.exp-item-meta > div').all():
        label, value = field.locator('dt'), field.locator('dd')
        label_box, value_box = label.bounding_box(), value.bounding_box()
        assert value_box['y'] >= label_box['y'] + label_box['height'] + 3, 'El valor debe verse debajo de su etiqueta'
        assert value_box['x'] >= label_box['x'] + 20, 'El valor debe alinearse con el texto, después del icono'
        assert value.evaluate('n => parseFloat(getComputedStyle(n).fontSize) >= 13 && n.scrollWidth <= n.clientWidth + 1')
        readable(label, row)
        readable(value, row)


def layout(page, theme, width, output):
    page.evaluate('theme => {document.documentElement.dataset.theme=theme;document.documentElement.dataset.effectiveTheme=theme}', theme)
    hero = page.locator('.exp-hero')
    expect(hero).to_have_css('background-color', 'rgb(18, 53, 74)')
    expect(hero).to_have_css('background-image', 'none')
    for selector in ['h2', 'p', '.exp-eyebrow']:
        readable(hero.locator(selector), hero)
    first, second = hero.get_by_role('link').all()
    for key in ['backgroundColor', 'color', 'borderRadius', 'fontSize', 'fontWeight', 'minHeight']:
        assert first.evaluate('(node,key)=>getComputedStyle(node)[key]', key) == second.evaluate('(node,key)=>getComputedStyle(node)[key]', key)
    for link in hero.get_by_role('link').all():
        readable(link, link); link.hover(); readable(link, link); page.mouse.move(0, 0)
    for button in page.locator('.exp-button, .exp-state-filter__list a, .exp-pagination a, .exp-pagination .active').all():
        readable(button, button)
        button.hover(); readable(button, button); page.mouse.move(0, 0)
    for row in page.locator('.exp-item').all():
        metadata(row)
        for selector in ['.exp-item-title', '.exp-item-code', '.exp-item-area', '.exp-item-amount strong', '.exp-item-meta dd']:
            for text in row.locator(selector).all():
                readable(text, row)
        title = row.locator('.exp-item-title')
        assert title.evaluate('n => n.scrollHeight <= n.clientHeight + 1 && getComputedStyle(n).webkitLineClamp === "none"')
        if width >= 1200:
            assert title.bounding_box()['width'] > row.bounding_box()['width'] * .7
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (width, theme)
    assert '\ufffd' not in page.locator('.exp-listado').inner_text()
    page.screenshot(path=str(output / f'expedientes-{width}-{theme}.png'), full_page=True, animations='disabled')


def exercise(browser, width, output):
    page = browser.new_page(viewport={'width': width, 'height': 1100})
    state = fixture(); errors = []; requests = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/static/**', static_asset)
    def serve(route):
        requests.append(route.request.url)
        route.fulfill(body=document(state), content_type='text/html')
    page.route('http://127.0.0.1:5177/expedientes*', serve)
    page.goto('http://127.0.0.1:5177/expedientes', wait_until='networkidle')
    expect(page.locator('#exp-vue-root')).not_to_have_attribute('aria-busy', 'true')
    expect(page.locator('.exp-item-title').first).to_have_text(TITLE)
    expect(page.get_by_role('link', name='Mis expedientes', exact=True)).to_have_attribute('href', '/mis-expedientes')
    expect(page.get_by_role('link', name='Ver requerimientos')).to_have_attribute('href', '/requerimientos')
    expect(page.get_by_role('link', name='Exportar a Excel')).to_have_attribute('href', state['exportUrl'])
    assert all(link.get_attribute('href') == '/expedientes/7' for link in page.locator('.exp-item').first.get_by_role('link').all())
    assert parse_qs(urlsplit(page.get_by_role('link', name='Página siguiente').get_attribute('href')).query) == {
        'anio': ['2026'], 'q': ['QA'], 'estado': ['EN_APROBACION'], 'etapa': ['aprobacion'], 'page': ['3']}
    expect(page.locator('.exp-pagination [aria-current="page"]')).to_have_text('2')
    for theme in ['light', 'dark']:
        layout(page, theme, width, output)
    page.get_by_role('searchbox', name='Buscar expediente').fill('A&B #texto')
    page.get_by_role('combobox', name='Año', exact=True).select_option('todos')
    page.get_by_role('button', name='Buscar', exact=True).click()
    page.wait_for_url('**/expedientes?**')
    assert parse_qs(urlsplit(requests[-1]).query) == {
        'anio': ['todos'], 'q': ['A&B #texto'], 'estado': ['EN_APROBACION'], 'etapa': ['aprobacion']}
    assert not errors, errors
    page.close()


def empty_and_unavailable(browser):
    page = browser.new_page(viewport={'width': 390, 'height': 1100})
    state = fixture(); state.update(erpAvailable=False)
    state['items'][0]['erp_disponible'] = False
    page.route('**/static/**', static_asset)
    page.route('http://127.0.0.1:5177/expedientes*', lambda route: route.fulfill(body=document(state), content_type='text/html'))
    page.goto('http://127.0.0.1:5177/expedientes', wait_until='networkidle')
    expect(page.get_by_role('status')).to_contain_text('No se pudo consultar el ERP Spring')
    expect(page.locator('.exp-item-title').first).to_have_text('Objeto no disponible')
    state.update(items=[], query='', status='', stage='', statusGroups=[], year='todos')
    state['pagination'].update(total_items=0, total_pages=1)
    page.reload(wait_until='networkidle')
    expect(page.get_by_role('heading', name='No hay expedientes en ningún año')).to_be_visible()
    expect(page.get_by_role('link', name='Exportar a Excel')).to_have_count(0)
    expect(page.get_by_role('navigation', name='Páginas de expedientes')).to_have_count(0)
    expect(page.locator('.exp-vacio').get_by_role('link', name='Limpiar filtros')).to_have_attribute('href', '/expedientes')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.close()


def main():
    output = ROOT / 'tmp/expedientes-workspace'; output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for width in [1440, 1024, 768, 390, 320]:
            exercise(browser, width, output)
            print(f'{width}px: cabecera, contraste, títulos completos, filtros, enlaces y paginación correctos', flush=True)
        empty_and_unavailable(browser)
        print('Estados sin resultados y ERP no disponible correctos', flush=True)
        browser.close()


if __name__ == '__main__':
    main()
