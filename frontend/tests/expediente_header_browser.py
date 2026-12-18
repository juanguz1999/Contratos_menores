"""Cabecera Vue del expediente con datos sintéticos y sin abrir registros reales."""
import html
import json

from playwright.sync_api import expect, sync_playwright

from requerimientos_browser import ROOT, static_asset
from review_contrast_browser import readable

TITLE = ('Servicio de internet satelital para la sede Pampas – Áncash e interconexión '
         'mediante VPN Site to Site con la sede central · Capacidad ≥ 10 Mbps & soporte 24/7')


def document(tone='warning'):
    state = {'code': 'EXP-QA-007', 'title': TITLE, 'number': 'QA-007',
             'area': 'Departamento de Ingeniería y Proyectos de la Gerencia de Operaciones',
             'amount': 'S/ 7,000.00', 'statusLabel': 'Estado de prueba', 'statusTone': tone}
    creator = {'nombre': 'Creador de prueba', 'gerencia': 'Gerencia de prueba', 'area': 'Área de prueba'}
    def payload(value):
        return html.escape(json.dumps(value, ensure_ascii=False), quote=True)
    steps = ''.join(f'<li class="pb-av-paso {"actual" if n == 1 else "pendiente"}"><a href="#tab-{n}">'
                    f'<span class="pb-av-n"><span class="pb-av-num">{n}</span></span>'
                    f'<span class="pb-av-nombre">Etapa {n}</span></a></li>' for n in range(1, 8))
    return f'''<!doctype html><html lang="es" data-theme="light" data-effective-theme="light">
      <meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
      <link rel="stylesheet" href="/static/app.css"><link rel="stylesheet" href="/static/ui-refinada.css">
      <link rel="stylesheet" href="/static/documento_detalle.css"><link rel="stylesheet" href="/static/expediente_detalle.css">
      <link rel="stylesheet" href="/static/vue/expediente_resumen.css"><link rel="stylesheet" href="/static/vue/OrganizacionCreador.css">
      <link rel="stylesheet" href="/static/design-system.css">
      <style>main.qa-shell{{width:100%;max-width:1480px;margin:0 auto;padding:24px}}
      @media(max-width:700px){{main.qa-shell{{padding:16px}}}}</style>
      <body><main class="qa-shell"><section class="summary-detail exp-header exp-header--solid" data-tour="exp-cabecera">
      <div id="expediente-cabecera-vue" data-state="{payload(state)}"></div>
      <div id="expediente-creador-vue" data-state="{payload(creator)}"></div>
      <div class="pb-avance"><p class="pb-av-resumen">Paso 1 de 7: Preparación</p>
      <ol class="pb-av-lista" aria-label="Avance del expediente">{steps}</ol></div>
      <div class="next-step mine" role="region" aria-label="Próximo paso"><div class="next-step-body">
      <span class="next-step-label">Próximo paso</span><strong>Continuar con la aprobación</strong>
      <p>Revise el expediente antes de enviarlo.</p></div></div></section></main>
      <script type="module" src="/static/vue/expediente_resumen.js"></script></body></html>'''


def check_theme(page, theme, output, width):
    page.evaluate('theme => {document.documentElement.dataset.theme=theme;document.documentElement.dataset.effectiveTheme=theme}', theme)
    hero = page.locator('.exph-hero')
    expect(hero).to_have_css('background-color', 'rgb(18, 53, 74)')
    expect(hero).to_have_css('background-image', 'none')
    expect(page.locator('.exp-header')).to_have_css('background-image', 'none')
    title = hero.get_by_role('heading', level=2)
    expect(title).to_have_text(TITLE)
    assert title.evaluate('n=>n.scrollHeight<=n.clientHeight+1 && getComputedStyle(n).webkitLineClamp==="none"')
    for selector in ['.exph-hero__title', '.exph-hero__eyebrow', '.exph-hero__code', 'dt', 'dd']:
        for text in hero.locator(selector).all():
            readable(text, hero)
    badge = hero.locator('.status')
    readable(badge, badge)
    for node in hero.locator('h2, dl > div, .exph-hero__identity > div').all():
        assert node.evaluate('n => n.scrollWidth <= n.clientWidth + 1'), (width, theme)
    expect(hero.locator('dd').nth(0)).to_have_text('QA-007')
    expect(hero.locator('dd').nth(1)).to_contain_text('Ingeniería')
    expect(hero.locator('dd').nth(2)).to_have_text('S/ 7,000.00')
    creator = page.get_by_role('region', name='Organización del creador')
    expect(creator).to_contain_text('Gerencia de prueba')
    expect(creator).to_contain_text('Área de prueba')
    assert hero.bounding_box()['y'] + hero.bounding_box()['height'] <= creator.bounding_box()['y']
    expect(page.get_by_role('list', name='Avance del expediente')).to_be_visible()
    expect(page.locator('.pb-av-lista a')).to_have_count(7)
    expect(page.get_by_role('region', name='Próximo paso')).to_be_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (width, theme)
    page.screenshot(path=str(output / f'cabecera-{width}-{theme}.png'), full_page=True, animations='disabled')


def exercise(browser, width, output):
    page = browser.new_page(viewport={'width': width, 'height': 1100})
    errors = []; page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/static/**', static_asset)
    page.route('**/__qa/expediente-header*', lambda route: route.fulfill(
        body=document(route.request.url.rsplit('=', 1)[-1]), content_type='text/html'))
    page.goto('http://127.0.0.1:5177/__qa/expediente-header?tone=warning', wait_until='networkidle')
    for theme in ['light', 'dark']:
        check_theme(page, theme, output, width)
    if width == 1440:
        for tone in ['danger', 'success', 'info']:
            page.goto(f'http://127.0.0.1:5177/__qa/expediente-header?tone={tone}', wait_until='networkidle')
            for theme in ['light', 'dark']:
                check_theme(page, theme, output, width)
    assert not errors, errors
    page.close()


def main():
    output = ROOT / 'tmp/expediente-header'; output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for width in [1440, 768, 390, 320]:
            exercise(browser, width, output)
            print(f'{width}px: cabecera Vue, contraste, datos, origen y avance correctos', flush=True)
        browser.close()


if __name__ == '__main__':
    main()
