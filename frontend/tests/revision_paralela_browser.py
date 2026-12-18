"""La revisión Vue permite registrar observaciones sin anunciar una devolución inmediata."""
import html
import json

from playwright.sync_api import expect, sync_playwright

from requerimientos_browser import ROOT, static_asset


def fixture(finalizada=False):
    steps = [{'id': n, 'role': role, 'roleLabel': role, 'days': 2, 'dueLabel': 'Plazo de prueba',
              'status': status, 'current': status == 'PENDIENTE', 'reviewer': 'Revisor de prueba',
              'field': 'general', 'fieldLabel': 'Documento en general', 'observation': observation}
             for n, (role, status, observation) in enumerate([
                 ('Compras', 'OBSERVADO', 'Precisar las actividades'),
                 ('Contabilidad', 'CONFORME', ''),
                 ('Presupuesto', 'OBSERVADO' if finalizada else 'PENDIENTE',
                  'Corregir la forma de pago' if finalizada else ''),
                 ('SSOMA', 'CONFORME' if finalizada else 'PENDIENTE', '')], 1)]
    review = {'id': 7, 'phase': 1 if finalizada else 2, 'version': 1,
              'canEdit': finalizada, 'steps': steps}
    actions = {'id': 7, 'canEdit': finalizada, 'canReview': not finalizada,
               'reviewRole': 'Presupuesto', 'version': 1, 'edition': 2,
               'fields': [{'value': 'general', 'label': 'Documento en general'}]}
    if finalizada:
        actions['correction'] = {'field': 'general', 'fieldLabel': 'Observaciones de las especialidades',
            'text': 'Compras: Precisar las actividades\n\nPresupuesto: Corregir la forma de pago',
            'role': 'Revisión técnica'}
    def mount(identifier, state):
        payload = html.escape(json.dumps(state, ensure_ascii=False), quote=True)
        return f'<div id="{identifier}" data-state="{payload}"></div>'
    styles = ['app.css', 'ui-refinada.css', 'mobile.css', 'documento_detalle.css',
              'vue/documento_detalle.css', 'design-system.css']
    links = ''.join(f'<link rel="stylesheet" href="/static/{name}">' for name in styles)
    return f'''<!doctype html><html lang="es"><meta charset="utf-8">
      <meta name="viewport" content="width=device-width,initial-scale=1">{links}
      <style>main.qa{{margin:0 auto;padding:16px;max-width:1300px}}</style><body>
      <main class="qa"><div class="dv-documento">{mount('documento-revision-vue', review)}
      {mount('documento-acciones-vue', actions)}</div></main>
      <script type="module" src="/static/vue/documento_detalle.js"></script></body></html>'''


def pending(page):
    page.goto('http://127.0.0.1:5177/__qa/parallel/pending', wait_until='networkidle')
    expect(page.locator('.dv-estado-turno')).to_have_count(2)
    expect(page.locator('.dv-observacion')).to_have_count(1)
    expect(page.get_by_role('link', name='Atender observación')).to_have_count(0)
    page.get_by_role('button', name='Hay algo que corregir').click()
    page.get_by_label('Detalle o corrección solicitada').fill('Precisar la forma de pago')
    button = page.get_by_role('button', name='Registrar observación', exact=True)
    expect(button).to_be_visible()
    expect(button).to_have_attribute('data-confirm-boton', 'Sí, registrar observación')
    expect(button).to_have_attribute('data-confirm',
        'Se registrará su observación. Las demás especialidades podrán seguir revisando; el documento se devolverá al elaborador cuando todas terminen.')
    page.evaluate('''document.querySelector('form[data-revision-documento]').addEventListener('submit',e=>{
      e.preventDefault();window.qaSubmission=Object.fromEntries(new FormData(e.target,e.submitter))})''')
    button.click()
    submitted = page.evaluate('window.qaSubmission')
    assert submitted['decision'] == 'OBSERVADO' and submitted['observacion'] == 'Precisar la forma de pago'
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')


def completed(page):
    page.goto('http://127.0.0.1:5177/__qa/parallel/completed', wait_until='networkidle')
    expect(page.locator('.dv-observacion')).to_have_count(2)
    expect(page.locator('.dv-estado-turno')).to_have_count(0)
    correction = page.locator('.dv-correction-note')
    expect(correction).to_contain_text('Precisar las actividades')
    expect(correction).to_contain_text('Corregir la forma de pago')
    expect(page.locator('form[data-revision-documento]')).to_have_count(0)
    expect(page.get_by_role('link', name='Atender observación', exact=True)).to_have_count(3)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')


def exercise(browser, width, theme, output):
    page = browser.new_page(viewport={'width': width, 'height': 1100}, reduced_motion='reduce')
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.add_init_script(f'document.addEventListener("DOMContentLoaded",()=>{{document.documentElement.dataset.theme="{theme}";document.documentElement.dataset.effectiveTheme="{theme}"}})')
    page.route('**/static/**', static_asset)
    page.route('**/__qa/parallel/*', lambda route: route.fulfill(
        body=fixture(route.request.url.endswith('/completed')), content_type='text/html'))
    pending(page)
    page.screenshot(path=str(output / f'pendiente-{width}-{theme}.png'), full_page=True)
    completed(page)
    page.screenshot(path=str(output / f'observado-{width}-{theme}.png'), full_page=True)
    assert not errors, errors
    page.close()


def main():
    output = ROOT / 'tmp/revision-paralela'
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for width in [1440, 390, 320]:
            for theme in ['light', 'dark']:
                exercise(browser, width, theme, output)
        browser.close()
    print('Revisión Vue paralela: observaciones abiertas, formulario y devolución conjunta; ambos temas y 3 anchos correctos.')


if __name__ == '__main__':
    main()
