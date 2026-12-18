"""Aprobaciones: Vue, filtros locales, contraste y acceso a revisión con datos sintéticos."""
import html
import json

from playwright.sync_api import expect, sync_playwright

from requerimientos_browser import ROOT, static_asset
from review_contrast_browser import readable

TITLE = ('Servicio de internet satelital para la sede Pampas – Áncash e interconexión '
         'mediante VPN Site to Site con la sede central · Capacidad ≥ 10 Mbps & soporte 24/7')


def fixture():
    base = {'erpDisponible': True, 'area': 'Departamento de Ingeniería y Proyectos',
            'analista': 'Analista de prueba', 'monto': 'S/ 7,000.00', 'nivel': 2, 'niveles': 4,
            'desde': '14/12/2026 10:30', 'desdeEnvio': True}
    return {'items': [
        {**base, 'id': 1, 'codigo': 'EXP-QA-001', 'requisicion': 'REQ-1', 'objeto': TITLE, 'dias': 9, 'gravedad': 'danger'},
        {**base, 'id': 2, 'codigo': 'EXP-QA-002', 'requisicion': 'REQ-2', 'objeto': 'Equipos de medición',
         'analista': 'Analista QA2', 'dias': 3, 'gravedad': 'warning'},
        {**base, 'id': 3, 'codigo': 'EXP-QA-003', 'requisicion': 'REQ-3', 'objeto': 'Servicio técnico',
         'area': 'Departamento de TI y Comunicaciones', 'dias': 0, 'gravedad': ''},
        {**base, 'id': 4, 'codigo': 'EXP-QA-004', 'requisicion': 'REQ-4', 'objeto': 'Sin ERP',
         'erpDisponible': False, 'dias': None, 'gravedad': '', 'desdeEnvio': False}],
        'propios': [{'id': 99, 'codigo': 'EXP-QA-PROPIO', 'nivel_actual': 2,
                     'aviso_bloqueo': 'Debe decidir otro aprobador de su nivel.'}],
        'erpDisponible': False, 'umbral': 3, 'modo': {'total': 4}}


def document(state):
    payload = html.escape(json.dumps(state, ensure_ascii=False), quote=True)
    return f'''<!doctype html><html lang="es" data-theme="light" data-effective-theme="light">
      <meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
      <link rel="stylesheet" href="/static/app.css"><link rel="stylesheet" href="/static/ui-refinada.css">
      <link rel="stylesheet" href="/static/vue/aprobaciones.css"><link rel="stylesheet" href="/static/design-system.css">
      <style>main.qa-shell{{width:100%;max-width:1480px;margin:0 auto;padding:24px}}
      @media(max-width:700px){{main.qa-shell{{padding:16px}}}}</style>
      <body><main class="qa-shell"><div id="ap-vue-root" data-state="{payload}" aria-busy="true"></div></main>
      <script type="module" src="/static/vue/aprobaciones.js"></script></body></html>'''


def layout(page, width, theme, output):
    page.evaluate('theme => {document.documentElement.dataset.theme=theme;document.documentElement.dataset.effectiveTheme=theme}', theme)
    hero = page.locator('.apw-hero')
    expect(hero).to_have_css('background-color', 'rgb(18, 53, 74)')
    expect(hero).to_have_css('background-image', 'none')
    for selector in ['h2', 'p', '.apw-eyebrow']:
        readable(hero.locator(selector), hero)
    for selector in ['strong', 'span']:
        readable(hero.locator('.apw-hero__total').locator(selector), hero.locator('.apw-hero__total'))
    for row in page.locator('.apw-item').all():
        for text in row.locator('h3, dt, dd, .apw-area, .apw-amount strong').all():
            readable(text, row)
        for field in row.locator('.apw-meta > div').all():
            label, value = field.locator('dt').bounding_box(), field.locator('dd').bounding_box()
            assert value['y'] >= label['y'] + label['height'] + 3
            assert value['x'] >= label['x'] + 20
        assert row.locator('h3').evaluate('n=>n.scrollHeight<=n.clientHeight+1 && getComputedStyle(n).webkitLineClamp==="none"')
    for badge in page.locator('.status').all():
        readable(badge, badge)
    for text in page.locator('.apw-notice strong, .apw-notice p, .apw-notice a').all():
        readable(text, text.locator('xpath=ancestor::div[@role="status"]'))
    for action in page.locator('.apw-item .apw-button').all():
        readable(action, action); action.hover(); readable(action, action); page.mouse.move(0, 0)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), (width, theme)
    page.screenshot(path=str(output / f'aprobaciones-{width}-{theme}.png'), full_page=True, animations='disabled')


