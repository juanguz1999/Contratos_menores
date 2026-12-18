"""Cabecera del documento Vue: contraste, estados, navegación y adaptación sin datos reales."""
import html
import json
import re
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from requerimientos_browser import ROOT, static_asset
from review_contrast_browser import readable

TITLE = ('Servicio de internet satelital para la sede Pampas – Áncash e interconexión '
         'mediante VPN Site to Site con la sede central · Capacidad ≥ 10 Mbps & soporte 24/7')
CASES = {
    'draft': {'status': 'BORRADOR', 'statusLabel': 'Borrador', 'canEdit': True},
    'observed': {'status': 'OBSERVADO', 'statusLabel': 'Observado', 'canEdit': True},
    'review': {'status': 'PENDIENTE_VERIFICACION', 'statusLabel': 'En revisión', 'canReview': True},
    'sign': {'status': 'PENDIENTE_FIRMA', 'statusLabel': 'Pendiente de firma', 'canSign': True},
    'ready': {'status': 'CONFORME', 'statusLabel': 'Conforme', 'canLink': True, 'annexesConfirmed': True,
              'hasCandidates': True, 'candidate': {'objeto': 'Requerimiento de prueba', 'numero': 'QA-7'}},
    'linked': {'status': 'CONFORME', 'statusLabel': 'En expediente', 'expedienteId': 7},
}


def fixture(case, kind):
    state = {'id': 7, 'code': f'{kind}-QA-7', 'type': kind, 'title': TITLE,
             'area': 'Departamento de prueba', 'hasTracking': True, 'hasReviews': False,
             'creador': {'nombre': 'Persona de prueba', 'gerencia': 'Gerencia de prueba', 'area': 'Área de prueba'},
             **CASES[case]}
    payload = html.escape(json.dumps(state, ensure_ascii=False), quote=True)
    styles = ['app.css', 'ui-refinada.css', 'mobile.css', 'process_intro.css', 'documento_detalle.css',
              'tdr_detalle_unificado.css', 'vue/documento_detalle.css', 'vue/OrganizacionCreador.css', 'design-system.css']
    links = ''.join(f'<link rel="stylesheet" href="/static/{name}">' for name in styles)
    return f'''<!doctype html><html lang="es"><meta charset="utf-8">
      <meta name="viewport" content="width=device-width,initial-scale=1">{links}
      <style>main.qa{{margin:0 auto;padding:24px;max-width:1400px}}
      @media(max-width:700px){{main.qa{{padding:16px}}}}</style><body><main class="qa">
      <div class="dv-documento"><div id="documento-detalle-vue" data-state="{payload}"></div>
      <section id="documento-consulta">Documento de prueba</section>
      <section id="seguimiento-documento">Revisión de prueba</section>
      <section id="historial-documento">Historial de prueba</section>
      <section id="firma-tdr">Firma de prueba</section></div></main>
      <script type="module" src="/static/vue/documento_detalle.js"></script></body></html>'''


def check_header(page, case, kind, theme):
    page.evaluate('theme => {document.documentElement.dataset.theme=theme;document.documentElement.dataset.effectiveTheme=theme}', theme)
    hero = page.get_by_role('region', name='Estado del documento')
    expect(hero).to_have_css('background-color', 'rgb(18, 53, 74)')
    expect(hero).to_have_css('background-image', 'none')
    title = hero.get_by_role('heading', level=2)
    expect(title).to_have_text(TITLE)
    assert title.evaluate('n=>n.scrollHeight<=n.clientHeight+1 && getComputedStyle(n).webkitLineClamp==="none"')
    for selector in ['h2', '.dv-overview-kicker', 'p', 'p strong']:
        for text in hero.locator(selector).all():
            readable(text, hero)
    expect(hero.locator('.dv-overview-kicker')).to_contain_text(f'{kind}-QA-7')
    badge = hero.locator('.p-tag')
    expect(badge).to_have_text(CASES[case]['statusLabel'])
    readable(badge, badge)
    for button in hero.locator('.p-button').all():
        readable(button, button)
        button.hover()
        readable(button, button)
    page.mouse.move(0, 0)
    expect(hero.get_by_role('link', name='Volver a documentos')).to_have_attribute('href', '/tdr-eett')
    expect(page.get_by_role('region', name='Organización del creador')).to_contain_text('Gerencia de prueba')
    if case == 'sign':
        expect(hero.get_by_role('link', name='Ir a la firma')).to_have_css('background-color', 'rgb(123, 35, 66)')
    if case == 'linked':
        expect(hero.get_by_role('link', name='Abrir expediente')).to_have_attribute('href', '/expedientes/7')
        expect(page.get_by_role('navigation', name='Secciones del documento')).to_have_count(0)
    else:
        expect(page.get_by_role('navigation', name='Secciones del documento')).to_be_visible()
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')


def exercise(browser, width, output):
    page = browser.new_page(viewport={'width': width, 'height': 1100}, reduced_motion='reduce')
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/static/**', static_asset)
    def serve(route):
        query = parse_qs(urlsplit(route.request.url).query)
        route.fulfill(body=fixture(query['case'][0], query['kind'][0]), content_type='text/html')
    page.route('**/__qa/document-header*', serve)
    cases = CASES if width in (1440, 390) else ['sign', 'linked']
    for index, case in enumerate(cases):
        kind = 'EETT' if index % 2 else 'TDR'
        page.goto(f'http://127.0.0.1:5177/__qa/document-header?case={case}&kind={kind}', wait_until='networkidle')
        for theme in ['light', 'dark']:
            check_header(page, case, kind, theme)
            page.locator('#documento-detalle-vue').screenshot(
                path=str(output / f'{case}-{width}-{theme}.png'), animations='disabled')
        if case == 'sign':
            page.get_by_role('link', name='Ir a la firma').click()
            expect(page).to_have_url(re.compile(r'#firma-tdr$'))
    assert not errors, errors
    page.close()


def main():
    output = ROOT / 'tmp/documento-header'
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for width in [1440, 768, 390, 320]:
            exercise(browser, width, output)
        browser.close()
    print('Cabecera Vue azul sólido: estados TDR/EETT, contraste en ambos temas, navegación y 4 anchos correctos.')


if __name__ == '__main__':
    main()
