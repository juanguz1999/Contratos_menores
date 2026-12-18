"""Contraste del paso final, estados de IA y confirmación con respuestas sintéticas."""
import time
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from continuidad_browser import config, editor_html
from editor_header_browser import contrast
from requerimientos_browser import ROOT, static_asset


def fixture(kind):
    state = config(kind)
    state.update(datos={'tipo': kind, 'area_usuaria': 'QA', 'denominacion': 'Conexión ≥ 10 Mbps',
                        'objetivo': '**Objetivo de prueba**', 'equipamiento': 'Equipo de prueba', 'jefe_area_id': 8},
                 secciones={kind: [['generales', 'Datos generales', ['area_usuaria', 'denominacion']],
                                   ['objetivo', 'Objetivo', ['objetivo']], ['recursos', 'Recursos', ['equipamiento']]]},
                 etiquetas={'area_usuaria': 'Área usuaria', 'denominacion': 'Contratación',
                            'objetivo': 'Objetivo', 'equipamiento': 'Equipamiento'},
                 areas=[{'valor': 'QA', 'etiqueta': 'Área de prueba'}],
                 jefes=[{'id': 8, 'nombre': 'Responsable de prueba'}], firma_roles=['JEFE_AREA'],
                 ia_disponible=True, word_editor_disponible=True)
    with patch('continuidad_browser.config', return_value=state):
        return editor_html(kind, 'qa-review-contrast')


def readable(text, surface):
    foreground, background = text.evaluate('''(node, surface) => {
      const canvas=document.createElement('canvas'); canvas.width=canvas.height=1;
      const ctx=canvas.getContext('2d',{willReadFrequently:true});
      function color(value) { ctx.clearRect(0,0,1,1);ctx.fillStyle=value;ctx.fillRect(0,0,1,1);
        return [...ctx.getImageData(0,0,1,1).data]; }
      let parent=surface, bg=color(getComputedStyle(parent).backgroundColor);
      while(bg[3]===0 && parent.parentElement){parent=parent.parentElement;bg=color(getComputedStyle(parent).backgroundColor);}
      const fg=color(getComputedStyle(node).color);
      return [fg.slice(0,3),bg.slice(0,3)].map(rgb=>'rgb('+rgb.join(',')+')');
    }''', surface.element_handle())
    ratio = contrast(foreground, background)
    assert ratio >= 4.5, (text.inner_text(), foreground, background, ratio)


def setup(page, kind):
    state = {'errors': [], 'starts': 0}
    page.on('pageerror', lambda error: state['errors'].append(str(error)))
    page.route('**/static/**', static_asset)
    page.route('**/__qa/review', lambda route: route.fulfill(body=fixture(kind), content_type='text/html'))
    now = int(time.time())
    page.route('**/sesion/renovar', lambda route: route.fulfill(json={
        'usuario': 7, 'inicio': now, 'ahora': now, 'absoluta': now + 28800, 'inactividad': now + 1800}))
    page.route('**/tdr-eett/editor/descargar/pdf', lambda route: route.fulfill(body=b'%PDF-1.7\nQA', content_type='application/pdf'))
    def start(route):
        state['starts'] += 1
        route.fulfill(status=202 if state['starts'] == 1 else 503,
                      json={'estado': 'EN_CURSO', 'token': 'qa-review', 'bloques_revisados': 3, 'total_bloques': 5}
                      if state['starts'] == 1 else {'error': 'No se pudo completar la revisión de prueba.'})
    page.route('**/tdr-eett/revision-ia-previa', start)
    page.route('**/tdr-eett/revision-ia-previa/qa-review', lambda route: route.fulfill(json={
        'estado': 'EXITOSO', 'resumen': 'Revisión de prueba completada.',
        'hallazgos': [{'tipo': 'Plazo', 'severidad': 'baja', 'evidencia': 'Texto de prueba',
                       'explicacion': 'Explicación de prueba', 'sugerencia': 'Sugerencia de prueba'}]}))
    return state


def screen_checks(page):
    for header in page.locator('.de-review-section__trigger').all():
        readable(header.locator('.de-review-section__name'), header)
        readable(header.locator('small'), header)
        readable(header.locator('.de-review-section__number'), header.locator('.de-review-section__number'))
    page.get_by_role('button', name='Expandir todo', exact=True).click()
    for title in page.locator('.de-review-card h4').all():
        readable(title, title.locator('xpath=ancestor::article'))
    ai = page.locator('.de-review-ai')
    for selector in ['h3', '.de-eyebrow', 'p']:
        readable(ai.locator(selector).first, ai)
    for button in page.locator('.de-review-layout button, .de-word-card button, .de-actions button').all():
        if button.is_visible() and button.is_enabled():
            readable(button, button)
            button.hover()
            readable(button, button)
            page.mouse.move(0, 0)
    page.get_by_role('button', name='Contraer todo', exact=True).click()
    for header in page.locator('.de-review-section__trigger').all():
        readable(header.locator('.de-review-section__name'), header)
    page.locator('.de-review-section__trigger').first.click()


def ai_checks(page):
    ai = page.locator('.de-review-ai')
    button = ai.get_by_role('button', name='Evaluar documento con IA', exact=True)
    button.click()
    progress = ai.locator('.de-review-ai__progress')
    expect(progress).to_contain_text('60 %')
    for selector in ['strong', 'small', 'b', 'p']:
        readable(progress.locator(selector).first, progress)
    expect(ai.get_by_text('Revisión de prueba completada.', exact=True)).to_be_visible(timeout=12000)
    ai.locator('summary').click()
    readable(ai.locator('summary'), ai.locator('details'))
    for paragraph in ai.locator('details p').all():
        readable(paragraph, ai.locator('details'))
    button.click()
    error = ai.get_by_role('alert')
    expect(error).to_contain_text('No se pudo completar')
    readable(error, ai)


def check(browser, kind, width, output):
    page = browser.new_page(viewport={'width': width, 'height': 1100})
    state = setup(page, kind)
    page.goto('http://127.0.0.1:5177/__qa/review', wait_until='networkidle')
    page.locator('.de-steps button').nth(4).click()
    for theme in ['dark', 'light']:
        page.evaluate('theme => { document.documentElement.dataset.theme=theme; document.documentElement.dataset.effectiveTheme=theme; }', theme)
        screen_checks(page)
        page.locator('.de-panel').screenshot(path=str(output / f'{kind}-{width}-{theme}.png'))
        page.get_by_role('button', name='Revisar y enviar', exact=True).click()
        dialog = page.get_by_role('dialog', name='Confirmar envío a revisión')
        expect(dialog).to_be_visible()
        confirm = dialog.locator('.de-send-dialog__confirm')
        readable(confirm.locator('span'), confirm)
        confirm.locator('input').check()
        readable(dialog.get_by_role('button', name='Confirmar y enviar'), dialog.get_by_role('button', name='Confirmar y enviar'))
        dialog.get_by_role('button', name='Seguir revisando').click()
    page.evaluate('document.documentElement.dataset.theme="dark";document.documentElement.dataset.effectiveTheme="dark"')
    ai_checks(page)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not state['errors'], state['errors']
    page.close()


def main():
    output = ROOT / 'tmp/review-contrast'
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for kind, width in [('TDR', 1440), ('TDR', 390), ('EETT', 1440), ('EETT', 390)]:
            check(browser, kind, width, output)
            print(f'{kind} {width}px: review panels, buttons, AI states and confirmation readable')
        browser.close()


if __name__ == '__main__':
    main()