def exercise(browser, width, output):
    page = browser.new_page(viewport={'width': width, 'height': 1100})
    state = fixture(); requests = []; errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/static/**', static_asset)
    def serve(route):
        requests.append(route.request.url)
        route.fulfill(body=document(state), content_type='text/html')
    page.route('http://127.0.0.1:5177/aprobaciones', serve)
    page.goto('http://127.0.0.1:5177/aprobaciones', wait_until='networkidle')
    expect(page.locator('#ap-vue-root')).not_to_have_attribute('aria-busy', 'true')
    expect(page.locator('#ap-jinja-fallback')).to_have_count(0)
    expect(page.locator('.apw-item')).to_have_count(4)
    expect(page.locator('.apw-item h3').first).to_have_text(TITLE)
    assert page.locator('.apw-code').all_text_contents() == [item['codigo'] for item in state['items']]
    for item in state['items']:
        expect(page.get_by_role('link', name=item['codigo'], exact=True)).to_have_attribute('href', f'/expedientes/{item["id"]}/revision')
    expect(page.get_by_role('link', name='EXP-QA-PROPIO')).to_have_attribute('href', '/expedientes/99')
    expect(page.locator('a[href="/expedientes/99/revision"]')).to_have_count(0)
    for theme in ['light', 'dark']:
        layout(page, width, theme, output)
    page.locator('.apw-help summary').click()
    expect(page.locator('.apw-help')).to_contain_text('El administrador definió 4 pasos')
    query = page.get_by_role('searchbox', name='Buscar en su bandeja')
    for needle, expected in [('exp-qa-002', 'EXP-QA-002'), ('ANALISTA QA2', 'EXP-QA-002'),
                             ('REQ-3', 'EXP-QA-003'), ('medición', 'EXP-QA-002'), ('TI y Comunicaciones', 'EXP-QA-003')]:
        query.fill(needle); expect(page.locator('.apw-item')).to_have_count(1)
        expect(page.locator('.apw-code')).to_have_text(expected)
    query.fill('No existe')
    expect(page.get_by_role('heading', name='No encontramos expedientes con esa búsqueda')).to_be_visible()
    page.locator('.apw-empty').get_by_role('button', name='Limpiar búsqueda').click()
    expect(page.locator('.apw-item')).to_have_count(4)
    query.fill('REQ-1'); query.press('Escape')
    expect(page.locator('.apw-item')).to_have_count(4)
    assert len(requests) == 1, 'La búsqueda local no debe recargar la página'
    state.update(items=[], propios=[], erpDisponible=True, modo={'total': 0})
    page.reload(wait_until='networkidle')
    expect(page.get_by_role('heading', name='No hay expedientes esperando su aprobación')).to_be_visible()
    expect(page.get_by_role('link', name='Revisar y decidir')).to_have_count(0)
    page.locator('.apw-help summary').click()
    expect(page.locator('.apw-help')).to_contain_text('Aún no hay personas en el flujo de aprobación')
    assert not errors, errors
    page.close()


def main():
    output = ROOT / 'tmp/aprobaciones-workspace'; output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for width in [1440, 1024, 768, 390, 320]:
            exercise(browser, width, output)
            print(f'{width}px: Vue, cabecera, contraste, filtros y decisiones autorizadas correctos', flush=True)
        browser.close()


if __name__ == '__main__':
    main()
